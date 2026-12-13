import { useEffect, type ReactNode } from "react";
import { reportar } from "../api/metricas";
import type { Canal, Puerta, RouteCard } from "../api/protocol";
import { Icon } from "../components/Icon";
import { Button, Card, Eyebrow, Pill } from "../components/ui";
import type { Ubicacion } from "../hooks/usePrefs";
import {
  AyudaGratis, Checklist, ConciliacionCard, Explicacion, FundamentoLegal, Jurisprudencia, PorQue, SedeCard, TopBar,
  UrgenciaBanner, conciliation, shareRoute, speechSummary, tipoRuta, type TipoRuta,
} from "./ruta";
import { Seguimiento, type SeguirProps } from "./Seguimiento";

type Props = {
  card: RouteCard; text: string; streaming: boolean;
  ubicacion: Ubicacion; onPickUbicacion: () => void;
  onBack: () => void; onRestart: () => void;
  seguir: SeguirProps;
};

const TITULO: Record<TipoRuta, ReactNode> = {
  una: <>Tu <span className="serif-em">puerta</span></>,
  alternativas: <>Tu puerta y <span className="serif-em">otra opción</span></>,
  secuencia: <>Paso a <span className="serif-em">paso</span></>,
  paralelo: <>Dos puertas <span className="serif-em">al mismo tiempo</span></>,
  persona: <>Habla con <span className="serif-em">una persona</span></>,
};

const scrollTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

/** Acciones de cada puerta grande: sedes cerca y checklist. */
function DoorActions({ card }: { card: RouteCard }) {
  return (
    <div className="mt-5 flex flex-wrap gap-2">
      <Button icon="pin" onClick={() => scrollTo("sede")}>Ver sedes cerca de mí</Button>
      {card.que_llevar.length > 0 && <Button icon="list" variant="secondary" onClick={() => scrollTo("checklist")}>Checklist</Button>}
    </div>
  );
}

/** Canales oficiales en línea de las puertas (contrato §7.3): radicar o informarse sin ir. */
function EnLinea({ puertas }: { puertas: Puerta[] }) {
  const vistos = new Set<string>();
  const canales: Canal[] = [];
  for (const d of puertas) for (const c of d.en_linea ?? []) if (c.url && !vistos.has(c.url)) { vistos.add(c.url); canales.push(c); }
  if (!canales.length) return null;
  return (
    <div className="mt-5">
      <Eyebrow>También en línea</Eyebrow>
      <ul className="mt-3 grid gap-2">
        {canales.slice(0, 3).map((c) => (
          <li key={c.url}>
            <a href={c.url} target="_blank" rel="noreferrer" className="group flex items-center justify-between gap-3 rounded-2xl bg-white/70 px-4 py-3 transition hover:bg-white">
              <span>
                <span className="block leading-snug">{c.nombre}</span>
                <span className="text-sm text-muted">
                  {c.tipo === "radicar" ? "Puedes radicar aquí" : "Información oficial"}
                  {c.costo ? ` · ${c.costo}` : ""}{c.requiere_abogado ? ` · ${c.requiere_abogado}` : ""}
                </span>
              </span>
              <Icon name="arrow" className="size-5 shrink-0 -rotate-45 transition-transform group-hover:rotate-0" strokeWidth={1.8} />
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ConcPill({ card }: { card: RouteCard }) {
  const c = conciliation(card.conciliacion_previa);
  return c ? <Pill tone={c.tone === "warning" ? "warning" : "neutral"}>{c.short}</Pill> : null;
}

/** Tarjeta grande: la puerta protagonista, con su por qué y su norma. */
function BigDoor({ card, puertas, label, children }: { card: RouteCard; puertas: Puerta[]; label: string; children?: ReactNode }) {
  return (
    <Card tone="lime" className="sm:!p-10">
      <div className="flex flex-wrap items-center gap-2">
        <Eyebrow>{label}</Eyebrow>
        <span className="ml-auto"><ConcPill card={card} /></span>
      </div>
      <ul className="mt-4 flex flex-col gap-1">
        {puertas.map((d, i) => (
          <li key={d.codigo} className="text-[clamp(1.9rem,4.5vw,3.4rem)] leading-[1.02] tracking-[-0.03em]">
            {i > 0 && <span className="serif-em mr-2 text-[0.7em] opacity-70">o</span>}
            {d.nombre}
          </li>
        ))}
      </ul>
      {children}
      <div className="mt-6"><PorQue card={card} /></div>
      <EnLinea puertas={puertas} />
      <DoorActions card={card} />
    </Card>
  );
}

/** Tarjeta pequeña: "También puedes" / "Si no te resuelven". */
function SmallDoor({ eyebrow, title, hint }: { eyebrow: string; title: string; hint?: string }) {
  return (
    <Card className="!p-5 sm:!p-6">
      <Eyebrow>{eyebrow}</Eyebrow>
      <p className="mt-2 text-xl leading-snug tracking-tight">{title}</p>
      {hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
    </Card>
  );
}

/** Puertas pequeñas: máximo 2 a la vista; el resto se abre al tocar. */
function OtrasPuertas({ puertas, tambien = [] }: { puertas: Puerta[]; tambien?: Puerta[] }) {
  const all = [...tambien.map((d) => ({ d, eyebrow: "También puedes" })), ...puertas.map((d) => ({ d, eyebrow: "También te pueden atender" }))];
  if (!all.length) return null;
  const visible = all.slice(0, 2);
  const rest = all.slice(2).map((x) => x.d);
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        {visible.map(({ d, eyebrow }) => <SmallDoor key={d.codigo} eyebrow={eyebrow} title={d.nombre} />)}
      </div>
      {rest.length > 0 && (
        <details className="group rounded-card bg-surface p-5">
          <summary className="flex cursor-pointer list-none items-center justify-between [&::-webkit-details-marker]:hidden">
            <span>{rest.length === 1 ? "Ver otra opción para tu caso" : `Ver otras ${rest.length} opciones para tu caso`}</span>
            <Icon name="plus" className="size-5 transition group-open:rotate-45" />
          </summary>
          <ul className="mt-3 flex flex-wrap gap-2">{rest.map((d) => <li key={d.codigo}><Pill tone="outline" className="cursor-default transition-colors duration-200 hover:border-lime hover:bg-lime hover:text-night">{d.nombre}</Pill></li>)}</ul>
        </details>
      )}
    </>
  );
}

/** Paso de la secuencia: solo el primero se destaca. */
function Step({ n, title, hint, last, active }: { n: number; title: string; hint: string; last?: boolean; active?: boolean }) {
  return (
    <li className="grid grid-cols-[2.5rem_1fr] gap-x-4">
      <span className="flex flex-col items-center">
        <span className={`grid size-10 place-items-center rounded-full text-sm font-semibold ${active ? "bg-night text-lime" : "border border-night/25"}`}>{n}</span>
        {!last && <span className="w-px flex-1 bg-night/20" />}
      </span>
      <div className={last ? "" : "pb-6"}>
        <p className="text-sm text-muted">{hint}</p>
        <p className={`mt-0.5 leading-snug tracking-tight ${active ? "text-2xl" : "text-xl"}`}>{title}</p>
      </div>
    </li>
  );
}

/** Pantalla 3 · Tus puertas: se dibuja según el tipo de ruta. */
/** "Volver a mi situación" por voz (en una emergencia, el botón de atrás lleva al chat). */
const A_SITUACION = [/\b(volver|ver|regresar)\s+(a\s+)?(mi|la)\s+situacion\b/];

export function PuertasScreen({ card, text, streaming, ubicacion, onPickUbicacion, onBack, onRestart, seguir }: Props) {
  const tipo = tipoRuta(card);
  // En voz, al llegar se dice la respuesta corta de la API (contrato §6.7); si no llegó, el resumen de la tarjeta.
  const intro = !streaming && text.trim() ? text.trim() : speechSummary(card);
  const dane = ubicacion?.kind === "municipio" ? ubicacion.codigo_dane : undefined;
  // Métricas: una vez por apertura de "Tus puertas" (no en cada render ni al cambiar de municipio).
  useEffect(() => { reportar({ tipo: "abrir_puertas", codigo_dane: dane }); }, []);

  return (
    <div className="mx-auto flex max-w-[1100px] flex-col gap-3 px-3 pb-3 sm:gap-4 sm:px-10">
      <TopBar onBack={onBack} onRestart={onRestart} onShare={() => void shareRoute(card)} backLabel="Tu situación" />
      <UrgenciaBanner card={card} />

      <header id="puertas" className="scroll-mt-20 px-2 pb-2 pt-4 animate-fade-up">
        <Eyebrow>Tus puertas · {card.submateria}</Eyebrow>
        <h1 className="mt-3 text-[clamp(2.4rem,6vw,4.6rem)] font-normal leading-[0.98] tracking-[-0.04em]">{TITULO[tipo]}</h1>
      </header>

      {tipo === "persona" && (
        <>
          <Card tone="cream">
            <p className="text-2xl leading-tight tracking-tight">Te orientan <span className="serif-em">gratis</span>: {card.remitir_a_persona?.a_quien ?? "personería o consultorio jurídico"}.</p>
            <p className="mt-2">{card.remitir_a_persona?.motivo ?? "No tenemos certeza de la ruta para tu caso; una persona puede revisarlo contigo."}</p>
          </Card>
          <p className="px-2 pt-2 text-sm text-muted">Mientras tanto, esta es la ruta que más se parece a tu caso:</p>
          <BigDoor card={card} puertas={card.primera_puerta} label="Tu primera puerta" />
          <OtrasPuertas puertas={card.otras_puertas} />
        </>
      )}

      {tipo === "una" && (
        <>
          <BigDoor card={card} puertas={card.primera_puerta} label="Tu primera puerta" />
          <OtrasPuertas puertas={card.otras_puertas} />
        </>
      )}

      {tipo === "alternativas" && (
        <>
          <BigDoor card={card} puertas={card.primera_puerta.slice(0, 1)} label="Tu primera puerta" />
          <OtrasPuertas tambien={card.primera_puerta.slice(1)} puertas={card.otras_puertas} />
        </>
      )}

      {tipo === "paralelo" && (
        <>
          <BigDoor card={card} puertas={card.primera_puerta} label="1 · Lo que te protege" />
          <Card tone="lime">
            <Eyebrow>2 · Al mismo tiempo, si quieres</Eyebrow>
            <p className="mt-3 text-[clamp(1.6rem,3.6vw,2.6rem)] leading-[1.05] tracking-[-0.03em]">{card.otras_puertas[0]?.nombre}</p>
          </Card>
          <OtrasPuertas puertas={card.otras_puertas.slice(1)} />
        </>
      )}

      {tipo === "secuencia" && (
        <>
          <Card>
            <ol>
              <Step n={1} active title={card.paso_previo ?? ""} hint="Primero" />
              <Step n={2} title={card.primera_puerta.map((d) => d.nombre).join(" o ")} hint="Si no te resuelven, tu puerta" last={!card.si_no_hay_acuerdo} />
              {card.si_no_hay_acuerdo && <Step n={3} title={card.si_no_hay_acuerdo} hint="Si aún no hay solución" last />}
            </ol>
          </Card>
          <BigDoor card={card} puertas={card.primera_puerta} label="Tu puerta (paso 2)" />
          <OtrasPuertas puertas={card.otras_puertas} />
        </>
      )}

      <div className="grid items-start gap-3 sm:gap-4 lg:grid-cols-2">
        <div id="conciliacion" className="scroll-mt-24 empty:hidden"><ConciliacionCard card={card} /></div>
        <Checklist card={card} id="checklist" />
      </div>
      <SedeCard card={card} ubicacion={ubicacion} onPickUbicacion={onPickUbicacion} id="sede" />
      <div id="explicacion" className="scroll-mt-24 empty:hidden"><Explicacion card={card} text={text} streaming={streaming} habla={seguir.habla} /></div>
      <Jurisprudencia card={card} id="jurisprudencia" />
      <FundamentoLegal card={card} />
      <AyudaGratis card={card} />
      <Seguimiento {...seguir} donde="puertas" intro={intro}
        comandos={A_SITUACION.map((patron) => ({ patron, accion: onBack }))} />
    </div>
  );
}
