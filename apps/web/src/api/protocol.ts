// Tipos del protocolo cliente/servidor. Espejo manual de los modelos Pydantic
// del backend (apps/api/app/schemas). `npm run gen:api` genera los tipos oficiales.

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";
/** Por defecto la maqueta usa datos de ejemplo. VITE_USE_MOCK=false conecta la API real. */
export const USE_MOCK: boolean = (import.meta.env.VITE_USE_MOCK as string | undefined) !== "false";

// ---------- Cliente → servidor ----------
export type StartSession = { type: "start_session"; session_token?: string; mode?: "text" | "voice" };
export type TextMessage = { type: "text"; text: string };
export type AudioChunk = { type: "audio_chunk"; data: string; seq: number };
export type AudioEnd = { type: "audio_end" };
export type LocationMessage = { type: "location"; lat?: number; lon?: number; codigo_dane?: string };
export type ClientMessage = StartSession | TextMessage | AudioChunk | AudioEnd | LocationMessage;

// ---------- RouteCard ----------
export type Certeza = "alta" | "media" | "baja";
export type Puerta = { codigo: string; nombre: string };
export type Fuente = { titulo: string; url?: string | null; ref: string };
export type LineaEmergencia = { numero: string; descripcion: string };
export type Sede = {
  nombre: string;
  tipo?: string;
  direccion: string;
  telefono: string;
  horario: string;
  municipio: string;
  distancia_km?: number | null;
  fuente: string;
  nota?: string;
};
export type RouteCard = {
  submateria_id: string;
  submateria: string;
  rama: string;
  certeza: Certeza;
  emergencia?: { triggered?: boolean; reasons?: string[]; lineas: LineaEmergencia[] } | null;
  paso_previo: string | null;
  conciliacion_previa: string;
  primera_puerta: Puerta[];
  otras_puertas: Puerta[];
  si_no_hay_acuerdo: string | null;
  que_llevar: string[];
  normas: string[];
  notas: string[];
  preguntas: string[];
  fuentes: Fuente[];
  sede?: Sede | null;
  remitir_a_persona: { motivo: string; a_quien: string } | null;
  estado_validacion: string;
  aviso: string;
  /** Opcional (maqueta del equipo): cómo se dibujan las puertas. Si no viene, el front lo deduce. */
  tipo_ruta?: "una" | "alternativas" | "secuencia" | "paralelo" | "persona";
  /** Opcional: explicación de la tabla `explicaciones_*.csv` (equipo de Derecho). Nunca la redacta la IA. */
  explicacion?: { titulo: string; texto: string; lo_que_puedes_solicitar?: string; norma?: string } | null;
};

// ---------- Servidor → cliente ----------
export type SessionEvent = { type: "session"; session_token: string };
export type TranscriptPartial = { type: "transcript_partial"; text: string };
export type TranscriptFinal = { type: "transcript_final"; text: string };
export type ClarifyingQuestion = { type: "clarifying_question"; questions: string[] };
export type TokenEvent = { type: "token"; text: string };
export type RouteCardEvent = { type: "route_card"; card: RouteCard };
export type ErrorEvent = { type: "error"; code: string; message: string; fallback?: "guided_mode" | null };
export type DoneEvent = { type: "done" };
export type ServerEvent =
  | SessionEvent
  | TranscriptPartial
  | TranscriptFinal
  | ClarifyingQuestion
  | TokenEvent
  | RouteCardEvent
  | ErrorEvent
  | DoneEvent;

// ---------- SSE ----------
export type ChatStreamRequest = {
  text: string;
  codigo_dane?: string;
  lat?: number;
  lon?: number;
  session_token?: string;
  answers?: string[];
};
