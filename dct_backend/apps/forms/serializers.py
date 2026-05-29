from rest_framework import serializers
from .models import FormTemplate, FormAssignment


class FormTemplateSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField(read_only=True)
    submission_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = FormTemplate
        fields = [
            "id",
            "title",
            "description",
            "schema",
            "status",
            "version",
            "is_offline_enabled",
            "created_by",
            "created_by_name",
            "submission_count",
            "organization",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "version",
            "created_by",
            "organization",
            "created_at",
            "updated_at",
        ]

    def get_created_by_name(self, obj):
        if obj.created_by:
            return obj.created_by.full_name
        return None

    def get_submission_count(self, obj):
        return obj.submissions.count()


class FormAssignmentSerializer(serializers.ModelSerializer):
    agent_name = serializers.SerializerMethodField(read_only=True)
    form_title = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = FormAssignment
        fields = [
            "id",
            "form",
            "form_title",
            "agent",
            "agent_name",
            "assigned_by",
            "due_date",
            "instructions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "assigned_by",
            "created_at",
            "updated_at",
        ]

    def get_agent_name(self, obj):
        return obj.agent.full_name

    def get_form_title(self, obj):
        return obj.form.title
