// Conversación de seguimiento en "Tu situación" y "Tus puertas": la persona puede seguir preguntando
// ("no entiendo qué es conciliar", "explícamelo más fácil") y, si va por voz, la app le habla y la escucha.
// Responde POST /v1/explicar solo con los datos de la tarjeta (contrato §4.9). Nada se guarda.
import { useCallback, useEffect, useRef, useState } from "react";
import { ExplicarError, explicar } from "../api/client";
import type { Habla, RouteCard, TurnoExplicar, Via } from "../api/protocol";
import { Icon } from "../components/Icon";
import { useDictation, useReadAloud } from "../hooks/useSpeech";
import { UrgenciaBanner } from "./ruta";

type Turno = { id: number; who: "tu" | "asistente"; texto: string; card?: RouteCard };

/** Un comando de voz de la pantalla, p. ej. "ver mis puertas". */
export type ComandoVoz = { patron: RegExp; accion: () => void };

type Props = {
  card: RouteCard;
  habla?: Habla;
  sessionToken: () => string | undefined;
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
};

/** Lo que ChatPage pasa a "Tu situación" y "Tus puertas" para seguir la conversación. */
export type SeguirProps = Pick<Props, "habla" | "sessionToken" | "modoVoz" | "onModoVoz" | "onNuevoCaso">;

const RAPIDAS = ["Explícamelo más fácil", "¿Qué tengo que llevar?", "¿Qué hago primero?"];
const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

export function Seguimiento({ card, habla, sessionToken, modoVoz, onModoVoz, intro, comandos = [], siguiente, onNuevoCaso }: Props) {
  const [abierto, setAbierto] = useState(false);
  const [turnos, setTurnos] = useState<Turno[]>([]);
  const turnosRef = useRef(turnos);
  turnosRef.current = turnos;
  const [draft, setDraft] = useState("");
  const [pensando, setPensando] = useState(false);
  const idRef = useRef(0);
  const pedido = useRef<AbortController | null>(null);
  const listRef = useRef<HTMLDivElement>(null);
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
  const modoVozRef = useRef(modoVoz);
  modoVozRef.current = modoVoz;
  // Qué hacer al terminar de hablar: llevar un caso nuevo al asistente o volver a escuchar.
  const nuevoPendiente = useRef<{ texto: string; via: Via } | null>(null);
  const alTerminar = useRef<() => void>(() => {});
  const voice = useReadAloud(() => alTerminar.current());

  const agregar = (who: Turno["who"], texto: string, extra?: Partial<Turno>) =>
    setTurnos((t) => [...t, { id: idRef.current++, who, texto, ...extra }]);

  const preguntar = useCallback(async (pregunta: string, deVoz: boolean) => {
    const q = pregunta.trim();
    if (!q) return;
    if (deVoz) {
      const n = norm(q);
      const cmd = comandos.find((c) => c.patron.test(n));
      if (cmd) { voice.cancel(); return cmd.accion(); }
    }
    if (deVoz && !modoVozRef.current) onModoVoz(true);
    setAbierto(true);
    agregar("tu", q); // después de leer el historial: la pregunta actual no va en él
    setPensando(true);
    pedido.current?.abort();
    const ctrl = new AbortController();
    pedido.current = ctrl;
    const via: Via = deVoz ? "voz_tiempo_real" : "texto";
    const previos = turnosRef.current;
    const historial: TurnoExplicar[] = [];
    for (let i = 0; i + 1 < previos.length; i++) {
      if (previos[i].who === "tu" && previos[i + 1].who === "asistente") historial.push({ pregunta: previos[i].texto, respuesta: previos[i + 1].texto });
    }
    try {
      const r = await explicar({ pregunta: q, card, historial: historial.slice(-6), via, habla, session_token: sessionToken() }, ctrl.signal);
      if (pedido.current !== ctrl) return;
      const conLineas = r.emergencia?.lineas.length ? { ...card, emergencia: r.emergencia } : undefined;
      agregar("asistente", r.respuesta, { card: conLineas });
      nuevoPendiente.current = r.nuevo_caso ? { texto: q, via } : null;
      if (deVoz || modoVozRef.current) void voice.speak(r.respuesta, habla);
      else if (r.nuevo_caso) setTimeout(() => alTerminar.current(), 2500); // en texto: se lee el aviso y se pasa
    } catch (e) {
      if ((e as Error).name === "AbortError" || pedido.current !== ctrl) return;
      const t = e instanceof ExplicarError ? e.message : "No pude conectarme. Revisa tu conexión y vuelve a preguntar.";
      agregar("asistente", t);
      if (deVoz || modoVozRef.current) void voice.speak(t, habla);
    } finally {
      if (pedido.current === ctrl) setPensando(false);
    }
  }, [card, comandos, habla, onModoVoz, sessionToken, voice]);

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
    void voice.speak(`${intro} Si algo no lo entiendes, pregúntame.`, habla);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => () => { pedido.current?.abort(); }, []);
  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [turnos, pensando, mic.interim]);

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
  const estado = mic.listening ? "Te escucho…" : pensando ? "Pensando…" : voice.speaking ? "Hablando…" : "";

  const micBtn = mic.supported && (
    <button type="button" onClick={toggleMic} aria-pressed={mic.listening} aria-label={mic.listening ? "Dejar de escuchar" : "Preguntar hablando"}
      className={`relative grid size-12 shrink-0 place-items-center rounded-full transition ${mic.listening ? "bg-flame text-white" : "bg-lime text-night hover:bg-lime-strong"}`}>
      {mic.listening && <span className="absolute inset-0 rounded-full bg-flame animate-pulse-ring" aria-hidden="true" />}
      <Icon name={mic.listening ? "stop" : "mic"} className="relative size-6" strokeWidth={1.8} />
    </button>
  );

  return (
    <>
    <div aria-hidden="true" className="shrink-0" style={{ height: alto }} />
    <div ref={barRef} className="on-dark fixed inset-x-0 bottom-0 z-30 px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-6">
      <div className="mx-auto w-full max-w-[760px] rounded-[1.75rem] bg-night text-white shadow-[0_-8px_40px_rgba(0,0,0,0.25)]">
        {abierto && (
          <div className="border-b border-white/10 px-4 pt-3">
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/60">Pregúntame sobre tu ruta</p>
              <button type="button" onClick={() => { setAbierto(false); voice.cancel(); mic.stop(); }} aria-label="Cerrar la conversación"
                className="grid size-9 place-items-center rounded-full hover:bg-white/10"><Icon name="close" className="size-5" /></button>
            </div>
            <div ref={listRef} className="chat-scroll mt-2 flex max-h-[40dvh] flex-col gap-2 overflow-y-auto pb-3" aria-live="polite">
              {turnos.length === 0 && <p className="text-white/70">Pregunta lo que no entiendas: qué es una palabra, qué llevar o qué hacer primero.</p>}
              {turnos.map((t) => (
                <div key={t.id} className={`max-w-[88%] rounded-[1.1rem] px-4 py-2.5 leading-snug ${t.who === "tu" ? "self-end bg-lime text-night" : "self-start bg-white/10"}`}>
                  {t.texto}
                  {t.card && <div className="mt-2"><UrgenciaBanner card={t.card} compact /></div>}
                  {t.who === "asistente" && voice.supported && !t.card && (
                    <button type="button" onClick={() => void voice.speak(t.texto, habla)} className="mt-1 flex items-center gap-1 text-xs text-white/60 hover:text-lime">
                      <Icon name="speaker" className="size-3.5" /> Escuchar
                    </button>
                  )}
                </div>
              ))}
              {mic.listening && mic.interim && <div className="max-w-[88%] self-end rounded-[1.1rem] bg-lime/70 px-4 py-2.5 text-night">{mic.interim}</div>}
            </div>
            {!pensando && (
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
        <form className="flex items-center gap-2 p-2" onSubmit={(e) => { e.preventDefault(); enviar(); }}>
          {micBtn}
          <label htmlFor="seguimiento-input" className="sr-only">Escribe tu pregunta</label>
          <input id="seguimiento-input" value={draft} onChange={(e) => setDraft(e.target.value)} onFocus={() => setAbierto(true)} maxLength={500}
            placeholder={estado || "¿Tienes dudas? Pregúntame"} autoComplete="off"
            className="min-h-12 min-w-0 flex-1 rounded-full bg-white/10 px-4 text-white outline-none placeholder:text-white/60 focus:ring-2 focus:ring-lime" />
          <button type="submit" disabled={!draft.trim() || pensando} aria-label="Enviar pregunta"
            className="grid size-12 shrink-0 place-items-center rounded-full bg-white text-night disabled:opacity-35">
            <Icon name="arrow" className="size-5" strokeWidth={1.8} />
          </button>
        </form>
      </div>
    </div>
    </>
  );
}
