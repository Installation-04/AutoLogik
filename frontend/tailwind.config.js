const c = (n) => `rgb(var(--c-${n}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: { bg: c("bg"), panel: c("panel"), raised: c("raised"), line: c("line"), ink: c("ink"), muted: c("muted"), brand: c("brand"), ok: c("ok"), err: c("err"), warn: c("warn") },
      fontFamily: {
        sans: ["Inter", "Segoe UI Variable", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Cascadia Code", "Consolas", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
