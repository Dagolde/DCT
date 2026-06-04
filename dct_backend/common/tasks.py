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
    import os
    from pathlib import Path

    expired = DataExport.objects.filter(expires_at__lt=timezone.now(), status="ready")

    r2_configured = all([
        getattr(settings, "R2_ENDPOINT_URL", ""),
        getattr(settings, "R2_ACCESS_KEY", ""),
        getattr(settings, "R2_SECRET_KEY", ""),
    ])

    for export in expired:
        if not export.file_url:
            continue
        if r2_configured and export.file_url.startswith("http"):
            try:
                import boto3
                s3 = boto3.client(
                    "s3",
                    endpoint_url=settings.R2_ENDPOINT_URL,
                    aws_access_key_id=settings.R2_ACCESS_KEY,
                    aws_secret_access_key=settings.R2_SECRET_KEY,
                )
                key = export.file_url.split(settings.R2_BUCKET_NAME + "/")[-1].split("?")[0]
                s3.delete_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
            except Exception:
                pass
        elif export.file_url.startswith("/media/"):
            # Local file — delete from disk
            try:
                rel_path = export.file_url.removeprefix("/media/")
                full_path = Path(settings.MEDIA_ROOT) / rel_path
                full_path.unlink(missing_ok=True)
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

        # Also try synced submissions if no accepted ones exist
        if not qs.exists():
            qs = FormSubmission.objects.filter(organization=report.organization)
            if f.get("form_id"):   qs = qs.filter(form_id=f["form_id"])
            if f.get("date_from"): qs = qs.filter(submitted_at__date__gte=f["date_from"])
            if f.get("date_to"):   qs = qs.filter(submitted_at__date__lte=f["date_to"])

        if not qs.exists():
            # No data — mark as generated with an informational message
            report.content = "No submission data found for the selected filters. Accept some submissions first, then regenerate."
            report.is_generated = True
            report.generated_at = timezone.now()
            report.save(update_fields=["content", "is_generated", "generated_at"])
            return

        data_raw = list(qs.values("id", "data", "submitted_at", "status"))

        # Strip base64 image data — it's too large for the context window
        # and not useful for text analysis
        def sanitize_submission(sub):
            clean_data = {}
            if isinstance(sub.get("data"), dict):
                for k, v in sub["data"].items():
                    if isinstance(v, str) and len(v) > 500:
                        clean_data[k] = "[photo/binary data omitted]"
                    else:
                        clean_data[k] = v
            else:
                clean_data = sub.get("data", {})
            return {
                "id": str(sub["id"]),
                "status": sub["status"],
                "submitted_at": str(sub["submitted_at"]),
                "data": clean_data,
            }

        data = [sanitize_submission(s) for s in data_raw]

        # Limit to 50 submissions to stay within token limits
        if len(data) > 50:
            data = data[:50]
            data_note = f"(showing first 50 of {len(data_raw)} submissions)"
        else:
            data_note = f"({len(data)} submissions)"
        prompt = (
            f"You are a data analyst. Generate a professional {report.report_type} report.\n"
            f"Organization: {report.organization.name}\n"
            f"Report Title: {report.title}\n"
            f"Total submissions: {len(data)} {data_note}\n"
            f"Submission data:\n{json.dumps(data, default=str)}\n\n"
            f"Write a clear, structured report with key findings, patterns, and recommendations."
        )
        report.prompt_used = prompt
        report.save(update_fields=["prompt_used"])

        api_key = getattr(settings, "GROK_API_KEY", "")
        if not api_key:
            report.content = "AI report generation is not configured. Please set GROK_API_KEY in your .env file."
            report.is_generated = True
            report.generated_at = timezone.now()
            report.save(update_fields=["content", "is_generated", "generated_at"])
            return

        # Detect API provider from key prefix
        # gsk_ = Groq (groq.com), xai- = xAI Grok
        if api_key.startswith("gsk_"):
            api_url = "https://api.groq.com/openai/v1/chat/completions"
            model = "llama-3.3-70b-versatile"  # current Groq production model
        else:
            api_url = "https://api.x.ai/v1/chat/completions"
            model = "grok-3"

        resp = http_requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={"model": model, "messages": [{"role": "user", "content": prompt}]},
            timeout=60,
        )
        # Log the error body before raising so we can see what went wrong
        if not resp.ok:
            error_detail = resp.text[:500]
            raise Exception(f"HTTP {resp.status_code}: {error_detail}")
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        report.content = content
        report.is_generated = True
        report.generated_at = timezone.now()
        report.save(update_fields=["content", "is_generated", "generated_at"])
    except Exception as exc:
        # Save error message so admin can see what went wrong
        error_msg = f"Report generation failed: {type(exc).__name__}: {exc}"
        report.content = error_msg
        report.is_generated = True  # mark done so it stops spinning
        report.generated_at = timezone.now()
        report.save(update_fields=["content", "is_generated", "generated_at"])
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_data_export(self, export_id):
    import pandas as pd, uuid, json
    from io import BytesIO
    from pathlib import Path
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

        # ── Build schema column map: field_id → column header ──────────────────
        # If exporting a single form, use its schema to get ordered labels.
        # For multi-form exports, collect schemas from all forms encountered.
        # Column order: meta fields first, then schema fields (parents before
        # their conditional children), then any unknown keys last.

        def build_column_map(form_obj):
            """
            Returns (ordered_field_ids, id_to_label) for a FormTemplate.
            Conditional (child) fields are inserted immediately after their
            parent field. Column header format:
              - parent: "Label"
              - child:  "↳ Label  [if ParentLabel = value]"
            """
            if form_obj is None:
                return [], {}
            schema = form_obj.schema or {}
            fields = schema.get("fields", [])
            if not fields:
                return [], {}

            # Build lookup dicts
            id_to_field = {f["id"]: f for f in fields if f.get("id")}
            top_level = [f for f in fields if not f.get("condition") and f.get("id")]
            conditional = [f for f in fields if f.get("condition") and f.get("id")]

            ordered_ids = []
            id_to_label = {}

            for parent in top_level:
                pid = parent["id"]
                parent_label = (parent.get("label") or "").strip() or pid
                ordered_ids.append(pid)
                id_to_label[pid] = parent_label

                # Find children of this parent, in original schema order
                children = [
                    c for c in conditional
                    if c.get("condition", {}).get("fieldId") == pid
                ]
                for child in children:
                    cid = child["id"]
                    child_label = (child.get("label") or "").strip() or cid
                    cond = child.get("condition", {})
                    cond_val = cond.get("value", "")
                    operator = cond.get("operator", "equals")
                    op_str = {"equals": "=", "not_equals": "≠", "contains": "contains"}.get(operator, "=")
                    ordered_ids.append(cid)
                    id_to_label[cid] = f"↳ {child_label}  [if {parent_label} {op_str} {cond_val}]"

            # Any remaining conditional fields whose parent wasn't in top_level
            seen = set(ordered_ids)
            for c in conditional:
                if c["id"] not in seen:
                    cid = c["id"]
                    child_label = (c.get("label") or "").strip() or cid
                    ordered_ids.append(cid)
                    id_to_label[cid] = f"↳ {child_label}"

            return ordered_ids, id_to_label

        # Pre-load schemas for all forms in this export
        form_schema_cache = {}  # form_id → (ordered_ids, id_to_label)

        def get_schema_for(form_obj):
            if form_obj is None:
                return [], {}
            fid = str(form_obj.id)
            if fid not in form_schema_cache:
                form_schema_cache[fid] = build_column_map(form_obj)
            return form_schema_cache[fid]

        def sanitize_value(v):
            """Convert a field value to a type safe for pandas / openpyxl."""
            if v is None:
                return ""
            if isinstance(v, str) and len(v) > 32767:
                return "[photo/binary data omitted]"
            if isinstance(v, (list, dict)):
                return json.dumps(v, default=str)
            if hasattr(v, "__float__"):
                return float(v)
            return str(v)

        rows = []
        for sub in qs.select_related("agent", "form"):
            ordered_ids, id_to_label = get_schema_for(sub.form)
            data = sub.data or {}

            row = {
                "submission_id": str(sub.id),
                "form": sub.form.title if sub.form else "",
                "agent": sub.agent.full_name if sub.agent else "",
                "status": sub.status,
                "submitted_at": str(sub.submitted_at) if sub.submitted_at else "",
                "latitude": float(sub.latitude) if sub.latitude is not None else "",
                "longitude": float(sub.longitude) if sub.longitude is not None else "",
            }

            # Add schema fields in order (parent → children), using labels as keys
            seen_ids = set()
            for field_id in ordered_ids:
                col = id_to_label.get(field_id, field_id)
                row[col] = sanitize_value(data.get(field_id))
                seen_ids.add(field_id)

            # Any data keys not in the schema (legacy / unknown fields)
            for field_id, val in data.items():
                if field_id not in seen_ids:
                    row[field_id] = sanitize_value(val)

            rows.append(row)

        df = pd.DataFrame(rows)
        buffer = BytesIO()

        if export.format == "csv":
            df.to_csv(buffer, index=False)
            content_type, ext = "text/csv", "csv"
        elif export.format == "xlsx":
            from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
            from openpyxl.drawing.image import Image as XLImage
            import base64

            # ── Identify photo columns across all forms in this export ──────────
            photo_col_labels = set()   # column header strings that hold photos
            for form_obj in {sub.form for sub in qs.select_related("form") if sub.form}:
                schema_fields = (form_obj.schema or {}).get("fields", [])
                for sf in schema_fields:
                    if sf.get("type") in ("photo", "image", "file"):
                        fid = sf.get("id", "")
                        _, id_to_label = get_schema_for(form_obj)
                        label = id_to_label.get(fid, fid)
                        photo_col_labels.add(label)

            # Write data — photo cells hold "[photo]" placeholder text
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                df.to_excel(writer, index=False, sheet_name="Submissions")
                ws = writer.sheets["Submissions"]

                # ── Colour palettes ────────────────────────────────────────────
                fill_meta     = PatternFill("solid", fgColor="1F3864")
                fill_parent   = PatternFill("solid", fgColor="1A6B8A")
                fill_child    = PatternFill("solid", fgColor="5B3A8A")
                fill_photo    = PatternFill("solid", fgColor="2E4057")   # dark slate for photo headers
                fill_accepted = PatternFill("solid", fgColor="C6EFCE")
                fill_rejected = PatternFill("solid", fgColor="FFC7CE")
                fill_synced   = PatternFill("solid", fgColor="FFEB9C")
                fill_draft    = PatternFill("solid", fgColor="F2F2F2")

                font_header = Font(bold=True, color="FFFFFF", size=10)
                font_normal = Font(size=10)
                align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
                align_left   = Alignment(horizontal="left",   vertical="center", wrap_text=True)

                thin   = Side(style="thin", color="CCCCCC")
                border = Border(left=thin, right=thin, top=thin, bottom=thin)

                meta_cols = {"submission_id", "form", "agent", "status",
                             "submitted_at", "latitude", "longitude"}

                headers = [ws.cell(row=1, column=c).value
                           for c in range(1, ws.max_column + 1)]

                # ── Style header row ───────────────────────────────────────────
                ws.row_dimensions[1].height = 36
                for col_idx, header in enumerate(headers, start=1):
                    cell = ws.cell(row=1, column=col_idx)
                    cell.font = font_header
                    cell.alignment = align_center
                    cell.border = border
                    if header in photo_col_labels:
                        cell.fill = fill_photo
                    elif header in meta_cols:
                        cell.fill = fill_meta
                    elif isinstance(header, str) and header.startswith("↳"):
                        cell.fill = fill_child
                    else:
                        cell.fill = fill_parent

                # Find status column index
                status_col_idx = next(
                    (i for i, h in enumerate(headers, 1) if h == "status"), None
                )

                # Build map: column_index → raw base64 per data row
                # We stored "[photo]" placeholder in df; now we need the real data.
                # Rebuild a photo_data map: {(row_idx, col_idx): base64_string}
                photo_data: dict = {}
                photo_col_indices = {
                    col_idx: header
                    for col_idx, header in enumerate(headers, 1)
                    if header in photo_col_labels
                }

                if photo_col_indices:
                    # Re-iterate submissions in same order to get raw base64
                    for data_row_idx, sub in enumerate(
                        qs.select_related("agent", "form"), start=2
                    ):
                        _, id_to_label = get_schema_for(sub.form)
                        # Reverse map: label → field_id
                        label_to_id = {v: k for k, v in id_to_label.items()}
                        for col_idx, col_label in photo_col_indices.items():
                            field_id = label_to_id.get(col_label)
                            if field_id:
                                raw = (sub.data or {}).get(field_id, "")
                                if isinstance(raw, str) and len(raw) > 100:
                                    photo_data[(data_row_idx, col_idx)] = raw

                # ── Style data rows & embed photos ─────────────────────────────
                PHOTO_ROW_HEIGHT = 100   # pixels-ish for row height
                PHOTO_WIDTH_PX   = 120   # thumbnail width
                PHOTO_HEIGHT_PX  = 90    # thumbnail height

                for row_idx in range(2, ws.max_row + 1):
                    status_val = ""
                    if status_col_idx:
                        status_val = str(
                            ws.cell(row=row_idx, column=status_col_idx).value or ""
                        ).lower()

                    if status_val == "rejected":
                        row_fill = fill_rejected
                    elif status_val == "accepted":
                        row_fill = fill_accepted
                    elif status_val in ("synced", "pending"):
                        row_fill = fill_synced
                    else:
                        row_fill = fill_draft

                    has_photo_in_row = False
                    for col_idx in range(1, ws.max_column + 1):
                        cell = ws.cell(row=row_idx, column=col_idx)
                        cell.fill = row_fill
                        cell.font = font_normal
                        cell.alignment = align_left
                        cell.border = border

                        # Embed image if this is a photo cell
                        b64 = photo_data.get((row_idx, col_idx))
                        if b64:
                            try:
                                img_bytes = base64.b64decode(b64)
                                img_io = BytesIO(img_bytes)
                                xl_img = XLImage(img_io)
                                xl_img.width  = PHOTO_WIDTH_PX
                                xl_img.height = PHOTO_HEIGHT_PX
                                col_letter = get_column_letter(col_idx)
                                xl_img.anchor = f"{col_letter}{row_idx}"
                                ws.add_image(xl_img)
                                cell.value = ""   # clear placeholder text
                                has_photo_in_row = True
                            except Exception:
                                cell.value = "[photo — could not decode]"

                    if has_photo_in_row:
                        ws.row_dimensions[row_idx].height = PHOTO_ROW_HEIGHT

                # ── Auto-fit column widths ─────────────────────────────────────
                for col_idx, header in enumerate(headers, start=1):
                    col_letter = get_column_letter(col_idx)
                    if header in photo_col_labels:
                        # Fixed width for photo columns
                        ws.column_dimensions[col_letter].width = 20
                        continue
                    header_len = len(str(header or ""))
                    max_data_len = max(
                        (len(str(ws.cell(row=r, column=col_idx).value or ""))
                         for r in range(2, min(ws.max_row + 1, 52))),
                        default=0,
                    )
                    ws.column_dimensions[col_letter].width = min(
                        max(header_len, max_data_len, 10), 50
                    ) + 2

                ws.freeze_panes = "A2"

            content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ext = "xlsx"
        else:
            # JSON: use labelled keys too, embed schema metadata
            labelled_rows = []
            for sub, row in zip(qs.select_related("agent", "form"), rows):
                labelled_rows.append(row)
            buffer.write(json.dumps(labelled_rows, default=str, ensure_ascii=False).encode())
            content_type, ext = "application/json", "json"

        buffer.seek(0)
        file_name = f"{uuid.uuid4()}.{ext}"

        # ── Try R2/S3 if configured, otherwise fall back to local media storage ──
        r2_configured = all([
            getattr(settings, "R2_ENDPOINT_URL", ""),
            getattr(settings, "R2_ACCESS_KEY", ""),
            getattr(settings, "R2_SECRET_KEY", ""),
        ])

        if r2_configured:
            import boto3
            file_key = f"exports/{export.organization.slug}/{file_name}"
            s3 = boto3.client(
                "s3",
                endpoint_url=settings.R2_ENDPOINT_URL,
                aws_access_key_id=settings.R2_ACCESS_KEY,
                aws_secret_access_key=settings.R2_SECRET_KEY,
            )
            s3.upload_fileobj(buffer, settings.R2_BUCKET_NAME, file_key,
                              ExtraArgs={"ContentType": content_type})
            file_url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.R2_BUCKET_NAME, "Key": file_key},
                ExpiresIn=3600 * 24,
            )
        else:
            export_dir = Path(settings.MEDIA_ROOT) / "exports" / export.organization.slug
            export_dir.mkdir(parents=True, exist_ok=True)
            file_path = export_dir / file_name
            file_path.write_bytes(buffer.getvalue())
            file_url = f"{settings.MEDIA_URL}exports/{export.organization.slug}/{file_name}"

        export.status = "ready"
        export.file_url = file_url
        export.row_count = len(rows)
        export.expires_at = timezone.now() + timedelta(hours=24)
        export.save()

        send_email_notification.delay(
            str(export.requested_by_id),
            "Your DCT export is ready",
            "export_ready",
            {"download_url": file_url, "expires_in": "24 hours"},
        )
    except Exception as exc:
        export.status = "failed"
        export.error_message = str(exc)
        export.save(update_fields=["status", "error_message"])
        raise self.retry(exc=exc)
