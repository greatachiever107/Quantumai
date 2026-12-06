"use client";
import { useEffect, useState } from "react";

export type Theme = "dark" | "light";

export function useTheme(): Theme {
  const [t, setT] = useState<Theme>("dark");
  useEffect(() => {
    const el = document.documentElement;
    const read = () => setT(el.classList.contains("dark") ? "dark" : "light");
    read();
    const mo = new MutationObserver(read);
    mo.observe(el, { attributes: true, attributeFilter: ["class"] });
    return () => mo.disconnect();
  }, []);
  return t;
}

export const chartColors = (t: Theme) =>
  t === "dark"
    ? { text: "#92A69E", grid: "#1F3A34", up: "#70CD98", down: "#EC7668", sma20: "#80C4D6", sma50: "#E8BA60" }
    : { text: "#5C6C66", grid: "#E0D9CA", up: "#1C7850", down: "#AC3630", sma20: "#1F687C", sma50: "#966010" };
