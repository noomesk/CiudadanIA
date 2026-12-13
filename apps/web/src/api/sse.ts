import { API_URL, USE_MOCK, type ChatStreamRequest, type ServerEvent } from "./protocol";

/** El cliente cancela un turno a los 60 s (el servidor corta a los 55 s). Contrato §8.3 y §11. */
const TURN_TIMEOUT_MS = 60_000;

/** Falla del turno con un mensaje que se puede mostrar tal cual. */
export class TurnError extends Error {
  name = "TurnError";
}

/** GET /health sin esperar respuesta: arranca la instancia en frío (~4 s) antes de la primera consulta. */
export function warmUp() {
  if (USE_MOCK) return;
  fetch(`${API_URL}/health`, { method: "GET", cache: "no-store" }).catch(() => {
    /* la primera consulta reintentará el arranque */
  });
}

/** POST /v1/session/delete: borra la sesión anónima en el servidor. Si falla, vence sola en 2 h. */
export async function deleteSession(sessionToken: string): Promise<void> {
  try {
    await fetch(`${API_URL}/v1/session/delete`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_token: sessionToken }),
      keepalive: true,
    });
  } catch {
    /* sin red: la sesión vence sola */
  }
}

/**
 * POST /v1/chat/stream con Server-Sent Events.
 * Se usa fetch + ReadableStream porque EventSource no admite POST.
 */
export async function streamChat(
  body: ChatStreamRequest,
  onEvent: (ev: ServerEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  // Se cancela si la persona sale (signal) o si pasan 60 s sin terminar el turno.
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(new DOMException("timeout", "TimeoutError")), TURN_TIMEOUT_MS);
  signal?.addEventListener("abort", () => ctrl.abort(signal.reason), { once: true });
  let gotDone = false;
  try {
    await readStream(body, (ev) => { if (ev.type === "done") gotDone = true; onEvent(ev); }, ctrl.signal);
  } catch (e) {
    if (signal?.aborted) throw e; // la persona canceló: no es un error que mostrar
    if (ctrl.signal.aborted) throw new TurnError("La respuesta tardó demasiado. Intenta de nuevo o elige el tema.");
    throw e;
  } finally {
    clearTimeout(timer);
  }
  // El stream terminó sin `done`: se cortó la conexión a mitad del turno.
  if (!gotDone) throw new TurnError("Se cortó la conexión. Intenta de nuevo.");
}

async function readStream(body: ChatStreamRequest, onEvent: (ev: ServerEvent) => void, signal: AbortSignal) {
  const res = await fetch(`${API_URL}/v1/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(body),
    signal,
  });
  if (res.status === 422) {
    // Cuerpo inválido: es un error del front (§8.1). El detalle va a la consola, no a la persona.
    console.warn("POST /v1/chat/stream 422", await res.json().catch(() => null));
    throw new TurnError("No pudimos enviar tu consulta. Revisa el texto e intenta de nuevo.");
  }
  if (!res.ok || !res.body) {
    throw new Error(`Error del servidor (${res.status})`);
  }

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    // Los eventos SSE se separan con una línea en blanco.
    let sep: number;
    while ((sep = buffer.search(/\r?\n\r?\n/)) !== -1) {
      const raw = buffer.slice(0, sep);
      buffer = buffer.slice(sep).replace(/^\r?\n\r?\n/, "");
      const data = raw
        .split(/\r?\n/)
        .filter((l) => l.startsWith("data:"))
        .map((l) => l.slice(5).replace(/^ /, ""))
        .join("\n");
      if (!data) continue;
      try {
        onEvent(JSON.parse(data) as ServerEvent);
      } catch {
        // Ignora líneas que no son JSON (p. ej. comentarios keep-alive).
      }
    }
  }
}
