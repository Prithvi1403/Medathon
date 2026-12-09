/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        clinical: {
          bg: "#070B14",
          surface: "#0D1422",
          panel: "#111A2C",
          elevated: "#162238",
          border: "#1E2D45",
          borderStrong: "#2B3F5E",
          cyan: "#22D3EE",
          blue: "#3B82F6",
          text: "#E6EDF7",
          muted: "#8B9BB4",
          subtle: "#5D6F8A",
          success: "#10B981",
          warning: "#F59E0B",
          danger: "#EF4444",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["JetBrains Mono", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
