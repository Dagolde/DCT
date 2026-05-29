"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Building2, Plus, Pencil, UserCog, Pause, Play, Trash2, Key } from "lucide-react";
import api from "@/lib/api";
import {
  PageHeader, Btn, Badge, statusVariant, TableWrap, Table, Th, Td,
  Modal, Input, Select, SearchBar, EmptyState,
} from "@/components/super-admin/ui";

interface Org {
  id: string;
  name: string;
  slug: string;
  email: string;
  phone?: string;
  address?: string;
  website?: string;
  country?: string;
  status: string;
  data_retention_days?: number | null;
  agent_count?: number;
  org_admin_email?: string;
  subscription_status?: string | null;
  org_admin?: { id: string; email: string; first_name: string; last_name: string } | null;
  subscription?: { plan_id: number; plan_name: string; status: string } | null;
  created_at: string;
}

interface Plan { id: number; name: string; }

const emptyCreate = () => ({
  name: "", slug: "", email: "", phone: "",
  admin_email: "", admin_password: "", admin_first_name: "", admin_last_name: "",
});

export default function OrganizationsPage() {
  const [orgs, setOrgs] = useState<Org[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [search, setSearch] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState(emptyCreate());
  const [editing, setEditing] = useState<Org | null>(null);
  const [editForm, setEditForm] = useState<Partial<Org>>({});
  const [newPassword, setNewPassword] = useState("");
  const [assignPlanId, setAssignPlanId] = useState("");
  const [deleteConfirm, setDeleteConfirm] = useState<{ id: string; name: string } | null>(null);
  const [confirmInput, setConfirmInput] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    api.get("/super-admin/organizations/").then((r) => setOrgs(r.data.results || r.data));
    api.get("/super-admin/billing/plans/").then((r) => setPlans(r.data.results || r.data));
  }, []);

  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return orgs;
    return orgs.filter((o) =>
      [o.name, o.slug, o.email, o.org_admin_email].some((v) => v?.toLowerCase().includes(q)),
    );
  }, [orgs, search]);

  const openEdit = async (id: string) => {
    const { data } = await api.get(`/super-admin/organizations/${id}/`);
    setEditing(data);
    setEditForm({
      name: data.name, email: data.email, phone: data.phone || "",
      address: data.address || "", website: data.website || "", country: data.country || "",
      status: data.status, data_retention_days: data.data_retention_days,
    });
    setAssignPlanId(data.subscription?.plan_id ? String(data.subscription.plan_id) : "");
    setNewPassword("");
  };

  const createOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post("/super-admin/organizations/", createForm);
      setShowCreate(false);
      setCreateForm(emptyCreate());
      load();
    } finally {
      setSaving(false);
    }
  };

  const saveOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      await api.patch(`/super-admin/organizations/${editing.id}/`, editForm);
      if (newPassword.length >= 8) {
        await api.post(`/super-admin/organizations/${editing.id}/reset-admin-password/`, { password: newPassword });
      }
      if (assignPlanId) {
        await api.post("/super-admin/billing/assign-subscription/", {
          organization_id: editing.id,
          plan_id: Number(assignPlanId),
          status: "active",
        });
      }
      setEditing(null);
      load();
    } finally {
      setSaving(false);
    }
  };

  const suspend = async (id: string) => { await api.post(`/super-admin/organizations/${id}/suspend/`); load(); };
  const reactivate = async (id: string) => { await api.post(`/super-admin/organizations/${id}/reactivate/`); load(); };
  const deleteOrg = async () => {
    if (!deleteConfirm || confirmInput !== deleteConfirm.name) return;
    await api.delete(`/super-admin/organizations/${deleteConfirm.id}/`, { data: { confirm_name: confirmInput } });
    setDeleteConfirm(null);
    setConfirmInput("");
    load();
  };
  const impersonate = async (id: string) => {
    const { data } = await api.post(`/super-admin/organizations/${id}/impersonate/`);
    document.cookie = `access_token=${data.access}; path=/`;
    document.cookie = `user_type=org_admin; path=/`;
    window.location.href = "/admin";
  };

  return (
    <div>
      <PageHeader
        title="Organizations"
        description="Create tenants, manage org admins, subscriptions, and access — same as Django admin."
        action={
          <div className="flex gap-2 items-center">
            <SearchBar value={search} onChange={setSearch} placeholder="Search…" />
            <Btn onClick={() => setShowCreate(true)}><Plus className="w-4 h-4" /> New organization</Btn>
          </div>
        }
      />

      <TableWrap>
        {filtered.length === 0 ? (
          <EmptyState icon={<Building2 className="w-8 h-8" />} title="No organizations" description="Create your first organization." />
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Organization</Th><Th>Slug</Th><Th>Org admin</Th><Th>Plan</Th><Th>Status</Th><Th>Actions</Th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((org) => (
                <tr key={org.id} className="hover:bg-slate-50/80">
                  <Td className="font-medium text-slate-900">{org.name}</Td>
                  <Td><code className="text-xs bg-slate-100 px-2 py-0.5 rounded">{org.slug}</code></Td>
                  <Td className="text-slate-500">{org.org_admin_email || "—"}</Td>
                  <Td className="text-slate-500 capitalize">{org.subscription_status || "none"}</Td>
                  <Td><Badge variant={statusVariant(org.status)}>{org.status}</Badge></Td>
                  <Td>
                    <div className="flex flex-wrap gap-1">
                      <Btn variant="ghost" size="sm" onClick={() => openEdit(org.id)}><Pencil className="w-3.5 h-3.5" /> Edit</Btn>
                      {org.status === "active" && (
                        <>
                          <Btn variant="ghost" size="sm" onClick={() => suspend(org.id)}><Pause className="w-3.5 h-3.5" /></Btn>
                          <Btn variant="secondary" size="sm" onClick={() => impersonate(org.id)}><UserCog className="w-3.5 h-3.5" /></Btn>
                        </>
                      )}
                      {org.status === "suspended" && (
                        <Btn variant="ghost" size="sm" onClick={() => reactivate(org.id)}><Play className="w-3.5 h-3.5" /></Btn>
                      )}
                      {org.status !== "deleted" && (
                        <Btn variant="ghost" size="sm" className="text-rose-600" onClick={() => setDeleteConfirm({ id: org.id, name: org.name })}>
                          <Trash2 className="w-3.5 h-3.5" />
                        </Btn>
                      )}
                    </div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableWrap>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create organization" wide
        footer={<><Btn variant="secondary" onClick={() => setShowCreate(false)}>Cancel</Btn><Btn type="submit" form="create-org" disabled={saving}>{saving ? "Creating…" : "Create"}</Btn></>}>
        <form id="create-org" onSubmit={createOrg} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <Input label="Organization name" required value={createForm.name} onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })} />
            <Input label="Slug (URL)" required value={createForm.slug} onChange={(e) => setCreateForm({ ...createForm, slug: e.target.value.toLowerCase().replace(/\s+/g, "-") })} />
          </div>
          <Input label="Contact email" type="email" required value={createForm.email} onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })} />
          <Input label="Phone" value={createForm.phone} onChange={(e) => setCreateForm({ ...createForm, phone: e.target.value })} />
          <p className="text-sm font-medium text-slate-700 pt-2 border-t">Organization admin login</p>
          <p className="text-xs text-slate-500">Admin signs in with email, password, and org slug at /admin/login</p>
          <div className="grid grid-cols-2 gap-3">
            <Input label="Admin email" type="email" required value={createForm.admin_email} onChange={(e) => setCreateForm({ ...createForm, admin_email: e.target.value })} />
            <Input label="Admin password" type="password" required minLength={8} value={createForm.admin_password} onChange={(e) => setCreateForm({ ...createForm, admin_password: e.target.value })} />
            <Input label="First name" required value={createForm.admin_first_name} onChange={(e) => setCreateForm({ ...createForm, admin_first_name: e.target.value })} />
            <Input label="Last name" required value={createForm.admin_last_name} onChange={(e) => setCreateForm({ ...createForm, admin_last_name: e.target.value })} />
          </div>
        </form>
      </Modal>

      <Modal open={!!editing} onClose={() => setEditing(null)} title={editing ? `Edit: ${editing.name}` : ""} wide
        footer={<><Btn variant="secondary" onClick={() => setEditing(null)}>Cancel</Btn><Btn type="submit" form="edit-org" disabled={saving}>{saving ? "Saving…" : "Save"}</Btn></>}>
        {editing && (
          <form id="edit-org" onSubmit={saveOrg} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <Input label="Name" value={editForm.name || ""} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
              <Input label="Email" value={editForm.email || ""} onChange={(e) => setEditForm({ ...editForm, email: e.target.value })} />
              <Input label="Phone" value={editForm.phone || ""} onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })} />
              <Select label="Status" value={editForm.status || "active"} onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}>
                <option value="active">Active</option>
                <option value="suspended">Suspended</option>
              </Select>
            </div>
            <Input label="Address" value={editForm.address || ""} onChange={(e) => setEditForm({ ...editForm, address: e.target.value })} />
            <div className="grid grid-cols-2 gap-3">
              <Input label="Website" value={editForm.website || ""} onChange={(e) => setEditForm({ ...editForm, website: e.target.value })} />
              <Input label="Country" value={editForm.country || ""} onChange={(e) => setEditForm({ ...editForm, country: e.target.value })} />
            </div>
            <p className="text-xs text-slate-500">Slug: <code>{editing.slug}</code> (cannot change)</p>
            {editing.org_admin && (
              <p className="text-sm text-slate-600">Org admin: <strong>{editing.org_admin.email}</strong></p>
            )}
            <div className="border-t pt-4 space-y-3">
              <p className="text-sm font-medium flex items-center gap-2"><Key className="w-4 h-4" /> Reset org admin password</p>
              <Input label="New password (min 8 chars, leave blank to keep)" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <div className="border-t pt-4">
              <Select label="Assign / change subscription plan" value={assignPlanId} onChange={(e) => setAssignPlanId(e.target.value)}>
                <option value="">— No change —</option>
                {plans.filter((p) => p).map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </Select>
              {editing.subscription && (
                <p className="text-xs text-slate-500 mt-1">Current: {editing.subscription.plan_name} ({editing.subscription.status})</p>
              )}
            </div>
          </form>
        )}
      </Modal>

      <Modal open={!!deleteConfirm} onClose={() => { setDeleteConfirm(null); setConfirmInput(""); }}
        title="Delete organization"
        description={deleteConfirm ? `Type "${deleteConfirm.name}" to confirm.` : undefined}
        footer={<><Btn variant="secondary" onClick={() => { setDeleteConfirm(null); setConfirmInput(""); }}>Cancel</Btn>
          <Btn variant="danger" disabled={confirmInput !== deleteConfirm?.name} onClick={deleteOrg}>Delete</Btn></>}>
        <Input value={confirmInput} onChange={(e) => setConfirmInput(e.target.value)} placeholder={deleteConfirm?.name} />
      </Modal>
    </div>
  );
}
