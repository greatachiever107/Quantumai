import { authConfigured, supabaseBrowser } from "@/lib/supabase/client";

export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export type Forecast = {
  ticker: string; recent_vol_ann_pct: number; forecast_vol_ann_pct: number; change_pct: number;
  typical_daily_move_pct: number; earnings_in_window: boolean; next_earnings: string | null; regime: string | null; is_fund?: boolean;
};
export type ForecastsResp = { data_mode: string; as_of: string | null; note: string; items: Forecast[] };
export type Candle = { date: string; open: number; high: number; low: number; close: number; volume: number | null };
export type CandlesResp = { data_mode: string; ticker: string; frequency?: string; source?: string; candles: Candle[] };
export type Row = Record<string, string | number | null>;
export type ListResp = { data_mode: string; note?: string; items: Row[] };

function key(): Record<string, string> {
  try { const k = localStorage.getItem("access_key"); return k ? { "x-access-key": k } : {}; } catch { return {}; }
}
/** Supabase session token (if signed in), sent as a Bearer token. The API verifies it with Supabase on every request. */
export async function authHeader(): Promise<Record<string, string>> {
  if (!authConfigured) return {};
  try {
    const { data } = await supabaseBrowser().auth.getSession();
    return data.session ? { Authorization: `Bearer ${data.session.access_token}` } : {};
  } catch { return {}; }
}
const headers = async (extra: Record<string, string> = {}) => ({ ...key(), ...(await authHeader()), ...extra });

function check(r: Response, path: string) {
  if (r.status === 401 && typeof window !== "undefined") {
    // Signed in but rejected by the API: sign out once and show a message (avoids a login <-> dashboard loop).
    if (authConfigured) void supabaseBrowser().auth.signOut().finally(() => window.location.assign("/login?error=session"));
    else window.dispatchEvent(new Event("locked"));
  }
  if (!r.ok) throw new Error(`${path} returned ${r.status}`);
}

// Responses are reused for 2 minutes, so moving between pages doesn't re-download the same data. Data is daily, so this is safe.
const TTL_MS = 120_000;
const cache = new Map<string, { at: number; data: unknown }>();
const inflight = new Map<string, Promise<unknown>>();
let owner: string | null = null;
export function clearApiCache() { cache.clear(); inflight.clear(); }
/** Call when the signed-in user changes so one person's cached data is never shown to the next. */
export function setCacheOwner(id: string | null) { if (id !== owner) { owner = id; clearApiCache(); } }

export async function get<T>(path: string): Promise<T> {
  const hit = cache.get(path);
  if (hit && Date.now() - hit.at < TTL_MS) return hit.data as T;
  const running = inflight.get(path);
  if (running) return running as Promise<T>;
  const p = (async () => {
    const r = await fetch(`${API}/api/v1${path}`, { cache: "no-store", headers: await headers() });
    check(r, path);
    const data = await r.json();
    cache.set(path, { at: Date.now(), data });
    return data;
  })().finally(() => inflight.delete(path));
  inflight.set(path, p);
  return p as Promise<T>;
}
export async function put<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API}/api/v1${path}`, {
    method: "PUT", headers: await headers({ "Content-Type": "application/json" }), body: JSON.stringify(body),
  });
  check(r, path);
  cache.delete(path);                                  // a saved change must show up on the next read
  return r.json();
}

export type NewsTicker = { ticker: string; sentiment: string; score: number };
export type NewsItem = {
  title: string; url: string; publisher: string | null; published_at: string | null;
  tickers: NewsTicker[]; sentiment: string; score: number | null;
};
export type NewsResp = { summary?: string; data_mode: string; source: string; note: string; stale: boolean; fetched_at?: string; items: NewsItem[] };
