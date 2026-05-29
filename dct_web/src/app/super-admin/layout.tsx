"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LogOut, Shield } from "lucide-react";
import { clearTokens } from "@/lib/auth";
import {
  SUPER_ADMIN_NAV,
  djangoAdminNavItem,
  filterSuperAdminNav,
  type SuperAdminPermissionMap,
} from "@/lib/super-admin-nav";
import api from "@/lib/api";

export default function SuperAdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [userLabel, setUserLabel] = useState("Super Admin");
  const [navItems, setNavItems] = useState(SUPER_ADMIN_NAV);

  useEffect(() => {
    api.get("/profile/").then((r) => {
      const name = r.data.full_name || r.data.email;
      if (name) setUserLabel(name);
      const perms = r.data.super_admin_permissions as SuperAdminPermissionMap | undefined;
      const userType = r.data.user_type as string | undefined;
      setNavItems(filterSuperAdminNav(SUPER_ADMIN_NAV, perms, userType));
    }).catch(() => setNavItems(SUPER_ADMIN_NAV));
  }, [pathname]);

  const allNav = [...navItems, djangoAdminNavItem];
  const currentNav = SUPER_ADMIN_NAV.find(
    (n) => pathname === n.href || (n.href !== "/super-admin" && pathname.startsWith(n.href)),
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="w-[260px] shrink-0 bg-slate-950 text-white flex flex-col border-r border-slate-800/80">
        <div className="p-6 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-indigo-600 shadow-lg shadow-indigo-600/30">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight">DCT Platform</h1>
              <p className="text-[11px] text-slate-400 uppercase tracking-wider">Super Admin</p>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
          {allNav.map((item) => {
            const active =
              !item.external &&
              (pathname === item.href ||
                (item.href !== "/super-admin" && pathname.startsWith(item.href)));
            const Icon = item.icon;
            const className = `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
              active
                ? "bg-indigo-600 text-white shadow-md shadow-indigo-900/40"
                : "text-slate-400 hover:text-white hover:bg-slate-800/80"
            }`;
            if (item.external) {
              return (
                <a key={item.href} href={item.href} target="_blank" rel="noopener noreferrer" className={className}>
                  <Icon className="w-[18px] h-[18px] shrink-0" />
                  {item.label}
                </a>
              );
            }
            return (
              <Link key={item.href} href={item.href} className={className}>
                <Icon className={`w-[18px] h-[18px] shrink-0 ${active ? "text-indigo-100" : ""}`} />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800">
          <div className="px-3 py-2 mb-2 rounded-xl bg-slate-900/80">
            <p className="text-xs text-slate-500">Signed in as</p>
            <p className="text-sm font-medium text-slate-200 truncate">{userLabel}</p>
          </div>
          <button
            onClick={() => { clearTokens(); router.push("/login"); }}
            className="w-full flex items-center gap-2 px-3 py-2.5 text-sm text-slate-400 hover:text-white hover:bg-slate-800 rounded-xl transition-colors"
          >
            <LogOut className="w-4 h-4" />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-10 bg-slate-50/90 backdrop-blur-md border-b border-slate-200/80 px-8 py-4">
          <p className="text-xs font-medium text-indigo-600 uppercase tracking-wider">Super Admin</p>
          <h2 className="text-lg font-semibold text-slate-900 mt-0.5">{currentNav?.label ?? "Dashboard"}</h2>
        </header>
        <main className="flex-1 p-8 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
