// QUANTORA design tokens. Semantic colours read CSS variables (see app/globals.css) so light/dark switch
// without touching components. `forest`, `mint` and `ivory` are the fixed brand colours.
const c = (n) => `rgb(var(--${n}) / <alpha-value>)`;
module.exports = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: {
    fontFamily: {
      sans: ['"Inter Variable"', "Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
      display: ["var(--font-display)", '"Inter Variable"', "system-ui", "sans-serif"],
      mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
    },
    colors: {
      forest: "#183B35", mint: "#B9E5D2", ivory: "#F5F0E6",
      bg: c("bg"), panel: c("panel"), line: c("line"), mute: c("mute"), fg: c("fg"), fg2: c("fg2"),
      up: c("up"), down: c("down"), ai: c("ai"), brand: c("brand"), onbrand: c("onbrand"), warn: c("warn"), info: c("info"),
    },
  } },
  plugins: [],
};
