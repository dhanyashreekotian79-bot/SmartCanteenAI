import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          DEFAULT: "#173D30",
          deep: "#102B22",
          mid: "#1F503F",
          soft: "#28614D",
        },
        sage: {
          DEFAULT: "#6E9D72",
          light: "#8CB58F",
          tint: "#EBF3EC",
          dark: "#4E7A52",
        },
        cream: {
          DEFAULT: "#F5F1E7",
          light: "#FAF8F2",
          deep: "#EAE2D0",
          border: "#E1D8C5",
        },
        amber: {
          harvest: "#E9A45B",
          deep: "#D4883C",
          tint: "#FCF1E4",
        },
        surface: {
          DEFAULT: "#FFFFFF",
          muted: "#F7F9F7",
          border: "#E3E9E5",
        },
        charcoal: {
          DEFAULT: "#26332C",
          muted: "#56665E",
          subtle: "#7D8C84",
        },
        danger: {
          DEFAULT: "#B84A39",
          tint: "#FAECE9",
        },
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
      },
      fontFamily: {
        display: ["Manrope", "system-ui", "sans-serif"],
        sans: ["DM Sans", "system-ui", "sans-serif"],
      },
      borderRadius: {
        lg: "0.9rem",
        md: "0.65rem",
        sm: "0.45rem",
        xl: "1.2rem",
        "2xl": "1.5rem",
      },
      boxShadow: {
        soft: "0 2px 12px rgba(23, 61, 48, 0.06)",
        card: "0 8px 28px rgba(23, 61, 48, 0.08)",
        hover: "0 14px 36px rgba(23, 61, 48, 0.12)",
        panel: "0 1px 4px rgba(23, 61, 48, 0.06)",
      },
    },
  },
  plugins: [],
};

export default config;
