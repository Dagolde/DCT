"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { clearTokens } from "@/lib/auth";
import { ADMIN_NAV_ITEMS, filterAdminNav, type PermissionMap } from "@/lib/access";
import api from "@/lib/api";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [navItems, setNavItems] = useState(ADMIN_NAV_ITEMS);

  useEffect(() => {
    if (pathname === "/admin/login") return;
    api.get("/profile/")
      .then((r) => {
        const perms = (r.data.effective_permissions || {}) as PermissionMap;
        const userType = r.data.user_type as string | undefined;
        setNavItems(filterAdminNav(ADMIN_NAV_ITEMS, perms, userType));
      })
      .catch(() => setNavItems(ADMIN_NAV_ITEMS));
  }, [pathname]);

  if (pathname === "/admin/login") {
    return <>{children}</>;
  }

  return (
    <div className="flex min-h-screen bg-gray-50">
      <aside className="w-64 bg-white border-r flex flex-col">
        <div className="p-6 border-b">
          <h1 className="text-xl font-bold text-blue-600">DCT Admin</h1>
        </div>
        <nav className="flex-1 p-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <Link key={item.href} href={item.href}
              className={`block px-4 py-2 rounded-lg text-sm transition-colors ${
                pathname === item.href || pathname.startsWith(item.href + "/")
                  ? "bg-blue-50 text-blue-700 font-medium"
                  : "text-gray-600 hover:bg-gray-100"
              }`}>
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="p-4 border-t">
          <button onClick={() => { clearTokens(); router.push("/admin/login"); }}
            className="w-full text-left px-4 py-2 text-sm text-gray-500 hover:text-gray-900 hover:bg-gray-100 rounded-lg">
            Logout
          </button>
        </div>
      </aside>
      <main className="flex-1 p-8 overflow-auto">{children}</main>
    </div>
  );
}
