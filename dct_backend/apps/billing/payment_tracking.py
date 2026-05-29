"""Create and update PaymentTransaction rows for billing flows."""

from django.utils import timezone

from .models import PaymentTransaction


def record_payment_pending(*, reference, organization, plan, amount, currency, initiated_by=None):
    PaymentTransaction.objects.update_or_create(
        reference=reference,
        defaults={
            "organization": organization,
            "plan": plan,
            "amount": amount,
            "currency": currency,
            "status": "pending",
            "initiated_by": initiated_by,
            "completed_at": None,
            "failure_message": "",
        },
    )


def mark_payment_success(reference):
    PaymentTransaction.objects.filter(reference=reference).update(
        status="success",
        completed_at=timezone.now(),
        failure_message="",
    )


def mark_payment_failed(reference, message=""):
    PaymentTransaction.objects.filter(reference=reference).update(
        status="failed",
        completed_at=timezone.now(),
        failure_message=(message or "")[:255],
    )


def record_subscription_cancelled(*, organization, plan, amount, currency, initiated_by=None):
    import uuid

    reference = f"cancel-{organization.slug}-{uuid.uuid4().hex[:10]}"
    PaymentTransaction.objects.create(
        reference=reference,
        organization=organization,
        plan=plan,
        amount=amount,
        currency=currency,
        status="cancelled",
        initiated_by=initiated_by,
        completed_at=timezone.now(),
    )
