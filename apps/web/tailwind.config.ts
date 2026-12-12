/**
 * Tokens de diseño (placeholders).
 *
 * IMPORTANTE: con Tailwind v4 lo que manda es el bloque `@theme` de `src/index.css`.
 * Este archivo es un espejo de referencia de esos tokens; si cambias un valor,
 * cámbialo en los dos lugares (o carga este archivo con `@config` en index.css).
 */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: "#1d4ed8", fg: "#ffffff" },
        surface: { DEFAULT: "#ffffff", muted: "#f1f5f9", fg: "#0f172a" },
        danger: { DEFAULT: "#b91c1c", fg: "#ffffff" },
        success: { DEFAULT: "#15803d", fg: "#ffffff" },
      },
      fontFamily: { sans: ["system-ui", "Segoe UI", "Roboto", "sans-serif"] },
      fontSize: { base: ["1.125rem", "1.6"], lg: ["1.375rem", "1.5"], xl: ["1.75rem", "1.3"] },
      borderRadius: { card: "1rem", button: "9999px" },
    },
  },
};
