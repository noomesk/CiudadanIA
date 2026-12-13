import { useCallback, useRef, useState } from "react";
import { endSession, orient } from "../api/client";
import type { Foto, Habla, RouteCard, ServerEvent, Via } from "../api/protocol";
import type { Ubicacion } from "./usePrefs";

export type Phase = "idle" | "thinking" | "clarifying" | "result" | "error";

export type OrientationState = {
  phase: Phase;
  relato: string;
  questions: string[];
  card: RouteCard | null;
  /** Región aproximada por la forma de hablar (del `route_card`): elige la voz. Solo en memoria. */
  habla: Habla | undefined;
  text: string;
  /** Último aviso de espera del backend ("Estoy buscando en las rutas…"). */
  status: string;
  streaming: boolean;
  error: { message: string; guided: boolean; code?: string } | null;
};

const INITIAL: OrientationState = {
  phase: "idle", relato: "", questions: [], card: null, habla: undefined, text: "", status: "", streaming: false, error: null,
};

export function useOrientation(ubicacion: Ubicacion) {
  const [state, setState] = useState<OrientationState>(INITIAL);
  const abortRef = useRef<AbortController | null>(null);
  // Sesión anónima del backend: se reutiliza en los turnos de la misma conversación y se borra al cerrar.
  const sessionRef = useRef<string | null>(null);

  const run = useCallback(
    /** `silent`: vuelve a pedir la ruta (p. ej. al cambiar la ubicación) sin salir de la pantalla de resultado. */
    async (relato: string, answers: string[] = [], opts: { silent?: boolean; via?: Via; foto?: Foto | null } = {}) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      const silent = opts.silent === true;
      setState((s) => (silent ? { ...s, text: "", streaming: true } : { ...INITIAL, phase: "thinking", relato, streaming: true }));

      const loc =
        ubicacion?.kind === "gps" ? { lat: ubicacion.lat, lon: ubicacion.lon }
        : ubicacion?.kind === "municipio" ? { codigo_dane: ubicacion.codigo_dane }
        : {};

      const onEvent = (ev: ServerEvent) => {
        setState((s) => {
          switch (ev.type) {
            case "session":
              sessionRef.current = ev.session_token;
              if (ev.version && !ev.version.startsWith("1.")) console.warn(`La API usa el contrato ${ev.version}; el front espera 1.x`);
              return s;
            case "status":
              return { ...s, status: ev.text };
            case "clarifying_question":
              return silent ? s : { ...s, phase: "clarifying", questions: ev.questions };
            case "route_card": {
              // Al repetir la ruta por la ubicación no se reenvía la foto: se conserva lo que se entendió de ella.
              const documento = ev.card.documento ?? (silent ? s.card?.documento : null) ?? null;
              return { ...s, phase: "result", card: { ...ev.card, documento }, habla: ev.habla ?? s.habla };
            }
            case "token":
              return { ...s, text: s.text + ev.text };
            case "error":
              return silent ? { ...s, streaming: false } : { ...s, phase: "error", error: { message: ev.message, guided: ev.fallback === "guided_mode", code: ev.code } };
            case "done":
              return { ...s, streaming: false };
            default:
              return s;
          }
        });
      };

      try {
        await orient(
          { text: relato, answers, via: opts.via ?? "texto", foto: opts.foto ?? null, session_token: sessionRef.current ?? undefined, ...loc },
          onEvent,
          ctrl.signal,
        );
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        if (silent) return setState((s) => ({ ...s, streaming: false }));
        setState((s) => ({
          ...s, phase: "error", streaming: false,
          error: {
            message: (e as Error).name === "TurnError" ? (e as Error).message : "No pudimos conectarnos. Revisa tu conexión o usa el modo guiado.",
            guided: true,
          },
        }));
      }
    },
    [ubicacion],
  );

  const reset = useCallback(() => {
    abortRef.current?.abort();
    endSession(sessionRef.current);
    sessionRef.current = null;
    setState(INITIAL);
  }, []);

  const sessionToken = useCallback(() => sessionRef.current ?? undefined, []);
  return { state, run, reset, sessionToken };
}
