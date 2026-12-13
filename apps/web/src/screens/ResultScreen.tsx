import { useState } from "react";
import type { RouteCard } from "../api/protocol";
import { Icon } from "../components/Icon";
import { Button, Card, Pill, SectionTitle } from "../components/ui";
import { useReadAloud } from "../hooks/useSpeech";

type Props = { card: RouteCard; text: string; streaming: boolean; relato: string; onRestart: () => void; onEdit: () => void };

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

export function ResultScreen({ card, text, streaming, relato, onRestart, onEdit }: Props) {
  const voice = useReadAloud();
  const [checked, setChecked] = useState<Set<number>>(new Set());
  const cert = CERTEZA[card.certeza];
  const conc = conciliation(card.conciliacion_previa);
  const emergency = card.emergencia?.lineas ?? [];
  const isEmergency = card.submateria_id === "EMERGENCIA";
  const phone = card.sede?.telefono && /\d/.test(card.sede.telefono) ? card.sede.telefono : "";
  const tel = phone ? dialable(phone) : null;

  const share = async () => {
    const msg = `Mi ruta en CiudadanIA: ${card.primera_puerta.map((d) => d.nombre).join(" o ")}${card.sede ? ` · ${card.sede.nombre}, ${card.sede.direccion}` : ""}. ${card.aviso}`;
    if (navigator.share) {
      try { await navigator.share({ title: "¿A qué puerta toco?", text: msg }); } catch { /* cancelado */ }
    } else {
      window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, "_blank");
    }
  };

  return (
    <div className="flex flex-col gap-4 pb-28">
      {/* Emergencia: siempre primero */}
      {emergency.length > 0 && (
        <section className="rounded-card border border-danger/30 bg-[#3B181A] p-5 text-white shadow-card animate-fade-up" role="alert">
          <p className="flex items-center gap-2 text-lg font-extrabold">
            <Icon name="alert" /> Si estás en peligro, llama ya
          </p>
          <div className="mt-3 grid gap-2">
            {emergency.map((l) => (
              <a key={l.numero} href={`tel:${l.numero}`} className="flex min-h-16 items-center gap-4 rounded-2xl bg-white px-4 text-danger">
                <span className="text-3xl font-black">{l.numero}</span>
                <span className="text-sm font-semibold leading-snug text-ink">{l.descripcion}</span>
                <Icon name="phone" className="ml-auto size-6 shrink-0" />
              </a>
            ))}
          </div>
        </section>
      )}

      {/* Encabezado */}
      <div className="flex flex-wrap items-center gap-2 pt-1">
        <Pill tone={cert.tone}>
          <span className="size-2 rounded-full bg-current" /> {cert.label}
        </Pill>
        {!isEmergency && <Pill tone="primary">{card.rama}</Pill>}
      </div>

      {/* Remisión / baja certeza */}
      {(card.remitir_a_persona || card.certeza === "baja") && !isEmergency && (
        <Card className="border-2 border-warning/30 bg-warning-soft">
          <SectionTitle icon="person" tone="warning">Mejor habla con una persona</SectionTitle>
          <p className="mt-3">{card.remitir_a_persona?.motivo ?? "No tenemos certeza de la ruta para tu caso."}</p>
          <p className="mt-2 font-semibold">Acude gratis a: {card.remitir_a_persona?.a_quien ?? "personería o consultorio jurídico"}.</p>
        </Card>
      )}

      {/* Lo que entendí */}
      {!isEmergency && (
        <Card>
          <p className="text-sm font-semibold uppercase tracking-wide text-muted">Lo que entendí</p>
          <p className="mt-1 text-xl font-bold">Tu caso es sobre: {card.submateria.toLowerCase()}</p>
          <p className="mt-1 line-clamp-2 text-muted">“{relato}”</p>
          <button onClick={onEdit} className="mt-3 text-sm font-semibold text-primary underline underline-offset-4">
            No es eso, quiero contarlo de nuevo
          </button>
        </Card>
      )}

      {/* Paso previo */}
      {card.paso_previo && !isEmergency && (
        <Card className="bg-accent-soft">
          <SectionTitle icon="list" tone="warning">Antes de ir</SectionTitle>
          <p className="mt-3 text-lg">{card.paso_previo}</p>
        </Card>
      )}

      {/* Primera puerta + sede */}
      <Card className="ring-2 ring-primary">
        <SectionTitle icon="door">Tu primera puerta</SectionTitle>
        <ul className="mt-3 flex flex-col gap-1">
          {card.primera_puerta.map((d, i) => (
            <li key={d.codigo} className="text-2xl font-extrabold leading-tight text-primary-strong">
              {i > 0 && <span className="mr-1 text-base font-semibold text-muted">o</span>}
              {d.nombre}
            </li>
          ))}
        </ul>

        {card.sede ? (
          <div className="mt-4 rounded-2xl bg-canvas p-4">
            <p className="flex items-start justify-between gap-2 font-bold">
              {card.sede.nombre}
              {card.sede.distancia_km != null && <Pill tone="primary">{card.sede.distancia_km} km</Pill>}
            </p>
            {card.sede.direccion && (
              <p className="mt-2 flex gap-2 text-muted"><Icon name="pin" className="size-5 shrink-0" />{card.sede.direccion}, {card.sede.municipio}</p>
            )}
            {card.sede.horario && (
              <p className="mt-1 flex gap-2 text-muted"><Icon name="clock" className="size-5 shrink-0" />{card.sede.horario}</p>
            )}
            {phone && (
              <p className="mt-1 flex gap-2 text-muted"><Icon name="phone" className="size-5 shrink-0" />{phone}</p>
            )}
            {card.sede.nota && <p className="mt-2 text-sm font-semibold text-warning">{card.sede.nota}</p>}
            <div className="mt-3 grid grid-cols-2 gap-2">
              {tel && <Button href={`tel:${tel}`} icon="phone" variant="secondary">Llamar</Button>}
              {card.sede.direccion && (
                <Button href={mapsUrl(`${card.sede.direccion}, ${card.sede.municipio}, Colombia`)} icon="pin" variant="secondary"
                  className={tel ? "" : "col-span-2"}>
                  Cómo llegar
                </Button>
              )}
            </div>
            <p className="mt-3 text-xs text-muted">Dato de: {card.sede.fuente}. Confírmalo antes de ir.</p>
          </div>
        ) : (
          <p className="mt-3 rounded-2xl bg-canvas p-4 text-muted">Dinos tu municipio arriba para mostrarte la sede más cercana.</p>
        )}
      </Card>

      {/* Conciliación */}
      {conc && (
        <Card>
          <SectionTitle icon="handshake" tone={conc.tone === "warning" ? "warning" : "success"}>¿Hay que conciliar antes?</SectionTitle>
          <p className="mt-3 text-xl font-bold">{conc.label}</p>
          {conc.label !== card.conciliacion_previa && <p className="mt-1 text-muted">{card.conciliacion_previa}</p>}
        </Card>
      )}

      {/* Qué llevar */}
      {card.que_llevar.length > 0 && (
        <Card>
          <SectionTitle icon="list">Qué llevar</SectionTitle>
          <ul className="mt-3 flex flex-col gap-2">
            {card.que_llevar.map((item, i) => (
              <li key={i}>
                <label className="flex cursor-pointer gap-3 rounded-2xl p-2 hover:bg-canvas">
                  <input type="checkbox" className="mt-1 size-6 shrink-0 accent-primary" checked={checked.has(i)}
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
          {card.si_no_hay_acuerdo && (
            <>
              <SectionTitle icon="arrow">Si no hay acuerdo</SectionTitle>
              <p className="mt-3 text-lg font-semibold">{card.si_no_hay_acuerdo}</p>
            </>
          )}
          {card.otras_puertas.length > 0 && (
            <>
              <p className={`text-sm font-semibold text-muted ${card.si_no_hay_acuerdo ? "mt-4" : ""}`}>Otras puertas que también te pueden atender</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {card.otras_puertas.map((d) => <Pill key={d.codigo}>{d.nombre}</Pill>)}
              </div>
            </>
          )}
        </Card>
      )}

      {/* Explicación redactada (streaming) */}
      <Card>
        <div className="flex items-center justify-between gap-2">
          <SectionTitle icon="speaker">Te lo explicamos</SectionTitle>
          {voice.supported && (
            <button onClick={() => (voice.speaking ? voice.cancel() : voice.speak(speechSummary(card)))}
              className="rounded-full bg-primary-soft px-3 py-2 text-sm font-bold text-primary" aria-pressed={voice.speaking}>
              {voice.speaking ? "Detener" : "Escuchar"}
            </button>
          )}
        </div>
        <p className="mt-3 whitespace-pre-line leading-relaxed" aria-live="polite">
          {text}
          {streaming && <span className="ml-0.5 inline-block h-5 w-2 animate-pulse bg-primary align-middle" />}
        </p>
      </Card>

      {/* Fundamento legal */}
      {(card.normas.length > 0 || card.fuentes.length > 0) && (
        <details className="group rounded-card bg-surface p-5 shadow-card">
          <summary className="flex cursor-pointer list-none items-center justify-between">
            <SectionTitle icon="scale">Ver fundamento legal</SectionTitle>
            <Icon name="chevron" className="size-5 text-muted transition group-open:rotate-90" />
          </summary>
          {card.normas.length > 0 && (
            <ul className="mt-4 flex flex-col gap-2">
              {card.normas.map((n) => <li key={n} className="rounded-xl bg-primary-soft px-3 py-2 font-semibold text-primary-strong">{n}</li>)}
            </ul>
          )}
          {card.notas.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-muted">{card.notas.map((n) => <li key={n}>{n}</li>)}</ul>
          )}
          {card.fuentes.length > 0 && (
            <>
              <p className="mt-4 text-sm font-semibold text-muted">Fuentes</p>
              <ul className="mt-1 flex flex-col gap-1 text-sm">
                {card.fuentes.map((f) => (
                  <li key={f.ref + f.titulo}>
                    {f.url ? <a href={f.url} target="_blank" rel="noreferrer" className="text-primary underline">{f.titulo}</a> : <span>{f.titulo}</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
          {card.estado_validacion && <p className="mt-3 text-xs text-muted">Estado de validación: {card.estado_validacion}</p>}
        </details>
      )}

      {/* Ayuda gratis */}
      <Card className="bg-success-soft">
        <SectionTitle icon="gift" tone="success">Ayuda gratis</SectionTitle>
        <p className="mt-3">Consultorio jurídico de una universidad, personería o casa de justicia de tu municipio.</p>
      </Card>

      <p className="rounded-2xl border border-line p-4 text-sm text-muted">{card.aviso}</p>

      {/* Acciones fijas */}
      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto grid max-w-xl grid-cols-3 gap-2 px-4 py-3">
          <Button variant="ghost" icon="speaker" onClick={() => (voice.speaking ? voice.cancel() : voice.speak(speechSummary(card)))} disabled={!voice.supported} className="px-2 text-sm">
            {voice.speaking ? "Detener" : "Escuchar"}
          </Button>
          <Button variant="secondary" icon="share" onClick={share} className="px-2 text-sm">Compartir</Button>
          <Button icon="refresh" onClick={onRestart} className="px-2 text-sm">Nueva</Button>
        </div>
      </div>
    </div>
  );
}
