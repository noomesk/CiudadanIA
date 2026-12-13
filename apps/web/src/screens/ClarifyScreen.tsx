import { useState } from "react";
import { Icon } from "../components/Icon";
import { Button, Eyebrow } from "../components/ui";

type Props = {
  relato: string;
  questions: string[];
  onAnswer: (answers: string[]) => void;
  onPickUbicacion: () => void;
};

const MUNICIPIO_Q = "¿En qué municipio vive?";

/** Sugerencias rápidas para preguntas de opción ("¿X o Y?"). */
function options(q: string): string[] {
  const m = q.match(/¿(.+)\?/);
  if (!m) return [];
  const parts = m[1].split(/,\s*|\s+o\s+/i).map((s) => s.trim()).filter(Boolean);
  return parts.length >= 2 && parts.length <= 4 ? parts.map((p) => p.charAt(0).toUpperCase() + p.slice(1)) : [];
}

export function ClarifyScreen({ relato, questions, onAnswer, onPickUbicacion }: Props) {
  const asked = questions.filter((q) => q !== MUNICIPIO_Q);
  const asksMunicipio = questions.includes(MUNICIPIO_Q);
  const [answers, setAnswers] = useState<string[]>(asked.map(() => ""));
  const ready = answers.every((a) => a.trim());
  const set = (i: number, v: string) => setAnswers((a) => a.map((x, j) => (j === i ? v : x)));

  return (
    <div className="mx-auto max-w-[900px] px-5 pb-16 pt-8 sm:px-10">
      <header className="animate-fade-up">
        <Eyebrow>Una pregunta rápida</Eyebrow>
        <h1 className="mt-4 text-[clamp(2.4rem,6.5vw,4.8rem)] font-normal leading-[0.98] tracking-[-0.04em]">
          Para darte la puerta <span className="serif-em">correcta</span> necesito saber:
        </h1>
        <p className="mt-5 line-clamp-2 max-w-2xl text-muted">Tu relato: “{relato}”</p>
      </header>

      <div className="mt-10 flex flex-col gap-4">
        {asked.map((q, i) => {
          const opts = options(q);
          return (
            <section key={q} className="rounded-card bg-surface p-6 animate-fade-up sm:p-8">
              <p className="text-2xl leading-tight tracking-tight sm:text-3xl">{q}</p>
              {opts.length > 0 && (
                <div className="mt-5 flex flex-wrap gap-2">
                  {opts.map((o) => {
                    const on = answers[i] === o;
                    return (
                      <button
                        key={o}
                        onClick={() => set(i, o)}
                        aria-pressed={on}
                        className={`inline-flex min-h-12 items-center gap-2 rounded-full border px-5 font-medium transition ${
                          on ? "border-night bg-night text-white" : "border-night/25 hover:border-night"
                        }`}
                      >
                        {on && <Icon name="check" className="size-4 text-lime" />}
                        {o}
                      </button>
                    );
                  })}
                </div>
              )}
              <input
                value={opts.includes(answers[i]) ? "" : answers[i]}
                onChange={(e) => set(i, e.target.value)}
                aria-label={q}
                placeholder={opts.length ? "O responde con tus palabras" : "Escribe tu respuesta"}
                className="mt-4 min-h-12 w-full border-b border-night/25 bg-transparent py-2 text-lg outline-none placeholder:text-ash focus:border-night"
              />
            </section>
          );
        })}

        {asksMunicipio && (
          <button onClick={onPickUbicacion} className="group flex items-center gap-4 rounded-card bg-cream p-6 text-left sm:p-8">
            <Icon name="pin" className="size-6 shrink-0" strokeWidth={1.6} />
            <span>
              <span className="block text-xl tracking-tight">{MUNICIPIO_Q}</span>
              <span className="text-sm text-night/70">Opcional: para mostrarte la sede más cercana</span>
            </span>
            <span className="ml-auto grid size-11 shrink-0 place-items-center rounded-full border border-night/30 transition group-hover:-rotate-45 group-hover:bg-night group-hover:text-white">
              <Icon name="arrow" className="size-5" strokeWidth={1.6} />
            </span>
          </button>
        )}
      </div>

      <Button trailing="arrow" disabled={!ready} onClick={() => onAnswer(answers)} className="mt-8 min-h-14 w-full text-lg sm:w-auto sm:px-10">
        Ver mi puerta
      </Button>
    </div>
  );
}
