"use client";

import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Building2,
  Check,
  ClipboardList,
  Shield,
  Smartphone,
  Users,
} from "lucide-react";
import type { LandingData } from "@/lib/public-api";

const iconFor = (title: string) => {
  const t = title.toLowerCase();
  if (t.includes("mobile")) return Smartphone;
  if (t.includes("form")) return ClipboardList;
  if (t.includes("visibility") || t.includes("analytics")) return BarChart3;
  if (t.includes("role")) return Users;
  if (t.includes("billing")) return Building2;
  return Shield;
};

export default function LandingPage({ data }: { data: LandingData }) {
  const { platform, plans } = data;

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <header className="sticky top-0 z-50 border-b border-white/10 bg-slate-950/80 backdrop-blur-lg">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 font-bold text-lg tracking-tight">
            <span className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-sm">
              DCT
            </span>
            {platform.name}
          </Link>
          <nav className="hidden sm:flex items-center gap-8 text-sm text-slate-300">
            <a href="#features" className="hover:text-white transition-colors">Features</a>
            <a href="#plans" className="hover:text-white transition-colors">Plans</a>
            <a href="#get-started" className="hover:text-white transition-colors">Get started</a>
          </nav>
          <div className="flex items-center gap-2 sm:gap-3">
            <Link
              href="/admin/login"
              className="text-sm text-slate-300 hover:text-white px-3 py-2 transition-colors"
            >
              Org sign in
            </Link>
            <Link
              href="/register"
              className="text-sm font-medium bg-white text-slate-900 px-4 py-2 rounded-lg hover:bg-slate-100 transition-colors"
            >
              Create organization
            </Link>
          </div>
        </div>
      </header>

      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_80%_60%_at_50%_-20%,rgba(99,102,241,0.35),transparent)]" aria-hidden />
        <div className="max-w-6xl mx-auto px-4 sm:px-6 pt-20 pb-24 relative">
          <p className="text-indigo-400 text-sm font-semibold tracking-wide uppercase mb-4">
            {platform.full_name}
          </p>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight max-w-3xl leading-[1.1]">
            {platform.tagline}
          </h1>
          <p className="mt-6 text-lg text-slate-400 max-w-2xl leading-relaxed">
            {platform.description}
          </p>
          <div className="mt-10 flex flex-wrap gap-4">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 bg-indigo-500 hover:bg-indigo-400 text-white font-medium px-6 py-3 rounded-xl transition-colors"
            >
              Start free organization
              <ArrowRight className="w-4 h-4" />
            </Link>
            <a
              href="#plans"
              className="inline-flex items-center gap-2 border border-white/20 hover:border-white/40 text-white font-medium px-6 py-3 rounded-xl transition-colors"
            >
              View plans
            </a>
          </div>
        </div>
      </section>

      <section id="features" className="py-20 border-t border-white/10 bg-slate-900/50">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <h2 className="text-2xl sm:text-3xl font-bold mb-3">Everything your field team needs</h2>
          <p className="text-slate-400 mb-12 max-w-xl">
            From mobile capture to org-wide analytics — DCT scales with your operations.
          </p>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {platform.highlights.map((h) => {
              const Icon = iconFor(h.title);
              return (
                <div
                  key={h.title}
                  className="p-6 rounded-2xl bg-slate-800/50 border border-white/10 hover:border-indigo-500/30 transition-colors"
                >
                  <div className="w-11 h-11 rounded-xl bg-indigo-500/20 text-indigo-400 flex items-center justify-center mb-4">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="font-semibold text-lg mb-2">{h.title}</h3>
                  <p className="text-sm text-slate-400 leading-relaxed">{h.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section id="plans" className="py-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <h2 className="text-2xl sm:text-3xl font-bold mb-3">Plans & pricing</h2>
          <p className="text-slate-400 mb-12 max-w-xl">
            Choose a subscription after you create your organization. Upgrade anytime from the admin billing page.
          </p>
          {plans.length === 0 ? (
            <p className="text-slate-500 max-w-xl">
              No active plans to show yet. In Super Admin → Billing, create a plan and keep{" "}
              <strong className="text-slate-400">Active</strong> checked — inactive plans are hidden from this page
              and from org subscribe flows.
            </p>
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
              {plans.map((plan) => (
                <div
                  key={plan.id}
                  className="relative flex flex-col p-6 rounded-2xl bg-slate-800/60 border border-white/10"
                >
                  <div className="absolute top-0 left-0 right-0 h-1 rounded-t-2xl bg-gradient-to-r from-indigo-500 to-violet-500" />
                  <h3 className="text-xl font-bold mt-2">{plan.name}</h3>
                  <p className="mt-3 text-3xl font-bold">
                    {plan.currency} {Number(plan.price).toLocaleString()}
                    <span className="text-sm font-normal text-slate-400">/{plan.interval}</span>
                  </p>
                  <p className="text-xs text-slate-500 mt-3">
                    {plan.max_agents} agents · {plan.max_forms} forms ·{" "}
                    {plan.max_submissions.toLocaleString()} submissions
                  </p>
                  {plan.feature_labels.length > 0 && (
                    <ul className="mt-5 space-y-2 flex-1">
                      {plan.feature_labels.map((label) => (
                        <li key={label} className="flex items-start gap-2 text-sm text-slate-300">
                          <Check className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                          {label}
                        </li>
                      ))}
                    </ul>
                  )}
                  <Link
                    href="/register"
                    className="mt-6 block text-center text-sm font-medium py-2.5 rounded-lg border border-white/20 hover:bg-white/10 transition-colors"
                  >
                    Get started with this plan
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section id="get-started" className="py-20 border-t border-white/10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="rounded-3xl bg-gradient-to-br from-indigo-600 to-violet-700 p-8 sm:p-12 text-center">
            <h2 className="text-2xl sm:text-3xl font-bold">Ready to collect better data?</h2>
            <p className="mt-3 text-indigo-100 max-w-lg mx-auto">
              Register your organization in minutes, verify your email, then sign in to build forms and invite agents.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-4">
              <Link
                href="/register"
                className="inline-flex items-center gap-2 bg-white text-indigo-700 font-semibold px-6 py-3 rounded-xl hover:bg-indigo-50 transition-colors"
              >
                Create organization
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/admin/login"
                className="inline-flex items-center gap-2 border border-white/40 text-white font-medium px-6 py-3 rounded-xl hover:bg-white/10 transition-colors"
              >
                Organization sign in
              </Link>
            </div>
            <p className="mt-6 text-xs text-indigo-200/80">
              Platform operators:{" "}
              <Link href="/login" className="underline hover:text-white">
                Super admin login
              </Link>
            </p>
          </div>
        </div>
      </section>

      <footer className="py-8 border-t border-white/10 text-center text-sm text-slate-500">
        © {new Date().getFullYear()} {platform.full_name}. All rights reserved.
      </footer>
    </div>
  );
}
