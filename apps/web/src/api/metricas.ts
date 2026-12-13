// Eventos de métricas ciudadanas (POST /v1/metricas/eventos, contrato 1.12.0). De mejor esfuerzo: nunca bloquea
// ni muestra errores. Solo toques de la persona (mapa, sede, cómo llegar, "Tus puertas", líneas): nada de texto,
// coordenadas, session_token ni teléfonos completos. Ver docs/guia-front-metricas.md.
import { API_URL as API, type RouteCard } from "./protocol";

export type TipoEvento =
  | "clic_mapa" | "clic_sede" | "como_llegar" | "abrir_puertas" | "llamar_linea" | "llamar_sede";

export type Evento = {
  tipo: TipoEvento;
  entidad?: string;     // código de la puerta: COM, CC, FIS…
  sede_id?: string;     // card.sede.id (vacío = no se manda)
  codigo_dane?: string; // 5 dígitos
  linea?: string;       // solo llamar_linea: "155", "123"…
};

/** Id anónimo de la visita: aleatorio, en sessionStorage. NO es el session_token del chat. */
function idVisita(): string | undefined {
  try {
    let id = sessionStorage.getItem("metricas_visita");
    if (!id) {
      id = crypto.randomUUID();
      sessionStorage.setItem("metricas_visita", id);
    }
    return id;
  } catch {
    return undefined; // modo privado o sin crypto: se manda sin id
  }
}

export function reportar(ev: Evento): void {
  try {
    const body: Record<string, string> = { tipo: ev.tipo };
    if (ev.entidad) body.entidad = ev.entidad;
    if (ev.sede_id) body.sede_id = ev.sede_id;
    if (ev.codigo_dane && /^\d{5}$/.test(ev.codigo_dane)) body.codigo_dane = ev.codigo_dane;
    if (ev.linea && /^\d{3}$/.test(ev.linea)) body.linea = ev.linea;
    if (ev.tipo === "llamar_linea" && !body.linea) return; // solo líneas cortas (155, 123…)
    if ((ev.tipo === "clic_sede" || ev.tipo === "como_llegar" || ev.tipo === "llamar_sede") && !body.sede_id && !body.entidad) return;
    const sesion = idVisita();
    if (sesion) body.sesion = sesion;
    // keepalive: el evento sale aunque la persona se vaya a Google Maps o al marcador.
    // No se usa navigator.sendBeacon con JSON: entre dominios distintos el navegador lo bloquea (CORS).
    fetch(`${API}/v1/metricas/eventos`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      keepalive: true,
    }).catch(() => {});
  } catch {
    /* nunca interrumpe la interfaz */
  }
}

/** Sede e institución de la tarjeta. */
export const desdeSede = (card: RouteCard): Pick<Evento, "sede_id" | "entidad"> => ({
  sede_id: card.sede?.id || undefined,
  entidad: card.sede?.tipo || card.primera_puerta?.[0]?.codigo || undefined,
});
