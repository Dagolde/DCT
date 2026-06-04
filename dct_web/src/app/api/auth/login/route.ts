import { NextRequest, NextResponse } from "next/server";

const API_BASE =
  process.env.INTERNAL_API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://localhost:8000/api";

export async function POST(req: NextRequest) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json(
      { error: { message: "Invalid request body." } },
      { status: 400 }
    );
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${API_BASE}/auth/login/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (err) {
    // Network error reaching Django — INTERNAL_API_URL misconfigured or backend down
    return NextResponse.json(
      { error: { message: `Cannot reach backend at ${API_BASE}. Details: ${String(err)}` } },
      { status: 502 }
    );
  }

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

  const isSecure = req.nextUrl.protocol === "https:";
  const shared = {
    path: "/",
    sameSite: "lax" as const,
    secure: isSecure,
    httpOnly: false, // must be false so js-cookie / middleware can read it
  };

  const response = NextResponse.json(data);
  response.cookies.set("access_token", data.access, { ...shared, maxAge: 60 * 15 });
  response.cookies.set("refresh_token", data.refresh, { ...shared, maxAge: 60 * 60 * 24 * 30 });
  response.cookies.set("user_type", data.user_type, { ...shared, maxAge: 60 * 60 * 24 * 30 });

  return response;
}
