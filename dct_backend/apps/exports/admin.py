from django.contrib import admin
from .models import DataExport, ImportJob

admin.site.register(DataExport)
admin.site.register(ImportJob)
