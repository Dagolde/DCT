"use client";
import { useEffect, useState } from "react";
import { useRouter, useParams } from "next/navigation";
import api from "@/lib/api";

const FIELD_TYPES = ["text", "long_text", "number", "date", "select", "multi_select", "file", "gps", "photo"];

interface Condition {
  fieldId: string;
  operator: "equals" | "not_equals" | "contains";
  value: string;
}

interface Field {
  id: string;
  type: string;
  label: string;
  required: boolean;
  order: number;
  options?: string[];
  condition?: Condition;
}

// ── Options editor ────────────────────────────────────────────────────────────
function OptionsEditor({ options = [], onChange }: { options: string[]; onChange: (opts: string[]) => void }) {
  const [input, setInput] = useState("");
  const add = () => {
    const val = input.trim();
    if (!val || options.includes(val)) return;
    onChange([...options, val]);
    setInput("");
  };
  const remove = (opt: string) => onChange(options.filter((o) => o !== opt));
  return (
    <div className="mt-2 col-span-3">
      <label className="text-xs text-gray-500 mb-1 block">Options</label>
      <div className="flex flex-wrap gap-1 mb-2">
        {options.map((opt) => (
          <span key={opt} className="flex items-center gap-1 bg-blue-100 text-blue-700 text-xs px-2 py-0.5 rounded-full">
            {opt}
            <button type="button" onClick={() => remove(opt)} className="hover:text-red-600 font-bold leading-none">×</button>
          </span>
        ))}
        {options.length === 0 && <span className="text-xs text-gray-400">No options yet</span>}
      </div>
      <div className="flex gap-2">
        <input
          className="border rounded px-2 py-1 text-sm flex-1"
          placeholder="Type an option and press Add"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }}
        />
        <button type="button" onClick={add} className="px-3 py-1 bg-blue-600 text-white text-xs rounded hover:bg-blue-700">Add</button>
      </div>
    </div>
  );
}

// ── Condition editor ──────────────────────────────────────────────────────────
function ConditionEditor({
  field,
  allFields,
  onChange,
}: {
  field: Field;
  allFields: Field[];
  onChange: (cond: Condition | undefined) => void;
}) {
  const eligibleFields = allFields.filter(
    (f) => f.id !== field.id && f.order < field.order && f.label.trim()
  );
  const cond = field.condition;
  const enabled = !!cond;

  const toggle = () => {
    if (enabled) { onChange(undefined); return; }
    const first = eligibleFields[0];
    if (!first) return;
    onChange({ fieldId: first.id, operator: "equals", value: "" });
  };

  return (
    <div className="mt-2 col-span-3 border-t pt-2">
      <div className="flex items-center gap-2 mb-2">
        <input
          type="checkbox"
          id={`cond-${field.id}`}
          checked={enabled}
          onChange={toggle}
          disabled={eligibleFields.length === 0}
        />
        <label htmlFor={`cond-${field.id}`} className="text-xs text-gray-600 select-none">
          {eligibleFields.length === 0
            ? "Show conditionally (add a field above first)"
            : "Show this field only when…"}
        </label>
      </div>

      {enabled && cond && (
        <div className="flex flex-wrap gap-2 items-center">
          <select
            className="border rounded px-2 py-1 text-xs"
            value={cond.fieldId}
            onChange={(e) => onChange({ ...cond, fieldId: e.target.value })}
          >
            {eligibleFields.map((f) => (
              <option key={f.id} value={f.id}>{f.label || `Field ${f.order + 1}`}</option>
            ))}
          </select>

          <select
            className="border rounded px-2 py-1 text-xs"
            value={cond.operator}
            onChange={(e) => onChange({ ...cond, operator: e.target.value as Condition["operator"] })}
          >
            <option value="equals">equals</option>
            <option value="not_equals">does not equal</option>
            <option value="contains">contains</option>
          </select>

          {(() => {
            const src = allFields.find((f) => f.id === cond.fieldId);
            if (src && (src.type === "select" || src.type === "multi_select") && (src.options?.length ?? 0) > 0) {
              return (
                <select
                  className="border rounded px-2 py-1 text-xs"
                  value={cond.value}
                  onChange={(e) => onChange({ ...cond, value: e.target.value })}
                >
                  <option value="">— pick a value —</option>
                  {src.options!.map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              );
            }
            return (
              <input
                className="border rounded px-2 py-1 text-xs w-32"
                placeholder="value"
                value={cond.value}
                onChange={(e) => onChange({ ...cond, value: e.target.value })}
              />
            );
          })()}

          <span className="text-xs text-gray-400 italic">→ then show this field</span>
        </div>
      )}
    </div>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────
export default function EditFormPage() {
  const router = useRouter();
  const params = useParams();
  const formId = params.id as string;

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [fields, setFields] = useState<Field[]>([]);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get(`/admin/forms/${formId}/`)
      .then((r) => {
        const form = r.data;
        setTitle(form.title || "");
        setDescription(form.description || "");
        setStatus(form.status || "draft");
        const schema = form.schema || form.field_schema || {};
        setFields(
          (schema.fields || []).map((f: Field, idx: number) => ({
            ...f,
            id: f.id || crypto.randomUUID(),
            order: f.order ?? idx,
          }))
        );
      })
      .catch(() => setError("Failed to load form."))
      .finally(() => setLoading(false));
  }, [formId]);

  const addField = () => {
    if (fields.length >= 50) return;
    setFields((prev) => [
      ...prev,
      { id: crypto.randomUUID(), type: "text", label: "", required: false, order: prev.length },
    ]);
  };

  const updateField = (id: string, updates: Partial<Field>) => {
    setFields((prev) => prev.map((f) => (f.id === id ? { ...f, ...updates } : f)));
  };

  const removeField = (id: string) => {
    setFields((prev) => {
      const filtered = prev.filter((f) => f.id !== id);
      return filtered.map((f) =>
        f.condition?.fieldId === id ? { ...f, condition: undefined } : f
      );
    });
  };

  const save = async (andPublish = false) => {
    if (!title.trim()) { setError("Title is required."); return; }
    if (andPublish && fields.length === 0) { setError("Add at least one field before publishing."); return; }
    setError("");
    setSaving(true);
    try {
      await api.patch(`/admin/forms/${formId}/`, { title, description, schema: { fields } });
      if (andPublish && status !== "published") {
        await api.post(`/admin/forms/${formId}/publish/`);
      }
      router.push("/admin/forms");
    } catch {
      setError("Failed to save form.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-48">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
      </div>
    );
  }

  return (
    <div className="max-w-3xl">
      <div className="flex items-center gap-3 mb-6">
        <h2 className="text-2xl font-bold">Edit Form</h2>
        {status && (
          <span className={`px-2 py-1 rounded-full text-xs font-medium ${
            status === "published" ? "bg-green-100 text-green-700"
            : status === "draft" ? "bg-gray-100 text-gray-700"
            : "bg-yellow-100 text-yellow-700"
          }`}>{status}</span>
        )}
      </div>

      <div className="bg-white rounded-xl shadow p-6 space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">Form Title *</label>
          <input className="w-full border rounded-lg px-3 py-2" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Enter form title" />
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">Description</label>
          <textarea className="w-full border rounded-lg px-3 py-2" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
        </div>

        <div>
          <div className="flex justify-between items-center mb-3">
            <h3 className="font-medium">Fields ({fields.length}/50)</h3>
            <button onClick={addField} disabled={fields.length >= 50} className="text-sm bg-blue-50 text-blue-600 px-3 py-1 rounded-lg hover:bg-blue-100 disabled:opacity-50">
              + Add Field
            </button>
          </div>

          <div className="space-y-3">
            {fields.map((field, idx) => (
              <div key={field.id} className={`border rounded-lg p-4 ${field.condition ? "bg-purple-50 border-purple-200" : "bg-gray-50"}`}>
                {field.condition && (
                  <div className="text-xs text-purple-600 mb-2 font-medium">⚡ Conditional field</div>
                )}
                <div className="flex gap-3 items-start flex-wrap">
                  <span className="text-gray-400 text-sm mt-2">{idx + 1}.</span>
                  <div className="flex-1 grid grid-cols-3 gap-3 min-w-0">
                    <input
                      className="border rounded px-2 py-1 text-sm col-span-2"
                      placeholder="Field label"
                      value={field.label}
                      onChange={(e) => updateField(field.id, { label: e.target.value })}
                    />
                    <select
                      className="border rounded px-2 py-1 text-sm"
                      value={field.type}
                      onChange={(e) => updateField(field.id, { type: e.target.value })}
                    >
                      {FIELD_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                    </select>

                    {(field.type === "select" || field.type === "multi_select") && (
                      <OptionsEditor
                        options={field.options || []}
                        onChange={(opts) => updateField(field.id, { options: opts })}
                      />
                    )}

                    {idx > 0 && (
                      <ConditionEditor
                        field={field}
                        allFields={fields}
                        onChange={(cond) => updateField(field.id, { condition: cond })}
                      />
                    )}
                  </div>

                  <label className="flex items-center gap-1 text-sm mt-2 whitespace-nowrap">
                    <input type="checkbox" checked={field.required} onChange={(e) => updateField(field.id, { required: e.target.checked })} />
                    Required
                  </label>
                  <button onClick={() => removeField(field.id)} className="text-red-500 hover:text-red-700 mt-1">✕</button>
                </div>
              </div>
            ))}
            {fields.length === 0 && (
              <p className="text-gray-400 text-sm text-center py-4">No fields yet. Click &quot;Add Field&quot; to start.</p>
            )}
          </div>
        </div>

        {error && <p className="text-red-600 text-sm">{error}</p>}

        <div className="flex gap-3 pt-2">
          <button onClick={() => save(false)} disabled={saving} className="px-4 py-2 border rounded-lg text-sm hover:bg-gray-50 disabled:opacity-50">
            {saving ? "Saving…" : "Save Changes"}
          </button>
          {status !== "published" && (
            <button onClick={() => save(true)} disabled={saving} className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm hover:bg-green-700 disabled:opacity-50">
              Save & Publish
            </button>
          )}
          <button onClick={() => router.push("/admin/forms")} className="px-4 py-2 text-gray-500 text-sm hover:text-gray-700">Cancel</button>
        </div>
      </div>
    </div>
  );
}
