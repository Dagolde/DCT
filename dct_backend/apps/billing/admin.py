from django.contrib import admin
from .models import BillingPlan, OrganizationSubscription, BillingChangeLog, Invoice, PaymentTransaction

admin.site.register(BillingPlan)
admin.site.register(OrganizationSubscription)
admin.site.register(BillingChangeLog)
admin.site.register(Invoice)
admin.site.register(PaymentTransaction)
