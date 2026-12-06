/** QUANTORA mark and wordmark. Colours follow the theme tokens (forest on ivory, mint on deep forest). */
export function LogoMark({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} fill="none" aria-hidden="true">
      <rect width="32" height="32" rx="8" className="fill-brand" />
      <circle cx="15.5" cy="15" r="7" className="stroke-onbrand" strokeWidth="2.4" />
      <path d="M18.5 18.5 L24 24" className="stroke-onbrand" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export default function Logo({ descriptor = false, className = "" }: { descriptor?: boolean; className?: string }) {
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <LogoMark />
      <div className="leading-none">
        <div className="font-display text-[17px] font-extrabold tracking-[0.16em] text-fg">QUANTORA</div>
        {descriptor && (
          <div className="mt-1.5 text-[8.5px] font-semibold uppercase leading-[1.35] tracking-[0.12em] text-mute">
            Quantitative Finance<br />&amp; AI Technology
          </div>
        )}
      </div>
    </div>
  );
}
