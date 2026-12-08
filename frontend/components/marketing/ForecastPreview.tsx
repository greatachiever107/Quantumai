"use client";
import { useEffect, useState } from "react";
import { API, ForecastsResp, authHeader } from "@/lib/api";
import { Badge, pct } from "@/lib/ui";

/** Real forecasts from the API. Never shows simulated numbers: demo/locked/offline states show a message instead. */
export default function ForecastPreview() {
  const [d, setD] = useState<ForecastsResp | null>(null);
  const [state, setState] = useState<"loading" | "ok" | "locked" | "demo" | "offline">("loading");
  useEffect(() => {
    authHeader()
      .then((h) => fetch(`${API}/api/v1/forecasts`, { cache: "no-store", headers: h }))
      .then(async (r) => {
        if (r.status === 401) return setState("locked");
        if (!r.ok) throw new Error(String(r.status));
        const j: ForecastsResp = await r.json();
        setD(j); setState(j.data_mode === "live-data" ? "ok" : "demo");
      })
      .catch(() => setState("offline"));
  }, []);
  const msg = { loading: "Loading forecasts…", locked: "Live preview is private. Sign in to view it.", demo: "No live forecast data is available in this environment, so nothing is shown.", offline: "The forecast service is unreachable right now (it may be waking up). Nothing is shown rather than placeholder numbers." } as const;
  const rows = [...(d?.items ?? [])].filter((i) => !i.is_fund).sort((a, b) => b.forecast_vol_ann_pct - a.forecast_vol_ann_pct).slice(0, 6);
  const max = Math.max(...rows.map((r) => r.forecast_vol_ann_pct), 1);
  return (
    <div className="card">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold">Expected size of price swings, next 5 trading days</h3>
        <span className="rounded-full bg-warn/15 px-2.5 py-1 text-xs font-semibold text-warn">Development preview</span>
      </div>
      {state !== "ok" ? <p className="py-10 text-center text-sm text-mute" role="status">{msg[state]}</p> : (
        <div className="overflow-x-auto"><table className="w-full text-sm">
          <thead><tr><th className="th">Ticker</th><th className="th">Forecast volatility (annualized)</th><th className="th">Change vs recent</th><th className="th">Regime</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.ticker} className="border-t border-line">
              <td className="py-2.5 font-semibold">{r.ticker}</td>
              <td className="min-w-[200px]"><div className="flex items-center gap-3"><div className="h-1.5 flex-1 rounded-full bg-line" aria-hidden="true"><div className="h-1.5 rounded-full bg-brand" style={{ width: `${(r.forecast_vol_ann_pct / max) * 100}%` }} /></div><span className="fig w-14 text-right">{r.forecast_vol_ann_pct}%</span></div></td>
              <td className="fig text-info">{pct(r.change_pct)}</td><td><Badge r={r.regime} /></td>
            </tr>))}</tbody></table></div>)}
      <p className="mt-4 text-xs text-mute">Real model output{d?.as_of ? `, prices through ${d.as_of} (end of day, not real-time)` : ""}. Volatility measures how large moves are expected to be, not their direction. Educational only; not financial advice.</p>
    </div>
  );
}
