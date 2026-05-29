"use client";
import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  Building2,
  CheckCircle2,
  PauseCircle,
  Users,
  FileStack,
  TrendingUp,
} from "lucide-react";
import api from "@/lib/api";
import {
  PageHeader,
  StatCard,
  StatGrid,
  LoadingStats,
  Card,
} from "@/components/super-admin/ui";

const statMeta: Record<
  string,
  { label: string; color: "indigo" | "emerald" | "amber" | "sky" | "violet" | "rose"; icon: React.ReactNode }
> = {
  total_organizations: { label: "Total Organizations", color: "indigo", icon: <Building2 className="w-5 h-5" /> },
  active_organizations: { label: "Active Organizations", color: "emerald", icon: <CheckCircle2 className="w-5 h-5" /> },
  suspended_organizations: { label: "Suspended", color: "amber", icon: <PauseCircle className="w-5 h-5" /> },
  total_agents: { label: "Total Agents", color: "sky", icon: <Users className="w-5 h-5" /> },
  total_submissions: { label: "Total Submissions", color: "violet", icon: <FileStack className="w-5 h-5" /> },
  new_orgs_this_month: { label: "New Orgs This Month", color: "rose", icon: <TrendingUp className="w-5 h-5" /> },
};

export default function SuperAdminAnalyticsPage() {
  const [stats, setStats] = useState<Record<string, number> | null>(null);

  const load = () => api.get("/super-admin/analytics/").then((r) => setStats(r.data));
  useEffect(() => {
    load();
    const interval = setInterval(load, 60000);
    return () => clearInterval(interval);
  }, []);

  const chartData = stats
    ? [
        { name: "Active", value: stats.active_organizations ?? 0, fill: "#10b981" },
        { name: "Suspended", value: stats.suspended_organizations ?? 0, fill: "#f59e0b" },
        {
          name: "Other",
          value: Math.max(
            0,
            (stats.total_organizations ?? 0) -
              (stats.active_organizations ?? 0) -
              (stats.suspended_organizations ?? 0),
          ),
          fill: "#94a3b8",
        },
      ].filter((d) => d.value > 0)
    : [];

  return (
    <div className="space-y-8">
      <PageHeader
        title="Platform Analytics"
        description="Aggregated metrics and organization distribution across the platform."
      />

      {!stats ? (
        <LoadingStats />
      ) : (
        <>
          <StatGrid>
            {Object.entries(stats).map(([key, val]) => {
              const meta = statMeta[key] ?? {
                label: key.replace(/_/g, " "),
                color: "indigo" as const,
                icon: <Building2 className="w-5 h-5" />,
              };
              return (
                <StatCard
                  key={key}
                  label={meta.label}
                  value={val}
                  icon={meta.icon}
                  color={meta.color}
                />
              );
            })}
          </StatGrid>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h3 className="font-semibold text-slate-900 mb-6">Organization status</h3>
              {chartData.length > 0 ? (
                <ResponsiveContainer width="100%" height={280}>
                  <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: "12px",
                        border: "1px solid #e2e8f0",
                        boxShadow: "0 4px 6px -1px rgb(0 0 0 / 0.1)",
                      }}
                    />
                    <Bar dataKey="value" radius={[8, 8, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <p className="text-sm text-slate-500 py-12 text-center">No organization data yet.</p>
              )}
            </Card>

            <Card>
              <h3 className="font-semibold text-slate-900 mb-4">Activity summary</h3>
              <dl className="space-y-4">
                {[
                  ["Agents across platform", stats.total_agents],
                  ["Submissions collected", stats.total_submissions],
                  ["New organizations (30d)", stats.new_orgs_this_month],
                ].map(([label, val]) => (
                  <div key={String(label)} className="flex justify-between items-center py-3 border-b border-slate-100 last:border-0">
                    <dt className="text-sm text-slate-600">{label}</dt>
                    <dd className="text-lg font-bold text-slate-900 tabular-nums">
                      {Number(val).toLocaleString()}
                    </dd>
                  </div>
                ))}
              </dl>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
