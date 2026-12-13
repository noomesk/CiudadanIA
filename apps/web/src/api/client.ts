import { USE_MOCK, type ChatStreamRequest, type ServerEvent } from "./protocol";
import { deleteSession, streamChat } from "./sse";
import { mockStream } from "../mocks/mockStream";

/** Punto único de entrada: datos de ejemplo (maqueta) o API real por SSE. */
export function orient(body: ChatStreamRequest, onEvent: (ev: ServerEvent) => void, signal?: AbortSignal) {
  return USE_MOCK ? mockStream(body, onEvent, signal) : streamChat(body, onEvent, signal);
}

/** Borra la sesión en el servidor (no aplica a los datos de ejemplo). */
export function endSession(sessionToken: string | null) {
  if (!USE_MOCK && sessionToken && sessionToken !== "demo") void deleteSession(sessionToken);
}
