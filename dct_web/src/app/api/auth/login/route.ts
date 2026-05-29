import { NextRequest, NextResponse } from "next/server";

const API_BASE =
  process.env.INTERNAL_API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000/api";

export async function POST(req: NextRequest) {
  const body = await req.json();

  const upstream = await fetch(`${API_BASE}/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  const data = await upstream.json().catch(() => ({}));

  if (!upstream.ok) {
    return NextResponse.json(data, { status: upstream.status });
  }

  if (!data?.access || !data?.refresh || !data?.user_type) {
    return NextResponse.json(
      { error: { message: "Login succeeded but no token was returned." } },
      { status: 502 }
    );
  }

  const response = NextResponse.json(data);

  const shared = {
    path: "/",
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production" && req.nextUrl.protocol === "https:",
  };

  response.cookies.set("access_token", data.access, { ...shared, maxAge: 60 * 15 });
  response.cookies.set("refresh_token", data.refresh, { ...shared, maxAge: 60 * 60 * 24 * 30 });
  response.cookies.set("user_type", data.user_type, { ...shared, maxAge: 60 * 60 * 24 * 30 });

  return response;
}
