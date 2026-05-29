"use client";
import { useEffect, useState } from "react";
import { UserCircle } from "lucide-react";
import api from "@/lib/api";
import {
  PageHeader, Badge, statusVariant, TableWrap, Table, Th, Td,
  Select, SearchBar, EmptyState,
} from "@/components/super-admin/ui";

interface PlatformUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  user_type: string;
  is_active: boolean;
  organization_name: string | null;
  organization_slug: string | null;
  created_at: string;
}

export default function PlatformUsersPage() {
  const [users, setUsers] = useState<PlatformUser[]>([]);
  const [search, setSearch] = useState("");
  const [userType, setUserType] = useState("");

  const load = () => {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (userType) params.set("user_type", userType);
    api.get(`/super-admin/platform-users/?${params}`).then((r) => setUsers(r.data.results || r.data));
  };

  useEffect(() => { load(); }, [userType]);

  return (
    <div>
      <PageHeader
        title="All Users"
        description="Every user on the platform — org admins, agents, org users, and staff."
        action={
          <div className="flex gap-2">
            <SearchBar value={search} onChange={setSearch} placeholder="Search email…" />
            <button onClick={load} className="text-sm text-indigo-600 font-medium">Search</button>
            <Select value={userType} onChange={(e) => setUserType(e.target.value)} className="w-40">
              <option value="">All types</option>
              <option value="org_admin">Org admin</option>
              <option value="org_user">Org user</option>
              <option value="agent">Agent</option>
              <option value="sub_super_admin">Sub super admin</option>
            </Select>
          </div>
        }
      />
      <TableWrap>
        {users.length === 0 ? (
          <EmptyState icon={<UserCircle className="w-8 h-8" />} title="No users found" />
        ) : (
          <Table>
            <thead><tr>
              <Th>Name</Th><Th>Email</Th><Th>Type</Th><Th>Organization</Th><Th>Status</Th>
            </tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50/80">
                  <Td className="font-medium">{u.first_name} {u.last_name}</Td>
                  <Td className="text-slate-500">{u.email}</Td>
                  <Td><Badge>{u.user_type.replace(/_/g, " ")}</Badge></Td>
                  <Td className="text-slate-500">{u.organization_name || "—"}</Td>
                  <Td><Badge variant={u.is_active ? "active" : "inactive"}>{u.is_active ? "Active" : "Inactive"}</Badge></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableWrap>
    </div>
  );
}
