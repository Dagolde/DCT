"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

interface Agent { id: string; first_name: string; last_name: string; username: string; is_active: boolean; created_at: string; }

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ first_name: "", last_name: "", username: "", email: "", password: "" });
  const [error, setError] = useState("");

  const load = () => api.get("/admin/agents/").then((r) => setAgents(r.data.results || r.data));
  useEffect(() => { load(); }, []);

  const suspend = async (id: string) => { await api.post(`/admin/agents/${id}/suspend/`); load(); };
  const reactivate = async (id: string) => { await api.post(`/admin/agents/${id}/reactivate/`); load(); };

  const create = async (e: React.FormEvent) => {
    e.preventDefault(); setError("");
    try {
      await api.post("/admin/agents/", { ...form, user_type: "agent" });
      setShowCreate(false); setForm({ first_name: "", last_name: "", username: "", email: "", password: "" }); load();
    } catch { setError("Failed to create agent."); }
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Agents</h2>
        <button onClick={() => setShowCreate(true)} className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm hover:bg-blue-700">+ Add Agent</button>
      </div>
      <div className="bg-white rounded-xl shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b">
            <tr>{["Name", "Username", "Status", "Created", "Actions"].map((h) => <th key={h} className="px-4 py-3 text-left font-medium text-gray-600">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y">
            {agents.map((a) => (
              <tr key={a.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{a.first_name} {a.last_name}</td>
                <td className="px-4 py-3 text-gray-500">{a.username}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded-full text-xs ${a.is_active ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"}`}>{a.is_active ? "Active" : "Suspended"}</span>
                </td>
                <td className="px-4 py-3 text-gray-500">{new Date(a.created_at).toLocaleDateString()}</td>
                <td className="px-4 py-3">
                  {a.is_active ? <button onClick={() => suspend(a.id)} className="text-yellow-600 hover:underline text-xs">Suspend</button>
                    : <button onClick={() => reactivate(a.id)} className="text-green-600 hover:underline text-xs">Reactivate</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showCreate && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl p-6 w-96">
            <h3 className="font-bold text-lg mb-4">Create Agent</h3>
            <form onSubmit={create} className="space-y-3">
              <input required placeholder="First name" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
              <input required placeholder="Last name" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
              <input required placeholder="Username (3–50 chars)" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
              <input required type="email" placeholder="Email" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              <input required type="password" placeholder="Password (min 8 chars)" className="w-full border rounded-lg px-3 py-2 text-sm" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              {error && <p className="text-red-600 text-xs">{error}</p>}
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
