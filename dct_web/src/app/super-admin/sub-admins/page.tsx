"use client";
import { useEffect, useState } from "react";
import { Plus, Users, UserX } from "lucide-react";
import api from "@/lib/api";
import {
  PageHeader, Btn, Badge, TableWrap, Table, Th, Td,
  Modal, Input, Select, EmptyState,
} from "@/components/super-admin/ui";

interface SubAdmin {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  role_name?: string;
}

interface SaRole { id: number; name: string; }

export default function SubAdminsPage() {
  const [users, setUsers] = useState<SubAdmin[]>([]);
  const [roles, setRoles] = useState<SaRole[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    email: "", username: "", password: "", first_name: "", last_name: "", super_admin_role_id: "",
  });
  const [saving, setSaving] = useState(false);

  const load = () => {
    api.get("/super-admin/users/").then((r) => setUsers(r.data.results || r.data));
    api.get("/super-admin/roles/").then((r) => setRoles(r.data.results || r.data));
  };

  useEffect(() => { load(); }, []);

  const deactivate = async (id: string) => {
    if (!confirm("Deactivate this sub-admin?")) return;
    await api.post(`/super-admin/users/${id}/deactivate/`);
    load();
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post("/super-admin/users/", {
        ...form,
        username: form.username || form.email,
        super_admin_role_id: form.super_admin_role_id ? Number(form.super_admin_role_id) : null,
      });
      setShowCreate(false);
      setForm({ email: "", username: "", password: "", first_name: "", last_name: "", super_admin_role_id: "" });
      load();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Sub-Admin Management"
        description="Create and manage sub-super-admin accounts with optional roles."
        action={<Btn onClick={() => setShowCreate(true)}><Plus className="w-4 h-4" /> Add sub-admin</Btn>}
      />
      <TableWrap>
        {users.length === 0 ? (
          <EmptyState icon={<Users className="w-8 h-8" />} title="No sub-admins" />
        ) : (
          <Table>
            <thead>
              <tr><Th>Name</Th><Th>Email</Th><Th>Role</Th><Th>Status</Th><Th>Actions</Th></tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50/80">
                  <Td className="font-medium">{u.first_name} {u.last_name}</Td>
                  <Td className="text-slate-500">{u.email}</Td>
                  <Td>{u.role_name || "—"}</Td>
                  <Td><Badge variant={u.is_active ? "active" : "inactive"}>{u.is_active ? "Active" : "Inactive"}</Badge></Td>
                  <Td>
                    {u.is_active && (
                      <Btn variant="ghost" size="sm" className="text-rose-600" onClick={() => deactivate(u.id)}>
                        <UserX className="w-3.5 h-3.5" /> Deactivate
                      </Btn>
                    )}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableWrap>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create sub-admin"
        footer={<><Btn variant="secondary" onClick={() => setShowCreate(false)}>Cancel</Btn>
          <Btn type="submit" form="sub-form" disabled={saving}>{saving ? "Creating…" : "Create"}</Btn></>}>
        <form id="sub-form" onSubmit={create} className="space-y-3">
          <Input label="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <Input label="Password" type="password" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="First name" required value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
            <Input label="Last name" required value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
          </div>
          <Select label="Super admin role (optional)" value={form.super_admin_role_id} onChange={(e) => setForm({ ...form, super_admin_role_id: e.target.value })}>
            <option value="">None</option>
            {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </Select>
        </form>
      </Modal>
    </div>
  );
}
