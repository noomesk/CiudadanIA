// Tipos del protocolo cliente/servidor, tomados del contrato de la API (contracts/openapi.json).
// No se escriben a mano: `npm run gen:api` regenera schema.d.ts cuando cambia el contrato.
// Reglas del protocolo y ejemplos: docs/contrato-api.md.
import type { components } from "./schema";

type S = components["schemas"];

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";
/** Por defecto la maqueta usa datos de ejemplo. VITE_USE_MOCK=false conecta la API real. */
export const USE_MOCK: boolean = (import.meta.env.VITE_USE_MOCK as string | undefined) !== "false";

// ---------- Cliente → servidor (WebSocket) ----------
export type ClientMessage = S["ClientMessage"];
export type StartSession = S["StartSession"];
export type TextMessage = S["TextMsg"];
export type AudioChunk = S["AudioChunk"];
export type AudioEnd = S["AudioEnd"];
export type LocationMessage = S["LocationMsg"];
export type DeleteSession = S["DeleteSession"];
export type Foto = S["Photo"];

// ---------- HTTP ----------
/** Cuerpo de POST /v1/chat/stream (SSE). */
export type ChatStreamRequest = S["ChatRequest"];
export type DeepHealth = S["DeepHealth"];

// ---------- Tarjeta ----------
export type RouteCard = S["RouteCard"];
export type Certeza = RouteCard["certeza"];
export type TipoTarjeta = RouteCard["tipo"];
export type Puerta = S["Door"];
export type Fuente = S["Source"];
export type Sede = S["Office"];
export type LineaEmergencia = S["EmergencyLine"];
export type LecturaDocumento = S["PhotoReading"];

// ---------- Servidor → cliente (WebSocket y SSE) ----------
export type ServerEvent = S["ServerMessage"];
export type SessionEvent = S["SessionMsg"];
export type StatusEvent = S["StatusMsg"];
export type SessionDeletedEvent = S["SessionDeleted"];
export type TranscriptPartial = S["TranscriptPartial"];
export type TranscriptFinal = S["TranscriptFinal"];
export type ClarifyingQuestion = S["ClarifyingQuestion"];
export type TokenEvent = S["TokenMsg"];
export type RouteCardEvent = S["RouteCardMsg"];
export type ErrorEvent = S["ErrorMsg"];
export type ErrorCode = ErrorEvent["code"];
export type DoneEvent = S["DoneMsg"];
