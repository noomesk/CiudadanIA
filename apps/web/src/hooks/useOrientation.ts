import { useCallback, useRef, useState } from "react";
import { orient } from "../api/client";
import type { RouteCard, ServerEvent } from "../api/protocol";
import type { Ubicacion } from "./usePrefs";

export type Phase = "idle" | "thinking" | "clarifying" | "result" | "error";

export type OrientationState = {
  phase: Phase;
  relato: string;
  questions: string[];
  card: RouteCard | null;
  text: string;
  streaming: boolean;
  error: { message: string; guided: boolean } | null;
};

const INITIAL: OrientationState = {
  phase: "idle", relato: "", questions: [], card: null, text: "", streaming: false, error: null,
};

export function useOrientation(ubicacion: Ubicacion) {
  const [state, setState] = useState<OrientationState>(INITIAL);
  const abortRef = useRef<AbortController | null>(null);

  const run = useCallback(
    /** `silent`: vuelve a pedir la ruta (p. ej. al cambiar la ubicación) sin salir de la pantalla de resultado. */
    async (relato: string, answers: string[] = [], opts: { silent?: boolean } = {}) => {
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
            case "clarifying_question":
              return silent ? s : { ...s, phase: "clarifying", questions: ev.questions };
            case "route_card":
              return { ...s, phase: "result", card: ev.card };
            case "token":
              return { ...s, text: s.text + ev.text };
            case "error":
              return silent ? { ...s, streaming: false } : { ...s, phase: "error", error: { message: ev.message, guided: ev.fallback === "guided_mode" } };
            case "done":
              return { ...s, streaming: false };
            default:
              return s;
          }
        });
      };

      try {
        await orient({ text: relato, answers, ...loc }, onEvent, ctrl.signal);
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        if (silent) return setState((s) => ({ ...s, streaming: false }));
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
    setState(INITIAL);
  }, []);

  return { state, run, reset };
}
