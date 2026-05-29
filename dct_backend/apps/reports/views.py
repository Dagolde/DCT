from rest_framework import viewsets, status, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from common.permissions import IsOrgAdminOrUser, HasRolePermission, IsAgent
from .models import AgentReport, AgentReportAttachment, AdminReport


# ── Serializers ───────────────────────────────────────────────────────────────

class AgentReportAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentReportAttachment
        fields = ["id", "file", "file_type", "file_size", "created_at"]
        read_only_fields = ["id", "created_at"]


class AgentReportSerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source="agent.full_name", read_only=True)
    attachments = AgentReportAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = AgentReport
        fields = [
            "id", "agent", "agent_name", "form", "submission",
            "title", "description", "priority", "status",
            "resolution_note", "resolved_by", "resolved_at",
            "attachments", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "agent", "resolved_by", "resolved_at", "created_at", "updated_at"]


class AdminReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdminReport
        fields = [
            "id", "title", "report_type", "filters", "content",
            "export_url", "is_generated", "generated_at", "created_at",
        ]
        read_only_fields = ["id", "content", "export_url", "is_generated", "generated_at", "created_at"]


# ── Admin: Agent Issue Reports (Task 14.1) ────────────────────────────────────

ALLOWED_TRANSITIONS = {
    "open": ["in_progress", "resolved"],
    "in_progress": ["resolved"],
    "resolved": [],
}


class AdminAgentReportViewSet(viewsets.ReadOnlyModelViewSet):
    """Admin view of all agent field reports with status update action."""
    serializer_class = AgentReportSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("reports")]

    def get_queryset(self):
        qs = AgentReport.objects.filter(
            organization=self.request.user.organization
        ).select_related("agent").prefetch_related("attachments").order_by("-created_at")
        p = self.request.query_params
        if p.get("status"):     qs = qs.filter(status=p["status"])
        if p.get("agent_name"): qs = qs.filter(agent__first_name__icontains=p["agent_name"])
        if p.get("date_from"):  qs = qs.filter(created_at__date__gte=p["date_from"])
        if p.get("date_to"):    qs = qs.filter(created_at__date__lte=p["date_to"])
        return qs

    @action(detail=True, methods=["patch"], url_path="status")
    def update_status(self, request, pk=None):
        report = self.get_object()
        new_status = request.data.get("status", "")
        resolution_note = request.data.get("resolution_note", "")
        allowed = ALLOWED_TRANSITIONS.get(report.status, [])
        if new_status not in allowed:
            return Response(
                {"error": {"code": "INVALID_STATUS_TRANSITION",
                           "message": f"Cannot transition from '{report.status}' to '{new_status}'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        report.status = new_status
        if resolution_note:
            report.resolution_note = resolution_note
        if new_status == "resolved":
            from django.utils import timezone
            report.resolved_by = request.user
            report.resolved_at = timezone.now()
        report.save()
        # Notify agent
        try:
            from common.tasks import send_push_notification
            send_push_notification.delay(
                str(report.agent_id),
                f"Issue Report {new_status.replace('_', ' ').title()}",
                resolution_note or f"Your report '{report.title}' status updated to {new_status}.",
            )
        except Exception:
            pass
        return Response(AgentReportSerializer(report).data)


# ── Admin: AI Reports (Task 12.1) ─────────────────────────────────────────────

class AdminReportViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AdminReportSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("reports")]

    def get_queryset(self):
        return AdminReport.objects.filter(
            organization=self.request.user.organization
        ).order_by("-created_at")

    @action(detail=False, methods=["post"])
    def generate(self, request):
        from apps.submissions.models import FormSubmission
        org = request.user.organization
        title = request.data.get("title", "")
        report_type = request.data.get("report_type", "summary")
        filters = request.data.get("filters", {})
        if not title:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "title is required."}}, status=400)
        qs = FormSubmission.objects.filter(organization=org, status="accepted")
        if filters.get("form_id"):   qs = qs.filter(form_id=filters["form_id"])
        if filters.get("date_from"): qs = qs.filter(submitted_at__date__gte=filters["date_from"])
        if filters.get("date_to"):   qs = qs.filter(submitted_at__date__lte=filters["date_to"])
        if not qs.exists():
            return Response({"detail": "No accepted submissions found for the selected criteria."}, status=200)
        report = AdminReport.objects.create(
            organization=org, created_by=request.user,
            title=title, report_type=report_type, filters=filters,
        )
        from common.tasks import generate_ai_report
        generate_ai_report.delay(str(report.id))
        return Response(AdminReportSerializer(report).data, status=202)


# ── Agent: Issue Reports (Task 17.6) ─────────────────────────────────────────

class AgentReportViewSet(viewsets.ModelViewSet):
    """Agent creates and views their own issue reports."""
    serializer_class = AgentReportSerializer
    permission_classes = [IsAgent]

    def get_queryset(self):
        return AgentReport.objects.filter(
            agent=self.request.user
        ).prefetch_related("attachments").order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(
            agent=self.request.user,
            organization=self.request.user.organization,
        )

    def create(self, request, *args, **kwargs):
        title = (request.data.get("title") or "").strip()
        description = (request.data.get("description") or "").strip()
        if not title or len(title) > 150:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "title must be 1–150 characters."}}, status=400)
        if not description or len(description) > 2000:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "description must be 1–2000 characters."}}, status=400)
        files = request.FILES.getlist("attachments")
        if len(files) > 5:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "Maximum 5 attachments allowed."}}, status=400)
        for f in files:
            if f.size > 10 * 1024 * 1024:
                return Response({"error": {"code": "VALIDATION_ERROR", "message": f"File '{f.name}' exceeds 10 MB limit."}}, status=400)
        response = super().create(request, *args, **kwargs)
        if response.status_code == 201:
            report_id = response.data["id"]
            report = AgentReport.objects.get(id=report_id)
            for f in files:
                AgentReportAttachment.objects.create(
                    report=report,
                    file=f,
                    file_type=f.content_type or "",
                    file_size=f.size,
                )
        return response
