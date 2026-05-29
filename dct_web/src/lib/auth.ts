import Cookies from "js-cookie";
import { jwtDecode } from "jwt-decode";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  user_type: "super_admin" | "sub_super_admin" | "org_admin" | "org_user" | "agent";
  org_slug: string | null;
}

export function getAuthUser(): AuthUser | null {
  const token = Cookies.get("access_token");
  if (!token) return null;
  try {
    const d = jwtDecode<Record<string, unknown>>(token);
    return {
      id: d.user_id as string,
      email: d.email as string,
      full_name: d.full_name as string,
      user_type: d.user_type as AuthUser["user_type"],
      org_slug: (d.org_slug as string) || null,
    };
  } catch {
    return null;
  }
}

const COOKIE_OPTS = { path: "/", sameSite: "lax" as const };

export function setTokens(access: string, refresh: string, userType: string) {
  Cookies.set("access_token", access, { ...COOKIE_OPTS, expires: 1 / 96 });
  Cookies.set("refresh_token", refresh, { ...COOKIE_OPTS, expires: 30 });
  Cookies.set("user_type", userType, { ...COOKIE_OPTS, expires: 30 });
}

/** Full page navigation so middleware sees cookies on the next request. */
export function redirectAfterLogin(userType: string) {
  const dest = getDashboardRoute(userType);
  window.location.assign(dest);
}

export function clearTokens() {
  ["access_token", "refresh_token", "user_type"].forEach((k) => Cookies.remove(k));
}

export function getDashboardRoute(userType: string): string {
  if (userType === "super_admin" || userType === "sub_super_admin") return "/super-admin";
  if (userType === "org_admin" || userType === "org_user") return "/admin";
  return "/login";
}
