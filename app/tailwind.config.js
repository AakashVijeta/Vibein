/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        "bg-base":        "var(--bg-base)",
        "bg-surface":     "var(--bg-surface)",
        "bg-elevated":    "var(--bg-elevated)",
        "accent":         "var(--accent-primary)",
        "accent-warm":    "var(--accent-warm)",
        "text-primary":   "var(--text-primary)",
        "text-secondary": "var(--text-secondary)",
        "text-muted":     "var(--text-muted)",
        "border-subtle":  "var(--border-subtle)",
        "border-active":  "var(--border-active)",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
      },
      borderRadius: { card: "12px", btn: "8px", chip: "6px" },
      boxShadow: {
        glow: "0 0 0 1px var(--border-active), 0 0 24px 0 var(--glow)",
      },
    },
  },
  plugins: [],
};
