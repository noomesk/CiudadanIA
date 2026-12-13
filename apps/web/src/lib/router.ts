import { useEffect, useState } from "react";

/**
 * Navegación mínima sin librerías: "/" (landing), "/chat" (asistente) y "/tablero" (métricas de impacto).
 * Los pasos del chat van en el hash (#situacion, #puertas) para que el botón
 * "atrás" del teléfono regrese al paso anterior.
 */
export type ChatEntry = { relato?: string; voz?: boolean };

export type Route = { path: "/" | "/chat" | "/tablero"; hash: string; state: ChatEntry | null };

function read(): Route {
  const p = window.location.pathname.replace(/\/+$/, "");
  const path = p === "/chat" ? "/chat" : p === "/tablero" ? "/tablero" : "/";
  return { path, hash: window.location.hash.replace("#", ""), state: (window.history.state as ChatEntry | null) ?? null };
}

export function navigate(to: string, state: ChatEntry | null = null, replace = false) {
  if (replace) window.history.replaceState(state, "", to);
  else window.history.pushState(state, "", to);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(read);
  useEffect(() => {
    const on = () => setRoute(read());
    window.addEventListener("popstate", on);
    return () => window.removeEventListener("popstate", on);
  }, []);
  return route;
}

/** Abre el asistente, opcionalmente con un relato ya escrito o con el micrófono. */
export const openChat = (entry: ChatEntry = {}) => navigate("/chat", entry);
