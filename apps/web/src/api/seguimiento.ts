import { responderLocal, type Contexto, type Respuesta } from "../chat/seguimiento";
import { API_URL, USE_MOCK, type Via } from "./protocol";

/**
 * Preguntas de seguimiento sobre una ruta ya mostrada.
 *
 * Hoy responde en el navegador con los datos de la tarjeta (`responderLocal`). Cuando el backend
 * tenga su endpoint, se activa con `VITE_SEGUIMIENTO_API=true` sin tocar las pantallas:
 * se llama primero al backend y, si falla o tarda, se responde con la tarjeta.
 *
 * TODO(contrato): la ruta y los campos de abajo son una propuesta; ajustarlos al contrato
 * cuando el equipo de backend lo publique (docs/contrato-api.md).
 *   POST /v1/chat/seguimiento
 *   { pregunta, submateria_id, session_token?, via? }  →  { texto, seccion? }
 * La tarjeta no se reenvía: el backend la reconstruye con su motor de reglas a partir de la
 * sesión. Nunca se envía el relato original.
 */
const USAR_API = !USE_MOCK && (import.meta.env.VITE_SEGUIMIENTO_API as string | undefined) === "true";
const ESPERA_MAX_MS = 12_000;

export type PreguntaSeguimiento = { pregunta: string; contexto: Contexto; sessionToken?: string | null; via?: Via };

export async function preguntarSeguimiento({ pregunta, contexto, sessionToken, via }: PreguntaSeguimiento): Promise<Respuesta> {
  const local = responderLocal(pregunta, contexto);
  // Lo que no depende del backend se responde de inmediato.
  if (!USAR_API || local.cierre) return local;

  const ctrl = new AbortController();
  const reloj = setTimeout(() => ctrl.abort(), ESPERA_MAX_MS);
  try {
    const r = await fetch(`${API_URL}/v1/chat/seguimiento`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pregunta, submateria_id: contexto.card.submateria_id, session_token: sessionToken ?? undefined, via }),
      signal: ctrl.signal,
    });
    if (!r.ok) throw new Error(String(r.status));
    const data = (await r.json()) as { texto?: string; seccion?: Respuesta["seccion"] };
    if (!data.texto?.trim()) throw new Error("vacía");
    return { texto: data.texto.trim(), seccion: data.seccion ?? local.seccion };
  } catch {
    return local;
  } finally {
    clearTimeout(reloj);
  }
}
