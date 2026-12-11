import type { Metadata } from "next";
import type { ReactNode } from "react";
import DashboardChrome from "@/components/DashboardChrome";

// The signed-in area should not be indexed by search engines.
export const metadata: Metadata = { robots: { index: false, follow: false } };

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return <DashboardChrome>{children}</DashboardChrome>;
}
