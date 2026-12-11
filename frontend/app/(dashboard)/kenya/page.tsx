"use client";
import { useEffect, useState } from "react";
import { Landmark, Link2, Newspaper, Percent } from "lucide-react";
import { PageStatus } from "@/components/DashboardChrome";
import Title from "@/components/Title";
import { get } from "@/lib/api";
import { timeAgo } from "@/lib/ui";

type Kes = { data_mode: string; note: string; items: { currency: string; kes_per_unit: number; unit?: number; kes_for_unit?: number; date: string | null }[] };
type Ind = { data_mode: string; note?: string; updated: string; entered_by: string;
  cbr: { value_pct: number; decision: string; decided_on: string; last_change: { direction: string; from_pct: number; to_pct: number; on: string };
    source_name: string; source_url: string; change_source_url: string; note: string; age_days: number; maybe_outdated: boolean };
  inflation: { month: string; overall_pct: number; previous_pct: number; core_pct: number; previous_core_pct: number; non_core_pct: number;
    previous_non_core_pct: number; released_on: string; target_band_pct: [number, number]; target_note: string; source_name: string;
    source_url: string; knbs_url: string; note: string; age_days: number; maybe_outdated: boolean };
  derived: { cbr_minus_inflation_pts: number; inflation_vs_target_band: string } };
const fmt = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
const mon = (ym: string) => new Date(ym + "-01T00:00:00").toLocaleDateString(undefined, { month: "long", year: "numeric" });
type KNews = { data_mode: string; note: string; items: { title: string; url: string; publisher: string; published_at: string | null }[];
  sources: { name: string; ok: boolean; count: number; error: string | null }[] };

const LINKS = [
  ["Nairobi Securities Exchange", "https://www.nse.co.ke/", "The exchange itself: listed companies, official announcements and market data (data redistribution is licensed)."],
  ["Central Bank of Kenya", "https://www.centralbank.go.ke/", "Daily exchange rates, the Central Bank Rate, Treasury bill and bond information."],
  ["Kenya National Bureau of Statistics", "https://www.knbs.or.ke/", "Inflation (CPI), GDP and trade statistics."],
  ["Capital Markets Authority", "https://www.cma.or.ke/", "The regulator of Kenya's securities markets and listed companies."],
  ["The National Treasury", "https://www.treasury.go.ke/", "Budget documents, public debt and government bond auctions."],
];

export default function Kenya() {
  const [kes, setKes] = useState<Kes | null>(null);
  const [ind, setInd] = useState<Ind | null>(null);
  const [news, setNews] = useState<KNews | null>(null);
  const [all, setAll] = useState(false);
  useEffect(() => {
    get<Kes>("/fx/kes").then(setKes).catch(() => {});
    get<Ind>("/kenya/indicators").then(setInd).catch(() => {});
  }, []);
  useEffect(() => { setNews(null); get<KNews>(`/kenya/news?limit=30&business_only=${!all}`).then(setNews).catch(() => {}); }, [all]);
  const pref = ["USD", "EUR", "GBP", "JPY", "UGX", "TZS", "RWF", "ZAR"].map((c) => kes?.items.find((i) => i.currency === c)).filter((x): x is NonNullable<typeof x> => Boolean(x));
  return (
    <>
      <PageStatus mode={ind && ind.data_mode !== "none" ? ind.data_mode : kes ? kes.data_mode : ""} />
      {ind && ind.data_mode !== "none" && (
        <div className="card tone-up">
          <Title icon={Percent} tone="up">Key Kenyan rates</Title>
          <div className="grid gap-6 md:grid-cols-2">
            <div>
              <div className="text-xs text-mute">Central Bank Rate (CBR)</div>
              <div className="fig text-3xl font-semibold">{ind.cbr.value_pct.toFixed(2)}%</div>
              <div className="text-sm text-fg2">{ind.cbr.decision} on {fmt(ind.cbr.decided_on)}</div>
              <div className="mt-1 text-xs text-mute">Last change: {ind.cbr.last_change.direction} from {ind.cbr.last_change.from_pct.toFixed(2)}% to {ind.cbr.last_change.to_pct.toFixed(2)}% on {fmt(ind.cbr.last_change.on)}.</div>
              <div className="mt-1 text-xs"><a className="text-brand hover:underline" href={ind.cbr.source_url} target="_blank" rel="noopener noreferrer">Source: {ind.cbr.source_name} &rarr;</a></div>
              {ind.cbr.maybe_outdated && <div className="mt-2 rounded-lg bg-warn/15 px-2 py-1 text-xs text-warn">A newer MPC decision may have been announced. Check the Central Bank of Kenya.</div>}
            </div>
            <div>
              <div className="text-xs text-mute">Inflation, {mon(ind.inflation.month)} (year on year)</div>
              <div className="fig text-3xl font-semibold">{ind.inflation.overall_pct.toFixed(1)}%</div>
              <div className="text-sm text-fg2">Previous month {ind.inflation.previous_pct.toFixed(1)}% &middot; published {fmt(ind.inflation.released_on)}</div>
              <div className="mt-1 text-xs text-mute">Core {ind.inflation.core_pct.toFixed(1)}% (was {ind.inflation.previous_core_pct.toFixed(1)}%) &middot; non-core {ind.inflation.non_core_pct.toFixed(1)}% (was {ind.inflation.previous_non_core_pct.toFixed(1)}%).</div>
              <div className="mt-1 text-xs text-mute">{ind.inflation.target_note} At {ind.inflation.overall_pct.toFixed(1)}%, inflation is {ind.derived.inflation_vs_target_band}.</div>
              <div className="mt-1 text-xs"><a className="text-brand hover:underline" href={ind.inflation.source_url} target="_blank" rel="noopener noreferrer">Source: KNBS inflation figures, as listed by CBK &rarr;</a></div>
              {ind.inflation.maybe_outdated && <div className="mt-2 rounded-lg bg-warn/15 px-2 py-1 text-xs text-warn">A newer inflation release is likely out. Check KNBS.</div>}
            </div>
          </div>
          <div className="mt-3 border-t border-line pt-2 text-xs text-mute">
            CBR minus inflation: {ind.derived.cbr_minus_inflation_pts > 0 ? "+" : ""}{ind.derived.cbr_minus_inflation_pts.toFixed(2)} points (a simple difference). {ind.entered_by} Last updated {fmt(ind.updated)}.
          </div>
        </div>)}
      <div className="card tone-warn">
        <Title icon={Landmark} tone="warn">Kenya shilling (KES) &mdash; CBK indicative rates</Title>
        {!kes ? <div className="text-sm text-mute">Loading rates...</div> : kes.data_mode === "none" ? <div className="text-sm text-mute">{kes.note}</div> : (
          <div className="flex flex-wrap gap-6">
            {pref.map((i) => (
              <div key={i.currency}><div className="text-xs text-mute">KES per {(i.unit ?? 1) > 1 ? `${i.unit} ` : ""}{i.currency}</div>
                <div className="text-xl font-semibold">{(i.kes_for_unit ?? i.kes_per_unit).toLocaleString(undefined, { maximumFractionDigits: 2 })}</div>
                <div className="text-xs text-mute">{i.date ?? ""}</div></div>))}
          </div>)}
        <div className="mt-2 text-xs text-mute">Source: Central Bank of Kenya via the Frankfurter API; derived from CBK&apos;s euro-based figures. Indicative daily rates, not executable broker quotes.</div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="card tone-info lg:col-span-2">
          <div className="mb-3 flex flex-wrap items-center gap-3">
            <Title icon={Newspaper} tone="info" mb="">Kenyan business headlines</Title>
            <label className="flex items-center gap-1 text-sm text-mute"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> Show all news</label>
          </div>
          {!news && <div className="text-sm text-mute">Loading headlines...</div>}
          {news && news.data_mode === "none" && <div className="text-sm text-fg2">{news.note}</div>}
          {news && news.items.map((n) => (
            <div key={n.url} className="border-t border-line py-3 first:border-t-0 first:pt-0">
              <a href={n.url} target="_blank" rel="noopener noreferrer" className="block font-medium leading-snug hover:text-brand">{n.title}</a>
              <div className="mt-1 text-xs text-mute">{n.publisher}{n.published_at ? ` \u00b7 ${timeAgo(n.published_at)}` : ""}</div>
            </div>))}
          {news && news.data_mode !== "none" && (
            <div className="mt-3 border-t border-line pt-3 text-xs text-mute">
              Headlines and links only; each opens the publisher&apos;s own page. {news.note}
              <div className="mt-1">Feeds: {news.sources.map((s) => `${s.name} ${s.ok ? `(${s.count})` : "(unavailable)"}`).join(", ")}</div>
            </div>)}
        </div>

        <div className="card tone-ai">
          <Title icon={Link2} tone="ai">Official sources</Title>
          <div className="mb-2 text-xs text-mute">Open these for the authoritative figures. QUANTORA links to them and does not copy their data.</div>
          {LINKS.map(([name, url, what]) => (
            <div key={url} className="border-t border-line py-2.5 first:border-t-0">
              <a href={url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium text-brand hover:underline">{name} &rarr;</a>
              <div className="text-xs text-mute">{what}</div>
            </div>))}
        </div>
      </div>

      <div className="card tone-brand text-sm text-fg2">
        <div className="mb-1 text-lg font-semibold">About NSE share prices</div>
        Prices for companies listed on the Nairobi Securities Exchange are licensed data. QUANTORA does not show them yet, because
        redistributing them needs a licence from the NSE. For live and historical NSE prices, use the exchange&apos;s own website or your broker.
        <div className="mt-2 text-xs text-mute">Educational only &mdash; not financial advice.</div>
      </div>
    </>
  );
}
