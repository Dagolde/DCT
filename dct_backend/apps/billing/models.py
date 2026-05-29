import uuid
from django.db import models
from common.mixins import TimestampMixin


class BillingPlan(TimestampMixin):
    INTERVAL_CHOICES = [("monthly", "Monthly"), ("yearly", "Yearly"), ("lifetime", "Lifetime")]
    name = models.CharField(max_length=100, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default="USD")
    interval = models.CharField(max_length=20, choices=INTERVAL_CHOICES, default="monthly")
    max_agents = models.PositiveIntegerField(default=10)
    max_forms = models.PositiveIntegerField(default=50)
    max_submissions = models.PositiveIntegerField(default=10000)
    features = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    stripe_price_id = models.CharField(max_length=100, blank=True)

    class Meta:
        db_table = "billing_plans"

    def __str__(self):
        return f"{self.name} – {self.price} {self.currency}/{self.interval}"


class OrganizationSubscription(TimestampMixin):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("trialing", "Trialing"),
        ("past_due", "Past Due"),
        ("cancelled", "Cancelled"),
    ]
    organization = models.OneToOneField(
        "tenants.Organization", on_delete=models.CASCADE, related_name="subscription"
    )
    plan = models.ForeignKey(BillingPlan, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="trialing")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    stripe_sub_id = models.CharField(max_length=100, blank=True)
    stripe_customer_id = models.CharField(max_length=100, blank=True)
    auto_renew = models.BooleanField(default=True)

    class Meta:
        db_table = "billing_subscriptions"

    def __str__(self):
        return f"{self.organization.name} – {self.plan.name} [{self.status}]"


class BillingChangeLog(TimestampMixin):
    super_admin = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True
    )
    organization = models.ForeignKey("tenants.Organization", on_delete=models.CASCADE)
    old_plan = models.ForeignKey(
        BillingPlan, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    new_plan = models.ForeignKey(
        BillingPlan, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "billing_change_logs"


class Invoice(TimestampMixin):
    STATUS_CHOICES = [("paid", "Paid"), ("unpaid", "Unpaid"), ("void", "Void")]
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE, related_name="invoices"
    )
    plan = models.ForeignKey(BillingPlan, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default="USD")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="unpaid")
    stripe_invoice_id = models.CharField(max_length=100, blank=True)
    invoice_pdf = models.URLField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    period_start = models.DateField()
    period_end = models.DateField()

    class Meta:
        db_table = "billing_invoices"

    def __str__(self):
        return f"Invoice {self.id} – {self.organization.name} [{self.status}]"


class PaymentTransaction(TimestampMixin):
    """Tracks Paystack checkout attempts for super-admin reporting."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("success", "Success"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    reference = models.CharField(max_length=120, unique=True, db_index=True)
    organization = models.ForeignKey(
        "tenants.Organization", on_delete=models.CASCADE, related_name="payment_transactions"
    )
    plan = models.ForeignKey(BillingPlan, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default="USD")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    initiated_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    failure_message = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "billing_payment_transactions"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} [{self.status}]"
