// Barra para seguir la conversación en "Tu situación" y "Tus puertas": la persona pregunta por voz o
// por texto ("no entiendo qué es conciliar", "¿dónde queda?") y la respuesta queda en el mismo hilo del
// chat (useHilo). Si va por voz, la app le habla y la vuelve a escuchar; en "Tus puertas" lleva a la
// parte de la pantalla que responde. "Volver al chat" retoma la conversación donde iba.
import { useCallback, useEffect, useRef, useState } from "react";
import type { Habla, RouteCard, SeccionRuta, Via } from "../api/protocol";
import { Icon } from "../components/Icon";
import { useDictation, useReadAloud } from "../hooks/useSpeech";
import { abrirMapa, pideMapa } from "./mapa";
import { FuentesCitadas, UrgenciaBanner } from "./ruta";
import { MiniTarjeta } from "./TarjetasChat";
import { PIDE_FUENTES, type Hilo } from "./useHilo";

/** Un comando de voz de la pantalla, p. ej. "ver mis opciones". */
export type ComandoVoz = { patron: RegExp; accion: () => void };

type Props = {
  /** La tarjeta con la sede de la ubicación elegida (para "abre el mapa"). */
  card: RouteCard;
  /** Elegir el municipio (cuando aún no hay sede). */
  onUbicacion: () => void;
  hilo: Hilo;
  donde: "situacion" | "puertas";
  habla?: Habla;
  /** La conversación viene por voz: al llegar se dice `intro` y se escucha. */
  modoVoz: boolean;
  onModoVoz: (voz: boolean) => void;
  /** Lo que se dice al llegar a la pantalla, solo en modo voz. */
  intro: string;
  comandos?: ComandoVoz[];
  /** El paso siguiente de la pantalla, a mano también con el panel abierto. */
  siguiente?: { label: string; onClick: () => void };
  /** La pregunta cuenta otro problema: se lleva al asistente como relato nuevo. */
  onNuevoCaso: (texto: string, via: Via) => void;
  /** Volver al chat, con la conversación tal como iba. */
  onChat: () => void;
  /** Llevar a una parte de "Tus puertas" (en "Tus puertas" desplaza; desde "Tu situación" cambia de pantalla). */
  onIrSeccion: (s: SeccionRuta) => void;
};

/** Lo que ChatPage pasa a "Tu situación" y "Tus puertas" para seguir la conversación. */
export type SeguirProps = Pick<Props, "card" | "onUbicacion" | "hilo" | "habla" | "modoVoz" | "onModoVoz" | "onNuevoCaso" | "onChat" | "onIrSeccion">;

/** Se agrega a la intro de cada pantalla (exportado para precargar el audio con el mismo texto). */
export const SUFIJO_INTRO = " Si algo no lo entiendes, pregúntame. Para seguir en el chat, di: volver al chat.";
const RAPIDAS = ["Explícamelo más fácil", "¿Qué tengo que llevar?", "¿Dónde queda?", "¿Qué hago primero?"];
const VOLVER_CHAT = /\b(volver|vuelve|regresar|regresa|ir|vamos)\s+(al\s+)?(chat|asistente)\b|^(al\s+)?chat$/;
const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[¿?¡!.,]/g, "").trim();

export function Seguimiento({ card, onUbicacion, hilo, donde, habla, modoVoz, onModoVoz, intro, comandos = [], siguiente, onNuevoCaso, onChat, onIrSeccion }: Props) {
  const [abierto, setAbierto] = useState(false);
  const [draft, setDraft] = useState("");
  const listRef = useRef<HTMLDivElement>(null);
  const modoVozRef = useRef(modoVoz);
  modoVozRef.current = modoVoz;
  // Qué hacer al terminar de hablar: llevar un caso nuevo al asistente o volver a escuchar.
  const nuevoPendiente = useRef<{ texto: string; via: Via } | null>(null);
  const alTerminar = useRef<() => void>(() => {});
  const voice = useReadAloud(() => alTerminar.current());
  const aviso = useReadAloud(); // frases de espera: al terminar no se abre el micrófono

  // La barra va fija abajo: un espacio del mismo alto al final de la página deja ver todo lo de arriba.
  const barRef = useRef<HTMLDivElement>(null);
  const [alto, setAlto] = useState(0);
  useEffect(() => {
    const el = barRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setAlto(el.offsetHeight));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const irAlChat = useCallback(() => { voice.cancel(); onChat(); }, [onChat, voice]);

  const preguntar = useCallback(async (pregunta: string, deVoz: boolean) => {
    const q = pregunta.trim();
    if (!q) return;
    if (deVoz) {
      const n = norm(q);
      if (VOLVER_CHAT.test(n)) return irAlChat();
      const cmd = comandos.find((c) => c.patron.test(n));
      if (cmd) { voice.cancel(); return cmd.accion(); }
      if (!modoVozRef.current) onModoVoz(true);
    }
    setAbierto(true);
    voice.cancel();
    if (pideMapa(q)) { // se abre aquí mismo, antes de esperar nada: así cuenta como el toque de la persona
      const m = abrirMapa(card);
      hilo.anotar(q, m.texto, donde, "sede");
      if (m.estado === "sin_sede") onUbicacion();
      else onIrSeccion("sede");
      if (deVoz || modoVozRef.current) void voice.speak(m.texto, habla);
      return;
    }
    const via: Via = deVoz ? "voz_tiempo_real" : "texto";
    if ((deVoz || modoVozRef.current) && PIDE_FUENTES.test(q)) void aviso.speak("Déjame buscarlo en fuentes oficiales.", habla);
    const r = await hilo.preguntar(q, via, donde);
    if (!r) return;
    nuevoPendiente.current = r.nuevoCaso ? { texto: q, via } : null;
    // En "Tus puertas" se lleva a la parte que responde; en "Tu situación" queda el botón para verla.
    if (r.seccion && donde === "puertas") onIrSeccion(r.seccion);
    if (deVoz || modoVozRef.current) void voice.speak(r.texto, habla);
    else if (r.nuevoCaso) setTimeout(() => alTerminar.current(), 2500); // en texto: se lee el aviso y se pasa
  }, [aviso, card, comandos, donde, habla, hilo, irAlChat, onIrSeccion, onModoVoz, onUbicacion, voice]);

  const onFinal = useCallback((t: string) => void preguntar(t, true), [preguntar]);
  const mic = useDictation(onFinal);

  alTerminar.current = () => {
    const nuevo = nuevoPendiente.current;
    if (nuevo) { nuevoPendiente.current = null; return onNuevoCaso(nuevo.texto, nuevo.via); }
    if (modoVozRef.current && !mic.listening) mic.start();
  };

  // Al llegar a la pantalla en modo voz: decir lo esencial e invitar a preguntar; luego escuchar.
  const dicho = useRef(false);
  useEffect(() => {
    if (dicho.current || !modoVoz || !intro) return;
    dicho.current = true;
    void voice.speak(`${intro}${SUFIJO_INTRO}`, habla);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [hilo.turnos, hilo.pensando, mic.interim, abierto]);

  const toggleMic = () => {
    if (mic.listening) return mic.stop();
    voice.cancel();
    setAbierto(true);
    onModoVoz(true);
    mic.start();
  };
  const enviar = () => {
    const t = draft;
    setDraft("");
    void preguntar(t, false);
  };
  // "Detener": se calla y deja de esperar la respuesta; el micrófono no se abre solo.
  const ocupado = voice.speaking || aviso.speaking || hilo.pensando;
  const detener = () => { voice.cancel(); aviso.cancel(); hilo.cancelar(); nuevoPendiente.current = null; };
  const estado = mic.listening ? "Te escucho…" : hilo.pensando ? (hilo.buscandoFuentes ? "Buscando en fuentes oficiales…" : "Buscando en tu ruta…") : voice.speaking ? "Hablando…" : "";

  return (
    <>
      <div aria-hidden="true" className="shrink-0" style={{ height: alto }} />
      <div ref={barRef} className="on-dark fixed inset-x-0 bottom-0 z-30 px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-6">
        <div className="mx-auto w-full max-w-[760px] rounded-[1.75rem] bg-night text-white shadow-[0_-8px_40px_rgba(0,0,0,0.25)]">
          {abierto && (
            <div className="border-b border-white/10 px-4 pt-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/60">{estado || "Pregúntame sobre tu ruta"}</p>
                <button type="button" onClick={() => { setAbierto(false); voice.cancel(); mic.stop(); }} aria-label="Cerrar la conversación"
                  className="grid size-9 place-items-center rounded-full hover:bg-white/10"><Icon name="close" className="size-5" /></button>
              </div>
              <div ref={listRef} className="chat-scroll mt-2 flex max-h-[40dvh] flex-col gap-2 overflow-y-auto pb-3" aria-live="polite">
                {hilo.turnos.length === 0 && <p className="text-white/70">Pregunta lo que no entiendas: qué es una palabra, qué llevar, dónde queda o qué hacer primero.</p>}
                {hilo.turnos.map((t) => (
                  <div key={t.id} className={`max-w-[88%] rounded-[1.1rem] px-4 py-2.5 leading-snug ${t.who === "tu" ? "self-end bg-lime text-night" : "self-start bg-white/10"}`}>
                    {t.texto}
                    <FuentesCitadas fuentes={t.fuentes} oscuro />
                    {t.lineas && <div className="mt-2"><UrgenciaBanner card={t.lineas} compact /></div>}
                    {/* En "Tu situación" la respuesta trae su tarjeta; en "Tus puertas" se lleva a la parte de la pantalla. */}
                    {donde === "situacion" && t.who === "asistente" && t.seccion && !t.lineas && (
                      <div className="mt-2 text-night"><MiniTarjeta card={card} seccion={t.seccion} onVer={onIrSeccion} onUbicacion={onUbicacion} /></div>
                    )}
                    {t.who === "asistente" && !t.lineas && (
                      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
                        {voice.supported && (
                          <button type="button" onClick={() => void voice.speak(t.texto, habla)} className="flex min-h-8 items-center gap-1 text-xs text-white/60 hover:text-lime">
                            <Icon name="speaker" className="size-3.5" /> Escuchar
                          </button>
                        )}
                        {t.seccion && (
                          <button type="button" onClick={() => onIrSeccion(t.seccion!)} className="flex min-h-8 items-center gap-1 text-xs text-white/60 hover:text-lime">
                            {donde === "puertas" ? "Ir ahí" : "Verlo en mis opciones"} <Icon name="arrow" className="size-3.5" />
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                ))}
                {hilo.pensando && <div className="self-start rounded-[1.1rem] bg-white/10 px-4 py-2.5 text-white/60">{hilo.buscandoFuentes ? "Buscando en fuentes oficiales…" : "Buscando en tu ruta…"}</div>}
                {mic.listening && mic.interim && <div className="max-w-[88%] self-end rounded-[1.1rem] bg-lime/70 px-4 py-2.5 text-night">{mic.interim}</div>}
              </div>
              {!hilo.pensando && (
                <div className="flex flex-wrap gap-2 pb-3">
                  {siguiente && (
                    <button type="button" onClick={siguiente.onClick}
                      className="min-h-10 rounded-full bg-lime px-4 text-sm font-medium text-night transition hover:bg-lime-strong">{siguiente.label} →</button>
                  )}
                  {RAPIDAS.map((r) => (
                    <button key={r} type="button" onClick={() => void preguntar(r, false)}
                      className="min-h-10 rounded-full border border-white/25 px-4 text-sm transition hover:bg-white hover:text-night">{r}</button>
                  ))}
                </div>
              )}
            </div>
          )}
          <form className="flex items-center gap-1.5 p-2 sm:gap-2" onSubmit={(e) => { e.preventDefault(); enviar(); }}>
            <button type="button" onClick={irAlChat} aria-label="Volver al chat" title="Volver al chat"
              className="inline-flex min-h-11 min-w-11 shrink-0 sm:min-h-12 sm:min-w-12 items-center justify-center gap-1 rounded-full bg-white/10 px-3 text-sm font-medium hover:bg-white/20">
              {/* En celular solo la flecha: así el campo deja leer "¿Dudas? Pregúntame" completo. */}
              <Icon name="back" className="size-4" strokeWidth={1.8} /> <span className="hidden sm:inline">Chat</span>
            </button>
            {mic.supported && (
              <button type="button" onClick={toggleMic} aria-pressed={mic.listening} aria-label={mic.listening ? "Dejar de escuchar" : "Preguntar hablando"}
                className={`relative grid size-11 shrink-0 place-items-center rounded-full transition sm:size-12 ${mic.listening ? "bg-flame text-white" : "bg-lime text-night hover:bg-lime-strong"}`}>
                {mic.listening && <span className="absolute inset-0 rounded-full bg-flame animate-pulse-ring" aria-hidden="true" />}
                <Icon name={mic.listening ? "stop" : "mic"} className="relative size-6" strokeWidth={1.8} />
              </button>
            )}
            <label htmlFor="seguimiento-input" className="sr-only">Escribe tu pregunta</label>
            <input id="seguimiento-input" value={draft} onChange={(e) => setDraft(e.target.value)} onFocus={() => setAbierto(true)} maxLength={500}
              placeholder={estado || "¿Dudas? Pregúntame"} autoComplete="off"
              className="min-h-11 min-w-0 flex-1 rounded-full bg-white/10 pl-3 pr-2 sm:min-h-12 sm:pr-4 text-[0.95rem] text-white sm:px-4 sm:text-base outline-none placeholder:text-white/60 focus:ring-2 focus:ring-lime" />
            {ocupado && !draft.trim() ? (
              <button type="button" onClick={detener} aria-label="Detener" title="Detener"
                className="grid size-11 shrink-0 place-items-center rounded-full bg-flame text-white sm:size-12">
                <Icon name="stop" className="size-5" strokeWidth={2} />
              </button>
            ) : (
              <button type="submit" disabled={!draft.trim() || hilo.pensando} aria-label="Enviar pregunta"
                className="grid size-11 shrink-0 place-items-center rounded-full bg-white text-night disabled:opacity-35 sm:size-12">
                <Icon name="arrow" className="size-5" strokeWidth={1.8} />
              </button>
            )}
          </form>
        </div>
      </div>
    </>
  );
}
