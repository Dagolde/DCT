"use client";

import { useEffect, useState } from "react";
import LandingPage from "@/components/landing/LandingPage";
import { LANDING_FALLBACK, type LandingData, publicLandingUrl } from "@/lib/public-api";

/**
 * Loads plans from the API in the browser so Docker / production work:
 * server-side fetch often points at the wrong host (localhost inside the web container).
 */
export default function LandingDataLoader() {
  const [data, setData] = useState<LandingData>(LANDING_FALLBACK);
  const [phase, setPhase] = useState<"loading" | "ready">("loading");
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const url = publicLandingUrl();

    fetch(url, { credentials: "omit" })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<LandingData>;
      })
      .then((json) => {
        if (cancelled) return;
        setData({
          platform: json.platform ?? LANDING_FALLBACK.platform,
          plans: Array.isArray(json.plans) ? json.plans : [],
          plan_features: Array.isArray(json.plan_features) ? json.plan_features : [],
        });
        setLoadError(false);
      })
      .catch(() => {
        if (cancelled) return;
        setData(LANDING_FALLBACK);
        setLoadError(true);
      })
      .finally(() => {
        if (!cancelled) setPhase("ready");
      });

    return () => {
      cancelled = true;
    };
  }, []);

  if (phase === "loading") {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-white gap-4">
        <div className="h-10 w-10 rounded-full border-2 border-indigo-500 border-t-transparent animate-spin" />
        <p className="text-slate-400 text-sm">Loading plans…</p>
      </div>
    );
  }

  return (
    <>
      {loadError && (
        <div className="bg-amber-950/90 text-amber-100 text-center text-sm py-2.5 px-4 border-b border-amber-800/50">
          Could not load live pricing from the API. Confirm the backend is running and{" "}
          <code className="text-amber-50 bg-black/30 px-1 rounded">NEXT_PUBLIC_API_URL</code> matches where you open
          this site (e.g. <code className="text-amber-50 bg-black/30 px-1 rounded">http://localhost:8000/api</code>).
        </div>
      )}
      <LandingPage data={data} />
    </>
  );
}
