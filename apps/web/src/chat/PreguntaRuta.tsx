import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { Via } from "../api/protocol";
import { Icon } from "../components/Icon";
import { useDictation, useReadAloud } from "../hooks/useSpeech";
import { SUGERENCIAS, type Respuesta, type Seccion } from "./seguimiento";

export type Preguntar = (pregunta: string, via: Via) => Promise<Respuesta>;

type Props = {
  onAsk: Preguntar;
  onChat: () => void;
  /** Llevar a la parte de la pantalla relacionada con la respuesta. */
  onSeccion?: (s: Seccion) => void;
  /** En "Tu situación": botón para ver el detalle en "Tus puertas" (sin salir solo de la pantalla). */
  onVerOpciones?: () => void;
  className?: string;
};

type Turno = { pregunta: string; respuesta?: Respuesta };

/**
 * Seguir preguntando sobre la ruta sin salir de la pantalla: micrófono (o texto), respuesta en
 * voz alta y botón para volver al chat. Todo queda también en la conversación del asistente.
 */
export function PreguntaRuta({ onAsk, onChat, onSeccion, onVerOpciones, className = "" }: Props) {
  const [abierto, setAbierto] = useState(false);
  const [turno, setTurno] = useState<Turno | null>(null);
  const [draft, setDraft] = useState("");
  const voice = useReadAloud();
  const pendiente = useRef(0);

  const preguntar = useCallback(async (texto: string, via: Via) => {
    const t = texto.trim();
    if (t.length < 2) return;
    const id = ++pendiente.current;
    setAbierto(true);
    setTurno({ pregunta: t });
    voice.cancel();
    const r = await onAsk(t, via);
    if (id !== pendiente.current) return; // llegó otra pregunta mientras tanto
    setTurno({ pregunta: t, respuesta: r });
    if (via !== "texto") voice.speak(r.texto); // si la persona habló, se le responde en voz
    if (r.seccion) onSeccion?.(r.seccion);
  }, [onAsk, onSeccion, voice]);

  const onFinal = useCallback((t: string) => void preguntar(t, "voz_tiempo_real"), [preguntar]);
  const mic = useDictation(onFinal);

  const toggleMic = () => {
    if (mic.listening) return mic.stop();
    voice.cancel();
    setAbierto(true);
    mic.start();
  };
  const cerrar = () => { mic.stop(); voice.cancel(); setAbierto(false); };
  const enviar = () => { const t = draft; setDraft(""); void preguntar(t, "texto"); };

  useEffect(() => {
    if (!abierto) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") cerrar(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto]);

  return (
    <>
      <div className={`flex flex-wrap items-center gap-2 ${className}`}>
        <button onClick={mic.supported ? toggleMic : () => setAbierto(true)} aria-pressed={mic.listening}
          aria-label={mic.listening ? "Dejar de escuchar" : mic.supported ? "Preguntarle al asistente por voz" : "Preguntarle al asistente"}
          className={`relative inline-flex min-h-12 items-center gap-2 rounded-full pl-1.5 pr-4 text-[0.95rem] font-medium transition ${mic.listening ? "bg-flame text-white" : "bg-lime text-night hover:bg-lime-strong"}`}>
          <span className={`relative grid size-9 place-items-center rounded-full ${mic.listening ? "bg-white/20" : "bg-night text-lime"}`}>
            {mic.listening && <span className="absolute inset-0 rounded-full bg-flame animate-pulse-ring" aria-hidden="true" />}
            <Icon name={mic.listening ? "stop" : mic.supported ? "mic" : "type"} className="relative size-5" strokeWidth={1.8} />
          </span>
          {mic.listening ? "Te escucho…" : "Pregúntame"}
        </button>
        <button onClick={() => { cerrar(); onChat(); }}
          className="inline-flex min-h-12 items-center gap-2 rounded-full border border-night/80 px-4 text-[0.95rem] font-medium text-night transition hover:bg-night hover:text-white">
          <Icon name="back" className="size-4" strokeWidth={1.8} /> Volver al chat
        </button>
      </div>

      {/* En un portal: la cabecera animada (transform) rompería el position: fixed. */}
      {abierto && createPortal(
        <div role="dialog" aria-label="Pregúntale al asistente" className="fixed inset-x-3 bottom-3 z-30 mx-auto max-w-xl animate-fade-up rounded-[1.75rem] bg-night p-4 text-white shadow-2xl sm:bottom-6 sm:p-5">
          <div className="flex items-center gap-2">
            <span className="text-[0.68rem] font-medium uppercase tracking-[0.16em] text-white/55">
              {mic.listening ? "Escuchando" : voice.speaking ? "Hablando" : "Pregúntale al asistente"}
            </span>
            <button onClick={cerrar} className="ml-auto grid size-9 place-items-center rounded-full hover:bg-white/10" aria-label="Cerrar"><Icon name="close" className="size-5" /></button>
          </div>

          <div className="mt-2 flex max-h-[45vh] flex-col gap-2 overflow-y-auto chat-scroll" aria-live="polite">
            {mic.listening && mic.interim && <p className="self-end rounded-[1.1rem] bg-lime/70 px-3.5 py-2 text-night">{mic.interim}</p>}
            {!mic.listening && turno && <p className="self-end rounded-[1.1rem] bg-lime px-3.5 py-2 text-night">{turno.pregunta}</p>}
            {!mic.listening && turno && (
              <p className="rounded-[1.1rem] bg-white/10 px-3.5 py-2.5 leading-snug">
                {turno.respuesta ? turno.respuesta.texto : <span className="text-white/60">Buscando en tu ruta…</span>}
              </p>
            )}
            {!turno && !mic.listening && (
              <div className="flex flex-wrap gap-2">
                {SUGERENCIAS.map((s) => (
                  <button key={s} onClick={() => void preguntar(s, "texto")} className="min-h-10 rounded-full border border-white/25 px-3.5 text-sm transition hover:bg-white hover:text-night">{s}</button>
                ))}
              </div>
            )}
          </div>

          {turno?.respuesta && !mic.listening && (
            <div className="mt-3 flex flex-wrap gap-2">
              {voice.supported && (
                <button onClick={() => (voice.speaking ? voice.cancel() : voice.speak(turno.respuesta!.texto))}
                  className="inline-flex min-h-10 items-center gap-1.5 rounded-full border border-white/25 px-3.5 text-sm transition hover:bg-white hover:text-night">
                  <Icon name={voice.speaking ? "stop" : "speaker"} className="size-4" strokeWidth={1.8} /> {voice.speaking ? "Detener" : "Escuchar"}
                </button>
              )}
              {onVerOpciones && turno.respuesta.seccion && (
                <button onClick={() => { cerrar(); onVerOpciones(); }} className="inline-flex min-h-10 items-center gap-1.5 rounded-full border border-white/25 px-3.5 text-sm transition hover:bg-white hover:text-night">
                  Verlo en mis opciones
                </button>
              )}
              <button onClick={() => { cerrar(); onChat(); }} className="inline-flex min-h-10 items-center gap-1.5 rounded-full bg-white px-3.5 text-sm text-night transition hover:bg-lime">
                {turno.respuesta.sinRespuesta ? "Contarlo en el chat" : "Seguir en el chat"}
              </button>
            </div>
          )}

          <form className="mt-3 flex items-center gap-2 rounded-full bg-white/10 p-1.5 focus-within:ring-2 focus-within:ring-lime" onSubmit={(e) => { e.preventDefault(); enviar(); }}>
            <label htmlFor="pregunta-ruta" className="sr-only">Escribe tu pregunta</label>
            <input id="pregunta-ruta" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500} autoComplete="off"
              placeholder="Escribe tu pregunta" className="min-h-10 flex-1 bg-transparent px-3 text-white outline-none placeholder:text-white/40" />
            {mic.supported && (
              <button type="button" onClick={toggleMic} aria-label={mic.listening ? "Dejar de escuchar" : "Hablar"}
                className={`grid size-10 shrink-0 place-items-center rounded-full ${mic.listening ? "bg-flame text-white" : "bg-white/15 text-white hover:bg-white/25"}`}>
                <Icon name={mic.listening ? "stop" : "mic"} className="size-5" strokeWidth={1.8} />
              </button>
            )}
            <button type="submit" disabled={!draft.trim()} aria-label="Enviar" className="grid size-10 shrink-0 place-items-center rounded-full bg-lime text-night disabled:opacity-35">
              <Icon name="arrow" className="size-5" strokeWidth={1.8} />
            </button>
          </form>
          <p className="mt-1.5 px-2 text-center text-[0.7rem] text-white/45">
            Te respondo con los datos de tu ruta; no es asesoría legal.{mic.supported && " Tu voz la transcribe tu navegador."}
          </p>
        </div>,
        document.body,
      )}
    </>
  );
}
