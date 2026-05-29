"use client";
import { useState } from "react";
import { redirectAfterLogin, setTokens } from "@/lib/auth";

export default function LoginPage() {
  const [form, setForm] = useState({ email: "", password: "", org_slug: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showOrgSlug, setShowOrgSlug] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const payload: Record<string, string> = {
        email: form.email.trim().toLowerCase(),
        password: form.password,
      };
      if (form.org_slug.trim()) {
        payload.org_slug = form.org_slug.trim().toLowerCase();
      }
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data?.error?.message || "Login failed. Please try again.");
        return;
      }
      setTokens(data.access, data.refresh, data.user_type);
      redirectAfterLogin(data.user_type);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })
        ?.response?.data?.error?.message || "Login failed. Please try again.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-100">
      <div className="bg-white rounded-2xl shadow-lg p-8 w-full max-w-md">
        <h1 className="text-2xl font-bold text-center mb-2">DCT</h1>
        <p className="text-center text-gray-500 mb-6">Data Collection Tool</p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Email</label>
            <input
              type="email" required
              className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Password</label>
            <input
              type="password" required
              className="w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
            />
          </div>
          <div>
            <button
              type="button"
              className="text-sm text-blue-600 underline"
              onClick={() => setShowOrgSlug(!showOrgSlug)}
            >
              {showOrgSlug ? "Hide" : "Enter organization slug (for org users)"}
            </button>
            {showOrgSlug && (
              <input
                type="text" placeholder="your-org-slug"
                className="mt-2 w-full border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
                value={form.org_slug}
                onChange={(e) => setForm({ ...form, org_slug: e.target.value })}
              />
            )}
          </div>
          {error && <p className="text-red-600 text-sm">{error}</p>}
          <button
            type="submit" disabled={loading}
            className="w-full bg-blue-600 text-white rounded-lg py-2 font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>
      </div>
    </div>
  );
}
