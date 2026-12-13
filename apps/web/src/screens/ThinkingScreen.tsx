import { useEffect, useState } from "react";
import { Icon } from "../components/Icon";

const STEPS = ["Entendiendo tu caso", "Buscando la puerta correcta", "Revisando la norma", "Buscando la sede más cercana"];

export function ThinkingScreen({ relato }: { relato: string }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 450);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="flex flex-col gap-6 pt-6" aria-live="polite" aria-busy="true">
      <blockquote className="rounded-card bg-surface p-5 text-lg italic text-muted shadow-card">“{relato}”</blockquote>
      <ol className="flex flex-col gap-3">
        {STEPS.map((label, i) => (
          <li key={label} className={`flex items-center gap-3 text-lg transition ${i <= step ? "text-ink" : "text-muted/50"}`}>
            <span className={`grid size-9 place-items-center rounded-full ${i < step ? "bg-[#166534] text-white" : i === step ? "bg-primary text-primary-fg" : "bg-line"}`}>
              {i < step ? <Icon name="check" className="size-5" /> : i === step ? <span className="size-3 animate-ping rounded-full bg-white" /> : null}
            </span>
            {label}
          </li>
        ))}
      </ol>
    </div>
  );
}
