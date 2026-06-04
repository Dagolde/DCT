from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.utils import timezone
from common.permissions import IsOrgAdminOrUser, HasRolePermission, IsAgent
from .models import FormSubmission, SubmissionReview, SubmissionAttachment
from .serializers import FormSubmissionSerializer, SubmissionReviewSerializer


class SubmissionPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100


class AdminSubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FormSubmissionSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("submissions")]
    pagination_class = SubmissionPagination

    def get_queryset(self):
        qs = FormSubmission.objects.filter(
            organization=self.request.user.organization
        ).select_related("agent", "form").prefetch_related("reviews", "attachments")
        p = self.request.query_params
        if p.get("status") and p["status"] != "all":
            qs = qs.filter(status=p["status"])
        if p.get("form_id"):   qs = qs.filter(form_id=p["form_id"])
        if p.get("agent_id"):  qs = qs.filter(agent_id=p["agent_id"])
        if p.get("date_from"): qs = qs.filter(submitted_at__date__gte=p["date_from"])
        if p.get("date_to"):   qs = qs.filter(submitted_at__date__lte=p["date_to"])
        return qs.order_by("-submitted_at")

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        submission = self.get_object()
        if submission.status != "synced":
            return Response(
                {"error": {"code": "INVALID_STATUS", "message": "Only synced submissions can be accepted."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        submission.status = "accepted"
        submission.save(update_fields=["status"])
        SubmissionReview.objects.create(
            submission=submission, reviewed_by=request.user, action="accepted"
        )
        # Notify agent
        from apps.notifications.models import Notification
        Notification.objects.create(
            recipient=submission.agent,
            type="submission_accepted",
            title="Submission Accepted",
            message=f"Your submission for '{submission.form.title}' was accepted.",
            related_submission=submission,
            channel="push",
        )
        from common.tasks import send_push_notification, refresh_analytics_cache
        send_push_notification.delay(
            str(submission.agent_id),
            "Submission Accepted",
            f"Your submission for '{submission.form.title}' was accepted.",
        )
        refresh_analytics_cache.delay()
        return Response({"detail": "Submission accepted."})

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        submission = self.get_object()
        if submission.status != "synced":
            return Response(
                {"error": {"code": "INVALID_STATUS", "message": "Only synced submissions can be rejected."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        comment = (request.data.get("comment") or "").strip()
        if not comment or len(comment) > 500:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Rejection reason must be 1–500 non-blank characters."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        submission.status = "rejected"
        submission.save(update_fields=["status"])
        SubmissionReview.objects.create(
            submission=submission, reviewed_by=request.user,
            action="rejected", comment=comment,
            flagged_fields=request.data.get("flagged_fields", []),
        )
        from apps.notifications.models import Notification
        Notification.objects.create(
            recipient=submission.agent,
            type="submission_rejected",
            title="Submission Rejected",
            message=comment,
            related_submission=submission,
            channel="push",
        )
        from common.tasks import send_push_notification, refresh_analytics_cache
        send_push_notification.delay(
            str(submission.agent_id),
            "Submission Rejected",
            comment,
        )
        refresh_analytics_cache.delay()
        return Response({"detail": "Submission rejected."})

    @action(detail=True, methods=["delete"])
    def remove(self, request, pk=None):
        submission = self.get_object()
        submission.delete()
        from common.tasks import refresh_analytics_cache
        refresh_analytics_cache.delay()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AgentSubmissionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAgent]

    def get_serializer_class(self):
        return FormSubmissionSerializer

    def get_queryset(self):
        return FormSubmission.objects.filter(
            agent=self.request.user
        ).prefetch_related("reviews", "attachments").order_by("-submitted_at")

    def partial_update(self, request, pk=None):
        submission = self.get_object()
        if submission.status != "rejected":
            return Response(
                {"error": {"code": "INVALID_STATUS", "message": "Only rejected submissions can be edited."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        submission.data = request.data.get("data", submission.data)
        submission.status = "synced"
        submission.synced_at = timezone.now()
        submission.save(update_fields=["data", "status", "synced_at"])
        return Response(FormSubmissionSerializer(submission).data)

    @action(detail=False, methods=["post"])
    def sync(self, request):
        submissions_data = request.data.get("submissions", [])
        if not isinstance(submissions_data, list):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "submissions must be a list."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        created, skipped = [], []
        for item in submissions_data:
            local_id = item.get("local_id", "")
            # Check if this submission already exists
            existing = None
            if local_id:
                existing = FormSubmission.objects.filter(
                    agent=request.user, local_id=local_id
                ).first()
            if not existing and item.get("id"):
                existing = FormSubmission.objects.filter(
                    id=item["id"], agent=request.user
                ).first()

            if existing:
                # If the existing submission was rejected, treat this as a resubmission:
                # update the data and reset status to synced so admin can review again.
                if existing.status == "rejected":
                    existing.data = item.get("data", existing.data)
                    existing.status = "synced"
                    existing.synced_at = timezone.now()
                    existing.save(update_fields=["data", "status", "synced_at"])
                    created.append(str(existing.id))
                    # Push WebSocket analytics update
                    try:
                        from channels.layers import get_channel_layer
                        from asgiref.sync import async_to_sync
                        channel_layer = get_channel_layer()
                        async_to_sync(channel_layer.group_send)(
                            f"analytics_{request.user.organization_id}",
                            {"type": "analytics.update", "data": {"resubmitted": str(existing.id)}}
                        )
                    except Exception:
                        pass
                else:
                    # Already synced/accepted — skip deduplication
                    skipped.append(local_id or str(existing.id))
                continue
            from apps.forms.models import FormTemplate
            try:
                form = FormTemplate.objects.get(id=item["form"], organization=request.user.organization)
            except (FormTemplate.DoesNotExist, KeyError):
                skipped.append(local_id)
                continue
            import uuid as _uuid
            sub = FormSubmission.objects.create(
                id=item.get("id") or _uuid.uuid4(),
                agent=request.user,
                organization=request.user.organization,
                form=form,
                data=item.get("data", {}),
                local_id=local_id,
                latitude=item.get("latitude"),
                longitude=item.get("longitude"),
                submitted_at=item.get("submitted_at", timezone.now()),
                synced_at=timezone.now(),
                status="synced",
            )
            created.append(str(sub.id))
            # Push WebSocket analytics update
            try:
                from channels.layers import get_channel_layer
                from asgiref.sync import async_to_sync
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"analytics_{request.user.organization_id}",
                    {"type": "analytics.update", "data": {"new_submission": str(sub.id)}}
                )
            except Exception:
                pass
        return Response({"synced": len(created), "skipped": len(skipped), "ids": created})
