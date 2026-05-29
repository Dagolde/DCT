"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

interface Plan {
  id: number;
  name: string;
  price: string;
  currency: string;
  interval: string;
  max_agents: number;
  max_forms: number;
  max_submissions: number;
  features: Record<string, boolean>;
  is_active: boolean;
}

interface Subscription {
  plan: string;
  status: string;
  start_date: string;
  end_date: string | null;
  auto_renew: boolean;
  max_agents: number;
  max_forms: number;
}

interface Invoice {
  id: string;
  plan_name: string;
  amount: string;
  currency: string;
  status: string;
  stripe_invoice_id: string;
  paid_at: string;
  period_start: string;
  period_end: string;
}

export default function BillingPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [processingPlanId, setProcessingPlanId] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/billing/plans/").then((r) =>
      setPlans((r.data.results || r.data).filter((p: Plan) => p.is_active))
    );
    api.get("/billing/subscription/").then((r) => setSubscription(r.data));
    api.get("/billing/invoices/").then((r) => setInvoices(r.data.results || r.data));
  }, []);

  const handleSubscribe = async (plan: Plan) => {
    if (processingPlanId !== null) return;

    setError("");
    setProcessingPlanId(plan.id);
    try {
      const callbackUrl = `${window.location.origin}/admin/billing/verify`;
      const { data } = await api.post("/billing/initiate/", {
        plan_id: plan.id,
        callback_url: callbackUrl,
      });
      if (data.authorization_url) {
        window.location.href = data.authorization_url;
        return;
      }
      setError("Payment could not be started. No checkout URL returned.");
    } catch (err: unknown) {
      const res = err as { response?: { data?: { error?: { message?: string; code?: string } } } };
      const msg =
        res?.response?.data?.error?.message ||
        "Payment initiation failed. Please try again.";
      setError(msg);
    } finally {
      setProcessingPlanId(null);
    }
  };

  const handleCancel = async () => {
    if (!confirm("Cancel your subscription? You will lose access to premium features.")) return;
    try {
      await api.post("/billing/cancel/");
      const r = await api.get("/billing/subscription/");
      setSubscription(r.data);
    } catch {
      setError("Failed to cancel subscription.");
    }
  };

  const statusBadge = (s: string) => {
    const c: Record<string, string> = {
      active: "bg-green-100 text-green-700",
      trialing: "bg-blue-100 text-blue-700",
      past_due: "bg-yellow-100 text-yellow-700",
      cancelled: "bg-red-100 text-red-700",
      free: "bg-gray-100 text-gray-700",
    };
    return (
      <span className={`px-2 py-1 rounded-full text-xs font-medium ${c[s] || "bg-gray-100 text-gray-700"}`}>
        {s}
      </span>
    );
  };

  return (
    <div className="space-y-8">
      <h2 className="text-2xl font-bold">Billing & Subscription</h2>

      {error && (
        <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm">{error}</div>
      )}

      {subscription && (
        <div className="bg-white rounded-xl shadow p-6">
          <h3 className="font-semibold mb-4">Current Subscription</h3>
          <div className="flex items-center gap-4 flex-wrap">
            <div>
              <p className="text-sm text-gray-500">Plan</p>
              <p className="font-bold text-lg">{subscription.plan}</p>
            </div>
            <div>
              <p className="text-sm text-gray-500">Status</p>
              {statusBadge(subscription.status)}
            </div>
            {subscription.start_date && (
              <div>
                <p className="text-sm text-gray-500">Started</p>
                <p className="text-sm">{subscription.start_date}</p>
              </div>
            )}
            {subscription.max_agents && (
              <div>
                <p className="text-sm text-gray-500">Max Agents</p>
                <p className="text-sm font-medium">{subscription.max_agents}</p>
              </div>
            )}
            {subscription.status === "active" && (
              <button
                onClick={handleCancel}
                className="ml-auto text-sm text-red-600 hover:underline"
              >
                Cancel Subscription
              </button>
            )}
          </div>
        </div>
      )}

      <div>
        <h3 className="font-semibold mb-4">Available Plans</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {plans.map((plan) => {
            const isCurrent = subscription?.plan === plan.name && subscription?.status === "active";
            const isProcessing = processingPlanId === plan.id;
            const anyProcessing = processingPlanId !== null;
            return (
              <div
                key={plan.id}
                className={`bg-white rounded-xl shadow p-6 border-2 ${
                  isCurrent ? "border-blue-500" : "border-transparent"
                }`}
              >
                {isCurrent && (
                  <span className="text-xs bg-blue-500 text-white px-2 py-1 rounded-full mb-3 inline-block">
                    Current Plan
                  </span>
                )}
                <h4 className="font-bold text-lg">{plan.name}</h4>
                <p className="text-3xl font-bold text-blue-600 mt-2">
                  {plan.currency} {Number(plan.price).toLocaleString()}
                  <span className="text-sm text-gray-500 font-normal">/{plan.interval}</span>
                </p>
                <ul className="mt-4 space-y-2 text-sm text-gray-600">
                  <li>✓ Up to {plan.max_agents} agents</li>
                  <li>✓ Up to {plan.max_forms} forms</li>
                  <li>✓ Up to {plan.max_submissions.toLocaleString()} submissions</li>
                  {Object.entries(plan.features)
                    .filter(([, v]) => v)
                    .map(([k]) => (
                      <li key={k}>✓ {k.replace(/_/g, " ")}</li>
                    ))}
                </ul>
                <button
                  type="button"
                  onClick={() => handleSubscribe(plan)}
                  disabled={isCurrent || anyProcessing}
                  className={`mt-6 w-full py-2 rounded-lg text-sm font-medium transition-colors ${
                    isCurrent
                      ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                      : isProcessing
                        ? "bg-blue-400 text-white cursor-wait"
                        : anyProcessing
                          ? "bg-gray-200 text-gray-500 cursor-not-allowed"
                          : "bg-blue-600 text-white hover:bg-blue-700"
                  }`}
                >
                  {isProcessing
                    ? "Processing…"
                    : isCurrent
                      ? "Active"
                      : "Subscribe with Paystack"}
                </button>
              </div>
            );
          })}
        </div>
      </div>

      {invoices.length > 0 && (
        <div className="bg-white rounded-xl shadow overflow-hidden">
          <h3 className="font-semibold px-4 py-3 border-b">Payment History</h3>
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                {["Plan", "Amount", "Status", "Reference", "Date"].map((h) => (
                  <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {invoices.map((inv) => (
                <tr key={inv.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3">{inv.plan_name}</td>
                  <td className="px-4 py-3 font-medium">
                    {inv.currency} {Number(inv.amount).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-1 rounded-full text-xs ${
                      inv.status === "paid" ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"
                    }`}>
                      {inv.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-500 text-xs font-mono">{inv.stripe_invoice_id}</td>
                  <td className="px-4 py-3 text-gray-500">
                    {inv.paid_at ? new Date(inv.paid_at).toLocaleDateString() : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
