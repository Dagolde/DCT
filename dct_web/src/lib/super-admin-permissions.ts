/** Must match dct_backend/apps/core/super_admin_catalog.py */
export const SUPER_ADMIN_PERMISSION_CATALOG: { key: string; label: string }[] = [
  { key: "organizations", label: "Organizations" },
  { key: "platform_users", label: "All users" },
  { key: "sub_admins", label: "Sub-admins" },
  { key: "billing", label: "Billing & plans" },
  { key: "invoices", label: "Invoices" },
  { key: "audit", label: "Audit logs" },
  { key: "settings", label: "System settings" },
  { key: "analytics", label: "Analytics" },
  { key: "sa_roles", label: "Super admin roles" },
];

export function buildPermissionMap(
  catalog: { key: string }[],
  existing?: Record<string, boolean>,
): Record<string, boolean> {
  const perms: Record<string, boolean> = {};
  catalog.forEach((c) => {
    perms[c.key] = Boolean(existing?.[c.key]);
  });
  return perms;
}
