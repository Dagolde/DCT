import csv
import io
from rest_framework import viewsets, status, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from common.permissions import IsOrgAdminOrUser, HasRolePermission
from .models import DataExport, ImportJob


class DataExportSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataExport
        fields = ["id", "form", "filters", "format", "status", "file_url", "row_count", "error_message", "expires_at", "created_at"]
        read_only_fields = ["id", "status", "file_url", "row_count", "error_message", "expires_at", "created_at"]


class DataExportViewSet(viewsets.ReadOnlyModelViewSet):
    """GET list + POST request_export action."""
    serializer_class = DataExportSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("exports")]

    def get_queryset(self):
        return DataExport.objects.filter(
            organization=self.request.user.organization
        ).order_by("-created_at")

    @action(detail=False, methods=["post"], url_path="request")
    def request_export(self, request):
        fmt = request.data.get("format", "xlsx")
        if fmt not in ("csv", "xlsx", "json"):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "format must be csv, xlsx, or json."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        export = DataExport.objects.create(
            organization=request.user.organization,
            requested_by=request.user,
            form_id=request.data.get("form_id"),
            format=fmt,
            filters={k: v for k, v in request.data.items() if k != "format"},
            status="pending",
        )
        from common.tasks import process_data_export
        process_data_export.delay(str(export.id))
        return Response(DataExportSerializer(export).data, status=status.HTTP_202_ACCEPTED)


class DataImportView(APIView):
    """POST /api/admin/imports/ — parse CSV, validate all rows, create submissions atomically."""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("exports")]

    def post(self, request):
        from apps.forms.models import FormTemplate
        from apps.submissions.models import FormSubmission
        import uuid as _uuid
        from django.utils import timezone
        from django.db import transaction

        form_id = request.data.get("form_id")
        if not form_id:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "form_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            form = FormTemplate.objects.get(id=form_id, organization=request.user.organization)
        except FormTemplate.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Form not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        csv_file = request.FILES.get("file")
        if not csv_file:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "CSV file is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        required_fields = [
            f["id"] for f in form.schema.get("fields", []) if f.get("required")
        ]
        try:
            reader = csv.DictReader(io.TextIOWrapper(csv_file, encoding="utf-8"))
            rows = list(reader)
        except Exception as e:
            return Response(
                {"error": {"code": "IMPORT_PARSE_ERROR", "message": f"Could not parse CSV: {e}"}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        errors = []
        for i, row in enumerate(rows, start=1):
            for field_id in required_fields:
                if not str(row.get(field_id, "")).strip():
                    errors.append({
                        "row": i,
                        "field": field_id,
                        "error": "Required field is missing or empty.",
                    })
        if errors:
            return Response(
                {
                    "error": {
                        "code": "IMPORT_VALIDATION_ERROR",
                        "message": "Import aborted. Fix the errors and retry.",
                        "errors": errors,
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            created = []
            for row in rows:
                sub = FormSubmission.objects.create(
                    id=_uuid.uuid4(),
                    form=form,
                    agent=request.user,
                    organization=request.user.organization,
                    data=dict(row),
                    status="synced",
                    submitted_at=timezone.now(),
                    synced_at=timezone.now(),
                )
                created.append(str(sub.id))
        return Response(
            {"imported": len(created), "total_rows": len(rows), "ids": created},
            status=status.HTTP_201_CREATED,
        )


class DataImportResultView(APIView):
    """GET /api/admin/imports/<pk>/result/ — import job status and summary."""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("exports")]

    def get(self, request, pk):
        try:
            job = ImportJob.objects.get(
                id=pk,
                organization=request.user.organization,
            )
        except ImportJob.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Import job not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "id": str(job.id),
                "status": job.status,
                "rows_processed": job.rows_processed,
                "rows_imported": job.rows_imported,
                "error_summary": job.error_summary,
                "created_at": job.created_at,
                "updated_at": job.updated_at,
            }
        )
