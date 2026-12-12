import { useRef, useState } from "react";
import { streamChat } from "./api/sse";
import type { RouteCard, ServerEvent } from "./api/protocol";

const AVISO = "Esta herramienta orienta: no es asesoría legal ni reemplaza a un abogado.";

const SpeechRecognitionCtor =
  typeof window !== "undefined" ? window.SpeechRecognition ?? window.webkitSpeechRecognition : undefined;

export default function App() {
  const [text, setText] = useState("");
  const [listening, setListening] = useState(false);
  const [loading, setLoading] = useState(false);
  const [answer, setAnswer] = useState("");
  const [questions, setQuestions] = useState<string[]>([]);
  const [card, setCard] = useState<RouteCard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);

  function toggleMic() {
    if (!SpeechRecognitionCtor) return;
    if (listening) {
      recRef.current?.stop();
      return;
    }
    const rec = new SpeechRecognitionCtor();
    rec.lang = "es-CO";
    rec.interimResults = true;
    rec.continuous = false;
    const base = text ? text + " " : "";
    rec.onresult = (ev) => {
      let heard = "";
      for (let i = 0; i < ev.results.length; i++) heard += ev.results[i][0].transcript;
      setText(base + heard);
    };
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    recRef.current = rec;
    rec.start();
    setListening(true);
  }

  function handleEvent(ev: ServerEvent) {
    switch (ev.type) {
      case "token":
        setAnswer((a) => a + ev.text);
        break;
      case "clarifying_question":
        setQuestions(ev.questions);
        break;
      case "route_card":
        setCard(ev.card);
        break;
      case "error":
        setError(ev.message);
        break;
      default:
        break;
    }
  }

  async function send() {
    if (!text.trim() || loading) return;
    setLoading(true);
    setAnswer("");
    setQuestions([]);
    setCard(null);
    setError(null);
    try {
      await streamChat({ text }, handleEvent);
    } catch {
      setError("No pudimos conectarnos. Revisa tu conexión e intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-5 p-5">
      <header>
        <h1 className="text-xl font-bold">¿A qué puerta toco?</h1>
        <p className="text-surface-fg/80">Cuéntanos qué te pasa y te decimos a dónde ir.</p>
      </header>

      <label htmlFor="relato" className="text-lg font-semibold">
        Cuéntanos tu problema con tus palabras
      </label>
      <textarea
        id="relato"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={5}
        className="w-full rounded-card border-2 border-slate-300 p-4 focus:border-primary focus:outline-none"
        placeholder="Por ejemplo: mi ex no le da plata a la niña desde hace 4 meses"
      />

      <div className="flex flex-col items-center gap-2">
        <button
          type="button"
          onClick={toggleMic}
          disabled={!SpeechRecognitionCtor}
          aria-pressed={listening}
          aria-label={listening ? "Dejar de escuchar" : "Hablar"}
          className={`flex h-24 w-24 items-center justify-center rounded-button text-4xl shadow-lg disabled:opacity-40 ${
            listening ? "bg-danger text-danger-fg animate-pulse" : "bg-primary text-primary-fg"
          }`}
        >
          🎤
        </button>
        <span className="text-base">
          {SpeechRecognitionCtor
            ? listening
              ? "Te escucho… toca para terminar"
              : "Toca para hablar"
            : "Tu navegador no permite dictar por voz. Escribe tu problema."}
        </span>
      </div>

      <button
        type="button"
        onClick={send}
        disabled={loading || !text.trim()}
        className="rounded-button bg-primary px-6 py-4 text-lg font-semibold text-primary-fg disabled:opacity-50"
      >
        {loading ? "Buscando tu puerta…" : "Enviar"}
      </button>

      <section aria-live="polite" className="flex flex-col gap-4">
        {error && <p className="rounded-card bg-danger p-4 text-danger-fg">{error}</p>}
        {questions.length > 0 && (
          <div className="rounded-card bg-surface-muted p-4">
            <p className="font-semibold">Necesitamos saber un poco más:</p>
            <ul className="list-disc pl-6">
              {questions.map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ul>
          </div>
        )}
        {answer && <p className="whitespace-pre-wrap">{answer}</p>}
        {card && (
          <article className="rounded-card border-2 border-primary p-4">
            {card.emergencia && card.emergencia.lineas.length > 0 && (
              <p className="mb-3 rounded-card bg-danger p-3 font-bold text-danger-fg">
                {card.emergencia.lineas.map((l) => `Llama a la línea ${l.numero} (${l.descripcion})`).join(" · ")}
              </p>
            )}
            <h2 className="text-lg font-bold">{card.submateria}</h2>
            <p>
              <strong>Tu primera puerta:</strong> {card.primera_puerta.map((p) => p.nombre).join(" o ")}
            </p>
            {card.paso_previo && (
              <p>
                <strong>Antes:</strong> {card.paso_previo}
              </p>
            )}
            <p>
              <strong>¿Hay que conciliar antes?</strong> {card.conciliacion_previa}
            </p>
            {card.si_no_hay_acuerdo && (
              <p>
                <strong>Si no hay acuerdo:</strong> {card.si_no_hay_acuerdo}
              </p>
            )}
            {card.sede && (
              <p>
                <strong>Sede:</strong> {card.sede.nombre}, {card.sede.direccion}
                {card.sede.telefono && ` · ${card.sede.telefono}`}
              </p>
            )}
            {card.remitir_a_persona && (
              <p className="mt-2 rounded-card bg-surface-muted p-3">
                Te recomendamos hablar con una persona: {card.remitir_a_persona.a_quien}. {card.remitir_a_persona.motivo}
              </p>
            )}
            <details className="mt-2">
              <summary className="cursor-pointer font-semibold">Ver fundamento legal</summary>
              <ul className="list-disc pl-6">
                {card.normas.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
              <p className="text-sm">Certeza: {card.certeza} · {card.estado_validacion}</p>
            </details>
          </article>
        )}
      </section>

      <footer className="mt-auto border-t border-slate-200 pt-4 text-base">{AVISO}</footer>
    </main>
  );
}
