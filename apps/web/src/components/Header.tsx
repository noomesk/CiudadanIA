import { Icon } from "./Icon";
import type { Ubicacion } from "../hooks/usePrefs";

type Props = {
  a11y: boolean;
  onToggleA11y: () => void;
  ubicacion: Ubicacion;
  onPickUbicacion: () => void;
  onHome: () => void;
  dark?: boolean;
};

/** Cabecera estilo Wokine: wordmark espaciado, enlace subrayado y botón píldora con contorno. */
export function Header({ a11y, onToggleA11y, ubicacion, onPickUbicacion, onHome, dark }: Props) {
  const fg = dark ? "text-white on-dark" : "text-night";
  return (
    <header className={`sticky top-0 z-30 transition-colors ${dark ? "bg-night/90" : "bg-canvas/85"} backdrop-blur-md ${fg}`}>
      <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-4 px-5 sm:h-20 sm:px-10">
        <button onClick={onHome} className="flex items-baseline text-[0.95rem] font-semibold uppercase tracking-[0.32em]" aria-label="EntiApp, ir al inicio">
          Entiapp<span className={`ml-0.5 inline-block size-2 rounded-full ${dark ? "bg-lime" : "bg-night"}`} aria-hidden="true" />
        </button>

        <nav className="ml-auto flex items-center gap-3 sm:gap-6" aria-label="Preferencias">
          <button
            onClick={onToggleA11y}
            aria-pressed={a11y}
            aria-label="Modo accesible: letra más grande"
            className={`flex items-center gap-1.5 text-sm font-medium link-line ${a11y ? "decoration-2" : "opacity-80 hover:opacity-100"}`}
          >
            <Icon name="type" className="size-4" strokeWidth={1.8} />
            <span>{a11y ? "Letra normal" : "Letra grande"}</span>
          </button>
          <button
            onClick={onPickUbicacion}
            aria-label="Cambiar municipio"
            className={`group flex max-w-[11rem] items-center gap-2 rounded-full border px-4 py-2.5 text-sm font-medium transition duration-300 sm:max-w-none sm:px-5 ${
              dark ? "border-white/60 hover:bg-white hover:text-night" : "border-night/70 hover:bg-night hover:text-white"
            }`}
          >
            <Icon name="pin" className="size-4 shrink-0" strokeWidth={1.8} />
            <span className="truncate">{ubicacion?.nombre ?? "¿Dónde vives?"}</span>
            <Icon name="arrow" className="hidden size-4 shrink-0 transition-transform group-hover:translate-x-0.5 sm:block" strokeWidth={1.8} />
          </button>
        </nav>
      </div>
    </header>
  );
}
