from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from common.permissions import IsOrgAdminOrUser, HasRolePermission, IsAgent
from .models import FormTemplate, FormAssignment
from .serializers import FormTemplateSerializer, FormAssignmentSerializer


class FormTemplateViewSet(viewsets.ModelViewSet):
    """
    CRUD + custom actions for form templates, scoped to the requesting user's organization.

    Custom actions:
      POST /{id}/publish/    — validate schema fields, set status=published
      POST /{id}/unpublish/  — set status=archived
      POST /{id}/duplicate/  — copy form as draft with "Copy of …" title
      POST /{id}/assign/     — create FormAssignment records for given agent IDs
    """

    serializer_class = FormTemplateSerializer
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("forms")]

    def get_queryset(self):
        return (
            FormTemplate.objects.filter(organization=self.request.user.organization)
            .order_by("-created_at")
        )

    def create(self, request, *args, **kwargs):
        from apps.billing.services import check_plan_limit

        org = request.user.organization
        allowed, current, max_allowed = check_plan_limit(org, "max_forms")
        if not allowed:
            return Response(
                {
                    "error": {
                        "code": "PLAN_LIMIT",
                        "message": f"Form limit reached ({current}/{max_allowed}). Upgrade your plan.",
                    }
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )

    # ------------------------------------------------------------------
    # publish
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"], url_path="publish")
    def publish(self, request, pk=None):
        form = get_object_or_404(self.get_queryset(), pk=pk)

        fields = form.schema.get("fields") if isinstance(form.schema, dict) else None

        if not fields or not isinstance(fields, list) or len(fields) == 0:
            return Response(
                {"fields": "A form must have at least one field before it can be published."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(fields) > 50:
            return Response(
                {"fields": "A form cannot have more than 50 fields."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        form.status = "published"
        form.save(update_fields=["status", "updated_at"])
        return Response(FormTemplateSerializer(form).data)

    # ------------------------------------------------------------------
    # unpublish
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"], url_path="unpublish")
    def unpublish(self, request, pk=None):
        form = get_object_or_404(self.get_queryset(), pk=pk)
        form.status = "archived"
        form.save(update_fields=["status", "updated_at"])
        return Response(FormTemplateSerializer(form).data)

    # ------------------------------------------------------------------
    # duplicate
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"], url_path="duplicate")
    def duplicate(self, request, pk=None):
        original = get_object_or_404(self.get_queryset(), pk=pk)

        duplicate_form = FormTemplate(
            organization=original.organization,
            created_by=request.user,
            title=f"Copy of {original.title}",
            description=original.description,
            schema=original.schema,
            status="draft",
            version=1,
            is_offline_enabled=original.is_offline_enabled,
        )
        duplicate_form.save()

        return Response(
            FormTemplateSerializer(duplicate_form).data,
            status=status.HTTP_201_CREATED,
        )

    # ------------------------------------------------------------------
    # assign
    # ------------------------------------------------------------------
    @action(detail=True, methods=["post"], url_path="assign")
    def assign(self, request, pk=None):
        form = get_object_or_404(self.get_queryset(), pk=pk)

        agent_ids = request.data.get("agent_ids")
        due_date = request.data.get("due_date")  # optional, "YYYY-MM-DD" or None

        if not agent_ids or not isinstance(agent_ids, list):
            return Response(
                {"agent_ids": "A non-empty list of agent IDs is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Import here to avoid circular imports at module level
        from apps.accounts.models import User

        org = request.user.organization
        agents = User.objects.filter(
            id__in=agent_ids,
            organization=org,
            user_type="agent",
        )

        found_ids = set(str(a.id) for a in agents)
        missing = [aid for aid in agent_ids if str(aid) not in found_ids]
        if missing:
            return Response(
                {"agent_ids": f"The following agent IDs were not found in your organization: {missing}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        created_assignments = []
        for agent in agents:
            assignment, _ = FormAssignment.objects.get_or_create(
                form=form,
                agent=agent,
                defaults={
                    "assigned_by": request.user,
                    "due_date": due_date or None,
                },
            )
            created_assignments.append(assignment)

        return Response(
            FormAssignmentSerializer(created_assignments, many=True).data,
            status=status.HTTP_201_CREATED,
        )


class AgentFormViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only form discovery for agents.
    Returns forms explicitly assigned to the agent UNION published forms with no assignments.
    Full implementation in Task 17.1.
    """

    serializer_class = FormTemplateSerializer
    permission_classes = [IsAgent]

    def get_queryset(self):
        agent = self.request.user
        org = agent.organization

        # Forms explicitly assigned to this agent
        assigned_form_ids = FormAssignment.objects.filter(agent=agent).values_list(
            "form_id", flat=True
        )

        # Published forms with no assignments at all (visible to all agents)
        unassigned_published = FormTemplate.objects.filter(
            organization=org,
            status="published",
        ).exclude(assignments__isnull=False)

        # Explicitly assigned published forms
        explicitly_assigned = FormTemplate.objects.filter(
            id__in=assigned_form_ids,
            organization=org,
            status="published",
        )

        return (explicitly_assigned | unassigned_published).distinct().order_by("-created_at")
