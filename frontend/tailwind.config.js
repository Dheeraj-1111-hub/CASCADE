/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        obsidian: "#070b14",
        panel: "#0d1422",
        panel2: "#111a2d",
        borderline: "rgba(148, 163, 184, 0.14)",
      },
    },
  },
  plugins: [],
};
