"use client";

import { useCallback, useEffect, useState } from "react";
import { Banknote } from "lucide-react";
import api from "@/lib/api";
import {
  PageHeader,
  Badge,
  statusVariant,
  TableWrap,
  Table,
  Th,
  Td,
  EmptyState,
} from "@/components/super-admin/ui";

type PaymentStatus = "pending" | "success" | "cancelled" | "failed" | "";

interface Payment {
  id: number;
  reference: string;
  organization_name: string;
  organization_slug: string;
  plan_name: string;
  amount: string;
  currency: string;
  status: string;
  initiated_by_email: string | null;
  failure_message: string;
  completed_at: string | null;
  created_at: string;
}

const TABS: { key: PaymentStatus; label: string }[] = [
  { key: "", label: "All" },
  { key: "pending", label: "Pending" },
  { key: "success", label: "Successful" },
  { key: "cancelled", label: "Cancelled" },
  { key: "failed", label: "Failed" },
];

export default function PaymentsPage() {
  const [tab, setTab] = useState<PaymentStatus>("");
  const [payments, setPayments] = useState<Payment[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});

  const load = useCallback(() => {
    const params = tab ? { status: tab } : {};
    api.get("/super-admin/billing/payments/", { params }).then((r) => {
      setPayments(r.data.results || r.data);
    });
    api.get("/super-admin/billing/payments/summary/").then((r) => setCounts(r.data));
  }, [tab]);

  useEffect(() => { load(); }, [load]);

  return (
    <div>
      <PageHeader
        title="Payments"
        description="All payment attempts across organizations — pending checkouts, successful charges, cancellations, and failures."
      />

      <div className="flex flex-wrap gap-2 mb-6">
        {TABS.map((t) => (
          <button
            key={t.key || "all"}
            type="button"
            onClick={() => setTab(t.key)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              tab === t.key
                ? "bg-indigo-600 text-white"
                : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            {t.label}
            {t.key && counts[t.key] !== undefined ? (
              <span className="ml-1.5 opacity-80">({counts[t.key]})</span>
            ) : null}
          </button>
        ))}
      </div>

      <TableWrap>
        {payments.length === 0 ? (
          <EmptyState icon={<Banknote className="w-8 h-8" />} title="No payments in this category" />
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Reference</Th>
                <Th>Organization</Th>
                <Th>Plan</Th>
                <Th>Amount</Th>
                <Th>Status</Th>
                <Th>Initiated by</Th>
                <Th>Date</Th>
              </tr>
            </thead>
            <tbody>
              {payments.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/80">
                  <Td className="font-mono text-xs text-slate-600 max-w-[140px] truncate">
                    <span title={p.reference}>{p.reference}</span>
                  </Td>
                  <Td>
                    <div className="font-medium">{p.organization_name}</div>
                    <div className="text-xs text-slate-500">{p.organization_slug}</div>
                  </Td>
                  <Td>{p.plan_name}</Td>
                  <Td>
                    {p.currency} {Number(p.amount).toLocaleString()}
                  </Td>
                  <Td>
                    <Badge variant={statusVariant(p.status)}>{p.status}</Badge>
                    {p.failure_message && (
                      <p className="text-xs text-rose-600 mt-1 max-w-xs">{p.failure_message}</p>
                    )}
                  </Td>
                  <Td className="text-slate-500 text-sm">{p.initiated_by_email || "—"}</Td>
                  <Td className="text-slate-500 text-xs whitespace-nowrap">
                    {new Date(p.completed_at || p.created_at).toLocaleString()}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableWrap>
    </div>
  );
}
