"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

interface Submission {
  id: string;
  form_id: string;
  form_title: string;
  agent_name: string;
  status: string;
  submitted_at: string;
  data?: Record<string, unknown>;
  fieldLabels?: Record<string, string>; // fieldId → human label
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

  /** Open view modal — fetch full submission data + form schema for field labels */
  const openView = async (sub: Submission) => {
    // If already fully loaded, just open
    if (sub.data && sub.fieldLabels) { setViewModal(sub); return; }
    try {
      // Fetch submission detail and form schema in parallel
      const subReq = api.get(`/admin/submissions/${sub.id}/`);
      const formId = sub.form_id || (sub as unknown as Record<string, unknown>).form as string;
      const formReq = formId
        ? api.get(`/admin/forms/${formId}/`).catch(() => null)
        : Promise.resolve(null);

      const [subRes, formRes] = await Promise.all([subReq, formReq]);

      // Build fieldId → label map from form schema
      const fieldLabels: Record<string, string> = {};
      if (formRes?.data) {
        const schema = formRes.data.schema || formRes.data.field_schema || {};
        const fields: Array<{ id: string; label: string }> = schema.fields || [];
        for (const f of fields) {
          if (f.id && f.label) fieldLabels[f.id] = f.label;
        }
      }

      const full: Submission = {
        ...sub,
        form_id: formId || sub.form_id,
        data: subRes.data.data || subRes.data,
        fieldLabels,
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

  /** Render a single field value nicely */
  const renderValue = (val: unknown): string => {
    if (val === null || val === undefined) return "—";
    if (typeof val === "object") return JSON.stringify(val, null, 2);
    return String(val);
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
                  {/* View data — always available */}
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
          <div className="bg-white rounded-xl w-full max-w-lg max-h-[80vh] flex flex-col">
            <div className="flex justify-between items-start p-6 border-b">
              <div>
                <h3 className="font-bold text-lg">{viewModal.form_title}</h3>
                <p className="text-sm text-gray-500 mt-0.5">
                  {viewModal.agent_name} · {new Date(viewModal.submitted_at).toLocaleString()} · {statusBadge(viewModal.status)}
                </p>
              </div>
              <button onClick={() => setViewModal(null)} className="text-gray-400 hover:text-gray-600 text-xl leading-none">×</button>
            </div>
            <div className="overflow-y-auto p-6 space-y-3 flex-1">
              {viewModal.data && typeof viewModal.data === "object" && Object.keys(viewModal.data).length > 0 ? (
                Object.entries(viewModal.data).map(([key, val]) => {
                  // Resolve human-readable label: use fieldLabels map, fall back to key
                  const label = viewModal.fieldLabels?.[key]
                    || key.replace(/_/g, " ");
                  const isUuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(key);
                  return (
                    <div key={key} className="border rounded-lg p-3">
                      <p className="text-xs font-semibold text-gray-700 mb-1">
                        {isUuid && !viewModal.fieldLabels?.[key]
                          ? <span className="text-gray-400 italic">Unknown field</span>
                          : label}
                      </p>
                      {/* Image field — base64 */}
                      {typeof val === "string" && val.length > 100 && /^[A-Za-z0-9+/=]+$/.test(val.slice(0, 20)) ? (
                        <img src={`data:image/jpeg;base64,${val}`} alt={label} className="max-h-48 rounded object-contain" />
                      ) : (
                        <p className="text-sm text-gray-800 whitespace-pre-wrap break-words">{renderValue(val)}</p>
                      )}
                    </div>
                  );
                })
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
