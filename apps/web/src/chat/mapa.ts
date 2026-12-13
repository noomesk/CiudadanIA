// "Abre el mapa", "¿cómo llego?": abrir la ruta a la sede en el mapa, en vez de solo responder con texto.
import { desdeSede, reportar } from "../api/metricas";
import type { RouteCard } from "../api/protocol";
import { mapsUrl } from "./ruta";

const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/** La persona pide el mapa o cómo llegar a la sede. */
export function pideMapa(texto: string): boolean {
  const n = norm(texto);
  return /\bmapa\b/.test(n) || /\bcomo (llego|llegar|llegas|me voy)\b/.test(n) || /\b(llevame|guiame|indicame) (a|hasta|al|a la)\b/.test(n);
}

/** Enlace de la ruta a la sede: transporte público si la API lo trae; si no, la dirección en Google Maps. */
export function urlMapa(card: RouteCard): string | null {
  const s = card.sede;
  if (!s) return null;
  return s.como_llegar?.transporte_publico || (s.direccion ? mapsUrl(`${s.direccion}, ${s.municipio}, Colombia`) : null);
}

export type ResultadoMapa = { estado: "abierto" | "bloqueado" | "sin_sede"; texto: string };

/**
 * Abre el mapa en otra pestaña (o en la app de mapas del teléfono). Con un toque o una tecla funciona;
 * desde un comando de voz el navegador puede bloquearlo: entonces se muestra el botón "Cómo llegar".
 */
export function abrirMapa(card: RouteCard): ResultadoMapa {
  const url = urlMapa(card);
  const nombre = card.sede?.nombre ?? "la sede";
  if (!url) return { estado: "sin_sede", texto: "Para abrir el mapa necesito saber en qué municipio estás. Elígelo y te muestro la sede más cercana." };
  reportar({ tipo: "como_llegar", ...desdeSede(card) });
  const w = window.open(url, "_blank"); // sin "noopener" para saber si se bloqueó; se corta el vínculo después
  if (w) w.opener = null;
  return w
    ? { estado: "abierto", texto: `Te abrí el mapa con la ruta a ${nombre}.` }
    : { estado: "bloqueado", texto: `Toca «Cómo llegar» para abrir el mapa con la ruta a ${nombre}.` };
}
