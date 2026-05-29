export type PermissionMap = Record<string, boolean>;

export interface AdminNavItem {
  href: string;
  label: string;
  permission?: string;
  orgAdminOnly?: boolean;
}

export const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  { href: "/admin", label: "Dashboard" },
  { href: "/admin/forms", label: "Forms", permission: "forms" },
  { href: "/admin/submissions", label: "Submissions", permission: "submissions" },
  { href: "/admin/agents", label: "Agents", permission: "agents" },
  { href: "/admin/users", label: "Admin Users", permission: "users", orgAdminOnly: true },
  { href: "/admin/roles", label: "Roles", permission: "roles", orgAdminOnly: true },
  { href: "/admin/analytics", label: "Analytics", permission: "analytics" },
  { href: "/admin/reports", label: "Reports", permission: "reports" },
  { href: "/admin/data", label: "Data Management", permission: "data_management" },
  { href: "/admin/issues", label: "Issue Reports", permission: "issues" },
  { href: "/admin/billing", label: "Billing", permission: "billing", orgAdminOnly: true },
  { href: "/admin/settings", label: "Settings", permission: "settings", orgAdminOnly: true },
];

export function filterAdminNav(
  items: AdminNavItem[],
  perms: PermissionMap | undefined,
  userType?: string,
): AdminNavItem[] {
  const isOrgAdmin = userType === "org_admin";
  return items.filter((item) => {
    if (item.orgAdminOnly && !isOrgAdmin) return false;
    if (!item.permission) return true;
    return Boolean(perms?.[item.permission]);
  });
}
