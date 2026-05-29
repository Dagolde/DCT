from django.contrib import admin
from .models import SystemSettings, SuperAdminRole

admin.site.register(SystemSettings)
admin.site.register(SuperAdminRole)
