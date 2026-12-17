const c = (n) => `rgb(var(--c-${n}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: { bg: c("bg"), panel: c("panel"), raised: c("raised"), line: c("line"), ink: c("ink"), muted: c("muted"), brand: c("brand"), ctl: c("ctl"), "on-brand": c("on-brand"), ok: c("ok"), err: c("err"), warn: c("warn") },
      // Géométrie Windows 11 : contrôles 4 px, volets et boîtes de dialogue 8 px
      borderRadius: { md: "3px", lg: "4px", xl: "8px", "2xl": "8px" },
      fontFamily: {
        sans: ["Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Cascadia Code", "Consolas", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
