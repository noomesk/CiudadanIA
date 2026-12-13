import { useEffect, useState } from "react";
import { DoorArt } from "../components/DoorArt";
import { Icon } from "../components/Icon";
import { Eyebrow } from "../components/ui";

const STEPS = ["Entendiendo tu caso", "Buscando la puerta correcta", "Revisando la norma", "Buscando la sede más cercana"];

export function ThinkingScreen({ relato }: { relato: string }) {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 450);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="on-dark min-h-[calc(100svh-5rem)] bg-night text-white" aria-live="polite" aria-busy="true">
      <div className="relative mx-auto grid max-w-[1100px] gap-12 px-5 py-12 sm:px-10 lg:grid-cols-2 lg:items-center lg:py-24">
        <div>
          <Eyebrow className="text-white">Tu relato</Eyebrow>
          <blockquote className="serif-em mt-5 line-clamp-6 text-[clamp(1.8rem,4vw,3rem)] leading-[1.1] text-white/90">“{relato}”</blockquote>
        </div>
        <div>
          <DoorArt className="mb-8 hidden w-28 animate-float lg:block" />
          <ol className="flex flex-col">
            {STEPS.map((label, i) => (
              <li key={label} className={`flex items-center gap-4 border-t border-white/15 py-5 text-xl transition-colors duration-500 sm:text-2xl ${i <= step ? "text-white" : "text-white/30"}`}>
                <span className={`grid size-9 shrink-0 place-items-center rounded-full transition-colors duration-500 ${i < step ? "bg-lime text-night" : i === step ? "border border-lime" : "border border-white/20"}`}>
                  {i < step ? <Icon name="check" className="size-4" /> : i === step ? <span className="size-2.5 animate-ping rounded-full bg-lime" /> : null}
                </span>
                {label}
              </li>
            ))}
          </ol>
        </div>
      </div>
    </div>
  );
}
