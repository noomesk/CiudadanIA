import { useCallback, useEffect, useRef, useState } from "react";
import { API_URL, USE_MOCK, type Habla } from "../api/protocol";

/** ¿El navegador reconoce voz? Firefox no: ahí se oculta el micrófono (contrato §10). */
export const vozSoportada = typeof window !== "undefined" && Boolean(window.SpeechRecognition ?? window.webkitSpeechRecognition);

/** Silencio que cierra el turno de la persona: después de esto se envía lo que dijo. */
const SILENCIO_MS = 1600;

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

  const stop = useCallback(() => recRef.current?.stop(), []);

  const start = useCallback(() => {
    if (!Ctor || recRef.current) return;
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
      if (text) onFinal(text);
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
  }, [Ctor, onFinal]);

  useEffect(() => () => recRef.current?.stop(), []);
  return { supported, listening, interim, start, stop };
}

/** Lecturas en curso en toda la app: al empezar una, se callan las demás (nunca dos voces a la vez). */
const lecturas = new Set<() => void>();

/** Si el audio de la API no llega en este tiempo, se lee con la voz del navegador (contrato §4.8). */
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
 * Lectura en voz alta. Primero la voz neural de la API (POST /v1/voz, con la región de la persona);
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
    u.onend = () => { if (turno.current === mio) { turno.current = null; terminar(); } };
    u.onerror = () => { if (turno.current === mio) { turno.current = null; setSpeaking(false); } };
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
    lecturas.forEach((otra) => { if (otra !== callar) otra(); });
    parar();
    const mio = new AbortController();
    turno.current = mio;
    setSpeaking(true);
    if (!neural || Date.now() < voz.navegadorHasta) return leerNativo(text, mio);
    const a = new Audio(); // se crea dentro del toque: Safari solo deja reproducir así
    audio.current = a;
    const reloj = setTimeout(() => mio.abort(), ESPERA_MAX_MS);
    const pedir = () => fetch(`${API_URL}/v1/voz`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto: text.slice(0, 1500), habla }),
      signal: mio.signal,
    });
    try {
      let r = await pedir();
      // Muchas frases seguidas (429): se espera un momento y se intenta otra vez antes de cambiar de voz.
      if (r.status === 429) { await new Promise((ok) => setTimeout(ok, 1500)); if (turno.current !== mio) return; r = await pedir(); }
      if (!r.ok) throw new Error(String(r.status)); // 422, 429 o 503: voz del navegador
      const blob = await r.blob();
      clearTimeout(reloj);
      if (turno.current !== mio) return;
      voz.fallos = 0;
      a.src = URL.createObjectURL(blob);
      a.onended = () => {
        if (audio.current !== a) return;
        URL.revokeObjectURL(a.src);
        audio.current = null;
        turno.current = null;
        terminar();
      };
      a.onerror = () => { if (audio.current === a) { audio.current = null; leerNativo(text, mio); } };
      await a.play();
    } catch {
      clearTimeout(reloj);
      if (turno.current !== mio) return; // lo detuvo la persona u otra lectura
      if (audio.current === a) audio.current = null;
      if (++voz.fallos >= 2) { voz.fallos = 0; voz.navegadorHasta = Date.now() + PAUSA_PC_MS; }
      leerNativo(text, mio);
    }
  }, [supported, neural, parar, callar, leerNativo, terminar]);

  useEffect(() => parar, [parar]);
  return { supported, speaking, speak, cancel: callar };
}
