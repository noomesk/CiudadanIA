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
    <header className="sticky top-0 z-20 bg-primary text-primary-fg">
      <div className="mx-auto flex max-w-xl items-center gap-3 px-4 py-3">
        <button onClick={onHome} className="flex items-center gap-2 font-bold" aria-label="Ir al inicio">
          <span className="grid size-9 place-items-center rounded-xl bg-accent text-primary-strong">
            <Icon name="door" className="size-5" strokeWidth={2.4} />
          </span>
          <span className="text-lg leading-none">
            Ciudadan<span className="text-accent">IA</span>
          </span>
        </button>
        <div className="ml-auto flex items-center gap-2">
          <button
            onClick={onPickUbicacion}
            className="flex max-w-[9.5rem] items-center gap-1 rounded-full bg-white/12 px-3 py-2 text-sm font-semibold hover:bg-white/20"
            aria-label="Cambiar municipio"
          >
            <Icon name="pin" className="size-4 shrink-0" />
            <span className="truncate">{ubicacion?.nombre ?? "¿Dónde vives?"}</span>
          </button>
          <button
            onClick={onToggleA11y}
            aria-pressed={a11y}
            className={`flex items-center gap-1 rounded-full px-3 py-2 text-sm font-bold ${a11y ? "bg-accent text-primary-strong" : "bg-white/12 hover:bg-white/20"}`}
            aria-label="Modo accesible: letra más grande"
          >
            <Icon name="type" className="size-4" />
            A+
          </button>
        </div>
      </div>
    </header>
  );
}
