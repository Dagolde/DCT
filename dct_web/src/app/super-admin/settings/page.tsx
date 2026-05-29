"use client";
import { useCallback, useEffect, useState } from "react";
import { Plus, Settings } from "lucide-react";
import api from "@/lib/api";
import { PageHeader, Btn, TableWrap, Table, Th, Td, Modal, Input, EmptyState } from "@/components/super-admin/ui";

interface Setting { id: number; key: string; value: string; description: string; updated_at: string; }

export default function SettingsPage() {
  const [items, setItems] = useState<Setting[]>([]);
  const [editing, setEditing] = useState<Partial<Setting> & { id?: number } | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    api.get("/super-admin/settings/").then((r) => setItems(r.data.results || r.data));
  }, []);

  useEffect(() => { load(); }, [load]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing?.key) return;
    setSaving(true);
    try {
      const payload = { key: editing.key, value: editing.value || "", description: editing.description || "" };
      if (editing.id) await api.patch(`/super-admin/settings/${editing.id}/`, payload);
      else await api.post("/super-admin/settings/", payload);
      setEditing(null);
      load();
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id: number) => {
    if (!confirm("Delete this setting?")) return;
    await api.delete(`/super-admin/settings/${id}/`);
    load();
  };

  return (
    <div>
      <PageHeader title="System Settings" description="Platform-wide configuration key-value store."
        action={<Btn onClick={() => setEditing({ key: "", value: "", description: "" })}><Plus className="w-4 h-4" /> Add setting</Btn>} />
      <TableWrap>
        {items.length === 0 ? (
          <EmptyState icon={<Settings className="w-8 h-8" />} title="No settings" />
        ) : (
          <Table>
            <thead><tr><Th>Key</Th><Th>Value</Th><Th>Description</Th><Th>Actions</Th></tr></thead>
            <tbody>
              {items.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/80">
                  <Td className="font-mono text-sm">{s.key}</Td>
                  <Td className="max-w-xs truncate">{s.value}</Td>
                  <Td className="text-slate-500">{s.description || "—"}</Td>
                  <Td className="space-x-2">
                    <Btn variant="ghost" size="sm" onClick={() => setEditing(s)}>Edit</Btn>
                    <Btn variant="ghost" size="sm" className="text-rose-600" onClick={() => remove(s.id)}>Delete</Btn>
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableWrap>
      <Modal open={!!editing} onClose={() => setEditing(null)} title={editing?.id ? "Edit setting" : "New setting"}
        footer={<><Btn variant="secondary" onClick={() => setEditing(null)}>Cancel</Btn>
          <Btn type="submit" form="setting-form" disabled={saving}>{saving ? "Saving…" : "Save"}</Btn></>}>
        {editing && (
          <form id="setting-form" onSubmit={save} className="space-y-3">
            <Input label="Key" required disabled={!!editing.id} value={editing.key || ""} onChange={(e) => setEditing({ ...editing, key: e.target.value })} />
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1.5">Value</label>
              <textarea className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm h-24" value={editing.value || ""}
                onChange={(e) => setEditing({ ...editing, value: e.target.value })} />
            </div>
            <Input label="Description" value={editing.description || ""} onChange={(e) => setEditing({ ...editing, description: e.target.value })} />
          </form>
        )}
      </Modal>
    </div>
  );
}
