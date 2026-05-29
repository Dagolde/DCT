"""
Paystack payment gateway integration for DCT billing.

Handles:
- Initializing payment transactions
- Verifying payments
- Processing webhooks (charge.success, subscription.create, etc.)
- Creating/managing Paystack customers and subscriptions
"""

import hashlib
import hmac
import json
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

PAYSTACK_BASE_URL = "https://api.paystack.co"


class PaystackError(Exception):
    """Base Paystack integration error."""


class PaystackConfigurationError(PaystackError):
    """Secret key missing or still a placeholder."""


class PaystackAPIError(PaystackError):
    """Paystack returned status=false or HTTP error."""


def is_paystack_configured() -> bool:
    key = (getattr(settings, "PAYSTACK_SECRET_KEY", "") or "").strip()
    if not key:
        return False
    if "your_paystack" in key.lower() or key.endswith("_here"):
        return False
    return key.startswith("sk_")


class PaystackService:
    """Wrapper around the Paystack REST API."""

    def __init__(self):
        self.secret_key = (getattr(settings, "PAYSTACK_SECRET_KEY", "") or "").strip()
        if not is_paystack_configured():
            raise PaystackConfigurationError(
                "Paystack is not configured. Set PAYSTACK_SECRET_KEY in the backend environment."
            )
        self.headers = {
            "Authorization": f"Bearer {self.secret_key}",
            "Content-Type": "application/json",
        }

    def _parse_response(self, response: requests.Response) -> dict:
        try:
            body = response.json()
        except ValueError as exc:
            raise PaystackAPIError("Invalid response from Paystack.") from exc

        if not response.ok:
            message = body.get("message") or response.reason or "Paystack request failed."
            raise PaystackAPIError(message)

        if not body.get("status"):
            raise PaystackAPIError(body.get("message") or "Paystack request failed.")

        return body

    def _post(self, endpoint: str, data: dict) -> dict:
        url = f"{PAYSTACK_BASE_URL}{endpoint}"
        response = requests.post(url, headers=self.headers, json=data, timeout=30)
        return self._parse_response(response)

    def _get(self, endpoint: str, params: dict = None) -> dict:
        url = f"{PAYSTACK_BASE_URL}{endpoint}"
        response = requests.get(url, headers=self.headers, params=params or {}, timeout=30)
        return self._parse_response(response)

    # ── Customer ──────────────────────────────────────────────────────────────

    def create_customer(self, email: str, first_name: str, last_name: str,
                        phone: str = "") -> dict:
        """Create a Paystack customer for an organization."""
        return self._post("/customer", {
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
        })

    def get_customer(self, email_or_code: str) -> dict:
        return self._get(f"/customer/{email_or_code}")

    # ── Transaction ───────────────────────────────────────────────────────────

    def initialize_transaction(
        self,
        email: str,
        amount_kobo: int,
        reference: str,
        callback_url: str,
        metadata: dict = None,
        currency: str = "NGN",
    ) -> dict:
        """
        Initialize a Paystack payment.
        amount_kobo: amount in the smallest currency unit (kobo for NGN, pesewas for GHS, etc.)
        """
        payload = {
            "email": email,
            "amount": amount_kobo,
            "reference": reference,
            "callback_url": callback_url,
            "metadata": metadata or {},
        }
        if currency:
            payload["currency"] = currency.upper()
        return self._post("/transaction/initialize", payload)

    def verify_transaction(self, reference: str) -> dict:
        """Verify a payment by reference."""
        return self._get(f"/transaction/verify/{reference}")

    # ── Plan (recurring) ──────────────────────────────────────────────────────

    def create_plan(self, name: str, amount_kobo: int, interval: str,
                    currency: str = "NGN") -> dict:
        """
        Create a Paystack plan for recurring billing.
        interval: daily | weekly | monthly | annually
        """
        return self._post("/plan", {
            "name": name,
            "amount": amount_kobo,
            "interval": interval,
            "currency": currency,
        })

    def list_plans(self) -> dict:
        return self._get("/plan")

    # ── Subscription ──────────────────────────────────────────────────────────

    def create_subscription(self, customer_code: str, plan_code: str,
                             authorization_code: str) -> dict:
        return self._post("/subscription", {
            "customer": customer_code,
            "plan": plan_code,
            "authorization": authorization_code,
        })

    def disable_subscription(self, subscription_code: str, token: str) -> dict:
        return self._post("/subscription/disable", {
            "code": subscription_code,
            "token": token,
        })

    # ── Webhook verification ──────────────────────────────────────────────────

    @staticmethod
    def verify_webhook_signature(payload: bytes, signature: str) -> bool:
        """
        Verify that a webhook request came from Paystack.
        Uses HMAC-SHA512 with the secret key.
        """
        secret_key = getattr(settings, "PAYSTACK_SECRET_KEY", "")
        expected = hmac.new(
            secret_key.encode("utf-8"),
            payload,
            hashlib.sha512,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)
