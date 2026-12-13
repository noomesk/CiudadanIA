import { Icon } from "./Icon";
import type { Ubicacion } from "../hooks/usePrefs";

type Props = {
  a11y: boolean;
  onToggleA11y: () => void;
  ubicacion: Ubicacion;
  onPickUbicacion: () => void;
  onHome: () => void;
};

export function Header({ a11y, onToggleA11y, ubicacion, onPickUbicacion, onHome }: Props) {
  return (
    <header className="sticky top-0 z-20 border-b border-white/10 bg-canvas/95 text-white backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1280px] items-center gap-3 px-4 sm:px-8">
        <button onClick={onHome} className="flex items-center gap-2.5 font-bold" aria-label="Ir al inicio">
          <span className="grid size-8 place-items-center rounded-lg bg-white text-sm font-black text-canvas">
            eA
          </span>
          <span className="text-xl leading-none">entiapp</span>
        </button>
        <div className="ml-auto flex items-center gap-2">
          <button
            onClick={onPickUbicacion}
            className="flex max-w-[10rem] items-center gap-1 rounded-full border border-white/15 bg-surface px-3 py-2 text-sm font-semibold text-white hover:bg-white/10 sm:max-w-none"
            aria-label="Cambiar municipio"
          >
            <Icon name="pin" className="size-4 shrink-0" />
            <span className="truncate">{ubicacion?.nombre ?? "¿Dónde vives?"}</span>
          </button>
          <button
            onClick={onToggleA11y}
            aria-pressed={a11y}
            className={`flex items-center gap-1 rounded-full border px-3 py-2 text-sm font-bold ${a11y ? "border-accent bg-accent text-canvas" : "border-white/15 bg-surface text-white hover:bg-white/10"}`}
            aria-label="Modo accesible: letra más grande"
          >
            <Icon name="type" className="size-4" />
            A+
          </button>
        </div>
      </div>
      <div className="mx-auto max-w-[1280px] px-4 sm:px-8">
        <div className="inline-flex items-center gap-2 rounded-b-xl bg-accent px-4 py-2 text-xs font-bold text-canvas sm:text-sm">
          <span>LegalApp + orientación ciudadana</span>
          <span aria-hidden="true">·</span>
          <span className="hidden sm:inline">Rutas claras, gratuitas y verificadas</span>
        </div>
      </div>
    </header>
  );
}
