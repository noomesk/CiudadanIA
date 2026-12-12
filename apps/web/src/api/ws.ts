import { API_URL, type ClientMessage, type ServerEvent } from "./protocol";

export const WS_URL = `${API_URL.replace(/^http/, "ws")}/v1/ws`;

/** Cliente WebSocket tipado para /v1/ws (texto y voz). */
export class CiudadaniaSocket {
  private ws: WebSocket | null = null;

  constructor(private onEvent: (ev: ServerEvent) => void) {}

  connect(sessionToken?: string, mode: "text" | "voice" = "text"): Promise<void> {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(WS_URL);
      this.ws = ws;
      ws.onopen = () => {
        this.send({ type: "start_session", session_token: sessionToken, mode });
        resolve();
      };
      ws.onerror = () => reject(new Error("No se pudo conectar con el servidor"));
      ws.onmessage = (msg) => {
        try {
          this.onEvent(JSON.parse(String(msg.data)) as ServerEvent);
        } catch {
          /* mensaje no JSON: se ignora */
        }
      };
    });
  }

  send(msg: ClientMessage): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(msg));
  }

  close(): void {
    this.ws?.close();
    this.ws = null;
  }
}
