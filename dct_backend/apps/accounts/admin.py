from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, AdminRole, UserRole, RoleChangeAuditLog, AgentProfile

admin.site.register(User)
admin.site.register(AdminRole)
admin.site.register(UserRole)
admin.site.register(RoleChangeAuditLog)
admin.site.register(AgentProfile)
