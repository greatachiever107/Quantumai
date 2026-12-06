import "@fontsource-variable/inter";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import { JetBrains_Mono, Manrope } from "next/font/google";
import type { ReactNode } from "react";
import Gate from "@/components/Gate";

// Self-hosted at build time by next/font (no runtime request to Google, no new npm dependency).
const display = Manrope({ subsets: ["latin"], variable: "--font-display", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono", display: "swap" });

export const metadata: Metadata = {
  applicationName: "QUANTORA",
  title: { default: "QUANTORA | Quantitative Finance & AI Technology", template: "%s | QUANTORA" },
  description: "Quantitative finance and machine-learning research: volatility forecasts, risk analytics and market data tools. Educational only; not financial advice.",
};
export const viewport: Viewport = {
  themeColor: [{ media: "(prefers-color-scheme: light)", color: "#F5F0E6" }, { media: "(prefers-color-scheme: dark)", color: "#0A1815" }],
};

const THEME_INIT = `try{var t=localStorage.getItem('theme');if(!t){t=window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}document.documentElement.classList.toggle('dark',t==='dark')}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${mono.variable}`} suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_INIT }} /></head>
      <body className="font-sans">
        <a href="#main" className="skip-link">Skip to content</a>
        {children}<Gate />
      </body>
    </html>
  );
}
