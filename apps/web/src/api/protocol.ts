// Tipos del protocolo cliente/servidor. Espejo manual de los modelos Pydantic
// del backend (apps/api/app/schemas). Ver docs/ws-protocol.md.

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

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
export type Fuente = { titulo: string; url?: string; ref: string };
export type Sede = {
  nombre: string;
  direccion: string;
  telefono: string;
  horario: string;
  municipio: string;
  distancia_km?: number;
  fuente: string;
};
export type RouteCard = {
  submateria_id: string;
  submateria: string;
  rama: string;
  certeza: Certeza;
  emergencia?: { lineas: { numero: string; descripcion: string }[] } | null;
  paso_previo: string | null;
  conciliacion_previa: string;
  primera_puerta: Puerta[];
  otras_puertas: Puerta[];
  si_no_hay_acuerdo: string | null;
  normas: string[];
  fuentes: Fuente[];
  sede?: Sede | null;
  remitir_a_persona: { motivo: string; a_quien: string } | null;
  estado_validacion: string;
  aviso: string;
};

// ---------- Servidor → cliente ----------
export type SessionEvent = { type: "session"; session_token: string };
export type TranscriptPartial = { type: "transcript_partial"; text: string };
export type TranscriptFinal = { type: "transcript_final"; text: string };
export type ClarifyingQuestion = { type: "clarifying_question"; questions: string[] };
export type TokenEvent = { type: "token"; text: string };
export type RouteCardEvent = { type: "route_card"; card: RouteCard };
export type ErrorEvent = { type: "error"; code: string; message: string; fallback?: "guided_mode" };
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
};
