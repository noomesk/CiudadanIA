import { useCallback, useRef, useState } from "react";
import { orient } from "../api/client";
import type { ChatStreamRequest, RouteCard, ServerEvent, StatusEvent } from "../api/protocol";
import { createSpeakQueue } from "./useSpeech";
import type { Ubicacion } from "./usePrefs";

/**
 * Mientras llega la respuesta en modo voz se cuenta qué es la app, frase por frase y sin cortar ninguna.
 * Al terminar cada frase: si ya hay respuesta, se lee; si no, sigue otra frase corta que conecta.
 */
const NARRATION = [
  "Con EntiApp puedes saber a dónde acudir cuando tienes un problema.",
  "Te decimos cuál es tu primera puerta, la entidad que te atiende.",
  "También te contamos si debes intentar conciliar antes de ir.",
  "Y qué documentos te conviene llevar.",
  "No necesitas registrarte ni darnos datos personales.",
  "Si no estamos seguros de la ruta, te decimos con quién hablar.",
];
const CONSULTING = "Estamos consultando las fuentes para darte una mejor respuesta.";
const GAVE_UP = "Lo siento, no pudimos procesar tu solicitud. Intenta de nuevo o usa el modo guiado.";
const CONSULT_AT_MS = 30_000;
const GIVE_UP_AT_MS = 60_000;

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
      const started = Date.now();
      let answered = false; // ya llegó algo que leer: la respuesta, una pregunta o un error
      let consulted = false;
      let line = 0;
      const giveUp = () => {
        ctrl.abort();
        setState((s) => ({ ...s, phase: "error", streaming: false, error: { message: GAVE_UP, guided: true } }));
      };
      // Respaldo si el navegador no avisa el fin de una frase: a los 60 s se cancela igual.
      const hardStop = window.setTimeout(() => {
        if (!answered && !ctrl.signal.aborted) {
          answered = true;
          voice.say(GAVE_UP);
          giveUp();
        }
      }, GIVE_UP_AT_MS + 5_000);
      const narrate = () => {
        if (answered || ctrl.signal.aborted) return;
        const waited = Date.now() - started;
        if (waited >= GIVE_UP_AT_MS) {
          answered = true;
          voice.say(GAVE_UP);
          return giveUp();
        }
        let next = NARRATION[line++ % NARRATION.length];
        if (waited >= CONSULT_AT_MS && !consulted) {
          consulted = true;
          next = CONSULTING;
        }
        voice.sayThen(next, narrate);
      };
      if (speaking) narrate();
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
          // Lo que llega se encola detrás de la frase que esté sonando: nunca la corta.
          if (ev.type === "clarifying_question" || ev.type === "token" || ev.type === "error") answered = true;
          if (ev.type === "clarifying_question") ev.questions.forEach((q) => voice.say(q));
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
        const message = "No pudimos conectarnos. Revisa tu conexión o usa el modo guiado.";
        if (speaking && !answered) voice.say(message);
        setState((s) => ({ ...s, phase: "error", streaming: false, error: { message, guided: true } }));
      } finally {
        answered = true; // el turno terminó: no hay más narración
        window.clearTimeout(hardStop);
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
