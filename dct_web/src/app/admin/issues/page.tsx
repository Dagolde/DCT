"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

interface Issue { id: string; title: string; agent_name: string; priority: string; status: string; created_at: string; description: string; resolution_note: string; }

const TRANSITIONS: Record<string, string[]> = { open: ["in_progress", "resolved"], in_progress: ["resolved"], resolved: [] };

export default function IssuesPage() {
  const [issues, setIssues] = useState<Issue[]>([]);
  const [selected, setSelected] = useState<Issue | null>(null);
  const [newStatus, setNewStatus] = useState("");
  const [note, setNote] = useState("");
  const [filters, setFilters] = useState({ status: "" });

  const load = () => {
    const params = filters.status ? `?status=${filters.status}` : "";
    api.get(`/admin/agent-reports/${params}`).then((r) => setIssues(r.data.results || r.data));
  };
  useEffect(() => { load(); }, [filters]);

  const updateStatus = async () => {
    if (!selected || !newStatus) return;
    await api.patch(`/admin/agent-reports/${selected.id}/status/`, { status: newStatus, resolution_note: note });
    setSelected(null); setNewStatus(""); setNote(""); load();
  };

  const priorityBadge = (p: string) => {
    const c: Record<string, string> = { low: "bg-gray-100 text-gray-700", medium: "bg-yellow-100 text-yellow-700", high: "bg-red-100 text-red-700" };
    return <span className={`px-2 py-1 rounded-full text-xs ${c[p] || ""}`}>{p}</span>;
  };
  const statusBadge = (s: string) => {
    const c: Record<string, string> = { open: "bg-blue-100 text-blue-700", in_progress: "bg-yellow-100 text-yellow-700", resolved: "bg-green-100 text-green-700" };
    return <span className={`px-2 py-1 rounded-full text-xs ${c[s] || ""}`}>{s.replace("_", " ")}</span>;
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-2xl font-bold">Agent Issue Reports</h2>
        <select className="border rounded-lg px-3 py-2 text-sm" value={filters.status} onChange={(e) => setFilters({ status: e.target.value })}>
          <option value="">All statuses</option>
          {["open", "in_progress", "resolved"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
        </select>
      </div>
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>{["Title", "Agent", "Priority", "Status", "Created", "Actions"].map((h) => <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y">
            {issues.map((i) => (
              <tr key={i.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{i.title}</td>
                <td className="px-4 py-3 text-gray-500">{i.agent_name}</td>
                <td className="px-4 py-3">{priorityBadge(i.priority)}</td>
                <td className="px-4 py-3">{statusBadge(i.status)}</td>
                <td className="px-4 py-3 text-gray-500">{new Date(i.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-3">
                  <button onClick={() => { setSelected(i); setNewStatus(""); setNote(""); }} className="text-blue-600 hover:underline text-xs">Manage</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl p-6 w-[480px]">
            <h3 className="font-bold text-lg mb-2">{selected.title}</h3>
            <p className="text-sm text-gray-600 mb-4">{selected.description}</p>
            {selected.resolution_note && <p className="text-sm bg-green-50 text-green-700 rounded p-2 mb-4">Resolution: {selected.resolution_note}</p>}
            {TRANSITIONS[selected.status]?.length > 0 && (
              <div className="space-y-3">
                <select className="w-full border rounded-lg px-3 py-2 text-sm" value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
                  <option value="">Select new status</option>
                  {TRANSITIONS[selected.status].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
                </select>
                <textarea className="w-full border rounded-lg px-3 py-2 text-sm" rows={2} placeholder="Resolution note (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
              </div>
            )}
            <div className="flex gap-2 justify-end mt-4">
              <button onClick={() => setSelected(null)} className="px-4 py-2 border rounded-lg text-sm">Close</button>
              {newStatus && <button onClick={updateStatus} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm">Update Status</button>}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
