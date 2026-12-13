import { useCallback, useEffect, useRef, useState } from "react";

/** ¿El navegador reconoce voz? Firefox no: ahí se oculta el micrófono (contrato §10). */
export const vozSoportada = typeof window !== "undefined" && Boolean(window.SpeechRecognition ?? window.webkitSpeechRecognition);

/** Dictado con Web Speech API (gratis, es-CO). Chrome Android lo soporta. */
export function useDictation(onFinal: (text: string) => void) {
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
    rec.continuous = true;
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
  }, [Ctor, onFinal]);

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
      // Contrato §10: una voz local (localService) no saca el texto del teléfono; las "Google …" sí.
      const es = window.speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith("es"));
      const voice = es.find((v) => v.localService && v.lang === "es-CO")
        ?? es.find((v) => v.localService && /es-(US|MX|419)/.test(v.lang))
        ?? es.find((v) => v.localService)
        ?? es[0];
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
