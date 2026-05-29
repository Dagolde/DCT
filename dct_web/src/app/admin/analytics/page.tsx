"use client";
import { useEffect, useState, useCallback } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import api from "@/lib/api";
import { useWebSocket } from "@/hooks/useWebSocket";

interface Summary { total_submissions: number; accepted: number; rejected: number; pending: number; total_agents: number; total_forms: number; }

export default function AnalyticsPage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [timeSeries, setTimeSeries] = useState<{ period: string; count: number }[]>([]);
  const [granularity, setGranularity] = useState("daily");

  const loadSummary = useCallback(() => {
    api.get("/admin/analytics/").then((r) => setSummary(r.data));
  }, []);

  const loadTimeSeries = useCallback(() => {
    api.get(`/admin/analytics/time-series/?granularity=${granularity}`).then((r) => setTimeSeries(r.data));
  }, [granularity]);

  useEffect(() => { loadSummary(); loadTimeSeries(); }, [loadSummary, loadTimeSeries]);

  // Live updates via WebSocket
  const wsUrl = `${process.env.NEXT_PUBLIC_WS_URL}/ws/admin/analytics/`;
  useWebSocket(wsUrl, useCallback(() => { loadSummary(); }, [loadSummary]));

  const cards = summary ? [
    { label: "Total", value: summary.total_submissions, color: "text-blue-600" },
    { label: "Accepted", value: summary.accepted, color: "text-green-600" },
    { label: "Rejected", value: summary.rejected, color: "text-red-600" },
    { label: "Pending", value: summary.pending, color: "text-yellow-600" },
    { label: "Agents", value: summary.total_agents, color: "text-purple-600" },
    { label: "Forms", value: summary.total_forms, color: "text-indigo-600" },
  ] : [];

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Live Analytics</h2>
      <div className="grid grid-cols-3 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="bg-white rounded-xl shadow p-6">
            <p className="text-sm text-gray-500">{c.label}</p>
            <p className={`text-3xl font-bold mt-1 ${c.color}`}>{c.value ?? "—"}</p>
          </div>
        ))}
      </div>
      <div className="bg-white rounded-xl shadow p-6">
        <div className="flex justify-between items-center mb-4">
          <h3 className="font-semibold">Submission Volume</h3>
          <select className="border rounded-lg px-3 py-1 text-sm" value={granularity} onChange={(e) => setGranularity(e.target.value)}>
            {["daily", "weekly", "monthly"].map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        </div>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={timeSeries}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} />
            <Tooltip />
            <Line type="monotone" dataKey="count" stroke="#3b82f6" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
