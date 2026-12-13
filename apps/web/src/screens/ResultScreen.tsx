import { useState, type ReactNode } from "react";
import type { RouteCard } from "../api/protocol";
import { BottomNav } from "../components/BottomNav";
import { Icon } from "../components/Icon";
import { NormaDesplegable } from "../components/NormaDesplegable";
import { Button, Card, Eyebrow, Pill } from "../components/ui";
import { useReadAloud } from "../hooks/useSpeech";
import type { Ubicacion } from "../hooks/usePrefs";

type Props = {
  card: RouteCard; text: string; streaming: boolean; relato: string; onRestart: () => void; onEdit: () => void;
  ubicacion: Ubicacion; onPickUbicacion: () => void;
};

const normTxt = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();

/** Solo mostramos una sede si corresponde a donde la persona dijo estar: nunca suponemos su ciudad. */
function sedeFor(card: RouteCard, ubicacion: Ubicacion): RouteCard["sede"] {
  const sede = card.sede;
  if (!sede || !ubicacion) return null;
  if (ubicacion.kind === "gps") return sede.distancia_km != null ? sede : null;
  const a = normTxt(sede.municipio), b = normTxt(ubicacion.nombre);
  return a && b && (a.includes(b) || b.includes(a)) ? sede : null;
}

const CERTEZA = {
  alta: { label: "Certeza alta", tone: "success" as const },
  media: { label: "Certeza media", tone: "warning" as const },
  baja: { label: "Sin certeza", tone: "danger" as const },
};

function conciliation(raw: string): { label: string; tone: "warning" | "success" | "neutral" } | null {
  const t = raw.toLowerCase();
  if (!t) return null;
  if (t.startsWith("requisito") || t.startsWith("sí")) return { label: "Sí, primero hay que conciliar", tone: "warning" };
  if (t.includes("no es obligatoria") || t.startsWith("opcional")) return { label: "No es obligatorio (opcional)", tone: "success" };
  if (t.startsWith("no se concilia")) return { label: "No: este caso no se concilia", tone: "success" };
  if (t.startsWith("no aplica")) return { label: "No aplica en este caso", tone: "neutral" };
  if (t.startsWith("depende")) return { label: "Depende del caso", tone: "neutral" };
  return { label: raw, tone: "neutral" };
}

function speechSummary(card: RouteCard): string {
  const parts: string[] = [];
  if (card.emergencia?.lineas.length) parts.push(`Primero comuníquese con la ${card.emergencia.lineas.map((l) => `línea ${l.numero}`).join(" o la ")}.`);
  if (card.primera_puerta.length) parts.push(`Su primera puerta es: ${card.primera_puerta.map((d) => d.nombre).join(" o ")}.`);
  if (card.sede?.direccion) parts.push(`Queda en ${card.sede.direccion}.`);
  const c = conciliation(card.conciliacion_previa);
  if (c) parts.push(`¿Hay que conciliar antes? ${c.label}.`);
  if (card.si_no_hay_acuerdo) parts.push(`Si no hay acuerdo, puede ir a: ${card.si_no_hay_acuerdo}.`);
  parts.push("Recuerde: esta herramienta orienta, no es asesoría legal.");
  return parts.join(" ");
}

const mapsUrl = (q: string) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`;
/** Primer número marcable del texto del directorio (ignora "No tiene" y listas de extensiones). */
function dialable(t: string): string | null {
  for (const token of t.split(/[\s,;/]+|\by\b/)) {
    if ((token.match(/-/g) ?? []).length > 1) continue;
    const d = token.replace(/[^\d+]/g, "");
    if (d.replace("+", "").length >= 7 && d.replace("+", "").length <= 12) return d;
  }
  return null;
}

/** Encabezado de bloque: rótulo pequeño + título mediano. */
function BlockTitle({ eyebrow, children }: { eyebrow: string; children: ReactNode }) {
  return (
    <div>
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className="mt-3 text-2xl leading-tight tracking-tight sm:text-3xl">{children}</h2>
    </div>
  );
}

export function ResultScreen({ card: rawCard, text, streaming, relato, onRestart, onEdit, ubicacion, onPickUbicacion }: Props) {
  const card: RouteCard = { ...rawCard, sede: sedeFor(rawCard, ubicacion) };
  const voice = useReadAloud();
  const [checked, setChecked] = useState<Set<number>>(new Set());
  const cert = CERTEZA[card.certeza];
  const conc = conciliation(card.conciliacion_previa);
  const emergency = card.emergencia?.lineas ?? [];
  const isEmergency = card.submateria_id === "EMERGENCIA";
  const phone = card.sede?.telefono && /\d/.test(card.sede.telefono) ? card.sede.telefono : "";
  const tel = phone ? dialable(phone) : null;
  const toggleVoice = () => (voice.speaking ? voice.cancel() : voice.speak(speechSummary(card)));

  const share = async () => {
    const msg = `Mi ruta en EntiApp: ${card.primera_puerta.map((d) => d.nombre).join(" o ")}${card.sede ? ` · ${card.sede.nombre}, ${card.sede.direccion}` : ""}. ${card.aviso}`;
    if (navigator.share) {
      try { await navigator.share({ title: "¿A qué puerta toco?", text: msg }); } catch { /* cancelado */ }
    } else {
      window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, "_blank");
    }
  };

  return (
    <div className="mx-auto flex max-w-[1100px] flex-col gap-3 px-3 pb-36 pt-4 sm:gap-4 sm:px-10">
      {/* Emergencia: siempre primero, en el bloque rojo */}
      {emergency.length > 0 && (
        <Card tone="flame" className="!p-6 sm:!p-10" >
          <div role="alert">
            <p className="text-[clamp(2rem,5vw,3.6rem)] leading-[1] tracking-[-0.03em]">
              Si estás en peligro, <span className="serif-em">llama ya</span>
            </p>
            <div className="mt-6 grid gap-2 sm:grid-cols-2">
              {emergency.map((l) => (
                <a key={l.numero} href={`tel:${l.numero}`} className="group flex min-h-20 items-center gap-4 rounded-[1.25rem] bg-white px-5 text-night transition hover:bg-lime">
                  <span className="text-4xl font-semibold tracking-tight">{l.numero}</span>
                  <span className="text-sm leading-snug">{l.descripcion}</span>
                  <Icon name="phone" className="ml-auto size-6 shrink-0" strokeWidth={1.6} />
                </a>
              ))}
            </div>
          </div>
        </Card>
      )}

      {/* Lo que entendí */}
      {!isEmergency && (
        <header className="px-2 pb-4 pt-6 animate-fade-up sm:pt-10">
          <div className="flex flex-wrap items-center gap-2">
            <Pill tone={cert.tone}><span className="size-1.5 rounded-full bg-current" /> {cert.label}</Pill>
            <Pill tone="outline">{card.rama}</Pill>
          </div>
          <h1 className="mt-6 max-w-4xl text-[clamp(2.2rem,6vw,4.6rem)] font-normal leading-[0.98] tracking-[-0.04em]">
            Tu caso es sobre <span className="serif-em">{card.submateria.toLowerCase()}</span>
          </h1>
          <p className="mt-4 line-clamp-2 max-w-2xl text-muted">“{relato}”</p>
          <button onClick={onEdit} className="mt-3 text-sm font-medium link-line hover:opacity-70">No es eso, quiero contarlo de nuevo</button>
        </header>
      )}

      {/* Remisión / baja certeza */}
      {(card.remitir_a_persona || card.certeza === "baja") && !isEmergency && (
        <Card tone="cream">
          <BlockTitle eyebrow="Recomendado">Mejor habla con <span className="serif-em">una persona</span></BlockTitle>
          <p className="mt-3 text-lg">{card.remitir_a_persona?.motivo ?? "No tenemos certeza de la ruta para tu caso."}</p>
          <p className="mt-2 font-medium">Acude gratis a: {card.remitir_a_persona?.a_quien ?? "personería o consultorio jurídico"}.</p>
        </Card>
      )}

      {/* Primera puerta + sede (bloque lima = protagonista) */}
      <Card tone="lime" className="sm:!p-10">
        <Eyebrow>Tu primera puerta</Eyebrow>
        <ul className="mt-4 flex flex-col gap-1">
          {card.primera_puerta.map((d, i) => (
            <li key={d.codigo} className="text-[clamp(1.9rem,4.5vw,3.4rem)] leading-[1.02] tracking-[-0.03em]">
              {i > 0 && <span className="serif-em mr-2 text-[0.7em] opacity-70">o</span>}
              {d.nombre}
            </li>
          ))}
        </ul>

        {/* Por qué esta puerta: fundamento + norma + remisión (rúbrica: "explica en qué se basa y cita la norma") */}
        <div className="mt-6 rounded-[1.25rem] bg-white p-5 sm:p-6">
          <h2 className="text-xl font-medium tracking-tight sm:text-2xl">¿Por qué <span className="serif-em">esta puerta</span>?</h2>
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

          {card.normas.length > 0 && (
            <div className="mt-5">
              <p className="flex items-center gap-2 text-sm font-medium"><Icon name="scale" className="size-4" strokeWidth={1.8} /> Se basa en</p>
              <ul className="mt-2 grid gap-2">
                {card.normas.map((n) => <li key={n}><NormaDesplegable cita={n} /></li>)}
              </ul>
            </div>
          )}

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

          {(() => {
            const src = card.fuentes.find((f) => f.url);
            return (
              <p className="mt-4 text-xs text-muted">
                {src ? <>Fuente: <a href={src.url!} target="_blank" rel="noreferrer" className="link-line hover:text-night">{src.titulo}</a>. </> : null}
                Validación: {card.estado_validacion}.
              </p>
            );
          })()}
        </div>
      </Card>

      {/* Sede más cercana (separada del fundamento) */}
        {card.sede ? (
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Eyebrow>¿Dónde queda?</Eyebrow>
              <button onClick={onPickUbicacion} className="text-sm link-line hover:opacity-70">Cerca de {ubicacion?.nombre} · Cambiar</button>
            </div>
            <div className="mt-3">
            <p className="flex items-start justify-between gap-3 text-lg font-medium leading-snug">
              {card.sede.nombre}
              {card.sede.distancia_km != null && <Pill tone="primary" className="shrink-0">{card.sede.distancia_km} km</Pill>}
            </p>
            <dl className="mt-3 grid gap-1.5 text-muted">
              {card.sede.direccion && (
                <div className="flex gap-2"><dt className="sr-only">Dirección</dt><Icon name="pin" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd>{card.sede.direccion}, {card.sede.municipio}</dd></div>
              )}
              {card.sede.horario && (
                <div className="flex gap-2"><dt className="sr-only">Horario</dt><Icon name="clock" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd>{card.sede.horario}</dd></div>
              )}
              {phone && (
                <div className="flex gap-2"><dt className="sr-only">Teléfono</dt><Icon name="phone" className="mt-0.5 size-5 shrink-0" strokeWidth={1.6} /><dd>{phone}</dd></div>
              )}
            </dl>
            {card.sede.nota && <p className="mt-3 rounded-xl bg-cream px-3 py-2 text-sm">{card.sede.nota}</p>}
            <div className="mt-4 flex flex-wrap gap-2">
              {card.sede.direccion && (
                <Button href={mapsUrl(`${card.sede.direccion}, ${card.sede.municipio}, Colombia`)} trailing="arrow">Cómo llegar</Button>
              )}
              {tel && <Button href={`tel:${tel}`} icon="phone" variant="secondary">Llamar</Button>}
            </div>
            <p className="mt-4 text-xs text-muted">Dato de: {card.sede.fuente}. Confírmalo antes de ir.</p>
            </div>
          </Card>
        ) : (
          !ubicacion ? (
            <Card tone="cream">
              <Eyebrow>Antes de decirte dónde queda</Eyebrow>
              <h2 className="mt-3 text-2xl leading-tight tracking-tight sm:text-3xl">¿En qué <span className="serif-em">municipio</span> te encuentras?</h2>
              <p className="mt-2 max-w-xl">Así te mostramos la sede más cercana a ti. Puedes elegirlo de la lista o usar tu ubicación; no la guardamos en el servidor.</p>
              <Button icon="pin" trailing="arrow" onClick={onPickUbicacion} className="mt-5">Elegir mi ubicación</Button>
            </Card>
          ) : (
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Eyebrow>¿Dónde queda?</Eyebrow>
                <button onClick={onPickUbicacion} className="text-sm link-line hover:opacity-70">Cerca de {ubicacion.nombre} · Cambiar</button>
              </div>
              <p className="mt-3 max-w-xl">Aún no tenemos la dirección exacta de esta puerta cerca de <strong className="font-medium">{ubicacion.nombre}</strong>. Búscala en el mapa y confírmala antes de ir.</p>
              <Button icon="search" trailing="arrow" variant="secondary" className="mt-5"
                href={mapsUrl(`${card.primera_puerta[0]?.nombre ?? ""} ${ubicacion.nombre} Colombia`)}>Buscar en el mapa</Button>
            </Card>
          )
        )}

      <div className="grid items-start gap-3 sm:gap-4 lg:grid-cols-2">
        {/* Paso previo */}
        {card.paso_previo && !isEmergency && (
          <Card tone="cream">
            <BlockTitle eyebrow="Antes de ir">{card.paso_previo}</BlockTitle>
          </Card>
        )}

        {/* Conciliación */}
        {conc && (
          <Card tone="night">
            <Eyebrow className="text-white">¿Hay que conciliar antes?</Eyebrow>
            <p className="mt-3 text-3xl leading-tight tracking-tight">
              {conc.tone === "warning" ? <span className="serif-em text-lime">{conc.label}</span> : conc.label}
            </p>
            {conc.label !== card.conciliacion_previa && <p className="mt-3 text-white/65">{card.conciliacion_previa}</p>}
          </Card>
        )}

        {/* Qué llevar */}
        {card.que_llevar.length > 0 && (
          <Card>
            <BlockTitle eyebrow="Checklist">Qué <span className="serif-em">llevar</span></BlockTitle>
            <ul className="mt-4">
              {card.que_llevar.map((item, i) => (
                <li key={i} className="border-t border-night/10 first:border-t-0">
                  <label className="flex cursor-pointer items-start gap-3 py-3">
                    <input type="checkbox" className="mt-0.5 size-6 shrink-0 accent-night" checked={checked.has(i)}
                      onChange={() => setChecked((s) => { const n = new Set(s); n.has(i) ? n.delete(i) : n.add(i); return n; })} />
                    <span className={checked.has(i) ? "text-muted line-through" : ""}>{item}</span>
                  </label>
                </li>
              ))}
            </ul>
          </Card>
        )}

        {/* Si no hay acuerdo + otras puertas */}
        {(card.si_no_hay_acuerdo || card.otras_puertas.length > 0) && (
          <Card>
            {card.si_no_hay_acuerdo && <BlockTitle eyebrow="Si no hay acuerdo">{card.si_no_hay_acuerdo}</BlockTitle>}
            {card.otras_puertas.length > 0 && (
              <>
                <p className={`text-sm text-muted ${card.si_no_hay_acuerdo ? "mt-6" : ""}`}>Otras puertas que también te pueden atender</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {card.otras_puertas.map((d) => <Pill key={d.codigo} tone="outline">{d.nombre}</Pill>)}
                </div>
              </>
            )}
          </Card>
        )}
      </div>

      {/* Explicación redactada (streaming) */}
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <BlockTitle eyebrow="En palabras sencillas">Te lo <span className="serif-em">explicamos</span></BlockTitle>
          {voice.supported && (
            <Button variant="secondary" icon={voice.speaking ? "stop" : "speaker"} onClick={toggleVoice} className="min-h-11 px-4 text-sm">
              {voice.speaking ? "Detener" : "Escuchar"}
            </Button>
          )}
        </div>
        <p className="mt-5 max-w-3xl whitespace-pre-line text-lg leading-relaxed" aria-live="polite">
          {text}
          {streaming && <span className="ml-0.5 inline-block h-5 w-2 animate-pulse bg-night align-middle" />}
        </p>
      </Card>

      {/* Fundamento legal */}
      {(card.normas.length > 0 || card.fuentes.length > 0) && (
        <details className="on-dark group rounded-card bg-night p-6 text-white sm:p-8">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4">
            <span>
              <Eyebrow className="text-white">Fundamento legal</Eyebrow>
              <span className="mt-2 block text-2xl tracking-tight sm:text-3xl">Ver la <span className="serif-em text-lime">norma</span> que lo respalda</span>
            </span>
            <span className="grid size-11 shrink-0 place-items-center rounded-full border border-white/30 transition group-open:rotate-45 group-open:bg-lime group-open:text-night">
              <Icon name="plus" className="size-5" strokeWidth={1.6} />
            </span>
          </summary>
          {card.normas.length > 0 && (
            <ul className="mt-6 flex flex-col">
              {card.normas.map((n) => <li key={n} className="border-t border-white/15 py-3 text-lg">{n}</li>)}
            </ul>
          )}
          {card.notas.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-white/65">{card.notas.map((n) => <li key={n}>{n}</li>)}</ul>
          )}
          {card.fuentes.length > 0 && (
            <>
              <p className="mt-6 text-sm text-white/60">Fuentes</p>
              <ul className="mt-1 flex flex-col gap-1 text-sm">
                {card.fuentes.map((f) => (
                  <li key={f.ref + f.titulo}>
                    {f.url ? <a href={f.url} target="_blank" rel="noreferrer" className="link-line hover:text-lime">{f.titulo}</a> : <span>{f.titulo}</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
          {card.estado_validacion && <p className="mt-4 text-xs text-white/50">Estado de validación: {card.estado_validacion}</p>}
        </details>
      )}

      {/* Ayuda gratis */}
      <Card className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <BlockTitle eyebrow="Ayuda gratis">Consultorio jurídico, personería o <span className="serif-em">casa de justicia</span></BlockTitle>
          <p className="mt-2 text-muted">De tu municipio. No tienes que pagar por orientación.</p>
        </div>
      </Card>

      <p className="px-2 pt-2 text-sm leading-snug text-muted">~ {card.aviso}</p>

      <BottomNav
        tabs={[
          { key: "oir", label: voice.speaking ? "Detener" : "Escuchar", onClick: toggleVoice, disabled: !voice.supported },
          { key: "compartir", label: "Compartir", onClick: () => void share() },
        ]}
        action={{ icon: "refresh", label: "Nueva consulta", onClick: onRestart }}
      />
    </div>
  );
}
