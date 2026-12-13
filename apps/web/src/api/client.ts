import { API_URL, USE_MOCK, type ChatStreamRequest, type ExplicarRequest, type ExplicarResponse, type ServerEvent } from "./protocol";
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

/** Error con un mensaje listo para mostrar (429/503 de /v1/explicar). */
export class ExplicarError extends Error {
  name = "ExplicarError";
}

/**
 * Pregunta de seguimiento sobre la ruta que ya se mostró (POST /v1/explicar, contrato §4.9).
 * Responde solo con los datos de la tarjeta; si la pregunta es otro problema, `nuevo_caso` es true.
 */
export async function explicar(body: ExplicarRequest, signal?: AbortSignal): Promise<ExplicarResponse> {
  if (USE_MOCK) {
    const puerta = body.card.primera_puerta.map((d) => d.nombre).join(" o ") || "la entidad de tu ruta";
    const llevar = body.card.que_llevar.slice(0, 2).join(" y ");
    return { respuesta: `Tu primera puerta es ${puerta}.${llevar ? ` Lleva ${llevar}.` : ""}`, nuevo_caso: false };
  }
  const r = await fetch(`${API_URL}/v1/explicar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (r.ok) return (await r.json()) as ExplicarResponse;
  const detail = await r.json().then((b: { detail?: unknown }) => (typeof b.detail === "string" ? b.detail : ""), () => "");
  throw new ExplicarError(detail || "No pude responder en este momento. Puedes volver a preguntar.");
}
