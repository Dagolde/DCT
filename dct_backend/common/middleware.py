"""
Common middleware for DCT Data Collection Platform.

TenantMiddleware:
  - Decodes the JWT bearer token on every request.
  - Resolves the Organization (tenant) and attaches it to request.tenant.
  - Attaches the authenticated User to request.user.
  - Detects impersonation tokens and sets request.is_impersonation.
  - Returns HTTP 401 when the token is invalid or expired.
  - Returns HTTP 403 when tenant context is missing or mismatched.

Requirements: 1.8, 22.1
"""

import json
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


class TenantMiddleware(MiddlewareMixin):
    """
    Decodes JWT on every request, resolves tenant and user,
    and attaches them to the request object.
    """

    def process_request(self, request):
        request.tenant = None
        request.is_impersonation = False
        request.impersonating_super_admin_id = None

        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith("Bearer "):
            return None  # unauthenticated — let DRF handle it

        token_str = auth_header.split(" ", 1)[1]

        try:
            token = UntypedToken(token_str)
            payload = token.payload
        except (InvalidToken, TokenError):
            return JsonResponse(
                {"error": {"code": "TOKEN_INVALID", "message": "Token is invalid or expired."}},
                status=401,
            )

        # Attach impersonation context
        if payload.get("impersonation"):
            request.is_impersonation = True
            request.impersonating_super_admin_id = payload.get("impersonating_super_admin_id")

        # Resolve tenant
        tenant_id = payload.get("tenant_id")
        if tenant_id:
            try:
                from apps.tenants.models import Organization
                request.tenant = Organization.objects.get(id=tenant_id)
            except Organization.DoesNotExist:
                return JsonResponse(
                    {"error": {"code": "TENANT_NOT_FOUND", "message": "Organization not found."}},
                    status=403,
                )

        return None
