import { useState } from "react";
import taxonomia from "../mocks/taxonomia-guiada.json";
import { BottomNav } from "../components/BottomNav";
import { Icon } from "../components/Icon";
import { ArrowRow, Eyebrow } from "../components/ui";
import { openChat } from "../lib/router";

type Sub = { id: string; nombre: string; ejemplos: string };
type Rama = { id: string; rama: string; que_cubre: string; submaterias: Sub[] };
const RAMAS = (taxonomia as { ramas: Rama[] }).ramas;

type Props = { onPick: (relato: string) => void; onBack: () => void; initialRama?: string };

/** Modo guiado: la persona elige tema y subtema (taxonomía del equipo de Derecho). */
export function GuidedScreen({ onPick, onBack, initialRama }: Props) {
  const [rama, setRama] = useState<Rama | null>(() => RAMAS.find((r) => r.id === initialRama) ?? null);
  const pad = (n: number) => String(n + 1).padStart(2, "0");

  return (
    <div className="mx-auto max-w-[1100px] px-5 pb-36 pt-6 sm:px-10">
      <button onClick={rama ? () => setRama(null) : onBack} className="group flex items-center gap-2 text-sm font-medium link-line">
        <Icon name="back" className="size-4 transition-transform group-hover:-translate-x-1" strokeWidth={1.8} />
        {rama ? "Todos los temas" : "Volver al inicio"}
      </button>

      {!rama ? (
        <>
          <header className="mt-10 animate-fade-up">
            <Eyebrow>Modo guiado · {RAMAS.length} temas</Eyebrow>
            <h1 className="mt-4 text-[clamp(2.8rem,8vw,6.5rem)] font-normal leading-[0.95] tracking-[-0.04em]">
              ¿Sobre qué es tu <span className="serif-em">problema</span>?
            </h1>
          </header>
          <div className="mt-10 border-b border-night/15">
            {RAMAS.map((r, i) => (
              <ArrowRow key={r.id} index={pad(i)} title={r.rama} hint={`${r.submaterias.length} situaciones`} onClick={() => setRama(r)} />
            ))}
          </div>
        </>
      ) : (
        <>
          <header className="mt-10 animate-fade-up" key={rama.id}>
            <Eyebrow>Tema</Eyebrow>
            <h1 className="mt-4 text-[clamp(2.6rem,7vw,5.5rem)] font-normal leading-[0.95] tracking-[-0.04em]">{rama.rama}</h1>
            <p className="mt-5 max-w-2xl text-lg text-muted">{rama.que_cubre}</p>
          </header>
          <p className="mt-10 text-sm text-muted">Elige lo que más se parece a tu caso:</p>
          <div className="mt-2 border-b border-night/15">
            {rama.submaterias.map((s, i) => (
              <ArrowRow key={s.id} index={pad(i)} title={s.nombre} hint={s.ejemplos} onClick={() => onPick(s.ejemplos.split(";")[0].trim())} />
            ))}
          </div>
        </>
      )}

      <BottomNav
        tabs={[
          { key: "caso", label: "Contar mi caso", onClick: () => openChat() },
          { key: "tema", label: "Elegir tema", onClick: () => setRama(null) },
        ]}
        active="tema"
      />
    </div>
  );
}
