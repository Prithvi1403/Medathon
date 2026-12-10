/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        clinical: {
          bg: "rgb(var(--clinical-bg) / <alpha-value>)",
          surface: "rgb(var(--clinical-surface) / <alpha-value>)",
          panel: "rgb(var(--clinical-panel) / <alpha-value>)",
          elevated: "rgb(var(--clinical-elevated) / <alpha-value>)",
          border: "rgb(var(--clinical-border) / <alpha-value>)",
          borderStrong: "rgb(var(--clinical-border-strong) / <alpha-value>)",
          cyan: "rgb(var(--clinical-cyan) / <alpha-value>)",
          blue: "rgb(var(--clinical-blue) / <alpha-value>)",
          text: "rgb(var(--clinical-text) / <alpha-value>)",
          muted: "rgb(var(--clinical-muted) / <alpha-value>)",
          subtle: "rgb(var(--clinical-subtle) / <alpha-value>)",
          success: "rgb(var(--clinical-success) / <alpha-value>)",
          warning: "rgb(var(--clinical-warning) / <alpha-value>)",
          danger: "rgb(var(--clinical-danger) / <alpha-value>)",
        },
      },
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          '"SF Pro Display"',
          '"SF Pro Text"',
          '"Helvetica Neue"',
          "Helvetica",
          "Arial",
          "sans-serif",
        ],
        mono: ["ui-monospace", '"SF Mono"', "Menlo", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
