// Tarjetas pequeñas dentro del chat: la puerta, dónde queda, qué llevar, si hay que conciliar y el caso.
// Muestran solo datos de la tarjeta de ruta (taxonomía, reglas y directorio; nunca la IA) y llevan a
// la parte de "Tus puertas" donde está el detalle.
import type { ReactNode } from "react";
import type { RouteCard, SeccionRuta } from "../api/protocol";
import { Icon, type IconName } from "../components/Icon";
import { fromApi, parseTelefono } from "../lib/telefono";
import { useLlamar } from "./llamar";
import { desdeSede, reportar } from "../api/metricas";
import { concDetail, conciliation, isEmergencia, mapsUrl, useChecklist } from "./ruta";

type Acceso = { seccion: SeccionRuta; label: string; icon: IconName };

/** Los accesos que tienen datos en esta tarjeta. */
export function accesos(card: RouteCard): Acceso[] {
  const xs: Acceso[] = [];
  if (card.primera_puerta.length) xs.push({ seccion: "puertas", label: "Tu puerta", icon: "door" });
  if (card.primera_puerta.length) xs.push({ seccion: "sede", label: "Dónde queda", icon: "pin" });
  if (card.que_llevar.length) xs.push({ seccion: "checklist", label: "Qué llevar", icon: "list" });
  if (!isEmergencia(card) && conciliation(card.conciliacion_previa)) xs.push({ seccion: "conciliacion", label: "¿Conciliar antes?", icon: "handshake" });
  xs.push({ seccion: "explicacion", label: "Tu caso", icon: "scale" });
  return xs;
}

/** Fila de accesos rápidos bajo la ruta lista: cada uno abre su tarjeta en el chat. */
export function AccesosRuta({ card, onAbrir }: { card: RouteCard; onAbrir: (s: SeccionRuta) => void }) {
  const xs = accesos(card);
  if (!xs.length) return null;
  return (
    <div className="mt-3 flex flex-wrap justify-center gap-2" role="group" aria-label="Ver partes de tu ruta">
      {xs.map((a) => (
        <button key={a.seccion} type="button" onClick={() => { if (a.seccion === "sede" && card.sede) reportar({ tipo: "clic_sede", ...desdeSede(card) }); onAbrir(a.seccion); }}
          className="inline-flex min-h-11 items-center gap-2 rounded-full bg-white/10 px-4 text-sm transition hover:bg-white hover:text-night">
          <Icon name={a.icon} className="size-4" strokeWidth={1.7} /> {a.label}
        </button>
      ))}
    </div>
  );
}

type Props = {
  card: RouteCard;
  seccion: SeccionRuta;
  /** Ver el detalle en "Tus puertas". */
  onVer: (s: SeccionRuta) => void;
  /** Elegir el municipio para saber qué sede corresponde. */
  onUbicacion: () => void;
};

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Una tarjeta pequeña con la parte de la ruta que se preguntó. */
export function MiniTarjeta({ card, seccion, onVer, onUbicacion }: Props) {
  const ver = (label = "Ver en mis opciones") => (
    <button type="button" onClick={() => onVer(seccion)} className="mt-3 inline-flex min-h-10 items-center gap-1.5 text-sm font-medium link-line hover:opacity-70">
      {label} <Icon name="arrow" className="size-4" strokeWidth={1.8} />
    </button>
  );
  const body = {
    puertas: () => <Puerta card={card} />,
    sede: () => <Sede card={card} onUbicacion={onUbicacion} />,
    checklist: () => <Llevar card={card} />,
    conciliacion: () => <Conciliar card={card} />,
    explicacion: () => <Caso card={card} />,
  }[seccion]();
  return (
    <section className="w-full animate-fade-up rounded-[1.25rem] bg-cream p-4 text-left text-night" aria-label={TITULO[seccion]}>
      <p className="text-[0.68rem] font-medium uppercase tracking-[0.16em] text-night/60">{TITULO[seccion]}</p>
      {body}
      {ver()}
    </section>
  );
}

const TITULO: Record<SeccionRuta, string> = {
  puertas: "Tu puerta", sede: "Dónde queda", checklist: "Qué llevar", conciliacion: "¿Hay que conciliar antes?", explicacion: "Tu caso",
};

function Puerta({ card }: { card: RouteCard }) {
  const [p, ...alternativas] = card.primera_puerta;
  const canal = card.primera_puerta.flatMap((d) => d.en_linea ?? []).find((c) => c.url);
  if (!p) return <p className="mt-1">No tengo una puerta para tu caso.</p>;
  return (
    <>
      {card.paso_previo && <p className="mt-1 text-sm text-night/70">Antes: {card.paso_previo}</p>}
      <p className="mt-1 text-lg font-medium leading-snug">{p.nombre}</p>
      {alternativas.length > 0 && <p className="text-sm text-night/70">o {alternativas.map((d) => d.nombre).join(" o ")}</p>}
      {p.que_atiende && <p className="mt-1.5 text-[0.95rem] leading-snug">Atiende {p.que_atiende.charAt(0).toLowerCase() + p.que_atiende.slice(1)}</p>}
      {canal?.url && (
        <a href={canal.url} target="_blank" rel="noreferrer" className="mt-2 inline-block text-sm link-line hover:opacity-70">
          {canal.tipo === "radicar" ? "Radicar en línea" : "Ver en línea"}: {canal.nombre}
        </a>
      )}
    </>
  );
}

function Sede({ card, onUbicacion }: { card: RouteCard; onUbicacion: () => void }) {
  const s = card.sede;
  const { onCall, dialog } = useLlamar();
  if (!s) {
    return (
      <>
        <p className="mt-1">Dime en qué municipio estás y te muestro la sede más cercana. No guardamos tu ubicación.</p>
        <button type="button" onClick={onUbicacion} className="mt-2 inline-flex min-h-10 items-center gap-1.5 rounded-full bg-night px-4 text-sm text-white hover:bg-night-3">
          <Icon name="pin" className="size-4" strokeWidth={1.8} /> Elegir mi municipio
        </button>
      </>
    );
  }
  const tel = s.telefonos ? (s.telefonos[0] ? fromApi(s.telefonos[0]) : null) : parseTelefono(s.telefono);
  const llegar = s.como_llegar?.transporte_publico || (s.direccion ? mapsUrl(`${s.direccion}, ${s.municipio}, Colombia`) : "");
  return (
    <>
      <p className="mt-1 font-medium leading-snug">{s.nombre}</p>
      {s.direccion && <Linea icon="pin">{s.direccion}, {s.municipio}{s.distancia_km != null ? ` · ${s.distancia_km} km` : ""}</Linea>}
      {s.horario && <Linea icon="clock">{s.horario}</Linea>}
      <div className="mt-2.5 flex flex-wrap gap-2">
        {llegar && <a href={llegar} onClick={() => reportar({ tipo: "como_llegar", ...desdeSede(card) })} target="_blank" rel="noreferrer" className="inline-flex min-h-10 items-center rounded-full bg-night px-4 text-sm text-white hover:bg-night-3">Cómo llegar</a>}
        {tel && (
          <a href={tel.href ?? `tel:${tel.tel}`} onClick={(e) => { reportar({ tipo: "llamar_sede", ...desdeSede(card) }); onCall(tel, s.nombre)(e); }} className="inline-flex min-h-10 items-center gap-1.5 rounded-full border border-night/30 px-4 text-sm hover:bg-night hover:text-white">
            <Icon name="phone" className="size-4" strokeWidth={1.8} /> Llamar
          </a>
        )}
      </div>
      {dialog}
    </>
  );
}

function Llevar({ card }: { card: RouteCard }) {
  const { checked, toggle } = useChecklist(card);
  if (!card.que_llevar.length) return <p className="mt-1">Para tu caso no tengo una lista de documentos. Pregunta en la entidad antes de ir.</p>;
  return (
    <>
      <ul className="mt-1">
        {card.que_llevar.map((item, i) => {
          const on = checked.includes(i);
          return (
            <li key={i}>
              <label className="flex cursor-pointer items-start gap-2.5 py-1.5">
                <input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-night" checked={on} onChange={() => toggle(i)} />
                <span className={`leading-snug ${on ? "text-night/50 line-through" : ""}`}>{item}</span>
              </label>
            </li>
          );
        })}
      </ul>
      {card.plazo && <p className="mt-2 text-sm"><strong className="font-medium">Plazo:</strong> {card.plazo}</p>}
      {card.abogado && <p className="mt-1 text-sm"><strong className="font-medium">¿Abogado?</strong> {cap(card.abogado)}</p>}
    </>
  );
}

function Conciliar({ card }: { card: RouteCard }) {
  const c = conciliation(card.conciliacion_previa);
  const det = concDetail(card);
  const gratis = card.conciliacion?.gratuitos.length ?? 0;
  return (
    <>
      <p className="mt-1 text-lg font-medium leading-snug">{c ? c.label : "No tengo ese dato para tu caso."}</p>
      {det && <p className="mt-1 text-[0.95rem] leading-snug">{det}</p>}
      {gratis > 0 && <p className="mt-1.5 text-sm">Hay {gratis === 1 ? "un centro" : `${gratis} centros`} para conciliar gratis cerca de ti.</p>}
    </>
  );
}

function Caso({ card }: { card: RouteCard }) {
  const exp = card.explicacion;
  return (
    <>
      <p className="mt-1 text-lg font-medium leading-snug">{card.submateria}</p>
      <p className="text-sm text-night/70">{card.rama}</p>
      {exp?.texto && <p className="mt-1.5 line-clamp-4 text-[0.95rem] leading-snug">{exp.texto}</p>}
      {card.jurisprudencia?.[0] && (
        <p className="mt-1.5 text-sm">
          La Corte Constitucional ya resolvió un caso parecido:{" "}
          <a href={card.jurisprudencia[0].url} target="_blank" rel="noreferrer" className="link-line hover:opacity-70">sentencia {card.jurisprudencia[0].numero}</a>.
        </p>
      )}
      {card.documento && <p className="mt-1.5 text-sm">Tu documento: {card.documento.tipo_documento}{card.documento.entidad_emisora ? ` de ${card.documento.entidad_emisora}` : ""}.</p>}
      <p className="mt-2 text-xs text-night/60">Te oriento a dónde ir; no es asesoría legal.</p>
    </>
  );
}

function Linea({ icon, children }: { icon: IconName; children: ReactNode }) {
  return <p className="mt-1 flex gap-1.5 text-[0.95rem] leading-snug text-night/80"><Icon name={icon} className="mt-0.5 size-4 shrink-0" strokeWidth={1.6} />{children}</p>;
}
