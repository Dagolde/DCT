"use client";
import { useEffect, useState } from "react";
import { Receipt } from "lucide-react";
import api from "@/lib/api";
import { PageHeader, Badge, statusVariant, TableWrap, Table, Th, Td, EmptyState } from "@/components/super-admin/ui";

interface Invoice {
  id: string;
  organization_name: string;
  plan_name: string;
  amount: string;
  currency: string;
  status: string;
  paid_at: string | null;
  period_start: string;
  period_end: string;
}

export default function InvoicesPage() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);

  useEffect(() => {
    api.get("/super-admin/invoices/").then((r) => setInvoices(r.data.results || r.data));
  }, []);

  return (
    <div>
      <PageHeader title="Invoices" description="Payment invoices across all organizations." />
      <TableWrap>
        {invoices.length === 0 ? (
          <EmptyState icon={<Receipt className="w-8 h-8" />} title="No invoices" />
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Organization</Th><Th>Plan</Th><Th>Amount</Th><Th>Status</Th><Th>Period</Th><Th>Paid</Th>
              </tr>
            </thead>
            <tbody>
              {invoices.map((inv) => (
                <tr key={inv.id} className="hover:bg-slate-50/80">
                  <Td className="font-medium">{inv.organization_name}</Td>
                  <Td>{inv.plan_name}</Td>
                  <Td>{inv.currency} {Number(inv.amount).toLocaleString()}</Td>
                  <Td><Badge variant={statusVariant(inv.status)}>{inv.status}</Badge></Td>
                  <Td className="text-slate-500 text-xs">{inv.period_start} → {inv.period_end}</Td>
                  <Td className="text-slate-500 text-xs">
                    {inv.paid_at ? new Date(inv.paid_at).toLocaleDateString() : "—"}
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
