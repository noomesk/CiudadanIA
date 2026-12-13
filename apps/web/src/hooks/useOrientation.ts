import { useCallback, useRef, useState } from "react";
import { orient } from "../api/client";
import type { ChatStreamRequest, RouteCard, ServerEvent, StatusEvent } from "../api/protocol";
import { createSpeakQueue } from "./useSpeech";
import type { Ubicacion } from "./usePrefs";

/** Cómo llegó el mensaje: en voz, la respuesta se lee en voz alta frase a frase. */
export type Via = NonNullable<ChatStreamRequest["via"]>;

export type Phase = "idle" | "thinking" | "clarifying" | "result" | "error";

export type OrientationState = {
  phase: Phase;
  relato: string;
  questions: string[];
  card: RouteCard | null;
  text: string;
  streaming: boolean;
  /** Último aviso del servidor mientras espera (`status`). */
  status: StatusEvent | null;
  error: { message: string; guided: boolean } | null;
};

const INITIAL: OrientationState = {
  phase: "idle", relato: "", questions: [], card: null, text: "", streaming: false, status: null, error: null,
};

export function useOrientation(ubicacion: Ubicacion) {
  const [state, setState] = useState<OrientationState>(INITIAL);
  const abortRef = useRef<AbortController | null>(null);
  // La sesión anónima se reutiliza entre turnos (por ejemplo, al responder una pregunta).
  const sessionRef = useRef<string | undefined>(undefined);
  const voiceRef = useRef(createSpeakQueue());

  const run = useCallback(
    async (relato: string, answers: string[] = [], via: Via = "texto") => {
      abortRef.current?.abort();
      const voice = voiceRef.current;
      voice.cancel();
      const speaking = via !== "texto" && voice.supported;
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setState({ ...INITIAL, phase: "thinking", relato, streaming: true });

      const loc =
        ubicacion?.kind === "gps" ? { lat: ubicacion.lat, lon: ubicacion.lon }
        : ubicacion?.kind === "municipio" ? { codigo_dane: ubicacion.codigo_dane }
        : {};

      const onEvent = (ev: ServerEvent) => {
        if (speaking) {
          // Aviso inmediato al recibir y respuesta frase a frase; los demás avisos solo se muestran.
          if (ev.type === "status" && ev.stage === "recibido") voice.say(ev.text);
          else if (ev.type === "clarifying_question") ev.questions.forEach(voice.say);
          else if (ev.type === "token") voice.push(ev.text);
          else if (ev.type === "error") voice.say(ev.message);
          else if (ev.type === "done") voice.flush();
        }
        setState((s) => {
          switch (ev.type) {
            case "session":
              sessionRef.current = ev.session_token;
              return s;
            case "status":
              return { ...s, status: ev };
            case "clarifying_question":
              return { ...s, phase: "clarifying", questions: ev.questions };
            case "route_card":
              return { ...s, phase: "result", card: ev.card };
            case "token":
              return { ...s, text: s.text + ev.text };
            case "error":
              return { ...s, phase: "error", error: { message: ev.message, guided: ev.fallback === "guided_mode" } };
            case "done":
              return { ...s, streaming: false };
            default:
              return s;
          }
        });
      };

      try {
        await orient({ text: relato, answers, via, session_token: sessionRef.current, ...loc }, onEvent, ctrl.signal);
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        setState((s) => ({
          ...s, phase: "error", streaming: false,
          error: { message: "No pudimos conectarnos. Revisa tu conexión o usa el modo guiado.", guided: true },
        }));
      }
    },
    [ubicacion],
  );

  const reset = useCallback(() => {
    abortRef.current?.abort();
    voiceRef.current.cancel();
    setState(INITIAL);
  }, []);

  return { state, run, reset };
}
