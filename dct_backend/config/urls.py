"""
Root URL configuration for DCT Data Collection Platform.

All REST API routes are mounted under /api/ and delegated to config.api_urls.
The Django admin interface is available at /django-admin/.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include("config.api_urls")),
]

# Serve uploaded media in development (static/admin assets use WhiteNoise).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
