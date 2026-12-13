import { useCallback, useEffect, useRef, useState } from "react";
import { API_URL, USE_MOCK, type Habla } from "../api/protocol";

/** ¿El navegador reconoce voz? Firefox no: ahí se oculta el micrófono (contrato §10). */
export const vozSoportada = typeof window !== "undefined" && Boolean(window.SpeechRecognition ?? window.webkitSpeechRecognition);

/** Silencio que cierra el turno de la persona: después de esto se envía lo que dijo. */
const SILENCIO_MS = 1600;

/**
 * Micrófonos abiertos en toda la app. Cuando la app empieza a hablar se descartan (sin enviar lo que oyeron):
 * así el micrófono nunca graba la voz de la app, y nunca hay dos escuchando a la vez.
 */
const dictados = new Set<() => void>();
const descartarDictados = () => dictados.forEach((descartar) => descartar());

/**
 * Dictado con Web Speech API (gratis, es-CO). Chrome Android lo soporta.
 * El turno termina solo cuando la persona deja de hablar (~1,6 s de silencio) o al tocar el micrófono.
 */
export function useDictation(onFinal: (text: string) => void) {
  const Ctor = typeof window !== "undefined" ? window.SpeechRecognition ?? window.webkitSpeechRecognition : undefined;
  const supported = Boolean(Ctor);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const finalRef = useRef("");
  const silencio = useRef<ReturnType<typeof setTimeout> | null>(null);
  const descartado = useRef(false);

  const stop = useCallback(() => recRef.current?.stop(), []);
  // Cerrar sin enviar: la app va a hablar u otra pantalla abrió su micrófono.
  const descartar = useCallback(() => {
    if (!recRef.current) return;
    descartado.current = true;
    recRef.current.stop();
  }, []);
  useEffect(() => {
    dictados.add(descartar);
    return () => { dictados.delete(descartar); };
  }, [descartar]);

  const start = useCallback(() => {
    if (!Ctor || recRef.current) return;
    lecturas.forEach((callar) => callar()); // si la app hablaba, la persona la interrumpe
    dictados.forEach((otro) => { if (otro !== descartar) otro(); });
    descartado.current = false;
    const rec = new Ctor();
    rec.lang = "es-CO";
    rec.interimResults = true;
    rec.continuous = true;
    finalRef.current = "";
    setInterim("");
    const reiniciarSilencio = () => {
      if (silencio.current) clearTimeout(silencio.current);
      silencio.current = setTimeout(() => rec.stop(), SILENCIO_MS);
    };
    rec.onresult = (ev) => {
      let partial = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const r = ev.results[i];
        if (r.isFinal) finalRef.current += r[0].transcript + " ";
        else partial += r[0].transcript;
      }
      setInterim((finalRef.current + partial).trim());
      reiniciarSilencio();
    };
    rec.onend = () => {
      if (silencio.current) clearTimeout(silencio.current);
      recRef.current = null;
      setListening(false);
      const text = finalRef.current.trim();
      if (text && !descartado.current) onFinal(text);
      descartado.current = false;
    };
    rec.onerror = () => {
      if (silencio.current) clearTimeout(silencio.current);
      recRef.current = null;
      setListening(false);
    };
    recRef.current = rec;
    try {
      rec.start();
      setListening(true);
    } catch {
      recRef.current = null; // ya había otro reconocimiento abierto
    }
  }, [Ctor, onFinal, descartar]);

  useEffect(() => () => { descartado.current = true; recRef.current?.stop(); }, []);
  return { supported, listening, interim, start, stop };
}

/** Lecturas en curso en toda la app: al empezar una, se callan las demás (nunca dos voces a la vez). */
const lecturas = new Set<() => void>();

/** Si el audio de un trozo no llega en este tiempo, se lee con la voz del navegador (contrato §4.8). */
const ESPERA_MAX_MS = 25_000;

/**
 * Una sola voz en toda la conversación: mezclar la del PC con la del navegador suena a dos personas.
 * Si la voz del PC falla dos veces seguidas, se usa la del navegador por 2 minutos y luego se vuelve a probar.
 */
const voz = { fallos: 0, navegadorHasta: 0 };
const PAUSA_PC_MS = 120_000;

/** En voz se dice "opciones" en lugar de "puertas" (en pantalla sigue "Tus puertas"). Mismo género: "la opción". */
export function paraVoz(texto: string): string {
  const igual = (palabra: string, nueva: string) => (palabra[0] === palabra[0].toUpperCase() ? nueva[0].toUpperCase() + nueva.slice(1) : nueva);
  return texto
    .replace(/\bpuertas\b/giu, (m) => igual(m, "opciones"))
    .replace(/\bpuerta\b/giu, (m) => igual(m, "opción"));
}

/**
 * Trozos para leer: el primero corto (una frase) para que empiece a sonar enseguida; los demás, de varias frases.
 * Mientras suena un trozo se genera el siguiente.
 */
export function trozos(texto: string): string[] {
  const frases = texto.match(/[^.!?]+[.!?]+["»”)]*\s*|[^.!?]+$/g) ?? [texto];
  const out: string[] = [];
  let cur = "";
  for (const f of frases) {
    const t = f.trim();
    if (!t) continue;
    const limite = out.length === 0 ? 90 : 260;
    if (cur && `${cur} ${t}`.length > limite) { out.push(cur); cur = t; } else cur = cur ? `${cur} ${t}` : t;
  }
  if (cur) out.push(cur);
  return out.length ? out : [texto];
}

/**
 * Cola de audios de esta pestaña: la GPU del PC genera uno a la vez (con más, responde "ocupada"), así que
 * se piden de a uno. Lo que se está diciendo (prioridad 0) va antes que lo que se precarga (prioridad 1).
 */
type Tarea = { prioridad: number; correr: () => void };
const cola: Tarea[] = [];
let ocupada = false;
function siguienteAudio() {
  if (ocupada) return;
  const t = cola.shift();
  if (!t) return;
  ocupada = true;
  t.correr();
}
function encolar<T>(prioridad: number, fn: () => Promise<T>): { promesa: Promise<T>; tarea: Tarea } {
  let tarea!: Tarea;
  const promesa = new Promise<T>((ok, mal) => {
    tarea = { prioridad, correr: () => { fn().then(ok, mal).finally(() => { ocupada = false; siguienteAudio(); }); } };
  });
  cola.push(tarea);
  cola.sort((a, b) => a.prioridad - b.prioridad); // estable: en la misma prioridad, en orden de llegada
  siguienteAudio();
  return { promesa, tarea };
}

/** Audios ya pedidos (o en camino) en esta pestaña: una frase repetida suena al instante. */
const audios = new Map<string, { promesa: Promise<Blob>; tarea: Tarea }>();
const MAX_AUDIOS = 40;

function pedirAudio(texto: string, habla?: Habla, prioridad = 0): Promise<Blob> {
  const clave = `${habla ?? ""}|${texto}`;
  const hay = audios.get(clave);
  if (hay) {
    // Si estaba precargándose y ahora se va a decir, pasa adelante en la cola.
    if (prioridad < hay.tarea.prioridad && cola.includes(hay.tarea)) {
      hay.tarea.prioridad = prioridad;
      cola.sort((a, b) => a.prioridad - b.prioridad);
    }
    return hay.promesa;
  }
  const pedir = () => fetch(`${API_URL}/v1/voz`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ texto: texto.slice(0, 1500), habla }),
    signal: AbortSignal.timeout(ESPERA_MAX_MS),
  });
  const item = encolar(prioridad, async () => {
    let r = await pedir();
    // Muchas frases seguidas (429): se espera un momento y se intenta otra vez antes de cambiar de voz.
    if (r.status === 429) { await new Promise((ok) => setTimeout(ok, 1500)); r = await pedir(); }
    if (!r.ok) throw new Error(String(r.status)); // 422, 429 o 503: voz del navegador
    return r.blob();
  });
  audios.set(clave, item);
  item.promesa.catch(() => audios.delete(clave));
  if (audios.size > MAX_AUDIOS) audios.delete(audios.keys().next().value as string);
  return item.promesa;
}

/** Pedir con tiempo el audio de algo que se va a decir pronto (p. ej. la intro de "Tu situación"). */
export function precargarVoz(original: string, habla?: Habla) {
  if (USE_MOCK || typeof Audio === "undefined" || Date.now() < voz.navegadorHasta || !original.trim()) return;
  trozos(paraVoz(original)).slice(0, 2).forEach((t) => { pedirAudio(t, habla, 1).catch(() => {}); });
}

/**
 * Lectura en voz alta. Primero la voz neural de la API (POST /v1/voz, una sola voz fija), por trozos;
 * si no responde, la voz del sistema (speechSynthesis), que no saca el texto del teléfono si es local.
 * `onEnd` se llama al terminar de hablar (no al cancelar): sirve para volver a abrir el micrófono.
 */
export function useReadAloud(onEnd?: () => void) {
  const nativo = typeof window !== "undefined" && "speechSynthesis" in window;
  const neural = !USE_MOCK && typeof Audio !== "undefined";
  const supported = nativo || neural;
  const [speaking, setSpeaking] = useState(false);
  const turno = useRef<AbortController | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const onEndRef = useRef(onEnd);
  onEndRef.current = onEnd;

  const parar = useCallback(() => {
    turno.current?.abort();
    turno.current = null;
    const a = audio.current;
    audio.current = null;
    if (a) {
      a.onended = null;
      a.onerror = null;
      a.pause();
      if (a.src.startsWith("blob:")) URL.revokeObjectURL(a.src);
    }
    if (nativo) window.speechSynthesis.cancel();
  }, [nativo]);

  const terminar = useCallback(() => {
    setSpeaking(false);
    onEndRef.current?.();
  }, []);

  const leerNativo = useCallback((text: string, mio: AbortController) => {
    if (!nativo) return terminar();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "es-CO";
    u.rate = 0.92;
    // Contrato §10: una voz local (localService) no saca el texto del teléfono; las "Google …" sí.
    const es = window.speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("es"));
    const voice = es.find((v) => v.localService && v.lang === "es-CO")
      ?? es.find((v) => v.localService && /es-(US|MX|419)/.test(v.lang))
      ?? es.find((v) => v.localService)
      ?? es[0];
    if (voice) u.voice = voice;
    // Seguro: algunos navegadores no avisan el final (o no tienen voces); la conversación no se queda esperando.
    const seguro = setTimeout(() => {
      if (turno.current !== mio) return;
      window.speechSynthesis.cancel();
      turno.current = null;
      terminar();
    }, 3000 + text.length * 90);
    u.onend = () => { clearTimeout(seguro); if (turno.current === mio) { turno.current = null; terminar(); } };
    u.onerror = () => { clearTimeout(seguro); if (turno.current === mio) { turno.current = null; terminar(); } };
    window.speechSynthesis.speak(u);
  }, [nativo, terminar]);

  const callar = useCallback(() => { parar(); setSpeaking(false); }, [parar]);
  useEffect(() => {
    lecturas.add(callar);
    return () => { lecturas.delete(callar); };
  }, [callar]);

  const speak = useCallback(async (original: string, habla?: Habla) => {
    if (!supported || !original.trim()) return;
    const text = paraVoz(original);
    descartarDictados(); // nunca hablar con un micrófono abierto: grabaría la voz de la app
    lecturas.forEach((otra) => { if (otra !== callar) otra(); });
    parar();
    const mio = new AbortController();
    turno.current = mio;
    setSpeaking(true);
    if (!neural || Date.now() < voz.navegadorHasta) return leerNativo(text, mio);
    const a = new Audio(); // se crea dentro del toque: Safari solo deja reproducir así
    audio.current = a;
    const partes = trozos(text);
    const pedidos = partes.map((t, i) => (i < 2 ? pedirAudio(t, habla) : null)); // los dos primeros ya
    const sigue = () => turno.current === mio && audio.current === a;
    for (let i = 0; i < partes.length; i++) {
      let blob: Blob;
      try {
        blob = await (pedidos[i] ?? pedirAudio(partes[i], habla));
      } catch {
        if (!sigue()) return; // lo detuvo la persona u otra lectura
        audio.current = null;
        if (++voz.fallos >= 2) { voz.fallos = 0; voz.navegadorHasta = Date.now() + PAUSA_PC_MS; }
        return leerNativo(partes.slice(i).join(" "), mio);
      }
      if (!sigue()) return;
      voz.fallos = 0;
      if (i + 2 < partes.length) pedidos[i + 2] = pedirAudio(partes[i + 2], habla); // el que viene después
      if (a.src.startsWith("blob:")) URL.revokeObjectURL(a.src);
      a.src = URL.createObjectURL(blob);
      const termino = await new Promise<boolean>((ok) => {
        a.onended = () => ok(true);
        a.onerror = () => ok(false);
        a.play().catch(() => ok(false));
      });
      if (!sigue()) return;
      if (!termino) { audio.current = null; return leerNativo(partes.slice(i).join(" "), mio); }
    }
    if (!sigue()) return;
    if (a.src.startsWith("blob:")) URL.revokeObjectURL(a.src);
    audio.current = null;
    turno.current = null;
    terminar();
  }, [supported, neural, parar, callar, leerNativo, terminar]);

  useEffect(() => parar, [parar]);
  return { supported, speaking, speak, cancel: callar };
}
