"""
Paystack payment views for DCT billing.

Endpoints:
  POST /api/billing/initiate/          — Start a payment for a plan
  GET  /api/billing/verify/{ref}/      — Verify payment after redirect
  POST /api/billing/webhook/           — Paystack webhook handler
  GET  /api/billing/subscription/      — Get current org subscription status
  POST /api/billing/cancel/            — Cancel subscription
"""

import json
import logging
import uuid

from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsOrgAdmin, IsSuperAdmin
from .models import BillingPlan, Invoice, OrganizationSubscription
from .payment_tracking import (
    mark_payment_failed,
    mark_payment_success,
    record_payment_pending,
    record_subscription_cancelled,
)
from django.conf import settings
from django.core.cache import cache

from .paystack import (
    PaystackAPIError,
    PaystackConfigurationError,
    PaystackService,
    is_paystack_configured,
)

logger = logging.getLogger(__name__)


class InitiatePaymentView(APIView):
    """
    POST /api/billing/initiate/
    Org admin initiates payment for a billing plan.
    Returns a Paystack authorization URL to redirect the user to.
    """
    permission_classes = [IsOrgAdmin]

    def post(self, request):
        plan_id = request.data.get("plan_id")
        callback_url = request.data.get(
            "callback_url",
            f"{request.build_absolute_uri('/api/billing/verify/')}",
        )

        if plan_id is None or plan_id == "":
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "plan_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan_id = int(plan_id)
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Invalid plan_id."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan = BillingPlan.objects.get(id=plan_id, is_active=True)
        except BillingPlan.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Plan not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        org = request.user.organization
        if not org:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "No organization on this account."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        amount_kobo = int(plan.price * 100)
        if amount_kobo < 100:
            return Response(
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "Plan price is too low for Paystack (minimum charge applies).",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        reference = f"dct-{org.slug}-{uuid.uuid4().hex[:12]}"
        record_payment_pending(
            reference=reference,
            organization=org,
            plan=plan,
            amount=plan.price,
            currency=plan.currency,
            initiated_by=request.user,
        )
        metadata = {
            "org_id": str(org.id),
            "org_slug": org.slug,
            "plan_id": str(plan.id),
            "plan_name": plan.name,
            "initiated_by": str(request.user.id),
        }

        # Local/dev: skip Paystack when key is not set (activate via verify redirect)
        dev_activate = getattr(settings, "BILLING_DEV_ACTIVATE", settings.DEBUG)
        if not is_paystack_configured() and dev_activate:
            cache.set(f"billing_pending:{reference}", metadata, timeout=3600)
            sep = "&" if "?" in callback_url else "?"
            return Response({
                "authorization_url": f"{callback_url}{sep}reference={reference}",
                "reference": reference,
                "amount": float(plan.price),
                "currency": plan.currency,
                "plan": plan.name,
                "dev_mode": True,
            })

        if not is_paystack_configured():
            return Response(
                {
                    "error": {
                        "code": "PAYSTACK_NOT_CONFIGURED",
                        "message": (
                            "Paystack is not configured on the server. "
                            "Add PAYSTACK_SECRET_KEY to dct_backend/.env and restart the backend."
                        ),
                    }
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            paystack = PaystackService()
            result = paystack.initialize_transaction(
                email=org.email,
                amount_kobo=amount_kobo,
                reference=reference,
                callback_url=callback_url,
                metadata=metadata,
                currency=plan.currency or "NGN",
            )
        except PaystackConfigurationError as e:
            return Response(
                {"error": {"code": "PAYSTACK_NOT_CONFIGURED", "message": str(e)}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except PaystackAPIError as e:
            logger.error("Paystack initiate error: %s", e)
            return Response(
                {"error": {"code": "PAYMENT_ERROR", "message": str(e)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception as e:
            logger.exception("Paystack initiate unexpected error")
            return Response(
                {"error": {"code": "PAYMENT_ERROR", "message": "Could not initiate payment. Try again."}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        auth_url = result.get("data", {}).get("authorization_url")
        if not auth_url:
            return Response(
                {"error": {"code": "PAYMENT_ERROR", "message": "Paystack did not return a checkout URL."}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response({
            "authorization_url": auth_url,
            "reference": reference,
            "amount": float(plan.price),
            "currency": plan.currency,
            "plan": plan.name,
        })


class VerifyPaymentView(APIView):
    """
    GET /api/billing/verify/{reference}/
    Called after Paystack redirects back. Verifies payment and activates subscription.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, reference):
        metadata = None
        dev_activate = getattr(settings, "BILLING_DEV_ACTIVATE", settings.DEBUG)

        if reference.startswith("dct-") and dev_activate and not is_paystack_configured():
            metadata = cache.get(f"billing_pending:{reference}")
            if not metadata:
                return Response(
                    {"error": {"code": "NOT_FOUND", "message": "Payment session expired. Try again."}},
                    status=status.HTTP_404_NOT_FOUND,
                )
        else:
            try:
                paystack = PaystackService()
                result = paystack.verify_transaction(reference)
            except PaystackConfigurationError as e:
                return Response(
                    {"error": {"code": "PAYSTACK_NOT_CONFIGURED", "message": str(e)}},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            except PaystackAPIError as e:
                logger.error("Paystack verify error: %s", e)
                return Response(
                    {"error": {"code": "PAYMENT_ERROR", "message": str(e)}},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
            except Exception as e:
                logger.error("Paystack verify error: %s", e)
                return Response(
                    {"error": {"code": "PAYMENT_ERROR", "message": "Could not verify payment."}},
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            data = result.get("data", {})
            if data.get("status") != "success":
                mark_payment_failed(reference, data.get("gateway_response") or "Payment was not successful.")
                return Response(
                    {"error": {"code": "PAYMENT_FAILED", "message": "Payment was not successful."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            metadata = data.get("metadata", {})

        # Activate subscription
        org_id = metadata.get("org_id")
        plan_id = metadata.get("plan_id")

        try:
            from apps.tenants.models import Organization
            org = Organization.objects.get(id=org_id)
            plan = BillingPlan.objects.get(id=plan_id)
        except Exception:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Organization or plan not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Create or update subscription
        sub, _ = OrganizationSubscription.objects.update_or_create(
            organization=org,
            defaults={
                "plan": plan,
                "status": "active",
                "start_date": timezone.now().date(),
                "end_date": None,
                "auto_renew": True,
            },
        )

        # Record invoice
        Invoice.objects.create(
            organization=org,
            plan=plan,
            amount=plan.price,
            currency=plan.currency,
            status="paid",
            stripe_invoice_id=reference,  # reusing field for Paystack reference
            paid_at=timezone.now(),
            period_start=timezone.now().date(),
            period_end=timezone.now().date(),
        )

        cache.delete(f"billing_pending:{reference}")
        mark_payment_success(reference)

        return Response({
            "detail": "Payment successful. Subscription activated.",
            "plan": plan.name,
            "status": "active",
        })


class PaystackWebhookView(APIView):
    """
    POST /api/billing/webhook/
    Receives and processes Paystack webhook events.
    Must be publicly accessible (no auth).
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        # Verify signature
        signature = request.META.get("HTTP_X_PAYSTACK_SIGNATURE", "")
        payload = request.body

        if not PaystackService.verify_webhook_signature(payload, signature):
            logger.warning("Invalid Paystack webhook signature")
            return Response({"detail": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            event = json.loads(payload)
        except json.JSONDecodeError:
            return Response({"detail": "Invalid JSON."}, status=status.HTTP_400_BAD_REQUEST)

        event_type = event.get("event")
        data = event.get("data", {})

        logger.info("Paystack webhook received: %s", event_type)

        if event_type == "charge.success":
            self._handle_charge_success(data)
        elif event_type == "subscription.create":
            self._handle_subscription_create(data)
        elif event_type == "subscription.disable":
            self._handle_subscription_disable(data)
        elif event_type == "invoice.payment_failed":
            self._handle_payment_failed(data)

        return Response({"detail": "Webhook processed."}, status=status.HTTP_200_OK)

    def _handle_charge_success(self, data: dict):
        """Handle successful one-time or recurring charge."""
        reference = data.get("reference", "")
        metadata = data.get("metadata", {})
        org_id = metadata.get("org_id")
        plan_id = metadata.get("plan_id")

        if not org_id or not plan_id:
            return

        try:
            from apps.tenants.models import Organization
            org = Organization.objects.get(id=org_id)
            plan = BillingPlan.objects.get(id=plan_id)

            OrganizationSubscription.objects.update_or_create(
                organization=org,
                defaults={
                    "plan": plan,
                    "status": "active",
                    "start_date": timezone.now().date(),
                    "auto_renew": True,
                },
            )

            Invoice.objects.get_or_create(
                stripe_invoice_id=reference,
                defaults={
                    "organization": org,
                    "plan": plan,
                    "amount": plan.price,
                    "currency": plan.currency,
                    "status": "paid",
                    "paid_at": timezone.now(),
                    "period_start": timezone.now().date(),
                    "period_end": timezone.now().date(),
                },
            )
            logger.info("Subscription activated for org %s via webhook", org.slug)
        except Exception as e:
            logger.error("Webhook charge.success error: %s", e)

    def _handle_subscription_create(self, data: dict):
        """Handle new Paystack subscription creation."""
        customer_code = data.get("customer", {}).get("customer_code", "")
        logger.info("Subscription created for customer %s", customer_code)

    def _handle_subscription_disable(self, data: dict):
        """Handle subscription cancellation."""
        customer_email = data.get("customer", {}).get("email", "")
        try:
            from apps.tenants.models import Organization
            org = Organization.objects.get(email=customer_email)
            sub = OrganizationSubscription.objects.filter(organization=org).select_related("plan").first()
            if sub:
                OrganizationSubscription.objects.filter(organization=org).update(status="cancelled")
                record_subscription_cancelled(
                    organization=org,
                    plan=sub.plan,
                    amount=sub.plan.price,
                    currency=sub.plan.currency,
                )
            logger.info("Subscription cancelled for org with email %s", customer_email)
        except Exception as e:
            logger.error("Webhook subscription.disable error: %s", e)

    def _handle_payment_failed(self, data: dict):
        """Handle failed recurring payment."""
        customer_email = data.get("customer", {}).get("email", "")
        try:
            from apps.tenants.models import Organization
            org = Organization.objects.get(email=customer_email)
            OrganizationSubscription.objects.filter(organization=org).update(
                status="past_due"
            )
            logger.warning("Payment failed for org with email %s", customer_email)
        except Exception as e:
            logger.error("Webhook invoice.payment_failed error: %s", e)


class SubscriptionStatusView(APIView):
    """
    GET /api/billing/subscription/
    Returns the current subscription status for the org.
    """
    permission_classes = [IsOrgAdmin]

    def get(self, request):
        org = request.user.organization
        try:
            sub = OrganizationSubscription.objects.select_related("plan").get(organization=org)
            return Response({
                "plan": sub.plan.name,
                "status": sub.status,
                "start_date": sub.start_date,
                "end_date": sub.end_date,
                "auto_renew": sub.auto_renew,
                "features": sub.plan.features,
                "max_agents": sub.plan.max_agents,
                "max_forms": sub.plan.max_forms,
            })
        except OrganizationSubscription.DoesNotExist:
            return Response({
                "plan": "Free",
                "status": "free",
                "features": {},
            })


class CancelSubscriptionView(APIView):
    """
    POST /api/billing/cancel/
    Cancel the current subscription.
    """
    permission_classes = [IsOrgAdmin]

    def post(self, request):
        org = request.user.organization
        try:
            sub = OrganizationSubscription.objects.select_related("plan").get(organization=org)
            plan = sub.plan
            sub.status = "cancelled"
            sub.auto_renew = False
            sub.save(update_fields=["status", "auto_renew"])
            record_subscription_cancelled(
                organization=org,
                plan=plan,
                amount=plan.price,
                currency=plan.currency,
                initiated_by=request.user,
            )
            return Response({"detail": "Subscription cancelled."})
        except OrganizationSubscription.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "No active subscription found."}},
                status=status.HTTP_404_NOT_FOUND,
            )


class InvoiceListView(APIView):
    """
    GET /api/billing/invoices/
    List invoices for the current org.
    """
    permission_classes = [IsOrgAdmin]

    def get(self, request):
        from rest_framework import serializers

        class InvoiceSerializer(serializers.ModelSerializer):
            plan_name = serializers.CharField(source="plan.name", read_only=True)
            class Meta:
                model = Invoice
                fields = ["id", "plan_name", "amount", "currency", "status",
                          "stripe_invoice_id", "invoice_pdf", "paid_at",
                          "period_start", "period_end", "created_at"]

        invoices = Invoice.objects.filter(
            organization=request.user.organization
        ).order_by("-created_at")
        return Response(InvoiceSerializer(invoices, many=True).data)
