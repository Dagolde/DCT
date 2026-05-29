"use client";
import { useCallback, useEffect, useState } from "react";
import { Plus, KeyRound, Check } from "lucide-react";
import api from "@/lib/api";
import {
  SUPER_ADMIN_PERMISSION_CATALOG,
  buildPermissionMap,
} from "@/lib/super-admin-permissions";
import {
  PageHeader, Btn, Card, Modal, Input, EmptyState,
} from "@/components/super-admin/ui";

interface CatalogItem { key: string; label: string; }
interface Role {
  id: number;
  name: string;
  description: string;
  permissions: Record<string, boolean>;
}

export default function SuperAdminRolesPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [catalog, setCatalog] = useState<CatalogItem[]>(SUPER_ADMIN_PERMISSION_CATALOG);
  const [catalogError, setCatalogError] = useState("");
  const [editing, setEditing] = useState<{
    id?: number;
    name: string;
    description: string;
    permissions: Record<string, boolean>;
  } | null>(null);
  const [saving, setSaving] = useState(false);

  const loadCatalog = useCallback(async () => {
    setCatalogError("");
    try {
      const r = await api.get("/super-admin/permission-catalog/");
      if (r.data.permissions?.length) {
        setCatalog(r.data.permissions);
        return;
      }
    } catch {
      /* try fallback */
    }
    try {
      const r = await api.get("/billing/feature-catalog/");
      const fromBilling = r.data.super_admin_permissions || r.data.permissions;
      if (fromBilling?.length) {
        setCatalog(fromBilling);
        return;
      }
    } catch {
      setCatalogError("Using built-in permission list (API catalog unavailable).");
    }
  }, []);

  const loadRoles = useCallback(() => {
    api.get("/super-admin/roles/").then((r) => setRoles(r.data.results || r.data));
  }, []);

  useEffect(() => {
    loadCatalog();
    loadRoles();
  }, [loadCatalog, loadRoles]);

  const openCreate = () => {
    setEditing({
      name: "",
      description: "",
      permissions: buildPermissionMap(catalog),
    });
  };

  const openEdit = (r: Role) => {
    setEditing({
      id: r.id,
      name: r.name,
      description: r.description || "",
      permissions: buildPermissionMap(catalog, r.permissions),
    });
  };

  const togglePerm = (key: string, checked: boolean) => {
    if (!editing) return;
    setEditing({
      ...editing,
      permissions: { ...editing.permissions, [key]: checked },
    });
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    try {
      const payload = {
        name: editing.name,
        description: editing.description || "",
        permissions: editing.permissions,
      };
      if (editing.id) {
        await api.patch(`/super-admin/roles/${editing.id}/`, payload);
      } else {
        await api.post("/super-admin/roles/", payload);
      }
      setEditing(null);
      loadRoles();
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id: number) => {
    if (!confirm("Delete this role? Sub-admins using it will lose their permissions.")) return;
    await api.delete(`/super-admin/roles/${id}/`);
    loadRoles();
  };

  const enabledLabels = (perms: Record<string, boolean>) =>
    catalog.filter((c) => perms[c.key]).map((c) => c.label);

  return (
    <div>
      <PageHeader
        title="Super Admin Roles"
        description="Define what each sub-super-admin can access. Assign roles when creating sub-admins."
        action={<Btn onClick={openCreate}><Plus className="w-4 h-4" /> New role</Btn>}
      />

      {catalogError && (
        <p className="text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-xl px-4 py-2 mb-4">
          {catalogError}
        </p>
      )}

      {roles.length === 0 ? (
        <Card>
          <EmptyState
            icon={<KeyRound className="w-8 h-8" />}
            title="No roles yet"
            description="Create a role with selected permissions, then assign it to sub-admins."
          />
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {roles.map((r) => {
            const enabled = enabledLabels(r.permissions || {});
            return (
              <Card key={r.id}>
                <div className="flex justify-between items-start gap-2">
                  <div>
                    <h3 className="font-semibold text-slate-900">{r.name}</h3>
                    <p className="text-sm text-slate-500 mt-1">{r.description || "No description"}</p>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    <Btn variant="ghost" size="sm" onClick={() => openEdit(r)}>Edit</Btn>
                    <Btn variant="ghost" size="sm" className="text-rose-600" onClick={() => remove(r.id)}>Delete</Btn>
                  </div>
                </div>
                {enabled.length > 0 ? (
                  <ul className="mt-4 flex flex-wrap gap-1.5">
                    {enabled.map((label) => (
                      <li key={label} className="inline-flex items-center gap-1 text-xs bg-indigo-50 text-indigo-700 px-2 py-1 rounded-full">
                        <Check className="w-3 h-3" />
                        {label}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-4 text-xs text-slate-400">No permissions selected</p>
                )}
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={!!editing}
        onClose={() => setEditing(null)}
        title={editing?.id ? "Edit role" : "Create role"}
        wide
        footer={
          <>
            <Btn variant="secondary" type="button" onClick={() => setEditing(null)}>Cancel</Btn>
            <Btn type="submit" form="sa-role-form" disabled={saving}>
              {saving ? "Saving…" : "Save role"}
            </Btn>
          </>
        }
      >
        {editing && (
          <form id="sa-role-form" onSubmit={save} className="space-y-4">
            <Input
              label="Role name"
              required
              placeholder="e.g. Billing manager"
              value={editing.name}
              onChange={(e) => setEditing({ ...editing, name: e.target.value })}
            />
            <Input
              label="Description"
              placeholder="Optional"
              value={editing.description}
              onChange={(e) => setEditing({ ...editing, description: e.target.value })}
            />
            <div>
              <p className="text-sm font-medium text-slate-900 mb-3">
                Permissions ({catalog.length} available)
              </p>
              {catalog.length === 0 ? (
                <p className="text-sm text-red-600">No permissions loaded. Refresh the page or rebuild the backend.</p>
              ) : (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {catalog.map((c) => (
                      <label
                        key={c.key}
                        className="flex items-center gap-2.5 p-3 rounded-xl border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/30 cursor-pointer transition-colors"
                      >
                        <input
                          type="checkbox"
                          className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                          checked={Boolean(editing.permissions[c.key])}
                          onChange={(e) => togglePerm(c.key, e.target.checked)}
                        />
                        <span className="text-sm text-slate-700">{c.label}</span>
                      </label>
                    ))}
                  </div>
                  <div className="mt-3 flex gap-2">
                    <Btn
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        const all: Record<string, boolean> = {};
                        catalog.forEach((c) => { all[c.key] = true; });
                        setEditing({ ...editing, permissions: all });
                      }}
                    >
                      Select all
                    </Btn>
                    <Btn
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setEditing({
                        ...editing,
                        permissions: buildPermissionMap(catalog),
                      })}
                    >
                      Clear all
                    </Btn>
                  </div>
                </>
              )}
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

