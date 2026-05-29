/** Normalize to `…/api` (no trailing slash). */
export function normalizeApiBaseUrl(raw: string | undefined): string {
  let u = (raw || "http://localhost:8000/api").trim();
  while (u.endsWith("/")) u = u.slice(0, -1);
  if (!u.endsWith("/api")) u = u.endsWith("/") ? `${u}api` : `${u}/api`;
  return u;
}

/** Browser: use public URL. Server (SSR): prefer internal Docker service name. */
export function publicLandingUrl(): string {
  const base =
    typeof window === "undefined"
      ? process.env.INTERNAL_API_URL || process.env.NEXT_PUBLIC_API_URL
      : process.env.NEXT_PUBLIC_API_URL;
  return `${normalizeApiBaseUrl(base)}/public/landing/`;
}

export interface LandingHighlight {
  title: string;
  description: string;
}

export interface LandingPlan {
  id: number;
  name: string;
  price: string;
  currency: string;
  interval: string;
  max_agents: number;
  max_forms: number;
  max_submissions: number;
  features: Record<string, boolean>;
  feature_labels: string[];
}

export interface LandingData {
  platform: {
    name: string;
    full_name: string;
    tagline: string;
    description: string;
    highlights: LandingHighlight[];
  };
  plans: LandingPlan[];
  plan_features: { key: string; label: string }[];
}

export const LANDING_FALLBACK: LandingData = {
  platform: {
    name: "DCT",
    full_name: "Data Collection Tool",
    tagline: "Multi-tenant field data collection for teams that work in the real world.",
    description:
      "DCT helps organizations build mobile-ready forms, deploy field agents, collect structured submissions, and turn data into reports and analytics.",
    highlights: [
      { title: "Mobile-first agents", description: "Flutter app for field data capture." },
      { title: "Custom forms", description: "Design templates and assign them to agents." },
      { title: "Real-time visibility", description: "Dashboards, analytics, and exports." },
    ],
  },
  plans: [],
  plan_features: [],
};

/** Server-side fetch (e.g. scripts); home page uses client fetch via LandingDataLoader. */
export async function fetchLandingData(): Promise<LandingData | null> {
  try {
    const url = publicLandingUrl();
    const res = await fetch(url, { next: { revalidate: 30 } });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}
