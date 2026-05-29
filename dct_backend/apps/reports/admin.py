from django.contrib import admin
from .models import AgentReport, AgentReportAttachment, AdminReport

admin.site.register(AgentReport)
admin.site.register(AgentReportAttachment)
admin.site.register(AdminReport)
