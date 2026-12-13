import type { RouteCard, SeccionRuta } from "../api/protocol";
import { concDetail, conciliation, hayLineas } from "./ruta";

/**
 * Respuestas inmediatas a preguntas de seguimiento sobre la ruta ("¿qué llevo?", "¿dónde queda?"…),
 * armadas SOLO con los campos de la tarjeta (taxonomía y reglas, nunca la IA). Si el dato no está,
 * se dice que no lo tenemos.
 *
 * `useHilo` las usa para los datos exactos (dirección, teléfono, horario, qué llevar…), que salen al
 * instante; lo que pide explicar ("no entiendo", "explícamelo más fácil") va a POST /v1/explicar,
 * y estas respuestas quedan de respaldo si la API no responde.
 */

/** Sección de "Tus puertas" relacionada con la respuesta, para llevar ahí a la persona. */
export type Seccion = SeccionRuta;

export type Respuesta = {
  /** Qué regla respondió (para decidir si basta o hay que preguntarle a la API). */
  intencion?: string;
  /** Texto para mostrar (y leer en voz alta). */
  texto: string;
  seccion?: Seccion;
  /** No supimos responder con la tarjeta: puede ser otro problema. */
  sinRespuesta?: boolean;
  /** La persona dio las gracias o dijo que ya entendió. */
  cierre?: boolean;
};

export type Contexto = {
  card: RouteCard;
  /** Explicación en lenguaje sencillo que mandó el backend (eventos `token`). */
  explicacion: string;
};

/** Sugerencias para mostrar como botones rápidos. */
export const SUGERENCIAS = ["¿Qué tengo que llevar?", "¿Dónde queda?", "¿Hay que conciliar antes?", "Explícame el primer paso"];

const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const lista = (xs: string[], y = "y") => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} ${y} ${xs[xs.length - 1]}`);
/** Las primeras puertas son alternativas: "A, B o C". */
const puertas = (card: RouteCard) => lista(card.primera_puerta.map((d) => d.nombre).filter(Boolean), "o");
const minus = (s: string) => s.charAt(0).toLowerCase() + s.slice(1);
const punto = (s: string) => (/[.!?]$/.test(s.trim()) ? s.trim() : `${s.trim()}.`);

type Intencion = { id: string; re: RegExp; responder: (c: Contexto) => Respuesta | null };

const LISTA: Intencion[] = [
  {
    id: "cierre",
    re: /^(gracias|muchas gracias|listo|ok|vale|perfecto|ya entendi|entendido|eso era todo|nada mas)\b/,
    responder: () => ({ texto: "Con gusto. Si te surge otra duda, pregúntame. Recuerda: te oriento, no es asesoría legal.", cierre: true }),
  },
  {
    id: "emergencia",
    re: /\b(linea|llamo|llamar|urgencia|emergencia|peligro|policia|123|155)\b/,
    responder: ({ card }) => {
      if (!hayLineas(card)) return null;
      const ls = card.emergencia!.lineas.map((l) => `la línea ${l.numero}${l.descripcion ? ` (${minus(l.descripcion)})` : ""}`);
      return { texto: `Primero comunícate con ${lista(ls)}. Están en la parte de arriba de la pantalla.`, seccion: "puertas" };
    },
  },
  {
    id: "llevar",
    re: /\b(llevar|llevo|documento|documentos|papeles|papel|requisito|requisitos|necesito|pruebas|copia|copias)\b/,
    responder: ({ card }) =>
      card.que_llevar.length
        ? { texto: `Lleva esto: ${lista(card.que_llevar.map(minus))}. Lo tienes en la lista "Qué llevar" para ir marcando.`, seccion: "checklist" }
        : { texto: "Para tu caso no tengo una lista de documentos. Pregunta en la entidad qué debes llevar antes de ir.", seccion: "checklist" },
  },
  {
    id: "telefono",
    re: /\b(telefono|numero|llamar|llamo|celular|contacto|correo|whatsapp)\b/,
    responder: ({ card }) => {
      const s = card.sede;
      if (!s) return { texto: "Aún no tengo la sede para tu municipio. Elige tu ubicación en la sección de la sede y te muestro el teléfono.", seccion: "sede" };
      const partes = [s.telefono ? `El teléfono de ${s.nombre} es ${s.telefono}.` : `No tengo el teléfono de ${s.nombre}.`];
      if (s.correo) partes.push(`El correo es ${s.correo}.`);
      partes.push("En la sección de la sede está el botón para llamar.");
      return { texto: partes.join(" "), seccion: "sede" };
    },
  },
  {
    id: "horario",
    re: /\b(horario|hora|horas|abren|cierran|atienden|dias|abierto)\b/,
    responder: ({ card }) => {
      const s = card.sede;
      if (!s) return { texto: "Aún no tengo la sede para tu municipio. Elige tu ubicación y te digo el horario.", seccion: "sede" };
      return { texto: s.horario ? `${s.nombre} atiende ${minus(s.horario)}.` : `No tengo el horario de ${s.nombre}. Llama antes de ir.`, seccion: "sede" };
    },
  },
  {
    id: "sede",
    re: /\b(donde|direccion|queda|sede|oficina|ubicacion|llego|llegar|cerca|mapa|ir)\b/,
    responder: ({ card }) => {
      const s = card.sede;
      if (!s) return { texto: `Tu puerta es ${puertas(card)}. Elige tu ubicación en la sección de la sede y te digo dónde queda la más cercana.`, seccion: "sede" };
      const dist = s.distancia_km != null ? `, a unos ${s.distancia_km.toFixed(1).replace(".", ",")} kilómetros` : "";
      return { texto: `Puedes ir a ${s.nombre}, en ${s.direccion}${s.municipio ? `, ${s.municipio}` : ""}${dist}. En la sección de la sede tienes cómo llegar.`, seccion: "sede" };
    },
  },
  {
    id: "conciliar",
    re: /\b(concilia\w*|acuerdo|arreglar|arreglo|negociar)\b/,
    responder: ({ card }) => {
      const c = conciliation(card.conciliacion_previa);
      const det = concDetail(card);
      if (!c && !det && !card.conciliacion) return { texto: "Para tu caso no tengo información sobre conciliar antes.", seccion: "conciliacion" };
      const partes = [c ? punto(c.label) : "", det ? punto(det) : ""];
      const info = card.conciliacion;
      if (info?.gratuitos.length) partes.push(`En ${info.municipio} hay ${info.gratuitos.length === 1 ? "un centro" : `${info.gratuitos.length} centros`} donde puedes conciliar gratis; te los muestro en la pantalla.`);
      return { texto: partes.filter(Boolean).join(" "), seccion: "conciliacion" };
    },
  },
  {
    id: "plazo",
    re: /\b(plazo|plazos|tiempo|cuanto tarda|demora|demoran|cuando|vence|caduca|prescribe|rapido)\b/,
    responder: ({ card }) => ({ texto: card.plazo ? punto(card.plazo) : "No tengo un plazo para tu caso. Pregúntalo en la entidad cuando vayas, para no perder tiempo.", seccion: "checklist" }),
  },
  {
    id: "abogado",
    re: /\b(abogado|abogada|apoderado|defensor)\b/,
    responder: ({ card }) => ({ texto: card.abogado ? punto(card.abogado) : "No tengo ese dato para tu caso. Un consultorio jurídico o la personería te pueden decir gratis si lo necesitas.", seccion: "checklist" }),
  },
  {
    id: "en_linea",
    re: /\b(linea|internet|virtual|pagina|web|en linea|online|radicar|sin ir)\b/,
    responder: ({ card }) => {
      const canales = card.primera_puerta.flatMap((d) => d.en_linea ?? []).filter((c) => c.url);
      if (!canales.length) return { texto: "Para tu puerta no tengo un canal en línea. Toca ir o llamar a la sede.", seccion: "sede" };
      const c = canales[0];
      return { texto: `Sí. ${c.tipo === "radicar" ? "Puedes radicar" : "Puedes informarte"} en línea en ${c.nombre}${c.costo ? `, ${minus(c.costo)}` : ""}. El enlace está debajo de tu puerta.`, seccion: "puertas" };
    },
  },
  {
    id: "otras",
    re: /\b(otra opcion|otras|otro lugar|otra entidad|otra puerta|alternativa|alternativas|opciones|no me atienden|no me resuelven|no me ayudan|no me reciben)\b/,
    responder: ({ card }) => {
      const partes: string[] = [];
      if (card.otras_puertas.length) partes.push(`También te pueden atender en ${lista(card.otras_puertas.slice(0, 3).map((d) => d.nombre))}.`);
      if (card.si_no_hay_acuerdo) partes.push(`Si no hay solución, puedes ir a ${minus(card.si_no_hay_acuerdo)}.`);
      if (!partes.length) partes.push(`Para tu caso, la puerta es ${puertas(card)}. Si no te resuelven, una personería o un consultorio jurídico te orientan gratis.`);
      return { texto: partes.join(" "), seccion: "puertas" };
    },
  },
  {
    id: "norma",
    re: /\b(ley|leyes|norma|normas|articulo|decreto|codigo|fundamento)\b/,
    responder: ({ card }) => ({ texto: card.normas.length ? `Tu ruta se basa en ${lista(card.normas.slice(0, 3))}. Lo ves en "Fundamento legal".` : "No tengo la norma de tu caso.", seccion: "explicacion" }),
  },
  {
    id: "que_es",
    re: /\b(que es|que hace|que atiende|quien es|para que sirve|por que)\b/,
    responder: ({ card }) => {
      const d = card.primera_puerta[0];
      if (!d) return null;
      const partes = [d.que_atiende ? `${d.nombre} atiende ${minus(punto(d.que_atiende))}` : `Tu primera puerta es ${d.nombre}.`];
      // El rol de la taxonomía ("Aplica", "Primera puerta", "Solo orienta") es una etiqueta interna: solo se dice si explica algo.
      if (d.rol && !/^(aplica|primera puerta|solo orienta|orienta)\.?$/i.test(d.rol.trim())) partes.push(`Para tu caso: ${minus(punto(d.rol))}`);
      return { texto: partes.join(" "), seccion: "puertas" };
    },
  },
  {
    id: "paso",
    re: /\b(paso|pasos|primero|empiezo|empezar|hago|hacer|explica\w*|entiendo|entendi|sencillo|resumen|repite|repetir|otra vez|despacio)\b/,
    responder: (ctx) => ({ texto: resumen(ctx), seccion: "puertas" }),
  },
];

// Orden de revisión: lo más específico primero ("¿necesito abogado?" no es "qué llevar";
// "¿dónde concilio?" no es "dónde queda"; "si no me atienden" no es el horario).
const ORDEN = ["cierre", "emergencia", "abogado", "llevar", "otras", "telefono", "horario", "conciliar", "plazo", "en_linea", "sede", "norma", "que_es", "paso"];
const INTENCIONES = ORDEN.map((id) => LISTA.find((i) => i.id === id)!);

/** Resumen de la ruta en pocas frases, en el orden en que la persona debe actuar. */
export function resumen({ card }: Contexto): string {
  const partes: string[] = [];
  if (hayLineas(card)) partes.push(`Primero comunícate con la ${card.emergencia!.lineas.map((l) => `línea ${l.numero}`).join(" o la ")}.`);
  if (card.paso_previo) partes.push(`Primero: ${minus(punto(card.paso_previo))}`);
  if (card.primera_puerta.length) partes.push(`${card.paso_previo ? "Después" : "Tu primera puerta es"}: ${puertas(card)}.`);
  if (card.sede?.direccion) partes.push(`Queda en ${card.sede.direccion}.`);
  if (card.que_llevar.length) partes.push(`Lleva ${lista(card.que_llevar.slice(0, 3).map(minus))}.`);
  if (card.si_no_hay_acuerdo) partes.push(`Si no hay acuerdo, puedes ir a ${minus(card.si_no_hay_acuerdo)}.`);
  return partes.join(" ") || "Te muestro tu ruta en la pantalla.";
}

/** Respuesta local con los datos de la tarjeta. */
export function responderLocal(pregunta: string, ctx: Contexto): Respuesta {
  const n = norm(pregunta).replace(/[¿?¡!.,;:]/g, " ").replace(/\s+/g, " ").trim();
  for (const i of INTENCIONES) {
    if (!i.re.test(n)) continue;
    const r = i.responder(ctx);
    if (r) return { ...r, intencion: i.id };
  }
  return {
    texto: "Eso no lo tengo en tu ruta. Puedo decirte qué llevar, dónde queda, el teléfono, el horario, si hay que conciliar o qué otras opciones tienes. Si es otro problema, cuéntamelo y busco otra ruta.",
    sinRespuesta: true,
  };
}
