"use client";
import { useCallback, useEffect, useState } from "react";
import { Plus, Pencil, CreditCard, Check } from "lucide-react";
import api from "@/lib/api";
import {
  PageHeader,
  Btn,
  Badge,
  statusVariant,
  Card,
  CardHeader,
  Modal,
  Input,
  Select,
  TableWrap,
  Table,
  Th,
  Td,
} from "@/components/super-admin/ui";

interface CatalogItem { key: string; label: string; }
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
interface Sub {
  id: number;
  organization: string;
  organization_name?: string;
  plan: Plan;
  status: string;
  start_date: string;
  end_date: string | null;
}

const emptyPlan = (): Omit<Plan, "id"> & { id?: number } => ({
  name: "",
  price: "0",
  currency: "NGN",
  interval: "monthly",
  max_agents: 10,
  max_forms: 50,
  max_submissions: 10000,
  features: {},
  is_active: true,
});

export default function BillingPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [subs, setSubs] = useState<Sub[]>([]);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [editing, setEditing] = useState<(Omit<Plan, "id"> & { id?: number }) | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    api.get("/super-admin/billing/plans/").then((r) => setPlans(r.data.results || r.data));
    api.get("/super-admin/billing/subs/").then((r) => setSubs(r.data.results || r.data));
    api.get("/billing/feature-catalog/").then((r) => setCatalog(r.data.plan_features || []));
  }, []);

  useEffect(() => { load(); }, [load]);

  const openCreate = () => {
    const features: Record<string, boolean> = {};
    catalog.forEach((c) => { features[c.key] = false; });
    setEditing({ ...emptyPlan(), features });
  };

  const openEdit = (p: Plan) => {
    const features: Record<string, boolean> = {};
    catalog.forEach((c) => { features[c.key] = Boolean(p.features?.[c.key]); });
    setEditing({ ...p, features });
  };

  const savePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      const payload = {
        name: editing.name,
        price: editing.price,
        currency: editing.currency,
        interval: editing.interval,
        max_agents: editing.max_agents,
        max_forms: editing.max_forms,
        max_submissions: editing.max_submissions,
        features: editing.features,
        is_active: editing.is_active,
      };
      if (editing.id) {
        await api.patch(`/super-admin/billing/plans/${editing.id}/`, payload);
      } else {
        await api.post("/super-admin/billing/plans/", payload);
      }
      setEditing(null);
      load();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-10">
      <PageHeader
        title="Billing & Plans"
        description="Configure subscription plans, features, and view organization subscriptions."
        action={
          <Btn onClick={openCreate}>
            <Plus className="w-4 h-4" />
            Create plan
          </Btn>
        }
      />

      <section>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wider mb-4">Plans</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {plans.map((p) => {
            const featureList = Object.entries(p.features || {}).filter(([, v]) => v);
            return (
              <Card
                key={p.id}
                className={`relative overflow-hidden ${!p.is_active ? "opacity-75" : ""}`}
              >
                <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-indigo-500 to-violet-500" />
                <div className="flex justify-between items-start mb-4">
                  <div className="flex items-center gap-2">
                    <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
                      <CreditCard className="w-4 h-4" />
                    </div>
                    <h4 className="font-bold text-slate-900">{p.name}</h4>
                  </div>
                  <button
                    type="button"
                    onClick={() => openEdit(p)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                  >
                    <Pencil className="w-4 h-4" />
                  </button>
                </div>
                <p className="text-3xl font-bold text-slate-900">
                  {p.currency} {Number(p.price).toLocaleString()}
                  <span className="text-sm font-normal text-slate-500">/{p.interval}</span>
                </p>
                <p className="text-xs text-slate-500 mt-3">
                  {p.max_agents} agents · {p.max_forms} forms · {p.max_submissions.toLocaleString()} submissions
                </p>
                {featureList.length > 0 && (
                  <ul className="mt-4 space-y-1.5">
                    {featureList.map(([k]) => (
                      <li key={k} className="flex items-center gap-2 text-xs text-slate-600">
                        <Check className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                        {k.replace(/_/g, " ")}
                      </li>
                    ))}
                  </ul>
                )}
                <div className="mt-4 pt-4 border-t border-slate-100">
                  <Badge variant={p.is_active ? "active" : "inactive"}>
                    {p.is_active ? "Active" : "Inactive"}
                  </Badge>
                </div>
              </Card>
            );
          })}
        </div>
      </section>

      <section>
        <CardHeader title="Organization subscriptions" description="Active and historical tenant subscriptions." />
        <TableWrap>
          <Table>
            <thead>
              <tr>
                <Th>Organization</Th>
                <Th>Plan</Th>
                <Th>Status</Th>
                <Th>Start</Th>
                <Th>End</Th>
              </tr>
            </thead>
            <tbody>
              {subs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-12 text-center text-sm text-slate-500">
                    No subscriptions yet.
                  </td>
                </tr>
              ) : (
                subs.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/80">
                    <Td className="font-medium">{s.organization_name || s.organization}</Td>
                    <Td>{s.plan?.name}</Td>
                    <Td>
                      <Badge variant={statusVariant(s.status)}>{s.status}</Badge>
                    </Td>
                    <Td className="text-slate-500">{s.start_date}</Td>
                    <Td className="text-slate-500">{s.end_date || "—"}</Td>
                  </tr>
                ))
              )}
            </tbody>
          </Table>
        </TableWrap>
      </section>

      <Modal
        open={!!editing}
        onClose={() => setEditing(null)}
        title={editing?.id ? "Edit plan" : "Create plan"}
        wide
        footer={
          <>
            <Btn variant="secondary" type="button" onClick={() => setEditing(null)}>Cancel</Btn>
            <Btn type="submit" form="plan-form" disabled={saving}>
              {saving ? "Saving…" : "Save plan"}
            </Btn>
          </>
        }
      >
        {editing && (
          <form id="plan-form" onSubmit={savePlan} className="space-y-4">
            <Input label="Plan name" required value={editing.name}
              onChange={(e) => setEditing({ ...editing, name: e.target.value })} />
            <div className="grid grid-cols-2 gap-4">
              <Input label="Price" type="number" step="0.01" required value={editing.price}
                onChange={(e) => setEditing({ ...editing, price: e.target.value })} />
              <Input label="Currency" value={editing.currency}
                onChange={(e) => setEditing({ ...editing, currency: e.target.value })} />
            </div>
            <Select label="Billing interval" value={editing.interval}
              onChange={(e) => setEditing({ ...editing, interval: e.target.value })}>
              <option value="monthly">Monthly</option>
              <option value="yearly">Yearly</option>
              <option value="lifetime">Lifetime</option>
            </Select>
            <div className="grid grid-cols-3 gap-3">
              <Input label="Max agents" type="number" min={0} value={editing.max_agents}
                onChange={(e) => setEditing({ ...editing, max_agents: Number(e.target.value) })} />
              <Input label="Max forms" type="number" min={0} value={editing.max_forms}
                onChange={(e) => setEditing({ ...editing, max_forms: Number(e.target.value) })} />
              <Input label="Max submissions" type="number" min={0} value={editing.max_submissions}
                onChange={(e) => setEditing({ ...editing, max_submissions: Number(e.target.value) })} />
            </div>
            <div>
              <p className="text-xs font-medium text-slate-600 mb-2">Plan features</p>
              <div className="grid grid-cols-2 gap-2">
                {catalog.map((c) => (
                  <label key={c.key} className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      checked={Boolean(editing.features[c.key])}
                      onChange={(e) => setEditing({
                        ...editing,
                        features: { ...editing.features, [c.key]: e.target.checked },
                      })}
                    />
                    {c.label}
                  </label>
                ))}
              </div>
            </div>
            <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                checked={editing.is_active}
                onChange={(e) => setEditing({ ...editing, is_active: e.target.checked })}
              />
              Active (shown on public landing page and available for org subscription)
            </label>
          </form>
        )}
      </Modal>
    </div>
  );
}
