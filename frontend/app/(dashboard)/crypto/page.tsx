"use client";
import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Coins, Gauge, Newspaper, ShieldCheck, Zap } from "lucide-react";
import Chart from "@/components/Chart";
import { PageStatus } from "@/components/DashboardChrome";
import Title from "@/components/Title";
import { CandlesResp, get } from "@/lib/api";
import { Badge, timeAgo } from "@/lib/ui";

type Horizon = {
  p_up: number | null; direction_validated: boolean; hist_up_share_pct: number | null; typical_move_pct: number;
  move_lo_pct: number | null; move_hi_pct: number | null; vol_forecast_ann_pct: number; recent_vol_ann_pct: number;
};
type Coin = {
  ticker: string; close: number; date: string; ret_1d_pct: number | null; ret_7d_pct: number | null; ret_30d_pct: number | null;
  ret_365d_pct: number | null; trend: string; regime?: string | null; horizons: Record<string, Horizon>;
};
type Overview = {
  data_mode: string; note: string; as_of?: string; fear_greed?: { value: number; date: string } | null; forecasts_ready?: boolean;
  generated_at?: string | null; validated_horizons?: string[]; items?: Coin[];
};
type DirRow = {
  horizon: string; model: string; features: string; validated: boolean; n_test: number; n_folds?: number; accuracy?: number;
  acc_majority?: number; acc_momentum?: number; auc?: number | null; brier_skill?: number; acc_vs_major?: number;
  acc_vs_major_lo?: number; acc_vs_major_hi?: number; folds_won?: number; ci_level?: number;
};
type VolRow = { horizon: string; model: string; vs_naive_pct?: number; mae_log_vol?: number; oos_coverage_pct?: number; folds_better_than_naive?: number; n_folds?: number };
type Validation = { data_mode: string; note?: string; direction: DirRow[]; volatility: VolRow[] };
type Analog = { horizon: string; state: string; days: number; effective_n: number; up_share_pct: number; median_return_pct: number; all_days_up_share_pct: number };
type Context = {
  trend: string; vs_sma20_pct: number; vs_sma50_pct: number; vs_sma200_pct: number; drawdown_from_365d_high_pct: number;
  vol_percentile: number; rsi14: number | null; rsi_zone: string | null; macd_state: string; relative_30d_vs_btc_pct: number | null;
  fear_greed: number | null; note: string; analogs: Analog[];
};
type EvRow = {
  category: string; label: string; n_events: number; median_ret_d0_pct: number; share_down_pct: number;
  median_range_multiple: number; ci90_lo: number | null; ci90_hi: number | null; enough_events: boolean;
};
type Events = { data_mode: string; note?: string; items: EvRow[] };
type NewsHist = { category: string; n_events: number; median_ret_d0_pct: number; share_down_pct: number; median_range_multiple: number; enough_events: boolean };
type NewsItem = {
  title: string; url: string; publisher: string | null; published_at: string | null; coins: string[]; topics: string[];
  tone: string; history: NewsHist[];
};
type News = { data_mode: string; note?: string; source?: string; stale?: boolean; items: NewsItem[] };
type Yearly = { data_mode: string; note?: string; stats?: Record<string, { full_years: number; years_up: number; best_pct: number; worst_pct: number }> };

const HZ: [string, string][] = [["1d", "Daily"], ["7d", "Weekly"], ["30d", "Monthly"]];
const RANGES = ["1M", "3M", "6M", "1Y", "5Y", "ALL"];
const TOPIC: Record<string, string> = {
  geopolitical: "Geopolitical", regulation: "Regulation", macro_shock: "Macro", adoption: "Adoption", supply_event: "Supply",
  market_failure: "Collapse", security: "Hack / security",
};
const TONE: Record<string, string> = { Positive: "bg-up/15 text-up", Negative: "bg-down/15 text-down", Neutral: "bg-mute/20 text-mute" };

const price = (n: number) => (n >= 100 ? n.toLocaleString(undefined, { maximumFractionDigits: 0 }) : n >= 1 ? n.toFixed(2) : n.toFixed(4));
const chg = (n: number | null | undefined) => (n == null ? <span className="text-mute">-</span>
  : <span className={n > 0 ? "text-up" : n < 0 ? "text-down" : ""}>{n > 0 ? "+" : ""}{n.toFixed(1)}%</span>);
const f1 = (n: number | null | undefined, d = 1) => (n == null ? "-" : n.toFixed(d));
const fng = (v: number) => (v < 25 ? "Extreme fear" : v < 45 ? "Fear" : v < 55 ? "Neutral" : v < 75 ? "Greed" : "Extreme greed");

export default function CryptoPage() {
  const [ov, setOv] = useState<Overview | null>(null);
  const [val, setVal] = useState<Validation | null>(null);
  const [yr, setYr] = useState<Yearly | null>(null);
  const [err, setErr] = useState("");
  const [sym, setSym] = useState("BTC");
  const [range, setRange] = useState("1Y");
  const [candles, setCandles] = useState<CandlesResp | null>(null);
  const [ctx, setCtx] = useState<Context | null>(null);
  const [ev, setEv] = useState<Events | null>(null);
  const [news, setNews] = useState<News | null>(null);

  useEffect(() => {
    get<Overview>("/crypto/overview").then(setOv).catch((e) => setErr(e.message));
    get<Validation>("/crypto/validation").then(setVal).catch(() => {});
    get<Yearly>("/crypto/yearly").then(setYr).catch(() => {});
    get<News>("/crypto/news?limit=40").then(setNews).catch(() => setNews({ data_mode: "none", items: [], note: "News could not be loaded." }));
  }, []);
  useEffect(() => {
    setCandles(null); setCtx(null); setEv(null);
    get<CandlesResp>(`/crypto/candles/${sym}?range=${range}`).then(setCandles).catch(() => setCandles({ data_mode: "none", ticker: sym, candles: [] }));
  }, [sym, range]);
  useEffect(() => {
    get<Context>(`/crypto/context/${sym}`).then(setCtx).catch(() => setCtx(null));
    get<Events>(`/crypto/events?coin=${sym}`).then(setEv).catch(() => setEv({ data_mode: "none", items: [] }));
  }, [sym]);

  const coin = ov?.items?.find((c) => c.ticker === sym) ?? null;
  const ready = ov?.data_mode === "live-data";
  const evidence = useMemo(() => {
    const out: Record<string, DirRow | undefined> = {};
    for (const [h] of HZ) {
      const rows = (val?.direction ?? []).filter((r) => r.horizon === h && r.accuracy != null);
      out[h] = rows.sort((a, b) => (Number(b.auc ?? 0) - Number(a.auc ?? 0)))[0];
    }
    return out;
  }, [val]);
  const volEv = (h: string) => val?.volatility.find((r) => r.horizon === h && r.model === "ensemble");
  const cover = (h: string) => val?.volatility.find((r) => r.horizon === h && r.model === "ensemble_80pct_range");
  const news_for = useMemo(() => (news?.items ?? []).filter((n) => n.coins.length === 0 || n.coins.includes(sym)), [news, sym]);

  return (
    <>
      <PageStatus mode={ov?.data_mode ?? ""} asOf={ready ? ov?.as_of ?? null : null} />
      {err && <div className="card text-down">Cannot reach the API ({err}).</div>}
      {ov && !ready && <div className="card tone-warn text-sm text-fg2">{ov.note} (Crypto runs from its own data files: <code>python run_crypto.py</code>.)</div>}
      {ready && (<>
        <div className="flex flex-wrap items-center gap-2">
          {(ov?.items ?? []).map((c) => (
            <button key={c.ticker} onClick={() => setSym(c.ticker)}
              className={`rounded-xl border px-3 py-1.5 text-sm font-medium ${c.ticker === sym ? "border-brand bg-brand/15 text-fg" : "border-line bg-panel text-fg2 hover:bg-fg/5"}`}>{c.ticker}</button>))}
        </div>

        {coin && (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="card tone-brand"><div className="text-xs text-mute">{coin.ticker} / USD, daily close {coin.date}</div>
              <div className="text-2xl font-semibold tnum">${price(coin.close)}</div>
              <div className="mt-1 flex gap-3 text-xs">1d {chg(coin.ret_1d_pct)} 7d {chg(coin.ret_7d_pct)} 30d {chg(coin.ret_30d_pct)}</div></div>
            <div className="card tone-info"><div className="text-xs text-mute">Trend and volatility regime</div>
              <div className={`text-xl font-semibold ${coin.trend === "Uptrend" ? "text-up" : coin.trend === "Downtrend" ? "text-down" : ""}`}>{coin.trend}</div>
              <div className="mt-1 text-xs text-mute">Regime <Badge r={coin.regime ?? null} /> &middot; describes the past</div></div>
            <div className="card tone-warn"><div className="text-xs text-mute">Fear &amp; Greed index</div>
              {ov?.fear_greed ? (<><div className="text-xl font-semibold tnum">{ov.fear_greed.value.toFixed(0)} <span className="text-sm font-normal text-fg2">{fng(ov.fear_greed.value)}</span></div>
                <div className="mt-1 text-xs text-mute">{ov.fear_greed.date} &middot; tested as a model input</div></>) : <div className="text-sm text-mute">Not loaded</div>}</div>
            <div className="card tone-ai"><div className="text-xs text-mute">Validated direction horizons</div>
              <div className="text-xl font-semibold">{(ov?.validated_horizons ?? []).length ? (ov?.validated_horizons ?? []).join(", ") : "None"}</div>
              <div className="mt-1 text-xs text-mute">{(ov?.validated_horizons ?? []).length ? "Passed the walk-forward gate" : "No up/down call beat the baselines"}</div></div>
          </div>)}

        <div className="card tone-ai">
          <Title icon={Zap} tone="ai">{sym} outlook by horizon</Title>
          {!ov?.forecasts_ready && <div className="text-sm text-mute">Forecasts are not generated yet. Run <code>python model_crypto.py</code>.</div>}
          {ov?.forecasts_ready && coin && (
            <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>
              <th className="th pr-4">Horizon</th><th className="th pr-4">Direction (up / down)</th>
              <th className="th pr-4">Typical swing (1&sigma;)</th><th className="th pr-4">80% range</th><th className="th pr-4">Volatility, annualised</th><th className="th">Out-of-sample evidence</th></tr></thead><tbody>
              {HZ.map(([h, name]) => {
                const x = coin.horizons[h]; const e = evidence[h]; const v = volEv(h); const cv = cover(h);
                if (!x) return null;
                return (<tr key={h} className="border-t border-line align-top">
                  <td className="py-2 pr-4 font-medium">{name}</td>
                  <td className="pr-4">{x.direction_validated && x.p_up != null
                    ? <span className={x.p_up >= 0.5 ? "text-up" : "text-down"}>{x.p_up >= 0.5 ? "\u25B2" : "\u25BC"} {(x.p_up * 100).toFixed(0)}% chance up <span className="text-xs text-mute">(validated)</span></span>
                    : <span className="text-mute">No validated edge<div className="text-xs">{x.hist_up_share_pct != null ? `${x.hist_up_share_pct.toFixed(0)}% of past ${name.toLowerCase()} windows were up` : ""}</div></span>}</td>
                  <td className="pr-4 tnum">&plusmn;{x.typical_move_pct.toFixed(1)}%</td>
                  <td className="pr-4 tnum text-mute">{x.move_lo_pct != null && x.move_hi_pct != null ? `\u00B1${x.move_lo_pct.toFixed(1)}% to \u00B1${x.move_hi_pct.toFixed(1)}%` : "-"}</td>
                  <td className="pr-4 tnum">{x.vol_forecast_ann_pct.toFixed(0)}% <span className="text-xs text-mute">(recent {x.recent_vol_ann_pct.toFixed(0)}%)</span></td>
                  <td className="text-xs text-mute">
                    {e ? <div>Direction test: {f1((e.accuracy ?? 0) * 100)}% right vs {f1((e.acc_majority ?? 0) * 100)}% for always guessing the common outcome ({e.model}, {e.n_folds} folds)</div> : <div>No direction test (too little history)</div>}
                    {v?.vs_naive_pct != null && <div>Swing size: {Math.abs(v.vs_naive_pct).toFixed(0)}% {v.vs_naive_pct >= 0 ? "lower" : "higher"} error than the naive forecast; the 80% range held {f1(cv?.oos_coverage_pct, 0)}% of the time</div>}
                  </td></tr>);
              })}
              <tr className="border-t border-line align-top"><td className="py-2 pr-4 font-medium">Yearly</td>
                <td className="pr-4 text-mute">Not predicted</td>
                <td className="pr-4 text-mute">-</td><td className="pr-4 text-mute">-</td><td className="pr-4 text-mute">-</td>
                <td className="text-xs text-mute">{yr?.stats?.[sym] ? `${sym} has ${yr.stats[sym].full_years} full calendar years of data (${yr.stats[sym].years_up} up, best ${yr.stats[sym].best_pct}%, worst ${yr.stats[sym].worst_pct}%). That is far too few independent years to test any model.` : "Too few independent years to test any model."}</td></tr>
            </tbody></table></div>)}
          <div className="mt-3 flex gap-2 text-xs text-mute"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" />
            <span>&ldquo;Typical swing&rdquo; is how far {sym} usually moves over the horizon (either way). A probability appears only when the horizon passed the out-of-sample gate; otherwise guessing direction was no better than a simple baseline. Educational only, not financial advice.{ov?.generated_at ? ` Models last run ${timeAgo(ov.generated_at)}.` : ""}</span></div>
        </div>

        <div className="card tone-brand">
          <div className="mb-3 flex flex-wrap items-center gap-3"><Title icon={Coins} tone="brand" mb="">{sym} price</Title>
            <div className="ml-auto flex gap-1">{RANGES.map((r) => (
              <button key={r} onClick={() => setRange(r)} className={`rounded-lg px-2.5 py-1 text-xs font-medium ${r === range ? "bg-brand text-onbrand" : "border border-line text-fg2 hover:bg-fg/5"}`}>{r}</button>))}</div></div>
          <div className="h-72">{candles && candles.candles.length > 0 ? <Chart candles={candles.candles} sma20 sma50 /> : <div className="text-sm text-mute">{candles ? "No price data." : "Loading..."}</div>}</div>
          <div className="mt-2 text-xs text-mute">Daily UTC candles, {candles?.source ?? ""}. Blue = 20-day average, amber = 50-day average.</div>
        </div>

        {ctx && (
          <div className="card tone-info">
            <Title icon={Gauge} tone="info">Market context for {sym} (descriptive)</Title>
            <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm md:grid-cols-4">
              <div><div className="text-xs text-mute">vs 50 / 200-day average</div>{chg(ctx.vs_sma50_pct)} / {chg(ctx.vs_sma200_pct)}</div>
              <div><div className="text-xs text-mute">Below 365-day high</div>{chg(ctx.drawdown_from_365d_high_pct)}</div>
              <div><div className="text-xs text-mute">Volatility vs own history</div>{ctx.vol_percentile}th percentile</div>
              <div><div className="text-xs text-mute">RSI (14)</div>{f1(ctx.rsi14)} <span className="text-xs text-mute">{ctx.rsi_zone}</span></div>
              <div><div className="text-xs text-mute">MACD</div><span className="text-xs">{ctx.macd_state}</span></div>
              <div><div className="text-xs text-mute">30-day move vs BTC</div>{chg(ctx.relative_30d_vs_btc_pct)}</div>
              <div><div className="text-xs text-mute">Trend state</div>{ctx.trend}</div>
              <div><div className="text-xs text-mute">Fear &amp; Greed</div>{ctx.fear_greed != null ? `${ctx.fear_greed.toFixed(0)} (${fng(ctx.fear_greed)})` : "-"}</div>
            </div>
            {ctx.analogs.length > 0 && (<div className="mt-4"><div className="mb-1 text-sm font-medium">What followed past days in the same trend state ({ctx.trend})</div>
              <table className="w-full text-sm"><thead><tr><th className="th">Horizon</th><th className="th">Days like this</th><th className="th">Independent samples (approx.)</th><th className="th">Went up</th><th className="th">All days went up</th><th className="th">Median move</th></tr></thead><tbody>
                {ctx.analogs.map((a) => (<tr key={a.horizon} className="border-t border-line"><td className="py-1.5">{a.horizon}</td><td>{a.days}</td><td>~{a.effective_n}</td><td>{a.up_share_pct}%</td><td className="text-mute">{a.all_days_up_share_pct}%</td><td>{chg(a.median_return_pct)}</td></tr>))}
              </tbody></table>
              <div className="mt-1 text-xs text-mute">Overlapping windows make these look more certain than they are. A gap between &ldquo;went up&rdquo; and &ldquo;all days&rdquo; of a few points is within noise.</div></div>)}
          </div>)}

        <div className="grid gap-4 lg:grid-cols-2">
          <div className="card tone-warn">
            <Title icon={Newspaper} tone="warn">Live headlines tagged by event type</Title>
            {!news && <div className="text-sm text-mute">Loading headlines...</div>}
            {news && news.data_mode === "none" && <div className="text-sm text-fg2">{news.note}</div>}
            {news_for.slice(0, 12).map((n, i) => (
              <div key={n.url + i} className="border-t border-line py-2.5 first:border-t-0 first:pt-0">
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="block text-sm font-medium leading-snug hover:text-brand">{n.title}</a>
                <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-mute">
                  <span className={`rounded-full px-2 py-0.5 font-medium ${TONE[n.tone] ?? TONE.Neutral}`}>{n.tone}</span>
                  {n.topics.map((t) => <span key={t} className="rounded bg-ai/15 px-1.5 py-0.5 font-medium text-ai">{TOPIC[t] ?? t}</span>)}
                  {n.coins.map((c) => <span key={c} className="rounded bg-fg/5 px-1.5 py-0.5 font-medium text-fg2">{c}</span>)}
                  <span>{n.publisher}{n.published_at ? ` \u00B7 ${timeAgo(n.published_at)}` : ""}</span></div>
                {n.history.map((h) => (<div key={h.category} className="mt-1 text-xs text-fg2">
                  Past {TOPIC[h.category] ?? h.category} events: BTC median day-0 move {h.median_ret_d0_pct > 0 ? "+" : ""}{h.median_ret_d0_pct}%, fell on {h.share_down_pct}% of them, n={h.n_events}{h.enough_events ? "" : " (too few to conclude)"}</div>))}
              </div>))}
            {news && news.data_mode !== "none" && news_for.length === 0 && <div className="text-sm text-mute">No headlines about {sym} right now.</div>}
            {news && news.data_mode !== "none" && <div className="mt-3 border-t border-line pt-2 text-xs text-mute">{news.note} Source: {news.source}.{news.stale ? " Showing the last successful update." : ""}</div>}
          </div>

          <div className="card tone-up">
            <Title icon={ShieldCheck} tone="up">How {sym} reacted to past events</Title>
            {ev && ev.data_mode === "none" && <div className="text-sm text-fg2">Run <code>python event_study_crypto.py</code> to build this table.</div>}
            {ev && ev.items.length > 0 && (<div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>
              <th className="th pr-3">Event type</th><th className="th pr-3">Events</th><th className="th pr-3">Median day-0 move</th><th className="th pr-3">Fell</th><th className="th">Range vs normal day</th></tr></thead><tbody>
              {ev.items.map((r) => (<tr key={r.category} className={`border-t border-line ${r.enough_events ? "" : "text-mute"}`}>
                <td className="py-1.5 pr-3">{r.label}</td><td className="pr-3">{r.n_events}{r.enough_events ? "" : "*"}</td>
                <td className="pr-3 tnum">{chg(r.median_ret_d0_pct)}</td><td className="pr-3">{r.share_down_pct.toFixed(0)}%</td><td className="tnum">{r.median_range_multiple.toFixed(2)}&times;</td></tr>))}
            </tbody></table></div>)}
            <div className="mt-3 text-xs text-mute">* fewer than 8 events: descriptive only. {ev?.note}</div>
          </div>
        </div>

        <details className="card tone-ai">
          <summary className="cursor-pointer text-base font-semibold">Model scorecard (why directions are or are not shown)</summary>
          {val && val.direction.length > 0 && (<div className="mt-3 overflow-x-auto"><table className="w-full text-sm"><thead><tr>
            <th className="th pr-3">Horizon</th><th className="th pr-3">Model</th><th className="th pr-3">Inputs</th><th className="th pr-3">Accuracy</th><th className="th pr-3">Always-common-outcome</th>
            <th className="th pr-3">Gain over it (CI lower)</th><th className="th pr-3">AUC</th><th className="th pr-3">Folds won</th><th className="th">Verdict</th></tr></thead><tbody>
            {val.direction.map((r, i) => (<tr key={i} className="border-t border-line">
              <td className="py-1.5 pr-3">{r.horizon}</td><td className="pr-3">{r.model}</td><td className="pr-3">{r.features}</td>
              <td className="pr-3 tnum">{r.accuracy != null ? `${(r.accuracy * 100).toFixed(1)}%` : "-"}</td><td className="pr-3 tnum">{r.acc_majority != null ? `${(r.acc_majority * 100).toFixed(1)}%` : "-"}</td>
              <td className="pr-3 tnum">{r.acc_vs_major != null ? `${(r.acc_vs_major * 100).toFixed(1)} pts (${((r.acc_vs_major_lo ?? 0) * 100).toFixed(1)})` : "-"}</td>
              <td className="pr-3 tnum">{f1(r.auc, 3)}</td><td className="pr-3">{r.folds_won != null ? `${r.folds_won}/${r.n_folds}` : "-"}</td>
              <td className={r.validated ? "text-up" : "text-mute"}>{r.validated ? "Validated" : "Not validated"}</td></tr>))}
          </tbody></table>
            <div className="mt-2 text-xs text-mute">{val.note}</div></div>)}
          {val && val.direction.length === 0 && <div className="mt-3 text-sm text-mute">Run <code>python model_crypto.py</code> to create the scorecard.</div>}
        </details>
      </>)}
    </>
  );
}
