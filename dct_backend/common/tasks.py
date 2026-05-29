from celery import shared_task
from django.utils import timezone
from datetime import timedelta


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def send_push_notification(self, user_id, title, message, notification_id=None):
    try:
        from firebase_admin import messaging
        from apps.accounts.models import AgentProfile
        profile = AgentProfile.objects.get(user_id=user_id)
        if not profile.device_token:
            return
        msg = messaging.Message(
            notification=messaging.Notification(title=title, body=message),
            token=profile.device_token,
        )
        messaging.send(msg)
        if notification_id:
            from apps.notifications.models import Notification
            Notification.objects.filter(id=notification_id).update(
                status="sent", last_attempted_at=timezone.now()
            )
    except Exception as exc:
        if notification_id:
            try:
                from apps.notifications.models import Notification
                notif = Notification.objects.get(id=notification_id)
                notif.retry_count += 1
                notif.last_attempted_at = timezone.now()
                if notif.retry_count >= 3:
                    notif.status = "permanently_failed"
                notif.save(update_fields=["retry_count", "last_attempted_at", "status"])
            except Exception:
                pass
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_notification(self, user_id, subject, template, context):
    try:
        from django.core.mail import send_mail
        from django.template.loader import render_to_string
        from apps.accounts.models import User
        user = User.objects.get(id=user_id)
        try:
            body = render_to_string(f"emails/{template}.html", context)
        except Exception:
            body = subject
        send_mail(subject, body, None, [user.email], html_message=body, fail_silently=False)
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task
def refresh_analytics_cache():
    from apps.tenants.models import Organization
    from apps.submissions.models import FormSubmission
    from django.core.cache import cache
    from django.db.models import Count
    for org in Organization.objects.filter(status="active"):
        counts = (
            FormSubmission.objects.filter(organization=org, is_archived=False)
            .values("status").annotate(total=Count("id"))
        )
        summary = {row["status"]: row["total"] for row in counts}
        cache.set(f"analytics_summary_{org.id}", summary, timeout=120)


@shared_task
def invalidate_org_sessions(organization_id):
    from apps.accounts.models import User
    try:
        from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
        user_ids = User.objects.filter(organization_id=organization_id).values_list("id", flat=True)
        tokens = OutstandingToken.objects.filter(user_id__in=user_ids)
        BlacklistedToken.objects.bulk_create(
            [BlacklistedToken(token=t) for t in tokens], ignore_conflicts=True
        )
    except Exception:
        pass


@shared_task
def archive_expired_submissions():
    from apps.tenants.models import Organization
    from apps.submissions.models import FormSubmission
    for org in Organization.objects.filter(status="active", data_retention_days__isnull=False):
        cutoff = timezone.now() - timedelta(days=org.data_retention_days)
        FormSubmission.objects.filter(
            organization=org, submitted_at__lt=cutoff, is_archived=False
        ).update(is_archived=True)


@shared_task
def cleanup_expired_exports():
    from apps.exports.models import DataExport
    from django.conf import settings
    import boto3
    expired = DataExport.objects.filter(expires_at__lt=timezone.now(), status="ready")
    try:
        s3 = boto3.client(
            "s3",
            endpoint_url=getattr(settings, "R2_ENDPOINT_URL", None),
            aws_access_key_id=getattr(settings, "R2_ACCESS_KEY", None),
            aws_secret_access_key=getattr(settings, "R2_SECRET_KEY", None),
        )
        for export in expired:
            if export.file_url:
                try:
                    key = export.file_url.split(settings.R2_BUCKET_NAME + "/")[-1].split("?")[0]
                    s3.delete_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
                except Exception:
                    pass
    except Exception:
        pass
    expired.update(file_url="", status="expired", error_message="Link expired")


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_ai_report(self, report_id):
    import json, requests as http_requests
    from apps.reports.models import AdminReport
    from apps.submissions.models import FormSubmission
    from django.conf import settings
    report = AdminReport.objects.get(id=report_id)
    try:
        f = report.filters
        qs = FormSubmission.objects.filter(organization=report.organization, status="accepted")
        if f.get("form_id"):   qs = qs.filter(form_id=f["form_id"])
        if f.get("date_from"): qs = qs.filter(submitted_at__date__gte=f["date_from"])
        if f.get("date_to"):   qs = qs.filter(submitted_at__date__lte=f["date_to"])
        if not qs.exists():
            report.is_generated = False
            report.save(update_fields=["is_generated"])
            return
        data = list(qs.values("id", "data", "submitted_at"))
        prompt = (
            f"Generate a {report.report_type} report for {report.organization.name}.\n"
            f"Title: {report.title}\nData: {json.dumps(data, default=str)}"
        )
        report.prompt_used = prompt
        report.save(update_fields=["prompt_used"])
        resp = http_requests.post(
            "https://api.x.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.GROK_API_KEY}"},
            json={"model": "grok-3", "messages": [{"role": "user", "content": prompt}]},
            timeout=30,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        report.content = content
        report.is_generated = True
        report.generated_at = timezone.now()
        report.save(update_fields=["content", "is_generated", "generated_at"])
    except Exception as exc:
        report.is_generated = False
        report.save(update_fields=["is_generated"])
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_data_export(self, export_id):
    import pandas as pd, boto3, uuid, json
    from io import BytesIO
    from apps.exports.models import DataExport
    from apps.submissions.models import FormSubmission
    from django.conf import settings
    export = DataExport.objects.get(id=export_id)
    export.status = "processing"
    export.save(update_fields=["status"])
    try:
        qs = FormSubmission.objects.filter(organization=export.organization)
        f = export.filters
        if f.get("form_id"):   qs = qs.filter(form_id=f["form_id"])
        if f.get("date_from"): qs = qs.filter(submitted_at__date__gte=f["date_from"])
        if f.get("date_to"):   qs = qs.filter(submitted_at__date__lte=f["date_to"])
        if f.get("status") and f["status"] != "all": qs = qs.filter(status=f["status"])
        if f.get("agent_ids"): qs = qs.filter(agent_id__in=f["agent_ids"])
        rows = []
        for sub in qs.select_related("agent", "form"):
            row = {"submission_id": str(sub.id), "form": sub.form.title,
                   "agent": sub.agent.full_name, "status": sub.status,
                   "submitted_at": sub.submitted_at, "latitude": sub.latitude, "longitude": sub.longitude}
            row.update(sub.data)
            rows.append(row)
        df = pd.DataFrame(rows)
        buffer = BytesIO()
        if export.format == "csv":
            df.to_csv(buffer, index=False); content_type, ext = "text/csv", "csv"
        elif export.format == "xlsx":
            with pd.ExcelWriter(buffer, engine="openpyxl") as w: df.to_excel(w, index=False)
            content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"; ext = "xlsx"
        else:
            buffer.write(json.dumps(rows, default=str).encode()); content_type, ext = "application/json", "json"
        buffer.seek(0)
        file_key = f"exports/{export.organization.slug}/{uuid.uuid4()}.{ext}"
        s3 = boto3.client("s3", endpoint_url=settings.R2_ENDPOINT_URL,
                          aws_access_key_id=settings.R2_ACCESS_KEY, aws_secret_access_key=settings.R2_SECRET_KEY)
        s3.upload_fileobj(buffer, settings.R2_BUCKET_NAME, file_key, ExtraArgs={"ContentType": content_type})
        file_url = s3.generate_presigned_url("get_object",
            Params={"Bucket": settings.R2_BUCKET_NAME, "Key": file_key}, ExpiresIn=3600*24)
        export.status = "ready"; export.file_url = file_url; export.row_count = len(rows)
        export.expires_at = timezone.now() + timedelta(hours=24)
        export.save()
        send_email_notification.delay(str(export.requested_by_id), "Your DCT export is ready",
            "export_ready", {"download_url": file_url, "expires_in": "24 hours"})
    except Exception as exc:
        export.status = "failed"; export.error_message = str(exc)
        export.save(update_fields=["status", "error_message"])
        raise self.retry(exc=exc)
