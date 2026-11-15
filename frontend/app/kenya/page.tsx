"use client";
import { useEffect, useState } from "react";
import { Landmark, Newspaper, Link2 } from "lucide-react";
import Shell from "@/components/Shell";
import Title from "@/components/Title";
import { get } from "@/lib/api";
import { timeAgo } from "@/lib/ui";

type Kes = { data_mode: string; note: string; items: { currency: string; kes_per_unit: number; unit?: number; kes_for_unit?: number; date: string | null }[] };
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
  const [news, setNews] = useState<KNews | null>(null);
  const [all, setAll] = useState(false);
  useEffect(() => { get<Kes>("/fx/kes").then(setKes).catch(() => {}); }, []);
  useEffect(() => { setNews(null); get<KNews>(`/kenya/news?limit=30&business_only=${!all}`).then(setNews).catch(() => {}); }, [all]);
  const pref = ["USD", "EUR", "GBP", "JPY", "UGX", "TZS", "RWF", "ZAR"].map((c) => kes?.items.find((i) => i.currency === c)).filter((x): x is NonNullable<typeof x> => Boolean(x));
  return (
    <Shell mode="live" asOf={null}>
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
          <div className="mb-2 text-xs text-mute">Open these for the authoritative figures. Quantum AI links to them and does not copy their data.</div>
          {LINKS.map(([name, url, what]) => (
            <div key={url} className="border-t border-line py-2.5 first:border-t-0">
              <a href={url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium text-brand hover:underline">{name} &rarr;</a>
              <div className="text-xs text-mute">{what}</div>
            </div>))}
        </div>
      </div>

      <div className="card tone-brand text-sm text-fg2">
        <div className="mb-1 text-lg font-semibold">About NSE share prices</div>
        Prices for companies listed on the Nairobi Securities Exchange are licensed data. Quantum AI does not show them yet, because
        redistributing them needs a licence from the NSE. For live and historical NSE prices, use the exchange&apos;s own website or your broker.
        <div className="mt-2 text-xs text-mute">Educational only &mdash; not financial advice.</div>
      </div>
    </Shell>
  );
}
