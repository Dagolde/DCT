"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

interface SchemaField {
  id: string;
  label: string;
  type: string;
  required?: boolean;
  options?: string[];
  condition?: {
    fieldId: string;
    operator: string;
    value: string;
  };
}

interface Submission {
  id: string;
  form: string;          // form UUID from API
  form_id?: string;      // alias
  form_title: string;
  agent_name: string;
  status: string;
  submitted_at: string;
  data?: Record<string, unknown>;
  schemaFields?: SchemaField[]; // ordered fields from form schema
}

export default function SubmissionsPage() {
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [filters, setFilters] = useState({ status: "all", date_from: "", date_to: "" });
  const [rejectModal, setRejectModal] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [viewModal, setViewModal] = useState<Submission | null>(null);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);

  const load = () => {
    const params = new URLSearchParams({ page: String(page) });
    if (filters.status !== "all") params.set("status", filters.status);
    if (filters.date_from) params.set("date_from", filters.date_from);
    if (filters.date_to) params.set("date_to", filters.date_to);
    api.get(`/admin/submissions/?${params}`).then((r) => {
      setSubmissions(r.data.results || r.data);
      setCount(r.data.count || 0);
    });
  };

  useEffect(() => { load(); }, [filters, page]);

  const accept = async (id: string) => { await api.post(`/admin/submissions/${id}/accept/`); load(); };
  const reject = async () => {
    if (!rejectModal || !rejectReason.trim()) return;
    await api.post(`/admin/submissions/${rejectModal}/reject/`, { comment: rejectReason });
    setRejectModal(null); setRejectReason(""); load();
  };

  /** Open view modal — fetch submission data + full form schema */
  const openView = async (sub: Submission) => {
    if (sub.data && sub.schemaFields) { setViewModal(sub); return; }
    try {
      const formId = sub.form || sub.form_id;
      const [subRes, formRes] = await Promise.all([
        api.get(`/admin/submissions/${sub.id}/`),
        formId ? api.get(`/admin/forms/${formId}/`).catch(() => null) : Promise.resolve(null),
      ]);

      const schema = formRes?.data?.schema || formRes?.data?.field_schema || {};
      const schemaFields: SchemaField[] = schema.fields || [];

      const full: Submission = {
        ...sub,
        data: subRes.data.data || subRes.data,
        schemaFields,
      };
      setSubmissions((prev) => prev.map((s) => (s.id === sub.id ? full : s)));
      setViewModal(full);
    } catch {
      setViewModal(sub);
    }
  };

  const statusBadge = (s: string) => {
    const c: Record<string, string> = {
      synced: "bg-blue-100 text-blue-700",
      accepted: "bg-green-100 text-green-700",
      rejected: "bg-red-100 text-red-700",
      draft: "bg-gray-100 text-gray-700",
      pending: "bg-yellow-100 text-yellow-700",
    };
    return <span className={`px-2 py-1 rounded-full text-xs font-medium ${c[s] || "bg-gray-100 text-gray-600"}`}>{s}</span>;
  };

  const renderValue = (val: unknown, type?: string): React.ReactNode => {
    if (val === null || val === undefined || val === "") return <span className="text-gray-400 italic">—</span>;
    // Base64 image
    if (typeof val === "string" && val.length > 200 && /^[A-Za-z0-9+/=]+$/.test(val.slice(0, 30))) {
      return <img src={`data:image/jpeg;base64,${val}`} alt="photo" className="max-h-48 rounded object-contain mt-1" />;
    }
    // GPS / location object
    if (typeof val === "object" && !Array.isArray(val)) {
      const loc = val as Record<string, unknown>;
      const lat = loc.latitude ?? loc.lat;
      const lon = loc.longitude ?? loc.lon;
      if (lat !== undefined && lon !== undefined) {
        return (
          <span className="text-sm text-gray-800">
            📍 {Number(lat).toFixed(6)}, {Number(lon).toFixed(6)}
          </span>
        );
      }
      return <span className="text-sm text-gray-800 whitespace-pre-wrap">{JSON.stringify(val, null, 2)}</span>;
    }
    // Array (multi_select)
    if (Array.isArray(val)) {
      return (
        <div className="flex flex-wrap gap-1 mt-1">
          {(val as string[]).map((v, i) => (
            <span key={i} className="bg-blue-100 text-blue-700 text-xs px-2 py-0.5 rounded-full">{v}</span>
          ))}
        </div>
      );
    }
    return <span className="text-sm text-gray-800">{String(val)}</span>;
  };

  /**
   * Build an ordered list of { field, answer } pairs for the modal.
   * Conditional fields are inserted immediately after the field they depend on.
   * Fields with no answer are still shown (with "—") so the admin sees the full form.
   */
  const buildOrderedEntries = (
    data: Record<string, unknown>,
    schemaFields: SchemaField[]
  ): Array<{ field: SchemaField; value: unknown; isConditional: boolean }> => {
    if (!schemaFields.length) {
      // No schema — fall back to raw data order
      return Object.entries(data).map(([key, value]) => ({
        field: { id: key, label: key.replace(/_/g, " "), type: "text" },
        value,
        isConditional: false,
      }));
    }

    // Separate top-level fields from conditional ones
    const topLevel = schemaFields.filter((f) => !f.condition);
    const conditional = schemaFields.filter((f) => !!f.condition);

    const result: Array<{ field: SchemaField; value: unknown; isConditional: boolean }> = [];

    for (const f of topLevel) {
      result.push({ field: f, value: data[f.id], isConditional: false });
      // Append any conditional fields that depend on this field, in schema order
      const dependents = conditional.filter((c) => c.condition?.fieldId === f.id);
      for (const dep of dependents) {
        // Only show if the condition was actually met (answer exists in data)
        if (dep.id in data) {
          result.push({ field: dep, value: data[dep.id], isConditional: true });
        }
      }
    }

    // Any remaining data keys not in schema (e.g. legacy fields)
    const schemaIds = new Set(schemaFields.map((f) => f.id));
    for (const [key, value] of Object.entries(data)) {
      if (!schemaIds.has(key)) {
        result.push({
          field: { id: key, label: key.replace(/_/g, " "), type: "text" },
          value,
          isConditional: false,
        });
      }
    }

    return result;
  };

  return (
    <div>
      <h2 className="text-2xl font-bold mb-4">Submissions</h2>

      {/* Filters */}
      <div className="flex gap-3 mb-4 flex-wrap">
        <select className="border rounded-lg px-3 py-2 text-sm" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
          {["all", "synced", "accepted", "rejected", "pending"].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <input type="date" className="border rounded-lg px-3 py-2 text-sm" value={filters.date_from} onChange={(e) => setFilters({ ...filters, date_from: e.target.value })} />
        <input type="date" className="border rounded-lg px-3 py-2 text-sm" value={filters.date_to} onChange={(e) => setFilters({ ...filters, date_to: e.target.value })} />
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>
              {["Form", "Agent", "Status", "Submitted", "Actions"].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">
            {submissions.map((s) => (
              <tr key={s.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{s.form_title}</td>
                <td className="px-4 py-3 text-gray-500">{s.agent_name}</td>
                <td className="px-4 py-3">{statusBadge(s.status)}</td>
                <td className="px-4 py-3 text-gray-500">{new Date(s.submitted_at).toLocaleString()}</td>
                <td className="px-4 py-3 space-x-2">
                  <button onClick={() => openView(s)} className="text-blue-600 hover:underline text-xs">View</button>
                  {(s.status === "synced" || s.status === "pending") && (
                    <>
                      <button onClick={() => accept(s.id)} className="text-green-600 hover:underline text-xs">Accept</button>
                      <button onClick={() => setRejectModal(s.id)} className="text-red-600 hover:underline text-xs">Reject</button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {submissions.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">No submissions found.</td></tr>
            )}
          </tbody>
        </table>
        <div className="px-4 py-3 border-t flex justify-between items-center text-sm text-gray-500">
          <span>{count} total</span>
          <div className="flex gap-2">
            <button onClick={() => setPage(Math.max(1, page - 1))} disabled={page === 1} className="px-3 py-1 border rounded disabled:opacity-50">Prev</button>
            <span>Page {page}</span>
            <button onClick={() => setPage(page + 1)} disabled={submissions.length < 50} className="px-3 py-1 border rounded disabled:opacity-50">Next</button>
          </div>
        </div>
      </div>

      {/* ── View Submission Modal ─────────────────────────────────────────── */}
      {viewModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-xl w-full max-w-lg max-h-[85vh] flex flex-col">
            <div className="flex justify-between items-start p-6 border-b">
              <div>
                <h3 className="font-bold text-lg">{viewModal.form_title}</h3>
                <p className="text-sm text-gray-500 mt-0.5">
                  {viewModal.agent_name} · {new Date(viewModal.submitted_at).toLocaleString()} · {statusBadge(viewModal.status)}
                </p>
              </div>
              <button onClick={() => setViewModal(null)} className="text-gray-400 hover:text-gray-600 text-xl leading-none">×</button>
            </div>

            <div className="overflow-y-auto p-6 space-y-2 flex-1">
              {viewModal.data && Object.keys(viewModal.data).length > 0 ? (
                buildOrderedEntries(viewModal.data, viewModal.schemaFields || []).map(({ field, value, isConditional }) => (
                  <div
                    key={field.id}
                    className={`border rounded-lg p-3 ${isConditional ? "ml-4 border-l-4 border-l-purple-300 bg-purple-50" : "bg-white"}`}
                  >
                    <div className="flex items-center gap-2 mb-1">
                      {isConditional && (
                        <span className="text-purple-500 text-xs font-medium">↳ conditional</span>
                      )}
                      <p className="text-xs font-semibold text-gray-700">{field.label}</p>
                      {field.required && <span className="text-red-400 text-xs">*</span>}
                    </div>
                    {renderValue(value, field.type)}
                  </div>
                ))
              ) : (
                <p className="text-gray-400 text-sm text-center py-4">No data available.</p>
              )}
            </div>

            <div className="p-4 border-t flex justify-end gap-2">
              {(viewModal.status === "synced" || viewModal.status === "pending") && (
                <>
                  <button
                    onClick={async () => { await accept(viewModal.id); setViewModal(null); }}
                    className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm hover:bg-green-700"
                  >
                    Accept
                  </button>
                  <button
                    onClick={() => { setRejectModal(viewModal.id); setViewModal(null); }}
                    className="px-4 py-2 bg-red-600 text-white rounded-lg text-sm hover:bg-red-700"
                  >
                    Reject
                  </button>
                </>
              )}
              <button onClick={() => setViewModal(null)} className="px-4 py-2 border rounded-lg text-sm">Close</button>
            </div>
          </div>
        </div>
      )}

      {/* ── Reject Modal ─────────────────────────────────────────────────── */}
      {rejectModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl p-6 w-96">
            <h3 className="font-bold text-lg mb-3">Reject Submission</h3>
            <textarea
              className="w-full border rounded-lg px-3 py-2 mb-1"
              rows={3}
              placeholder="Rejection reason (1–500 chars)"
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              maxLength={500}
            />
            <p className="text-xs text-gray-400 mb-4">{rejectReason.length}/500</p>
            <div className="flex gap-2 justify-end">
              <button onClick={() => { setRejectModal(null); setRejectReason(""); }} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button onClick={reject} disabled={!rejectReason.trim()} className="px-4 py-2 bg-red-600 text-white rounded-lg text-sm disabled:opacity-50">Reject</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
