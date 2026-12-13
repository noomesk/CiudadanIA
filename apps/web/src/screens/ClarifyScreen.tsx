import { useState } from "react";
import { Icon } from "../components/Icon";
import { Button, Card } from "../components/ui";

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

  return (
    <div className="flex flex-col gap-5">
      <div>
        <p className="text-sm font-semibold uppercase tracking-wide text-primary">Una pregunta rápida</p>
        <h1 className="text-2xl font-extrabold text-primary-strong">Para darte la puerta correcta necesito saber:</h1>
        <p className="mt-2 text-muted">Tu relato: “{relato}”</p>
      </div>

      {asked.map((q, i) => {
        const opts = options(q);
        return (
          <Card key={q}>
            <p className="mb-3 text-xl font-bold">{q}</p>
            {opts.length > 0 && (
              <div className="mb-3 grid gap-2">
                {opts.map((o) => (
                  <button
                    key={o}
                    onClick={() => setAnswers((a) => a.map((x, j) => (j === i ? o : x)))}
                    aria-pressed={answers[i] === o}
                    className={`flex min-h-14 items-center justify-between rounded-2xl border-2 px-4 text-left font-semibold transition ${
                      answers[i] === o ? "border-primary bg-primary-soft text-primary-strong" : "border-line hover:border-primary/40"
                    }`}
                  >
                    {o}
                    {answers[i] === o && <Icon name="check" className="size-5 text-primary" />}
                  </button>
                ))}
              </div>
            )}
            <input
              value={opts.includes(answers[i]) ? "" : answers[i]}
              onChange={(e) => setAnswers((a) => a.map((x, j) => (j === i ? e.target.value : x)))}
              placeholder={opts.length ? "O responde con tus palabras" : "Escribe tu respuesta"}
              className="min-h-12 w-full rounded-2xl border-2 border-line bg-canvas px-4 outline-none focus:border-primary"
            />
          </Card>
        );
      })}

      {asksMunicipio && (
        <button onClick={onPickUbicacion} className="flex items-center gap-3 rounded-card bg-surface p-4 text-left shadow-card">
          <span className="grid size-10 place-items-center rounded-full bg-primary-soft text-primary">
            <Icon name="pin" className="size-5" />
          </span>
          <span>
            <span className="block font-bold">{MUNICIPIO_Q}</span>
            <span className="text-sm text-muted">Opcional: para mostrarte la sede más cercana</span>
          </span>
          <Icon name="chevron" className="ml-auto size-5 text-muted" />
        </button>
      )}

      <Button icon="arrow" disabled={!ready} onClick={() => onAnswer(answers)} className="min-h-14 text-lg">
        Ver mi puerta
      </Button>
    </div>
  );
}
