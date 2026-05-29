import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

function isSuperAdmin(userType: string | undefined) {
  return userType === "super_admin" || userType === "sub_super_admin";
}

function isOrgUser(userType: string | undefined) {
  return userType === "org_admin" || userType === "org_user";
}

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const accessToken = request.cookies.get("access_token")?.value;
  const userType = request.cookies.get("user_type")?.value;

  const isLoginPage = pathname === "/login" || pathname === "/admin/login";

  // Already signed in — leave login pages
  if (isLoginPage && accessToken) {
    const dest = isSuperAdmin(userType) ? "/super-admin" : "/admin";
    return NextResponse.redirect(new URL(dest, request.url));
  }

  // Super-admin area
  if (pathname.startsWith("/super-admin")) {
    if (!accessToken) {
      return NextResponse.redirect(new URL("/login", request.url));
    }
    if (!isSuperAdmin(userType)) {
      const dest = isOrgUser(userType) ? "/admin" : "/access-denied";
      return NextResponse.redirect(new URL(dest, request.url));
    }
  }

  // Org admin dashboard (not the login screen)
  if (pathname.startsWith("/admin") && !isLoginPage) {
    if (!accessToken) {
      return NextResponse.redirect(new URL("/admin/login", request.url));
    }
    if (isSuperAdmin(userType)) {
      return NextResponse.redirect(new URL("/super-admin", request.url));
    }
    if (!isOrgUser(userType)) {
      return NextResponse.redirect(new URL("/access-denied", request.url));
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/login",
    "/admin",
    "/admin/:path*",
    "/super-admin",
    "/super-admin/:path*",
  ],
};
