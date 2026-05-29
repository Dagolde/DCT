"use client";
import { useEffect, useState } from "react";
import api from "@/lib/api";

export default function AdminDashboard() {
  const [stats, setStats] = useState<Record<string, number> | null>(null);

  useEffect(() => {
    api.get("/admin/analytics/").then((r) => setStats(r.data));
  }, []);

  const cards = stats ? [
    { label: "Total Submissions", value: stats.total_submissions, color: "text-blue-600" },
    { label: "Accepted", value: stats.accepted, color: "text-green-600" },
    { label: "Rejected", value: stats.rejected, color: "text-red-600" },
    { label: "Pending Review", value: stats.pending, color: "text-yellow-600" },
    { label: "Total Agents", value: stats.total_agents, color: "text-purple-600" },
    { label: "Total Forms", value: stats.total_forms, color: "text-indigo-600" },
  ] : [];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Dashboard</h2>
      <div className="grid grid-cols-3 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="bg-white rounded-xl shadow p-6">
            <p className="text-sm text-gray-500">{c.label}</p>
            <p className={`text-3xl font-bold mt-1 ${c.color}`}>{c.value ?? "—"}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
