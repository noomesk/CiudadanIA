import type { Via } from "../api/protocol";
import { useEffect, useRef, useState } from "react";
import { LocationSheet } from "../components/LocationSheet";
import { useOrientation } from "../hooks/useOrientation";
import type { Ubicacion } from "../hooks/usePrefs";
import { navigate, type ChatEntry } from "../lib/router";
import { AsistenteScreen } from "./AsistenteScreen";
import { PuertasScreen } from "./PuertasScreen";
import { SituacionScreen } from "./SituacionScreen";
import { isEmergencia, sedeFor } from "./ruta";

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
  const { state, run, reset } = useOrientation(ubicacion);
  const [sheet, setSheet] = useState(false);
  const [chatKey, setChatKey] = useState(0);
  const answersRef = useRef<string[]>([]);
  const card = state.card ? { ...state.card, sede: sedeFor(state.card, ubicacion) } : null;
  const step = card && (hash === "situacion" || hash === "puertas") ? hash : "asistente";

  // Recargar en #situacion o #puertas sin conversación: volver al asistente.
  useEffect(() => {
    if (!state.card && hash) navigate("/chat", null, true);
  }, [hash, state.card]);

  useEffect(() => { window.scrollTo({ top: 0 }); }, [step]);

  // Al elegir o cambiar la ubicación en "Tus puertas", se pide de nuevo la ruta para traer la sede que corresponde.
  const lastUbicacion = useRef(ubicacion);
  useEffect(() => {
    if (lastUbicacion.current === ubicacion) return;
    lastUbicacion.current = ubicacion;
    if (state.card && ubicacion) void run(state.relato, answersRef.current, { silent: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ubicacion, run]);

  const trackedRun = (relato: string, answers: string[] = [], opts: { via?: Via } = {}) => {
    answersRef.current = answers;
    return run(relato, answers, opts);
  };
  const close = () => { reset(); navigate("/"); };
  const restart = () => { reset(); setChatKey((k) => k + 1); navigate("/chat", null, true); };
  const notMine = () => { reset(); setChatKey((k) => k + 1); navigate("/chat", null, true); };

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
          onListo={() => navigate(card && isEmergencia(card) ? "/chat#puertas" : "/chat#situacion")}
          onClose={close}
          onTemas={() => { reset(); navigate("/#temas"); }}
          a11y={a11y}
          onToggleA11y={onToggleA11y}
        />
      </div>

      {step === "situacion" && card && (
        <SituacionScreen card={card} onNext={() => navigate("/chat#puertas")} onNotMine={notMine}
          onBack={() => navigate("/chat")} onRestart={restart} />
      )}

      {step === "puertas" && card && (
        <PuertasScreen card={card} text={state.text} streaming={state.streaming} ubicacion={ubicacion}
          onPickUbicacion={() => setSheet(true)} onBack={() => navigate(isEmergencia(card) ? "/chat" : "/chat#situacion")} onRestart={restart} />
      )}

      {sheet && <LocationSheet onClose={() => setSheet(false)} onPick={(u) => { setUbicacion(u); setSheet(false); }} />}
    </>
  );
}
