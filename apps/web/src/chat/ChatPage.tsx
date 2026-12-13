import type { Foto, SeccionRuta, Via } from "../api/protocol";
import { useCallback, useEffect, useRef, useState } from "react";
import { LocationSheet } from "../components/LocationSheet";
import { useOrientation } from "../hooks/useOrientation";
import type { Ubicacion } from "../hooks/usePrefs";
import { navigate, type ChatEntry } from "../lib/router";
import { AsistenteScreen } from "./AsistenteScreen";
import { PuertasScreen } from "./PuertasScreen";
import { SituacionScreen } from "./SituacionScreen";
import { isEmergencia, sedeFor } from "./ruta";
import { useHilo } from "./useHilo";
import { precargarVoz } from "../hooks/useSpeech";
import { introSituacion } from "./SituacionScreen";
import { SUFIJO_INTRO } from "./Seguimiento";

type Props = {
  hash: string;
  entry: ChatEntry | null;
  ubicacion: Ubicacion;
  setUbicacion: (u: Ubicacion) => void;
  a11y: boolean;
  onToggleA11y: () => void;
};

/**
 * Subpágina /chat: 1) asistente de voz → 2) tu situación (#situacion) → 3) tus puertas (#puertas).
 * La conversación vive solo en memoria: al cerrar se borra.
 */
export function ChatPage({ hash, entry, ubicacion, setUbicacion, a11y, onToggleA11y }: Props) {
  const { state, run, reset, sessionToken } = useOrientation(ubicacion);
  const [sheet, setSheet] = useState(false);
  // La conversación sigue en las tres pantallas: si va por voz, "Tu situación" y "Tus puertas" también hablan y escuchan.
  const [modoVoz, setModoVoz] = useState(false);
  const [nuevoRelato, setNuevoRelato] = useState<{ id: number; texto: string; via: Via } | null>(null);
  const onModoVoz = useCallback((v: boolean) => setModoVoz(v), []);
  const onNuevoCaso = (texto: string, via: Via) => {
    setNuevoRelato((n) => ({ id: (n?.id ?? 0) + 1, texto, via }));
    navigate("/chat");
  };
  const [chatKey, setChatKey] = useState(0);
  const answersRef = useRef<string[]>([]);
  const card = state.card ? { ...state.card, sede: sedeFor(state.card, ubicacion) } : null;
  const step = card && (hash === "situacion" || hash === "puertas") ? hash : "asistente";

  // Recargar en #situacion o #puertas sin conversación: volver al asistente.
  useEffect(() => {
    if (!state.card && hash) navigate("/chat", null, true);
  }, [hash, state.card]);

  useEffect(() => { window.scrollTo({ top: 0 }); }, [step]);

  // En voz, el audio de lo que se dirá al pasar a "Tu situación" se pide apenas llega la ruta: suena sin esperar.
  useEffect(() => {
    if (!modoVoz || !state.card || state.card.submateria_id === "EMERGENCIA") return;
    precargarVoz("Listo. Ya sé a dónde puedes ir. Te muestro tu situación, y si algo no lo entiendes, me preguntas.", state.habla);
    precargarVoz(`${introSituacion(state.card)}${SUFIJO_INTRO}`, state.habla);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.card?.submateria_id, modoVoz]);

  // Un solo hilo de preguntas sobre la ruta para el chat, "Tu situación" y "Tus puertas".
  // "Ya concilié y no cumplió": mismo caso, otra etapa. La ruta se pide de nuevo con ese dato y cambia de puerta.
  const rehacerRuta = useCallback((dato: string, via: Via) => {
    answersRef.current = [...answersRef.current, dato];
    void run(state.relato, answersRef.current, { silent: true, via });
  }, [run, state.relato]);
  const hilo = useHilo({ card, habla: state.habla, sessionToken, relato: state.relato, explicacion: state.text, onRehacerRuta: rehacerRuta });

  // Hasta dónde llegó la persona en esta ruta: al volver al chat, el botón la lleva de regreso ahí.
  const [visto, setVisto] = useState<"situacion" | "puertas" | null>(null);
  useEffect(() => {
    if (!state.card) setVisto(null);
    else if (step === "puertas") setVisto("puertas");
    else if (step === "situacion") setVisto((v) => v ?? "situacion");
  }, [step, state.card]);

  const toChat = useCallback(() => navigate("/chat"), []);
  const irA = useCallback((dest: "situacion" | "puertas") => navigate(`/chat#${dest}`), []);
  // Llevar a una parte de "Tus puertas": si hace falta, cambia de pantalla y luego desplaza.
  const stepRef = useRef(step);
  stepRef.current = step;
  const irSeccion = useCallback((s: SeccionRuta) => {
    const cambia = stepRef.current !== "puertas";
    if (cambia) navigate("/chat#puertas");
    setTimeout(() => document.getElementById(s)?.scrollIntoView({ behavior: "smooth", block: "start" }), cambia ? 400 : 60);
  }, []);

  // Al elegir o cambiar la ubicación en "Tus puertas", se pide de nuevo la ruta para traer la sede que corresponde.
  const lastUbicacion = useRef(ubicacion);
  useEffect(() => {
    if (lastUbicacion.current === ubicacion) return;
    lastUbicacion.current = ubicacion;
    if (state.card && ubicacion) void run(state.relato, answersRef.current, { silent: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ubicacion, run]);

  const trackedRun = (relato: string, answers: string[] = [], opts: { via?: Via; foto?: Foto | null } = {}) => {
    answersRef.current = answers;
    return run(relato, answers, opts);
  };
  const close = () => { reset(); navigate("/"); };
  const restart = () => { reset(); setNuevoRelato(null); setChatKey((k) => k + 1); navigate("/chat", null, true); };
  const notMine = restart;
  const seguir = { card: card!, onUbicacion: () => setSheet(true), hilo, habla: state.habla, modoVoz, onModoVoz, onNuevoCaso, onChat: toChat, onIrSeccion: irSeccion };

  return (
    <>
      {/* El asistente se mantiene montado para conservar la conversación al volver de las otras pantallas. */}
      <div hidden={step !== "asistente"}>
        <AsistenteScreen
          key={chatKey}
          state={state}
          run={trackedRun}
          reset={reset}
          initialRelato={entry?.relato}
          startWithVoice={entry?.voz}
          onListo={() => irA(visto === "puertas" || (card && isEmergencia(card)) ? "puertas" : "situacion")}
          onIr={irA}
          card={card}
          hilo={hilo}
          visto={visto}
          activo={step === "asistente"}
          onIrSeccion={irSeccion}
          onUbicacion={() => setSheet(true)}
          onClose={close}
          onTemas={() => { reset(); navigate("/#temas"); }}
          a11y={a11y}
          onToggleA11y={onToggleA11y}
          onModoVoz={onModoVoz}
          modoVoz={modoVoz}
          nuevoRelato={nuevoRelato}
        />
      </div>

      {step === "situacion" && card && (
        <SituacionScreen card={card} onNext={() => navigate("/chat#puertas")} onNotMine={notMine}
          onBack={toChat} onRestart={restart} seguir={seguir} />
      )}

      {step === "puertas" && card && (
        <PuertasScreen card={card} text={state.text} streaming={state.streaming} ubicacion={ubicacion}
          onPickUbicacion={() => setSheet(true)} onBack={() => navigate(isEmergencia(card) ? "/chat" : "/chat#situacion")} onRestart={restart}
          seguir={seguir} />
      )}

      {sheet && <LocationSheet onClose={() => setSheet(false)} onPick={(u) => { setUbicacion(u); setSheet(false); }} />}
    </>
  );
}
