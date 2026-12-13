// Tipos del protocolo cliente/servidor. Espejo manual de los modelos Pydantic del backend
// (apps/api/app/schemas, versión 1.9.1 de docs/contrato-api.md). Contrato del front: docs/contrato-front.md.
// `npm run gen:api` genera los tipos oficiales.

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";
/** Por defecto la maqueta usa datos de ejemplo. VITE_USE_MOCK=false conecta la API real. */
export const USE_MOCK: boolean = (import.meta.env.VITE_USE_MOCK as string | undefined) !== "false";

// ---------- Cliente → servidor ----------
export type StartSession = { type: "start_session"; session_token?: string; mode?: "text" | "voice" };
/** Cómo llegó el mensaje. En voz, el backend responde con una frase inmediata y un texto más corto. */
export type Via = "texto" | "nota_voz" | "voz_tiempo_real";
/** Región aproximada por la forma de hablar (llega en `route_card`); elige la voz en POST /v1/voz. No se guarda. */
export type Habla = "neutro" | "rolo" | "cundiboyacense" | "paisa" | "costeno" | "santandereano" | "valluno" | "pastuso" | "llanero";
/** Foto de un documento (máx. 1,5 MB). El backend la lee sin datos personales y la descarta. */
export type Foto = { mime: "image/jpeg" | "image/png" | "image/webp"; base64: string };
/** `hechos`: datos del caso que el front ya conoce, como "clave=valor" (p. ej. "estado_vinculo=casados"). Activan las reglas de familia del motor. */
export type TextMessage = { type: "text"; text: string; foto?: Foto | null; answers?: string[]; hechos?: string[]; via?: Via };
export type AudioChunk = { type: "audio_chunk"; data: string; seq: number };
export type AudioEnd = { type: "audio_end" };
export type LocationMessage = { type: "location"; lat?: number; lon?: number; codigo_dane?: string };
export type DeleteSession = { type: "delete_session" };
export type ClientMessage = StartSession | TextMessage | AudioChunk | AudioEnd | LocationMessage | DeleteSession;

// ---------- RouteCard ----------
export type Certeza = "alta" | "media" | "baja";
/** Canal oficial en línea de una puerta (§7.3). */
export type Canal = {
  nombre: string;
  url: string;
  tipo: "radicar" | "informacion" | string;
  costo?: string;
  requiere_abogado?: string;
  verificado_en?: string;
};
/** Número listo para marcar, normalizado por el backend con el plan de la CRC (§7.4.1). */
export type TelefonoApi = {
  texto: string;
  marcar: string;
  ext: string;
  tipo: "fijo" | "celular" | "linea_gratuita" | "corto";
  tel_url: string;
  whatsapp_url: string | null;
};
/** Rutas a la sede sin el origen de la persona (§7.4.2). */
export type ComoLlegar = {
  precision: "exacta" | "cuadra" | "aproximada" | "direccion";
  nota: string;
  ver_mapa: string;
  carro: string;
  transporte_publico: string;
  a_pie: string;
  bicicleta: string;
  waze: string;
};
export type CentroConciliacion = {
  nombre: string;
  tipo?: string;
  gratuito?: boolean;
  direccion?: string;
  telefono?: string;
  correo?: string;
  telefonos?: TelefonoApi[];
  correo_url?: string;
};
/** Dónde conciliar gratis en el municipio (§7.5). */
export type ConciliacionInfo = {
  requisito: string;
  municipio: string;
  gratuitos: CentroConciliacion[];
  total_en_municipio?: number;
  gratuitos_en_municipio?: number;
  nota?: string;
  directorio_url?: string;
};
export type Puerta = {
  codigo: string;
  nombre: string;
  en_linea?: Canal[];
  /** "Primera puerta", "Aplica", "Solo orienta"… */
  rol?: string;
  que_atiende?: string;
  norma?: string;
};
export type Fuente = { titulo: string; url?: string | null; ref: string };
export type LineaEmergencia = { numero: string; descripcion: string; tel_url?: string };
export type Sede = {
  /** Desde 1.12.0 (Office.id): para los eventos de métricas. */
  id?: string;
  nombre: string;
  tipo?: string;
  direccion: string;
  telefono: string;
  horario: string;
  municipio: string;
  distancia_km?: number | null;
  fuente: string;
  nota?: string;
  correo?: string;
  lat?: number | null;
  lon?: number | null;
  mapa_url?: string;
  /** Para los botones de llamar (si viene vacía, no se pinta "Llamar"). `telefono` es solo texto. */
  telefonos?: TelefonoApi[];
  correo_url?: string;
  como_llegar?: ComoLlegar | null;
  vcard?: string;
};
/** Lo que el backend entendió de la foto de un documento (sin datos personales). */
export type LecturaDocumento = { tipo_documento: string; entidad_emisora: string; asunto_general: string; menciona_plazo: boolean };
export type RouteCard = {
  submateria_id: string;
  submateria: string;
  rama: string;
  certeza: Certeza;
  /** coincidencia: de la taxonomía · nueva_verificada: caso armado con fuentes oficiales · mas_cercano: lo más parecido con datos locales. */
  tipo?: "coincidencia" | "nueva_verificada" | "mas_cercano";
  documento?: LecturaDocumento | null;
  emergencia?: { triggered?: boolean; reasons?: string[]; lineas: LineaEmergencia[]; enfoques?: string[]; source?: string } | null;
  paso_previo: string | null;
  /** Valor de la taxonomía: "requisito" | "opcional" | "depende" | "no aplica" | "no se concilia", o una frase de una regla. */
  conciliacion_previa: string;
  conciliacion?: ConciliacionInfo | null;
  primera_puerta: Puerta[];
  otras_puertas: Puerta[];
  si_no_hay_acuerdo: string | null;
  que_llevar: string[];
  /** Explicación del requisito previo (de los datos, no de la IA). */
  requisito_previo?: string;
  plazo?: string;
  abogado?: string;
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
  /** Solo en un trámite sin conflicto (submateria_id "FUERA_DE_ALCANCE"): no hay puertas; mostrar `mensaje` y el enlace del trámite. */
  alcance?: AlcanceInfo | null;
  /** Ruta completa del motor de ENTIAPP con los datos del caso (pasos con por qué, para qué y norma verificada). */
  ruta_entiapp?: RutaEntiapp | null;
  /** Desde 1.9.0: sentencias ancla de la Corte Constitucional para el tema, con enlace oficial. */
  jurisprudencia?: Sentencia[];
  /** Desde 1.9.0: la persona ya pasó por la primera puerta; `primera_puerta` es la del paso siguiente. */
  etapa?: "acuerdo_incumplido" | "sin_acuerdo" | null;
};
export type Sentencia = { numero: string; fecha?: string; resumen?: string; url: string };
/** Norma o sentencia oficial (enlace gov.co) que cita una respuesta de seguimiento. */
export type FuenteOficial = { titulo: string; url: string; tipo: "norma" | "sentencia" | "tramite" | "pagina" | string };
export type AlcanceInfo = {
  en_alcance: boolean;
  motivo: "tramite_sin_conflicto" | string;
  mensaje: string;
  regla?: string;
  tramite?: { entidad: string; nombre: string; tramite: string; url: string; norma?: string; norma_fuente?: string } | null;
};
export type PasoEntiapp = {
  orden: number; puerta: string; alternativa: boolean; nombre_ciudadano: string; que_haces: string;
  por_que_aqui: string; para_que: string; norma: string; norma_fuente: string; norma_verificada: boolean;
  costo?: string; abogado?: string;
};
export type RutaEntiapp = {
  id_situacion: string; nombre?: string; id_variante?: string;
  tipo_ruta: "una" | "alternativas" | "secuencia" | "paralelo" | "persona" | "varios_temas" | string;
  conciliar: "si" | "no" | "no_aplica" | string; remitir_a_persona: boolean; urgencia: boolean;
  puerta_1: string | null; puertas_siguientes: string[]; pasos: PasoEntiapp[];
  explicacion?: { titulo: string; texto: string; lo_que_puedes_solicitar?: string; norma?: string; norma_verificada?: boolean };
  checklist?: { lleva?: string[]; ten_en_cuenta?: string[] };
  reglas_aplicadas: string[];
  /** Los "clave=valor" con que se decidió. */
  hechos_usados: string[];
  /** Si la ruta salió de una situación compleja de familia (FX), la situación de la API de donde partió. */
  puente_desde?: string;
};

// ---------- Servidor → cliente ----------
export type SessionEvent = { type: "session"; session_token: string; version?: string };
/** Aviso neutro mientras se espera. Llega antes de la tarjeta; se puede ignorar. */
export type StatusEvent = {
  type: "status";
  stage: "recibido" | "leyendo_foto" | "buscando" | "consultando_fuentes" | "redactando";
  text: string;
};
export type TranscriptPartial = { type: "transcript_partial"; text: string };
export type TranscriptFinal = { type: "transcript_final"; text: string };
export type ClarifyingQuestion = { type: "clarifying_question"; questions: string[] };
export type TokenEvent = { type: "token"; text: string };
export type RouteCardEvent = { type: "route_card"; card: RouteCard; habla?: Habla };
export type ErrorCode =
  | "rate_limited" | "bad_message" | "no_session" | "bad_audio" | "llm_unavailable"
  | "internal" | "bad_photo" | "photo_too_big" | "photo_unreadable";
export type ErrorEvent = { type: "error"; code: ErrorCode | string; message: string; fallback?: "guided_mode" | string | null };
export type DoneEvent = { type: "done" };
export type SessionDeletedEvent = { type: "session_deleted" };
export type ServerEvent =
  | SessionEvent
  | StatusEvent
  | TranscriptPartial
  | TranscriptFinal
  | ClarifyingQuestion
  | TokenEvent
  | RouteCardEvent
  | ErrorEvent
  | DoneEvent
  | SessionDeletedEvent;

// ---------- SSE ----------
export type ChatStreamRequest = {
  text: string;
  codigo_dane?: string;
  lat?: number;
  lon?: number;
  session_token?: string;
  answers?: string[];
  /** Datos del caso como "clave=valor" (ver TextMessage). */
  hechos?: string[];
  foto?: Foto | null;
  via?: Via;
};

// ---------- Preguntas de seguimiento (POST /v1/explicar, contrato §4.9) ----------
export type TurnoExplicar = { pregunta: string; respuesta: string };
export type ExplicarRequest = {
  pregunta: string;
  card: RouteCard;
  historial?: TurnoExplicar[];
  via?: Via;
  habla?: Habla;
  /** Cómo tratar a la persona; la app le habla de "tú". */
  trato?: "usted" | "tu" | "sumerce";
  session_token?: string;
};
/** Parte de "Tus puertas" donde se ve el dato (para llevar ahí a la persona). */
export type SeccionRuta = "puertas" | "sede" | "checklist" | "conciliacion" | "explicacion";
export type ExplicarResponse = {
  respuesta: string;
  /** La pregunta cuenta otro problema: se manda como relato nuevo al asistente. */
  nuevo_caso: boolean;
  /** Si la pregunta muestra peligro: las líneas para llamar. */
  emergencia?: RouteCard["emergencia"];
  /** Desde 1.8.0: dónde ve la persona ese dato en "Tus puertas". */
  seccion?: SeccionRuta | null;
  /** Desde 1.9.0: normas y sentencias oficiales que cita la respuesta (preguntas sobre leyes o jurisprudencia). */
  fuentes?: FuenteOficial[];
  /** Desde 1.9.0: la persona contó que ya pasó por la primera puerta: pedir la ruta otra vez con la pregunta en `answers`. */
  rehacer_ruta?: boolean;
};
