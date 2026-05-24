/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 900: "#0f172a", 800: "#1e293b", 700: "#334155", 500: "#64748b", 300: "#cbd5e1" },
        accent: { DEFAULT: "#2563eb", soft: "#dbeafe" },
        signal: { high: "#16a34a", mid: "#ca8a04", low: "#94a3b8", down: "#dc2626" },
      },
      fontFamily: {
        sans: ["-apple-system", "BlinkMacSystemFont", "PingFang SC", "Microsoft YaHei", "sans-serif"],
      },
    },
  },
  plugins: [],
};
