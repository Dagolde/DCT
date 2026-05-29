import {
  LayoutDashboard,
  Building2,
  BarChart3,
  Users,
  UserCircle,
  CreditCard,
  Banknote,
  Receipt,
  ScrollText,
  Settings,
  KeyRound,
  ExternalLink,
  type LucideIcon,
} from "lucide-react";

export interface SuperAdminNavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  permission?: string;
  external?: boolean;
  superAdminOnly?: boolean;
}

export const SUPER_ADMIN_NAV: SuperAdminNavItem[] = [
  { href: "/super-admin", label: "Dashboard", icon: LayoutDashboard },
  { href: "/super-admin/organizations", label: "Organizations", icon: Building2, permission: "organizations" },
  { href: "/super-admin/users", label: "All Users", icon: UserCircle, permission: "platform_users" },
  { href: "/super-admin/sub-admins", label: "Sub-Admins", icon: Users, permission: "sub_admins" },
  { href: "/super-admin/roles", label: "Admin Roles", icon: KeyRound, permission: "sa_roles", superAdminOnly: true },
  { href: "/super-admin/billing", label: "Billing", icon: CreditCard, permission: "billing" },
  { href: "/super-admin/payments", label: "Payments", icon: Banknote, permission: "billing" },
  { href: "/super-admin/invoices", label: "Invoices", icon: Receipt, permission: "invoices" },
  { href: "/super-admin/audit", label: "Audit Logs", icon: ScrollText, permission: "audit" },
  { href: "/super-admin/settings", label: "System Settings", icon: Settings, permission: "settings" },
  { href: "/super-admin/analytics", label: "Analytics", icon: BarChart3, permission: "analytics" },
];

export type SuperAdminPermissionMap = Record<string, boolean>;

export function filterSuperAdminNav(
  items: SuperAdminNavItem[],
  perms: SuperAdminPermissionMap | undefined,
  userType?: string,
): SuperAdminNavItem[] {
  const isFullSuperAdmin = userType === "super_admin";
  return items.filter((item) => {
    if (item.superAdminOnly && !isFullSuperAdmin) return false;
    if (!item.permission) return true;
    if (isFullSuperAdmin) return true;
    return Boolean(perms?.[item.permission]);
  });
}

export const DJANGO_ADMIN_URL =
  (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api").replace(/\/api\/?$/, "") +
  "/django-admin/";

export const djangoAdminNavItem: SuperAdminNavItem = {
  href: DJANGO_ADMIN_URL,
  label: "Django Admin",
  icon: ExternalLink,
  external: true,
};
