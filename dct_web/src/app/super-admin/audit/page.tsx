"use client";
import { useEffect, useState } from "react";
import { ScrollText } from "lucide-react";
import api from "@/lib/api";
import { PageHeader, Badge, TableWrap, Table, Th, Td, EmptyState } from "@/components/super-admin/ui";

interface Log {
  id: string;
  actor_email: string | null;
  organization_name: string | null;
  action: string;
  model_name: string;
  object_id: string;
  ip_address: string | null;
  created_at: string;
}

export default function AuditPage() {
  const [logs, setLogs] = useState<Log[]>([]);

  useEffect(() => {
    api.get("/super-admin/audit-logs/").then((r) => setLogs(r.data.results || r.data));
  }, []);

  return (
    <div>
      <PageHeader title="Audit Logs" description="Platform activity trail (create, update, login, export, etc.)." />
      <TableWrap>
        {logs.length === 0 ? (
          <EmptyState icon={<ScrollText className="w-8 h-8" />} title="No audit logs yet" />
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Time</Th><Th>Actor</Th><Th>Organization</Th><Th>Action</Th><Th>Model</Th><Th>IP</Th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id} className="hover:bg-slate-50/80">
                  <Td className="text-slate-500 text-xs whitespace-nowrap">
                    {new Date(l.created_at).toLocaleString()}
                  </Td>
                  <Td>{l.actor_email || "—"}</Td>
                  <Td className="text-slate-500">{l.organization_name || "—"}</Td>
                  <Td><Badge>{l.action}</Badge></Td>
                  <Td className="font-mono text-xs">{l.model_name}</Td>
                  <Td className="text-slate-400 text-xs">{l.ip_address || "—"}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableWrap>
    </div>
  );
}
