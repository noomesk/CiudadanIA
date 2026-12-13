import { API_URL, type ChatStreamRequest, type ServerEvent } from "./protocol";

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
  const res = await fetch(`${API_URL}/v1/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(body),
    signal,
  });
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
