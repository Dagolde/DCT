from django.contrib import admin
from .models import FormSubmission, SubmissionReview, SubmissionAttachment

admin.site.register(FormSubmission)
admin.site.register(SubmissionReview)
admin.site.register(SubmissionAttachment)
