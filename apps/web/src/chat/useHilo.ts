// Un solo hilo de conversación sobre la ruta: lo que la persona pregunta en el chat, en "Tu situación"
// o en "Tus puertas" queda en la misma lista, y cada respuesta tiene en cuenta las anteriores.
// Nada se guarda: vive en memoria mientras la conversación está abierta.
import { useCallback, useEffect, useRef, useState } from "react";
import { ExplicarError, explicar } from "../api/client";
import { USE_MOCK, type FuenteOficial, type Habla, type RouteCard, type SeccionRuta, type TurnoExplicar, type Via } from "../api/protocol";
import { responderLocal } from "./intenciones";

/** Dónde hizo la pregunta la persona. */
export type Donde = "chat" | "situacion" | "puertas";

export type TurnoHilo = {
  id: number;
  who: "tu" | "asistente";
  texto: string;
  donde: Donde;
  /** Parte de "Tus puertas" que responde: se muestra su tarjeta o se lleva ahí. */
  seccion?: SeccionRuta;
  /** La pregunta mostró peligro: tarjeta con las líneas para llamar. */
  lineas?: RouteCard;
  nuevoCaso?: boolean;
  /** Normas y sentencias oficiales que cita la respuesta (con enlace). */
  fuentes?: FuenteOficial[];
};

export type RespuestaHilo = { texto: string; seccion?: SeccionRuta; nuevoCaso: boolean; lineas?: RouteCard; fuentes?: FuenteOficial[] };

/** "¿Qué ley…?", "¿hay sentencias?": la API busca en fuentes oficiales con Croma (tarda más; se avisa). */
export const PIDE_FUENTES = /\b(ley(es)?|norma(s|tiva)?|decreto|art[ií]culo|c[oó]digo|jurisprudencia|sentencias?|fallos?|corte constitucional|corte suprema|consejo de estado|constituci[oó]n|fundamento legal|base legal|qu[eé] dice la ley)\b/i;

/**
 * Reglas que bastan para responder al instante con la tarjeta (son datos, no explicaciones).
 * "que_es", "paso" y "conciliar" piden explicar: van a la API, que responde con palabras sencillas.
 */
const DATOS = new Set(["cierre", "llevar", "telefono", "horario", "sede", "plazo", "abogado", "en_linea", "otras", "norma"]);
/** Palabras de miedo o agresión: aunque pregunte un dato, la API revisa si hay peligro (triage). */
const PELIGRO = /(pega|golpe|mata|amenaz|abus|viol|encerr|peligro|miedo|suicid|morir|hacerme dano|lastim|agred|empuj)/;
const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

type Opciones = {
  card: RouteCard | null; habla?: Habla; sessionToken: () => string | undefined; relato: string; explicacion: string;
  /** "Ya concilié y no cumplió": la ruta cambia de puerta; se pide otra vez con esta frase como dato del caso. */
  onRehacerRuta?: (dato: string, via: Via) => void;
};

export function useHilo({ card, habla, sessionToken, relato, explicacion, onRehacerRuta }: Opciones) {
  const [turnos, setTurnos] = useState<TurnoHilo[]>([]);
  const [pensando, setPensando] = useState(false);
  // Pregunta por leyes o sentencias en curso: la pantalla dice "Buscando en fuentes oficiales…".
  const [buscandoFuentes, setBuscandoFuentes] = useState(false);
  const turnosRef = useRef(turnos);
  turnosRef.current = turnos;
  const idRef = useRef(1);
  const pedido = useRef<AbortController | null>(null);
  const ctx = useRef({ card, habla, sessionToken, explicacion, onRehacerRuta });
  ctx.current = { card, habla, sessionToken, explicacion, onRehacerRuta };

  // Un caso nuevo empieza un hilo nuevo.
  useEffect(() => {
    pedido.current?.abort();
    setTurnos([]);
    setPensando(false);
  }, [relato]);
  useEffect(() => () => pedido.current?.abort(), []);

  const agregar = (t: Omit<TurnoHilo, "id">) => setTurnos((xs) => [...xs, { ...t, id: idRef.current++ }]);

  /** Una frase del asistente que no es respuesta a una pregunta (p. ej. "Aquí sigo con tu caso"). */
  const decir = useCallback((texto: string, donde: Donde) => agregar({ who: "asistente", texto, donde }), []);

  /** Una pregunta que la app resolvió sola (p. ej. "abre el mapa"): queda en el hilo con su respuesta. */
  const anotar = useCallback((pregunta: string, texto: string, donde: Donde, seccion?: SeccionRuta) => {
    agregar({ who: "tu", texto: pregunta, donde });
    agregar({ who: "asistente", texto, donde, seccion });
  }, []);

  const preguntar = useCallback(async (pregunta: string, via: Via, donde: Donde): Promise<RespuestaHilo | null> => {
    const q = pregunta.trim();
    const { card, habla, sessionToken, explicacion, onRehacerRuta } = ctx.current;
    if (q.length < 2 || !card) return null;
    // El historial va sin la pregunta actual: pares pregunta → respuesta, los más recientes.
    const previos = turnosRef.current;
    const historial: TurnoExplicar[] = [];
    for (let i = 0; i + 1 < previos.length; i++) {
      if (previos[i].who === "tu" && previos[i + 1].who === "asistente") historial.push({ pregunta: previos[i].texto, respuesta: previos[i + 1].texto });
    }
    agregar({ who: "tu", texto: q, donde });

    const local = responderLocal(q, { card, explicacion });
    const fuentes = PIDE_FUENTES.test(q);
    const basta = !fuentes && (local.cierre || (DATOS.has(local.intencion ?? "") && q.length <= 90 && !PELIGRO.test(norm(q))));
    const responder = (r: RespuestaHilo) => {
      agregar({ who: "asistente", texto: r.texto, donde, seccion: r.seccion, lineas: r.lineas, nuevoCaso: r.nuevoCaso, fuentes: r.fuentes });
      return r;
    };
    if (basta || (USE_MOCK && !local.sinRespuesta)) return responder({ texto: local.texto, seccion: local.seccion, nuevoCaso: false });

    pedido.current?.abort();
    const ctrl = new AbortController();
    pedido.current = ctrl;
    setPensando(true);
    setBuscandoFuentes(fuentes);
    try {
      const r = await explicar({ pregunta: q, card, historial: historial.slice(-6), via, habla, trato: "tu", session_token: sessionToken() }, ctrl.signal);
      if (pedido.current !== ctrl) return null;
      const lineas = r.emergencia?.lineas.length ? { ...card, emergencia: r.emergencia } : undefined;
      const seccion = r.nuevo_caso ? undefined : (r.seccion ?? (local.sinRespuesta ? undefined : local.seccion));
      if (r.rehacer_ruta) onRehacerRuta?.(q, via);
      return responder({ texto: r.respuesta, seccion, nuevoCaso: r.nuevo_caso, lineas, fuentes: r.fuentes?.length ? r.fuentes : undefined });
    } catch (e) {
      if ((e as Error).name === "AbortError" || pedido.current !== ctrl) return null;
      // Sin la API: lo que sí está en la tarjeta se responde igual.
      if (!local.sinRespuesta) return responder({ texto: local.texto, seccion: local.seccion, nuevoCaso: false });
      const texto = e instanceof ExplicarError ? e.message : "No pude conectarme. Revisa tu conexión y vuelve a preguntar.";
      return responder({ texto, nuevoCaso: false });
    } finally {
      if (pedido.current === ctrl) { pedido.current = null; setPensando(false); setBuscandoFuentes(false); }
    }
  }, []);

  /** "Detener": se deja de esperar la respuesta en curso (la persona quiere decir otra cosa). */
  const cancelar = useCallback(() => {
    pedido.current?.abort();
    pedido.current = null;
    setPensando(false);
    setBuscandoFuentes(false);
  }, []);

  return { turnos, pensando, buscandoFuentes, preguntar, decir, anotar, cancelar };
}

export type Hilo = ReturnType<typeof useHilo>;
