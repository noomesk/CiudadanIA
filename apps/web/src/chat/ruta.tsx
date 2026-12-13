// Piezas de la ruta reutilizadas por "Tu situación" y "Tus puertas".
// Migradas de la antigua ResultScreen: mismo contenido, mismos datos, sin inventar nada.
import { useEffect, useState, type ReactNode } from "react";
import type { FuenteOficial, Habla, RouteCard } from "../api/protocol";
import { Icon } from "../components/Icon";
import { NormaDesplegable } from "../components/NormaDesplegable";
import { Button, Card, Eyebrow, Pill } from "../components/ui";
import type { Ubicacion } from "../hooks/usePrefs";
import { useReadAloud } from "../hooks/useSpeech";
import { useLlamar } from "./llamar";
import { desdeSede, reportar } from "../api/metricas";
import municipios from "../mocks/municipios.json";
import { fuenteSede, validacionLegible } from "../lib/fuentes";
import { fromApi, parseTelefono, type Telefono } from "../lib/telefono";

export type TipoRuta = "una" | "alternativas" | "secuencia" | "paralelo" | "persona";

/** Si el backend no manda `tipo_ruta`, se deduce de la tarjeta que ya existe. */
export function tipoRuta(card: RouteCard): TipoRuta {
  if (card.tipo_ruta) return card.tipo_ruta;
  if (card.remitir_a_persona || card.certeza === "baja") return "persona";
  if (card.emergencia?.lineas.length && card.otras_puertas.length) return "paralelo";
  if (card.paso_previo) return "secuencia";
  if (card.primera_puerta.length > 1) return "alternativas";
  return "una";
}

/**
 * Emergencia: peligro claro; la tarjeta solo trae las líneas y las puertas de protección (contrato §7.6).
 * Una tarjeta normal también puede traer líneas (`triggered: false`, p. ej. violencia en la familia):
 * se muestra el aviso para llamar, pero la ruta sigue igual. Para el aviso, use `hayLineas`.
 */
export const isEmergencia = (card: RouteCard) => card.submateria_id === "EMERGENCIA";
export const hayLineas = (card: RouteCard) => Boolean(card.emergencia?.lineas.length);

export const CERTEZA = {
  alta: { label: "Certeza alta", tone: "success" as const },
  media: { label: "Certeza media", tone: "warning" as const },
  baja: { label: "Sin certeza", tone: "danger" as const },
};

/** Conciliar: siempre un sí, un no o "no hace falta". */
export function conciliation(raw: string): { label: string; short: string; tone: "warning" | "success" | "neutral" } | null {
  const t = raw.toLowerCase();
  if (!t) return null;
  if (t.startsWith("requisito") || t.startsWith("sí")) return { label: "Sí, primero hay que conciliar", short: "Primero concilia", tone: "warning" };
  if (t.includes("no es obligatoria") || t.startsWith("opcional")) return { label: "No hace falta conciliar antes", short: "No tienes que conciliar antes", tone: "success" };
  if (t.startsWith("no se concilia")) return { label: "No: este caso no se concilia", short: "No se concilia", tone: "success" };
  if (t.startsWith("no aplica")) return { label: "No hace falta conciliar", short: "No hace falta conciliar", tone: "neutral" };
  if (t.startsWith("depende")) return { label: "Depende del caso", short: "Conciliar: depende", tone: "neutral" };
  return { label: raw, short: raw, tone: "neutral" };
}

/** Detalle de la conciliación: la explicación del backend (requisito_previo) o la frase de la regla; nunca el código. */
const CONC_CODES = ["requisito", "opcional", "depende", "no aplica", "no se concilia"];
export function concDetail(card: RouteCard): string {
  if (card.requisito_previo?.trim()) return card.requisito_previo.trim();
  const raw = card.conciliacion_previa.trim();
  return CONC_CODES.includes(raw.toLowerCase()) ? "" : raw;
}

/** Enlace de una entidad del Estado colombiano (gov.co). */
export const esOficial = (url?: string | null) => {
  try { const h = new URL(url ?? "").hostname; return h === "gov.co" || h.endsWith(".gov.co"); } catch { return false; }
};

/**
 * Las fuentes que ve la persona: primero las oficiales. LegalApp solo si no hay ninguna oficial;
 * las referencias internas (reglas aplicadas, archivos de la taxonomía sin enlace) no se muestran.
 */
export function fuentesVisibles(card: RouteCard) {
  const conEnlace = card.fuentes.filter((f) => f.url && !f.titulo.startsWith("Reglas aplicadas"));
  const oficiales = conEnlace.filter((f) => esOficial(f.url) && !f.titulo.startsWith("LegalApp"));
  return oficiales.length || card.jurisprudencia?.length ? oficiales : conEnlace;
}

export const mapsUrl = (q: string) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`;


const normTxt = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();

/** Solo mostramos una sede si corresponde a donde la persona dijo estar: nunca suponemos su ciudad. */
export function sedeFor(card: RouteCard, ubicacion: Ubicacion): RouteCard["sede"] {
  const sede = card.sede;
  if (!sede || !ubicacion) return null;
  if (ubicacion.kind === "gps") return sede.distancia_km != null ? sede : null;
  const a = normTxt(sede.municipio), b = normTxt(ubicacion.nombre);
  return a && b && (a.includes(b) || b.includes(a)) ? sede : null;
}

export function speechSummary(card: RouteCard): string {
  const parts: string[] = [];
  if (card.emergencia?.lineas.length) parts.push(`Primero comunícate con la ${card.emergencia.lineas.map((l) => `línea ${l.numero}`).join(" o la ")}.`);
  if (card.primera_puerta.length) parts.push(`Tu primera puerta es: ${card.primera_puerta.map((d) => d.nombre).join(" o ")}.`);
  if (card.sede?.direccion) parts.push(`Queda en ${card.sede.direccion}.`);
  const c = conciliation(card.conciliacion_previa);
  if (c) parts.push(`¿Hay que conciliar antes? ${c.label}.`);
  if (card.si_no_hay_acuerdo) parts.push(`Si no hay acuerdo, puedes ir a: ${card.si_no_hay_acuerdo}.`);
  parts.push("Recuerda: esta herramienta orienta, no es asesoría legal.");
  return parts.join(" ");
}

/** Compartir manda el resumen de las puertas, nunca el relato. */
export async function shareRoute(card: RouteCard) {
  const msg = `Mi ruta en EntiApp: ${card.primera_puerta.map((d) => d.nombre).join(" o ")}${card.sede ? ` · ${card.sede.nombre}, ${card.sede.direccion}` : ""}. ${card.aviso}`;
  if (navigator.share) {
    try { await navigator.share({ title: "¿A qué puerta toco?", text: msg }); } catch { /* cancelado */ }
  } else {
    window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, "_blank");
  }
}

export function BlockTitle({ eyebrow, children }: { eyebrow: string; children: ReactNode }) {
  return (
    <div>
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className="mt-3 text-2xl leading-tight tracking-tight sm:text-3xl">{children}</h2>
    </div>
  );
}

/** Aviso de urgencia: va arriba de todo y no se puede cerrar. */
export function UrgenciaBanner({ card, compact }: { card: RouteCard; compact?: boolean }) {
  const lineas = card.emergencia?.lineas ?? [];
  const { onCall, dialog } = useLlamar();
  if (!lineas.length) return null;
  return (
    <section role="alert" className={`on-dark rounded-[1.5rem] bg-flame text-white ${compact ? "p-4" : "p-6 sm:p-8"}`}>
      <p className={compact ? "text-lg leading-tight" : "text-[clamp(1.8rem,4.5vw,3rem)] leading-none tracking-[-0.03em]"}>
        ¿Estás en peligro ahora? <span className="serif-em">Puedes llamar ya.</span>
      </p>
      <div className={`mt-3 flex flex-wrap gap-2 ${compact ? "" : "sm:mt-5"}`}>
        {lineas.map((l) => (
          <a key={l.numero} href={l.tel_url || `tel:${parseTelefono(l.numero)?.tel ?? l.numero}`} onClick={(e) => { reportar({ tipo: "llamar_linea", linea: l.numero }); onCall(parseTelefono(l.numero) ?? l.numero, l.descripcion)(e); }} className="inline-flex min-h-12 items-center gap-2 rounded-full bg-white px-4 text-night transition hover:bg-lime">
            <Icon name="phone" className="size-4" strokeWidth={1.8} />
            <span className="font-semibold">{l.numero}</span>
            {!compact && <span className="text-sm">{l.descripcion}</span>}
          </a>
        ))}
      </div>
      {dialog}
    </section>
  );
}

/** "¿Por qué esta puerta?": razón, notas, normas desplegables, remisión y fuente. */
export function PorQue({ card }: { card: RouteCard }) {
  const src = fuentesVisibles(card)[0];
  return (
    <div className="rounded-[1.25rem] bg-white p-5 sm:p-6">
      <h3 className="text-xl font-medium tracking-tight sm:text-2xl">¿Por qué <span className="serif-em">esta puerta</span>?</h3>
      <p className="mt-3 text-lg leading-snug">
        Tu caso es sobre <strong className="font-medium">{card.submateria.toLowerCase()}</strong>. Para este tipo de casos, la ruta indicada es acudir a{" "}
        <strong className="font-medium">{card.primera_puerta.map((d) => d.nombre.toLowerCase()).join(" o ")}</strong>.
      </p>
      {card.notas.length > 0 && (
        <ul className="mt-3 grid gap-1.5 text-muted">
          {card.notas.map((n) => (
            <li key={n} className="flex gap-2"><Icon name="check" className="mt-1 size-4 shrink-0 text-night" />{n}</li>
          ))}
        </ul>
      )}
      <Normas card={card} className="mt-5" />
      {(card.remitir_a_persona || card.certeza !== "alta") && (
        <p className="mt-5 flex gap-2 rounded-xl bg-cream px-4 py-3">
          <Icon name="person" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} />
          <span>
            {card.remitir_a_persona
              ? <>{card.remitir_a_persona.motivo} Te remitimos a: <strong className="font-medium">{card.remitir_a_persona.a_quien}</strong>.</>
              : <>No tenemos certeza total de la ruta para tu caso. Confírmalo gratis en la <strong className="font-medium">personería o un consultorio jurídico</strong>.</>}
          </span>
        </p>
      )}
      <p className="mt-4 text-xs text-muted">
        {src ? <>Fuente: <a href={src.url!} target="_blank" rel="noreferrer" className="link-line hover:text-night">{src.titulo}</a>. </> : null}
        {validacionLegible(card.estado_validacion) && <>{validacionLegible(card.estado_validacion)}.</>}
      </p>
    </div>
  );
}

export function Normas({ card, className = "" }: { card: RouteCard; className?: string }) {
  if (!card.normas.length) return null;
  return (
    <div className={className}>
      <p className="flex items-center gap-2 text-sm font-medium"><Icon name="scale" className="size-4" strokeWidth={1.8} /> Se basa en</p>
      <ul className="mt-2 grid gap-2">
        {card.normas.map((n) => <li key={n}><NormaDesplegable cita={n} /></li>)}
      </ul>
    </div>
  );
}

/**
 * Código DANE del municipio de la sede, para el indicativo de los teléfonos de 7 dígitos: el que eligió
 * la persona o, con GPS, el municipio de la sede si su nombre es único en el país.
 */
function daneDeSede(municipio: string, ubicacion: Ubicacion): string | null {
  if (ubicacion?.kind === "municipio") return ubicacion.codigo_dane;
  const n = normTxt(municipio);
  const hits = (municipios as { c: string; m: string }[]).filter((x) => normTxt(x.m) === n);
  return hits.length === 1 ? hits[0].c : null;
}

/** ¿Dónde queda? — pregunta la ubicación antes de mostrar una sede. */
export function SedeCard({ card, ubicacion, onPickUbicacion, id }: { card: RouteCard; ubicacion: Ubicacion; onPickUbicacion: () => void; id?: string }) {
  const sede = card.sede;
  // Contrato 1.4.0: los botones usan `telefonos` del backend; si viene vacía, no hay botón "Llamar".
  // Los datos de ejemplo (sin `telefonos`) pasan por el normalizador propio.
  const tel: Telefono | null = !sede ? null
    : sede.telefonos ? (sede.telefonos[0] ? fromApi(sede.telefonos[0]) : null)
    : parseTelefono(sede.telefono, daneDeSede(sede.municipio, ubicacion));
  const telTexto = sede?.telefonos ? sede.telefono : tel ? `${tel.display}${tel.ext ? ` · ext. ${tel.ext}` : ""}` : "";
  const { onCall, dialog } = useLlamar();
  const llegar = () => reportar({ tipo: "como_llegar", ...desdeSede(card) });
  const header = (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <Eyebrow>¿Dónde queda?</Eyebrow>
      <button onClick={onPickUbicacion} className="text-sm link-line hover:opacity-70">Cerca de {ubicacion?.nombre} · Cambiar</button>
    </div>
  );
  if (!ubicacion) {
    return (
      <div id={id} className="scroll-mt-24">
        <Card tone="cream">
          <Eyebrow>Antes de decirte dónde queda</Eyebrow>
          <h2 className="mt-3 text-2xl leading-tight tracking-tight sm:text-3xl">¿En qué <span className="serif-em">municipio</span> te encuentras?</h2>
          <p className="mt-2 max-w-xl">Así te mostramos la sede más cercana a ti. Puedes elegirlo de la lista o usar tu ubicación; no la guardamos: se olvida al cerrar la página.</p>
          <Button icon="pin" trailing="arrow" onClick={onPickUbicacion} className="mt-5">Ver sedes cerca de mí</Button>
        </Card>
      </div>
    );
  }
  if (!sede) {
    return (
      <div id={id} className="scroll-mt-24">
        <Card>
          {header}
          <p className="mt-3 max-w-xl">Aún no tenemos la dirección exacta de esta puerta cerca de <strong className="font-medium">{ubicacion.nombre}</strong>. Búscala en el mapa y confírmala antes de ir.</p>
          <Button icon="search" trailing="arrow" variant="secondary" className="mt-5"
            href={mapsUrl(`${card.primera_puerta[0]?.nombre ?? ""} ${ubicacion.nombre} Colombia`)}
            onClick={() => reportar({ tipo: "clic_mapa", entidad: card.primera_puerta[0]?.codigo, codigo_dane: ubicacion.kind === "municipio" ? ubicacion.codigo_dane : undefined })}>Buscar en el mapa</Button>
        </Card>
      </div>
    );
  }
  return (
    <div id={id} className="scroll-mt-24">
      <Card>
        {header}
        <p className="mt-3 flex items-start justify-between gap-3 text-lg font-medium leading-snug">
          {sede.nombre}
          {sede.distancia_km != null && <Pill tone="primary" className="shrink-0">{sede.distancia_km} km</Pill>}
        </p>
        <dl className="mt-3 grid gap-1.5 text-muted">
          {sede.direccion && <div className="flex gap-2"><dt className="sr-only">Dirección</dt><Icon name="pin" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd>{sede.direccion}, {sede.municipio}</dd></div>}
          {sede.horario && <div className="flex gap-2"><dt className="sr-only">Horario</dt><Icon name="clock" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd>{sede.horario}</dd></div>}
          {telTexto && <div className="flex gap-2"><dt className="sr-only">Teléfono</dt><Icon name="phone" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd>{telTexto}</dd></div>}
          {sede.correo_url && <div className="flex gap-2"><dt className="sr-only">Correo</dt><Icon name="send" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd><a href={sede.correo_url} className="link-line hover:opacity-70">{sede.correo_url.replace(/^mailto:/, "")}</a></dd></div>}
        </dl>
        {sede.nota && <p className="mt-3 rounded-xl bg-cream px-3 py-2 text-sm">{sede.nota}</p>}
        {/* Con precisión aproximada o solo dirección, la nota va antes de los botones de ruta (§7.4.3). */}
        {sede.como_llegar?.nota && <p className="mt-3 rounded-xl bg-mist px-3 py-2 text-sm">{sede.como_llegar.nota}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          {sede.como_llegar ? (
            <Button href={sede.como_llegar.transporte_publico} onClick={llegar} trailing="arrow">Cómo llegar</Button>
          ) : sede.direccion && <Button href={mapsUrl(`${sede.direccion}, ${sede.municipio}, Colombia`)} onClick={llegar} trailing="arrow">Cómo llegar</Button>}
          {tel && <Button href={tel.href ?? `tel:${tel.tel}`} onClick={(e) => { reportar({ tipo: "llamar_sede", ...desdeSede(card) }); onCall(tel, sede.nombre)(e); }} icon="phone" variant="secondary">Llamar</Button>}
        </div>
        {sede.como_llegar && (
          <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            <span className="text-muted">Otras rutas:</span>
            <a href={sede.como_llegar.a_pie} onClick={llegar} target="_blank" rel="noreferrer" className="link-line hover:opacity-70">A pie</a>
            <a href={sede.como_llegar.carro} onClick={llegar} target="_blank" rel="noreferrer" className="link-line hover:opacity-70">En carro</a>
            <a href={sede.como_llegar.bicicleta} onClick={llegar} target="_blank" rel="noreferrer" className="link-line hover:opacity-70">En bicicleta</a>
            <a href={sede.como_llegar.waze} onClick={llegar} target="_blank" rel="noreferrer" className="link-line hover:opacity-70">Waze</a>
          </p>
        )}
        <p className="mt-4 text-xs text-muted">{fuenteSede(sede.fuente) && <>Dato de: {fuenteSede(sede.fuente)}. </>}Confírmalo antes de ir.</p>
        {dialog}
      </Card>
    </div>
  );
}

/**
 * Casillas de "Qué llevar", guardadas solo en el teléfono. La misma lista se marca en el chat y en
 * "Tus puertas": un evento avisa a las demás copias.
 */
export function useChecklist(card: RouteCard) {
  const key = `entiapp.checklist.${card.submateria_id}`;
  const leer = (): number[] => { try { return JSON.parse(localStorage.getItem(key) ?? "[]"); } catch { return []; } };
  const [checked, setChecked] = useState<number[]>(leer);
  useEffect(() => {
    setChecked(leer());
    const sync = (e: Event) => { if ((e as CustomEvent<string>).detail === key) setChecked(leer()); };
    window.addEventListener("entiapp-checklist", sync);
    return () => window.removeEventListener("entiapp-checklist", sync);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const toggle = (i: number) => {
    const next = checked.includes(i) ? checked.filter((x) => x !== i) : [...checked, i];
    setChecked(next);
    try { localStorage.setItem(key, JSON.stringify(next)); } catch { /* sin espacio: queda en pantalla */ }
    window.dispatchEvent(new CustomEvent("entiapp-checklist", { detail: key }));
  };
  return { checked, toggle };
}

/** Checklist de qué llevar: las casillas quedan guardadas solo en el teléfono. */
export function Checklist({ card, id }: { card: RouteCard; id?: string }) {
  const { checked, toggle } = useChecklist(card);
  const conc = conciliation(card.conciliacion_previa);
  if (!card.que_llevar.length) return null;
  return (
    <div id={id} className="scroll-mt-24">
      <Card>
        <BlockTitle eyebrow="Tu checklist">Qué <span className="serif-em">llevar</span></BlockTitle>
        <ul className="mt-4">
          {card.que_llevar.map((item, i) => {
            const on = checked.includes(i);
            return (
              <li key={i} className="border-t border-night/10 first:border-t-0">
                <label className="flex cursor-pointer items-start gap-3 py-3">
                  <input type="checkbox" className="mt-0.5 size-6 shrink-0 accent-night" checked={on}
                    onChange={() => toggle(i)} />
                  <span className={on ? "text-muted line-through" : ""}>{item}</span>
                </label>
              </li>
            );
          })}
        </ul>
        {(conc || card.si_no_hay_acuerdo || card.abogado || card.plazo) && (
          <div className="mt-4 grid gap-3 border-t border-night/10 pt-4 text-[0.95rem]">
            {conc && <p><span className="text-xs font-medium uppercase tracking-[0.18em] opacity-70">Ten en cuenta</span><br />{conc.label}.</p>}
            {card.si_no_hay_acuerdo && <p><span className="text-xs font-medium uppercase tracking-[0.18em] opacity-70">Si no te resuelven</span><br />{card.si_no_hay_acuerdo}</p>}
            {card.abogado && <p><span className="text-xs font-medium uppercase tracking-[0.18em] opacity-70">¿Necesitas abogado?</span><br />{card.abogado.charAt(0).toUpperCase() + card.abogado.slice(1)}</p>}
            {card.plazo && <p><span className="text-xs font-medium uppercase tracking-[0.18em] opacity-70">Plazos</span><br />{card.plazo}</p>}
          </div>
        )}
      </Card>
    </div>
  );
}

export function ConciliacionCard({ card }: { card: RouteCard }) {
  const conc = conciliation(card.conciliacion_previa);
  const { onCall, dialog } = useLlamar();
  if (!conc) return null;
  const info = card.conciliacion;
  return (
    <Card tone="night">
      <Eyebrow className="text-white">¿Hay que conciliar antes?</Eyebrow>
      <p className="mt-3 text-3xl leading-tight tracking-tight">
        {conc.tone === "warning" ? <span className="serif-em text-lime">{conc.label}</span> : conc.label}
      </p>
      {concDetail(card) && <p className="mt-3 text-white/65">{concDetail(card)}</p>}
      {/* Dónde conciliar gratis en el municipio (contrato §7.5). */}
      {info && info.gratuitos.length > 0 && (
        <div className="mt-5 border-t border-white/15 pt-4">
          <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/60">Dónde conciliar gratis{info.municipio ? ` en ${info.municipio.toLowerCase().replace(/(^|\s)\S/g, (m) => m.toUpperCase())}` : ""}</p>
          <ul className="mt-3 grid gap-3">
            {info.gratuitos.map((c) => {
              const t = c.telefonos?.[0] ? fromApi(c.telefonos[0]) : null;
              return (
                <li key={c.nombre} className="rounded-2xl bg-white/10 p-4">
                  <p className="leading-snug">{c.nombre}</p>
                  {c.direccion && <p className="mt-1 text-sm text-white/65">{c.direccion}</p>}
                  {(t || c.correo_url) && (
                    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                      {t && <a href={t.href ?? `tel:${t.tel}`} onClick={onCall(t, c.nombre)} className="link-line text-lime hover:opacity-80">Llamar · {t.display}</a>}
                      {c.correo_url && <a href={c.correo_url} className="link-line text-white/80 hover:opacity-80">Escribir correo</a>}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
          {info.nota && <p className="mt-3 text-sm text-white/65">{info.nota}</p>}
          {info.directorio_url && <a href={info.directorio_url} target="_blank" rel="noreferrer" className="mt-3 inline-block text-sm link-line hover:opacity-80">Ver todos los centros en el directorio oficial (SICAAC)</a>}
        </div>
      )}
      {dialog}
    </Card>
  );
}

/** Explicación redactada (llega en streaming) con lectura en voz alta. */
export function Explicacion({ card, text, streaming, habla }: { card: RouteCard; text: string; streaming: boolean; habla?: Habla }) {
  const voice = useReadAloud();
  if (!text && !streaming) return null;
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <BlockTitle eyebrow="En palabras sencillas">Te lo <span className="serif-em">explicamos</span></BlockTitle>
        {voice.supported && (
          <Button variant="secondary" icon={voice.speaking ? "stop" : "speaker"} onClick={() => (voice.speaking ? voice.cancel() : voice.speak(speechSummary(card), habla))} className="min-h-11 px-4 text-sm">
            {voice.speaking ? "Detener" : "Escuchar"}
          </Button>
        )}
      </div>
      <p className="mt-5 max-w-3xl whitespace-pre-line text-lg leading-relaxed" aria-live="polite">
        {text}
        {streaming && <span className="ml-0.5 inline-block h-5 w-2 animate-pulse bg-night align-middle" />}
      </p>
    </Card>
  );
}

/** Lo que se entendió de la foto del documento (sin datos personales, contrato §7.7). */
export function Documento({ card }: { card: RouteCard }) {
  const d = card.documento;
  if (!d || !(d.tipo_documento || d.asunto_general)) return null;
  return (
    <Card tone="cream">
      <Eyebrow>Tu documento</Eyebrow>
      <p className="mt-3 text-xl leading-snug tracking-tight">
        {d.tipo_documento || "Documento"}{d.entidad_emisora ? <span className="text-muted"> · {d.entidad_emisora}</span> : null}
      </p>
      {d.asunto_general && <p className="mt-2 text-lg leading-snug">{d.asunto_general}</p>}
      {d.menciona_plazo && (
        <p className="mt-4 flex items-start gap-2 rounded-2xl bg-white px-4 py-3 font-medium">
          <Icon name="info" className="mt-0.5 size-5 shrink-0" strokeWidth={1.8} />
          El documento menciona un plazo: revísalo con atención y no dejes pasar la fecha.
        </p>
      )}
      <p className="mt-3 text-sm text-muted">La foto se leyó para orientarte y se descartó: no la guardamos.</p>
    </Card>
  );
}

/** "Lo que ha dicho la Corte": sentencias ancla de la Corte Constitucional para el tema (contrato 1.9.0). */
export function Jurisprudencia({ card, id }: { card: RouteCard; id?: string }) {
  const js = card.jurisprudencia ?? [];
  if (!js.length) return null;
  return (
    <div id={id} className="scroll-mt-24">
      <Card>
        <BlockTitle eyebrow="Jurisprudencia">Lo que ha dicho <span className="serif-em">la Corte</span></BlockTitle>
        <p className="mt-2 text-sm text-muted">Casos parecidos que resolvió la Corte Constitucional. Te ayudan a entender tu situación; cada caso se decide por separado.</p>
        <ul className="mt-4 grid gap-3">
          {js.map((j) => (
            <li key={j.numero} className="border-t border-night/10 pt-3 first:border-t-0 first:pt-0">
              <p className="font-medium">Sentencia {j.numero}{j.fecha ? <span className="font-normal text-muted"> · {j.fecha.slice(0, 4)}</span> : null}</p>
              {j.resumen && <p className="mt-1 leading-snug">{j.resumen}</p>}
              <a href={j.url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm link-line hover:opacity-70">Leerla en la Corte Constitucional</a>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

/** Enlaces oficiales que cita una respuesta del asistente. */
export function FuentesCitadas({ fuentes, oscuro }: { fuentes?: FuenteOficial[]; oscuro?: boolean }) {
  if (!fuentes?.length) return null;
  return (
    <ul className={`mt-2 grid gap-1 text-left text-sm ${oscuro ? "text-white/80" : "text-night/80"}`} aria-label="Fuentes oficiales">
      {fuentes.map((f) => (
        <li key={f.url} className="flex gap-1.5">
          <Icon name="scale" className="mt-0.5 size-4 shrink-0" strokeWidth={1.6} />
          <a href={f.url} target="_blank" rel="noreferrer" className="link-line hover:opacity-70">{f.tipo === "sentencia" ? `Sentencia ${f.titulo}` : f.titulo}</a>
        </li>
      ))}
    </ul>
  );
}

export function FundamentoLegal({ card }: { card: RouteCard }) {
  const fuentes = fuentesVisibles(card);
  if (!fuentes.length && !card.notas.length) return null;
  return (
    <details className="on-dark group rounded-card bg-night p-6 text-white sm:p-8">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 [&::-webkit-details-marker]:hidden">
        <span>
          <Eyebrow className="text-white">Fuentes oficiales</Eyebrow>
          <span className="mt-2 block text-2xl tracking-tight sm:text-3xl">¿De dónde sale <span className="serif-em text-lime">esta ruta</span>?</span>
        </span>
        <span className="grid size-11 shrink-0 place-items-center rounded-full border border-white/30 transition group-open:rotate-45 group-open:bg-lime group-open:text-night">
          <Icon name="plus" className="size-5" strokeWidth={1.6} />
        </span>
      </summary>
      {fuentes.length > 0 && (
        <ul className="mt-6 flex flex-col gap-1 text-sm">
          {fuentes.map((f) => (
            <li key={f.ref + f.titulo} className="border-t border-white/15 py-2">
              {f.url ? <a href={f.url} target="_blank" rel="noreferrer" className="link-line hover:text-lime">{f.titulo}</a> : <span>{f.titulo}</span>}
            </li>
          ))}
        </ul>
      )}
      {validacionLegible(card.estado_validacion) && <p className="mt-4 text-xs text-white/50">{validacionLegible(card.estado_validacion)}.</p>}
    </details>
  );
}

export function AyudaGratis({ card }: { card: RouteCard }) {
  return (
    <>
      <Card>
        <BlockTitle eyebrow="Ayuda gratis">Consultorio jurídico, personería o <span className="serif-em">casa de justicia</span></BlockTitle>
        <p className="mt-2 text-muted">De tu municipio. No tienes que pagar por orientación.</p>
      </Card>
      <p className="px-2 pt-2 text-sm leading-snug text-muted">~ {card.aviso}</p>
    </>
  );
}

/** Barra superior de las pantallas 2 y 3: Volver · Reiniciar · Compartir. */
export function TopBar({ onBack, onRestart, onShare, backLabel = "Volver" }: { onBack: () => void; onRestart: () => void; onShare?: () => void; backLabel?: string }) {
  return (
    <div className="sticky top-0 z-20 -mx-3 flex items-center justify-between bg-canvas/85 px-3 py-3 backdrop-blur-md sm:-mx-10 sm:px-10">
      <button onClick={onBack} className="group flex min-h-11 items-center gap-2 text-sm font-medium">
        <Icon name="back" className="size-4 transition-transform group-hover:-translate-x-1" strokeWidth={1.8} /> <span className="link-line">{backLabel}</span>
      </button>
      <div className="flex items-center gap-2">
        <button onClick={onRestart} aria-label="Empezar de nuevo" title="Empezar de nuevo" className="grid size-11 place-items-center rounded-full border border-night/20 hover:bg-night hover:text-white">
          <Icon name="refresh" className="size-5" strokeWidth={1.6} />
        </button>
        {onShare && (
          <button onClick={onShare} aria-label="Compartir mi ruta" title="Compartir mi ruta" className="grid size-11 place-items-center rounded-full border border-night/20 hover:bg-night hover:text-white">
            <Icon name="share" className="size-5" strokeWidth={1.6} />
          </button>
        )}
      </div>
    </div>
  );
}
