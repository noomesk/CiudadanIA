/**
 * Tokens de diseño · espejo de referencia.
 *
 * IMPORTANTE: con Tailwind v4 lo que manda es el bloque `@theme` de `src/index.css`.
 * Si cambias un valor, cámbialo en los dos lugares.
 */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: "#1546a8", strong: "#0d2f73", soft: "#e8efff", fg: "#ffffff" },
        accent: { DEFAULT: "#f4b400", soft: "#fff6d6" },
        canvas: "#f4f6fa",
        surface: "#ffffff",
        line: "#dce3ee",
        ink: "#0f1f38",
        muted: "#52627c",
        danger: { DEFAULT: "#b42318", soft: "#fdecea" },
        success: { DEFAULT: "#157f3c", soft: "#e6f5ec" },
        warning: { DEFAULT: "#8a5a00", soft: "#fff3d1" },
      },
      fontFamily: { sans: ["system-ui", "Segoe UI", "Roboto", "sans-serif"] },
      fontSize: { base: ["1.0625rem", "1.6"] },
      borderRadius: { card: "1.25rem", button: "9999px" },
    },
  },
};
