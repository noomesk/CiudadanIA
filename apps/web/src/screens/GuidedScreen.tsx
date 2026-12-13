import { useState } from "react";
import taxonomia from "../mocks/taxonomia-guiada.json";
import { Icon, type IconName } from "../components/Icon";

type Sub = { id: string; nombre: string; ejemplos: string };
type Rama = { id: string; rama: string; que_cubre: string; submaterias: Sub[] };
const RAMAS = (taxonomia as { ramas: Rama[] }).ramas;

const ICONS: Record<string, IconName> = {
  FAM: "person", LAB: "list", SSO: "shield", CIV: "door", COM: "gift", PEN: "alert", POL: "speaker",
  ADM: "scale", SPD: "refresh", CON: "scale", VIC: "shield", AGR: "pin", AMB: "pin", PNT: "door",
};

/** Modo guiado: la persona elige tema y subtema (taxonomía del equipo de Derecho). */
export function GuidedScreen({ onPick, onBack }: { onPick: (relato: string) => void; onBack: () => void }) {
  const [rama, setRama] = useState<Rama | null>(null);

  return (
    <div className="flex flex-col gap-4">
      <button onClick={rama ? () => setRama(null) : onBack} className="flex items-center gap-2 self-start font-semibold text-primary">
        <Icon name="back" className="size-5" /> {rama ? "Todos los temas" : "Volver"}
      </button>

      {!rama ? (
        <>
          <h1 className="text-2xl font-extrabold text-primary-strong">¿Sobre qué es tu problema?</h1>
          <div className="grid grid-cols-2 gap-3">
            {RAMAS.map((r) => (
              <button key={r.id} onClick={() => setRama(r)}
                className="flex min-h-28 flex-col items-start gap-2 rounded-card bg-surface p-4 text-left shadow-card transition hover:ring-2 hover:ring-primary/40">
                <span className="grid size-10 place-items-center rounded-full bg-primary-soft text-primary">
                  <Icon name={ICONS[r.id] ?? "door"} className="size-5" />
                </span>
                <span className="font-bold leading-snug">{r.rama}</span>
              </button>
            ))}
          </div>
        </>
      ) : (
        <>
          <div>
            <h1 className="text-2xl font-extrabold text-primary-strong">{rama.rama}</h1>
            <p className="mt-1 text-muted">{rama.que_cubre}</p>
          </div>
          <ul className="flex flex-col gap-2">
            {rama.submaterias.map((s) => (
              <li key={s.id}>
                <button onClick={() => onPick(s.ejemplos.split(";")[0].trim())}
                  className="flex w-full items-center gap-3 rounded-card bg-surface p-4 text-left shadow-card hover:ring-2 hover:ring-primary/40">
                  <span>
                    <span className="block font-bold">{s.nombre}</span>
                    <span className="text-sm text-muted">{s.ejemplos}</span>
                  </span>
                  <Icon name="chevron" className="ml-auto size-5 shrink-0 text-primary" />
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
