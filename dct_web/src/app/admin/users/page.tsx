"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

interface OrgUser {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  role_name: string;
  role_id: number | null;
  is_active: boolean;
}
interface Role { id: number; name: string; }

export default function AdminUsersPage() {
  const [users, setUsers] = useState<OrgUser[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ first_name: "", last_name: "", email: "", username: "", password: "", role_id: "" });

  const load = () => {
    api.get("/admin/users/").then((r) => setUsers(r.data.results || r.data));
    api.get("/admin/roles/").then((r) => setRoles(r.data.results || r.data));
  };
  useEffect(() => { load(); }, []);

  const deactivate = async (id: string) => { await api.post(`/admin/users/${id}/deactivate/`); load(); };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/admin/users/", {
      ...form,
      role_id: form.role_id ? Number(form.role_id) : undefined,
      user_type: "org_user",
    });
    setShowCreate(false);
    load();
  };

  const updateRole = async (userId: string, roleId: string) => {
    await api.patch(`/admin/users/${userId}/`, {
      role_id: roleId ? Number(roleId) : null,
    });
    load();
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Admin Users</h2>
        <button onClick={() => setShowCreate(true)} className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">+ Add User</button>
      </div>
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>{["Name", "Email", "Role", "Status", "Actions"].map((h) => <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y">
            {users.map((u) => (
              <tr key={u.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{u.first_name} {u.last_name}</td>
                <td className="px-4 py-3 text-gray-500">{u.email}</td>
                <td className="px-4 py-3">
                  <select
                    className="border rounded-lg px-2 py-1 text-sm"
                    value={u.role_id ?? ""}
                    onChange={(e) => updateRole(u.id, e.target.value)}
                  >
                    <option value="">No role</option>
                    {roles.map((r) => (
                      <option key={r.id} value={r.id}>{r.name}</option>
                    ))}
                  </select>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded-full text-xs ${u.is_active ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"}`}>{u.is_active ? "Active" : "Inactive"}</span>
                </td>
                <td className="px-4 py-3">
                  {u.is_active && <button onClick={() => deactivate(u.id)} className="text-red-600 hover:underline text-xs">Deactivate</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showCreate && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl p-6 w-96">
            <h3 className="font-bold text-lg mb-4">Create Admin User</h3>
            <form onSubmit={create} className="space-y-3">
              <input required placeholder="First name" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
              <input required placeholder="Last name" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
              <input required type="email" placeholder="Email" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              <input required placeholder="Username" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
              <input required type="password" placeholder="Password" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              <select required className="w-full border rounded-lg px-3 py-2 text-sm" value={form.role_id} onChange={(e) => setForm({ ...form, role_id: e.target.value })}>
                <option value="">Select role</option>
                {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
              <div className="flex gap-2 justify-end pt-2">
                <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
