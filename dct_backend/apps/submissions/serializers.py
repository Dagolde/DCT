from rest_framework import serializers
from .models import FormSubmission, SubmissionReview, SubmissionAttachment


class SubmissionReviewSerializer(serializers.ModelSerializer):
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True)

    class Meta:
        model = SubmissionReview
        fields = ["id", "action", "comment", "flagged_fields", "reviewed_by", "reviewed_by_name", "created_at"]
        read_only_fields = ["id", "reviewed_by", "created_at"]


class SubmissionAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubmissionAttachment
        fields = ["id", "field_id", "file", "file_type", "file_size", "created_at"]
        read_only_fields = ["id", "created_at"]


class FormSubmissionSerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source="agent.full_name", read_only=True)
    form_title = serializers.CharField(source="form.title", read_only=True)
    reviews = SubmissionReviewSerializer(many=True, read_only=True)
    attachments = SubmissionAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = FormSubmission
        fields = [
            "id", "form", "form_title", "agent", "agent_name",
            "data", "status", "local_id", "latitude", "longitude",
            "synced_at", "submitted_at", "reviews", "attachments",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "agent", "status", "synced_at", "created_at", "updated_at"]
