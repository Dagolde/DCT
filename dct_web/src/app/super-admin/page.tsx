"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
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

interface Stats {
  total_organizations: number;
  active_organizations: number;
  suspended_organizations: number;
  total_agents: number;
  total_submissions: number;
  new_orgs_this_month: number;
}

export default function SuperAdminDashboard() {
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    const load = () => api.get("/super-admin/analytics/").then((r) => setStats(r.data));
    load();
    const interval = setInterval(load, 60000);
    return () => clearInterval(interval);
  }, []);

  if (!stats) {
    return (
      <div>
        <PageHeader
          title="Platform Overview"
          description="Real-time metrics across all organizations on DCT."
        />
        <LoadingStats />
      </div>
    );
  }

  const activeRate =
    stats.total_organizations > 0
      ? Math.round((stats.active_organizations / stats.total_organizations) * 100)
      : 0;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Platform Overview"
        description="Real-time metrics across all organizations on DCT."
      />

      <StatGrid>
        <StatCard
          label="Total Organizations"
          value={stats.total_organizations}
          icon={<Building2 className="w-5 h-5" />}
          color="indigo"
        />
        <StatCard
          label="Active Organizations"
          value={stats.active_organizations}
          icon={<CheckCircle2 className="w-5 h-5" />}
          color="emerald"
          sub={`${activeRate}% of total`}
        />
        <StatCard
          label="Suspended"
          value={stats.suspended_organizations}
          icon={<PauseCircle className="w-5 h-5" />}
          color="amber"
        />
        <StatCard
          label="Total Agents"
          value={stats.total_agents}
          icon={<Users className="w-5 h-5" />}
          color="sky"
        />
        <StatCard
          label="Total Submissions"
          value={stats.total_submissions}
          icon={<FileStack className="w-5 h-5" />}
          color="violet"
        />
        <StatCard
          label="New Orgs This Month"
          value={stats.new_orgs_this_month}
          icon={<TrendingUp className="w-5 h-5" />}
          color="rose"
        />
      </StatGrid>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <h3 className="font-semibold text-slate-900 mb-4">Organization health</h3>
          <div className="space-y-4">
            <HealthBar
              label="Active"
              value={stats.active_organizations}
              total={stats.total_organizations}
              color="bg-emerald-500"
            />
            <HealthBar
              label="Suspended"
              value={stats.suspended_organizations}
              total={stats.total_organizations}
              color="bg-amber-500"
            />
          </div>
        </Card>
        <Card className="bg-gradient-to-br from-indigo-600 to-violet-700 text-white border-0 shadow-lg shadow-indigo-500/25">
          <h3 className="font-semibold mb-2">Quick actions</h3>
          <p className="text-sm text-indigo-100 mb-6">
            Manage tenants, billing plans, and platform access from the sidebar.
          </p>
          <div className="flex flex-wrap gap-2">
            <QuickLink href="/super-admin/organizations" label="Organizations" />
            <QuickLink href="/super-admin/billing" label="Billing" />
            <QuickLink href="/super-admin/sub-admins" label="Sub-Admins" />
          </div>
        </Card>
      </div>
    </div>
  );
}

function HealthBar({
  label,
  value,
  total,
  color,
}: {
  label: string;
  value: number;
  total: number;
  color: string;
}) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0;
  return (
    <div>
      <div className="flex justify-between text-sm mb-1.5">
        <span className="text-slate-600">{label}</span>
        <span className="font-medium text-slate-900">
          {value} <span className="text-slate-400 font-normal">({pct}%)</span>
        </span>
      </div>
      <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
        <div className={`h-full rounded-full ${color} transition-all duration-500`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function QuickLink({ href, label }: { href: string; label: string }) {
  return (
    <Link
      href={href}
      className="inline-flex px-3 py-1.5 rounded-lg bg-white/15 hover:bg-white/25 text-sm font-medium transition-colors"
    >
      {label}
    </Link>
  );
}
