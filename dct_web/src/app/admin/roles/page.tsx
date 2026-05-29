"use client";
import { useCallback, useEffect, useState } from "react";
import api from "@/lib/api";

interface CatalogItem { key: string; label: string; }
interface Role {
  id: number;
  name: string;
  description: string;
  permissions: Record<string, boolean>;
}

const emptyRole = (): Omit<Role, "id"> & { id?: number } => ({
  name: "",
  description: "",
  permissions: {},
});

export default function AdminRolesPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [planFeatures, setPlanFeatures] = useState<Record<string, boolean>>({});
  const [editing, setEditing] = useState<(Omit<Role, "id"> & { id?: number }) | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    api.get("/admin/roles/").then((r) => setRoles(r.data.results || r.data));
    api.get("/billing/feature-catalog/").then((r) => setCatalog(r.data.role_permissions || []));
    api.get("/profile/").then((r) => setPlanFeatures(r.data.plan_features || {}));
  }, []);

  useEffect(() => { load(); }, [load]);

  const allowedCatalog = catalog.filter((c) => planFeatures[c.key]);

  const openCreate = () => {
    const perms: Record<string, boolean> = {};
    allowedCatalog.forEach((c) => { perms[c.key] = false; });
    setEditing({ ...emptyRole(), permissions: perms });
  };

  const openEdit = (role: Role) => {
    const perms: Record<string, boolean> = {};
    allowedCatalog.forEach((c) => { perms[c.key] = Boolean(role.permissions?.[c.key]); });
    setEditing({ ...role, permissions: perms });
  };

  const saveRole = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      const payload = {
        name: editing.name,
        description: editing.description,
        permissions: editing.permissions,
      };
      if (editing.id) {
        await api.patch(`/admin/roles/${editing.id}/`, payload);
      } else {
        await api.post("/admin/roles/", payload);
      }
      setEditing(null);
      load();
    } finally {
      setSaving(false);
    }
  };

  const removeRole = async (id: number) => {
    if (!confirm("Delete this role? Users assigned to it will lose their role.")) return;
    await api.delete(`/admin/roles/${id}/`);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Roles</h2>
          <p className="text-sm text-gray-500 mt-1">
            Define what each admin user can access. Only features included in your plan can be assigned.
          </p>
        </div>
        <button
          onClick={openCreate}
          disabled={allowedCatalog.length === 0}
          className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700 disabled:opacity-50"
        >
          + Create Role
        </button>
      </div>

      {allowedCatalog.length === 0 && (
        <div className="bg-amber-50 text-amber-800 px-4 py-3 rounded-lg text-sm">
          Subscribe to a plan with dashboard features before creating roles.
        </div>
      )}

      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Name", "Permissions", "Actions"].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {roles.map((r) => (
              <tr key={r.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{r.name}</td>
                <td className="px-4 py-3 text-gray-600">
                  {Object.entries(r.permissions || {}).filter(([, v]) => v).map(([k]) => k.replace(/_/g, " ")).join(", ") || "—"}
                </td>
                <td className="px-4 py-3 space-x-3">
                  <button onClick={() => openEdit(r)} className="text-blue-600 hover:underline text-xs">Edit</button>
                  <button onClick={() => removeRole(r.id)} className="text-red-600 hover:underline text-xs">Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {editing && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl p-6 w-full max-w-md">
            <h3 className="font-bold text-lg mb-4">{editing.id ? "Edit Role" : "Create Role"}</h3>
            <form onSubmit={saveRole} className="space-y-3">
              <input required placeholder="Role name" className="w-full border rounded-lg px-3 py-2 text-sm"
                value={editing.name} onChange={(e) => setEditing({ ...editing, name: e.target.value })} />
              <textarea placeholder="Description (optional)" className="w-full border rounded-lg px-3 py-2 text-sm"
                rows={2} value={editing.description}
                onChange={(e) => setEditing({ ...editing, description: e.target.value })} />
              <div>
                <p className="text-sm font-medium mb-2">Permissions</p>
                <div className="grid grid-cols-2 gap-2">
                  {allowedCatalog.map((c) => (
                    <label key={c.key} className="flex items-center gap-2 text-sm">
                      <input type="checkbox"
                        checked={Boolean(editing.permissions[c.key])}
                        onChange={(e) => setEditing({
                          ...editing,
                          permissions: { ...editing.permissions, [c.key]: e.target.checked },
                        })} />
                      {c.label}
                    </label>
                  ))}
                </div>
              </div>
              <div className="flex gap-2 justify-end pt-2">
                <button type="button" onClick={() => setEditing(null)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
                <button type="submit" disabled={saving} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm disabled:opacity-50">
                  {saving ? "Saving…" : "Save"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
