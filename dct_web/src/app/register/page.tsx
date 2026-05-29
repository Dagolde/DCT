"use client";

import Link from "next/link";
import { useState } from "react";
import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export default function RegisterPage() {
  const [form, setForm] = useState({
    name: "",
    slug: "",
    email: "",
    password: "",
    phone: "",
  });
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  const update = (key: keyof typeof form, value: string) => {
    setForm((f) => {
      const next = { ...f, [key]: value };
      if (key === "name" && !f.slug) {
        next.slug = value
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/^-|-$/g, "")
          .slice(0, 63);
      }
      return next;
    });
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);
    try {
      const { data } = await axios.post(`${API_BASE}/auth/register/`, form);
      setSuccess(data.detail || "Registration successful. Check your email to verify your account.");
    } catch (err: unknown) {
      const res = err as { response?: { data?: { error?: { message?: string; fields?: Record<string, string[]> } } } };
      const fields = res?.response?.data?.error?.fields;
      if (fields) {
        const msgs = Object.entries(fields)
          .map(([k, v]) => `${k}: ${v.join(", ")}`)
          .join("; ");
        setError(msgs);
      } else {
        setError(res?.response?.data?.error?.message || "Registration failed. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-white flex flex-col">
      <header className="border-b border-white/10 px-6 py-4">
        <Link href="/" className="font-bold text-lg">
          ← Back to DCT
        </Link>
      </header>
      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="w-full max-w-md">
          <h1 className="text-2xl font-bold">Create your organization</h1>
          <p className="mt-2 text-sm text-slate-400">
            You will be the organization admin. After email verification, sign in at org login with your slug.
          </p>
          {success ? (
            <div className="mt-8 p-4 rounded-xl bg-emerald-500/20 border border-emerald-500/30 text-emerald-200 text-sm">
              {success}
              <Link href="/admin/login" className="block mt-4 text-white font-medium underline">
                Go to organization sign in
              </Link>
            </div>
          ) : (
            <form onSubmit={submit} className="mt-8 space-y-4">
              {error && (
                <div className="p-3 rounded-lg bg-rose-500/20 border border-rose-500/30 text-rose-200 text-sm">
                  {error}
                </div>
              )}
              <label className="block text-sm">
                <span className="text-slate-400">Organization name</span>
                <input
                  required
                  className="mt-1 w-full rounded-lg bg-slate-800 border border-white/10 px-3 py-2 text-white"
                  value={form.name}
                  onChange={(e) => update("name", e.target.value)}
                />
              </label>
              <label className="block text-sm">
                <span className="text-slate-400">URL slug (used at sign-in)</span>
                <input
                  required
                  pattern="[a-z0-9][a-z0-9\-]{1,61}[a-z0-9]"
                  className="mt-1 w-full rounded-lg bg-slate-800 border border-white/10 px-3 py-2 text-white font-mono text-sm"
                  value={form.slug}
                  onChange={(e) => update("slug", e.target.value.toLowerCase())}
                />
              </label>
              <label className="block text-sm">
                <span className="text-slate-400">Admin email</span>
                <input
                  type="email"
                  required
                  className="mt-1 w-full rounded-lg bg-slate-800 border border-white/10 px-3 py-2 text-white"
                  value={form.email}
                  onChange={(e) => update("email", e.target.value)}
                />
              </label>
              <label className="block text-sm">
                <span className="text-slate-400">Password (min 8 characters)</span>
                <input
                  type="password"
                  required
                  minLength={8}
                  className="mt-1 w-full rounded-lg bg-slate-800 border border-white/10 px-3 py-2 text-white"
                  value={form.password}
                  onChange={(e) => update("password", e.target.value)}
                />
              </label>
              <label className="block text-sm">
                <span className="text-slate-400">Phone (optional)</span>
                <input
                  className="mt-1 w-full rounded-lg bg-slate-800 border border-white/10 px-3 py-2 text-white"
                  value={form.phone}
                  onChange={(e) => update("phone", e.target.value)}
                />
              </label>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-xl bg-indigo-500 hover:bg-indigo-400 font-medium disabled:opacity-50 transition-colors"
              >
                {loading ? "Creating…" : "Register organization"}
              </button>
            </form>
          )}
          <p className="mt-6 text-center text-sm text-slate-500">
            Already have an account?{" "}
            <Link href="/admin/login" className="text-indigo-400 hover:text-indigo-300">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
