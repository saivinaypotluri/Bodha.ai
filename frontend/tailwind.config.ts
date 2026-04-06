import type { Config } from "tailwindcss";
import plugin from "tailwindcss/plugin";

export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1c1917",
        cream: "#faf8f2",
        paper: "#fffef7",
        accent: {
          yellow: "#fde047",
          coral: "#fb7185",
          mint: "#4ade80",
          sky: "#60a5fa",
          lavender: "#c084fc",
        },
      },
      fontFamily: {
        display: ["Caveat", "cursive"],
        body: ["Kalam", "cursive"],
      },
      boxShadow: {
        sketch: "3px 3px 0 0 currentColor",
      },
      borderRadius: {
        sketch: "4px 12px 8px 6px",
      },
    },
  },
  plugins: [
    plugin(function ({ addComponents }) {
      addComponents({
        ".sketch-box": {
          "@apply rounded-sketch border-2 border-ink shadow-sketch": {},
        },
      });
    }),
  ],
} satisfies Config;
