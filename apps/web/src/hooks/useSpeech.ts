import { useCallback, useEffect, useRef, useState } from "react";

/** Dictado con Web Speech API (gratis, es-CO). Chrome Android lo soporta. */
/** `continuous: false` termina sola tras una pausa corta: sirve para hablar y enviar sin tocar nada. */
export function useDictation(onFinal: (text: string) => void, { continuous = true } = {}) {
  const Ctor = typeof window !== "undefined" ? window.SpeechRecognition ?? window.webkitSpeechRecognition : undefined;
  const supported = Boolean(Ctor);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const finalRef = useRef("");

  const stop = useCallback(() => recRef.current?.stop(), []);

  const start = useCallback(() => {
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = "es-CO";
    rec.interimResults = true;
    rec.continuous = continuous;
    finalRef.current = "";
    setInterim("");
    rec.onresult = (ev) => {
      let partial = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const r = ev.results[i];
        if (r.isFinal) finalRef.current += r[0].transcript + " ";
        else partial += r[0].transcript;
      }
      setInterim((finalRef.current + partial).trim());
    };
    rec.onend = () => {
      setListening(false);
      const text = finalRef.current.trim();
      if (text) onFinal(text);
    };
    rec.onerror = () => setListening(false);
    recRef.current = rec;
    rec.start();
    setListening(true);
  }, [Ctor, onFinal, continuous]);

  useEffect(() => () => recRef.current?.stop(), []);
  return { supported, listening, interim, start, stop };
}

/** Lectura en voz alta con speechSynthesis (voz del sistema, sin costo). */
export function useReadAloud() {
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  const [speaking, setSpeaking] = useState(false);

  const speak = useCallback(
    (text: string) => {
      if (!supported) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "es-CO";
      u.rate = 0.92;
      const voice = window.speechSynthesis.getVoices().find((v) => v.lang.startsWith("es"));
      if (voice) u.voice = voice;
      u.onend = () => setSpeaking(false);
      u.onerror = () => setSpeaking(false);
      setSpeaking(true);
      window.speechSynthesis.speak(u);
    },
    [supported],
  );
  const cancel = useCallback(() => {
    if (supported) window.speechSynthesis.cancel();
    setSpeaking(false);
  }, [supported]);

  useEffect(() => () => { if (supported) window.speechSynthesis.cancel(); }, [supported]);
  return { supported, speaking, speak, cancel };
}

/**
 * Cola de lectura en voz alta para el modo voz (spec 07 R5-R6): lee frase a frase a medida que llega
 * el texto, sin cortar la anterior. `cancel` la vacía (por ejemplo, si la persona vuelve a hablar).
 */
/**
 * La voz más cercana a Colombia que tenga el equipo: es-CO neuronal (p. ej. Edge: Salome, Gonzalo),
 * luego cualquier es-CO, luego español latinoamericano, y al final cualquier español.
 */
function colombianVoice(): SpeechSynthesisVoice | undefined {
  const voices = window.speechSynthesis.getVoices();
  const natural = (v: SpeechSynthesisVoice) => /natural|online|neural/i.test(v.name);
  const lang = (v: SpeechSynthesisVoice) => v.lang.replace("_", "-").toLowerCase();
  return (
    voices.find((v) => lang(v) === "es-co" && natural(v)) ??
    voices.find((v) => lang(v) === "es-co") ??
    voices.find((v) => ["es-419", "es-us", "es-mx"].includes(lang(v)) && natural(v)) ??
    voices.find((v) => ["es-419", "es-us", "es-mx"].includes(lang(v))) ??
    voices.find((v) => lang(v).startsWith("es"))
  );
}

export function createSpeakQueue() {
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  let pending = "";

  /** `onEnd` corre cuando esa frase termina de sonar (o si no se pudo decir). */
  const say = (text: string, onEnd?: () => void) => {
    const clean = text.replace(/\s+/g, " ").trim();
    if (!supported || !clean) return onEnd?.();
    const u = new SpeechSynthesisUtterance(clean);
    if (onEnd) {
      u.onend = onEnd;
      u.onerror = onEnd;
    }
    u.lang = "es-CO";
    u.rate = 1;
    const voice = colombianVoice();
    if (voice) u.voice = voice;
    window.speechSynthesis.speak(u); // se encola detrás de lo que esté sonando
  };

  return {
    supported,
    say,
    /** Lee una frase y avisa cuando termina: sirve para encadenar frases sin cortarlas. */
    sayThen: (text: string, onEnd: () => void) => say(text, onEnd),
    /** Suma texto que llega en trozos y lee cada frase completa apenas termina. */
    push(chunk: string) {
      pending += chunk;
      const parts = pending.split(/(?<=[.!?¿¡:])\s+|\n+/);
      pending = parts.pop() ?? "";
      parts.forEach((p) => say(p));
    },
    /** Lee lo que quedó sin punto final. */
    flush() {
      say(pending);
      pending = "";
    },
    cancel() {
      pending = "";
      if (supported) window.speechSynthesis.cancel();
    },
  };
}
