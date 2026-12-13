import { useCallback, useState } from "react";
import { Icon } from "../components/Icon";
import { Button } from "../components/ui";
import { useDictation } from "../hooks/useSpeech";
import { DEMO_EXAMPLES } from "../mocks/mockStream";

type Props = { onSubmit: (text: string) => void; onGuided: () => void };

export function HomeScreen({ onSubmit, onGuided }: Props) {
  const [text, setText] = useState("");
  const onFinal = useCallback((t: string) => setText((prev) => (prev ? `${prev} ${t}` : t)), []);
  const mic = useDictation(onFinal);
  const canSend = text.trim().length >= 8;

  return (
    <div className="flex flex-col gap-6">
      <section className="pt-2 text-center">
        <p className="mb-2 inline-flex items-center gap-2 rounded-full bg-accent-soft px-3 py-1 text-sm font-semibold text-warning">
          <Icon name="gift" className="size-4" /> Gratis · sin registrarte
        </p>
        <h1 className="text-[2rem] font-extrabold leading-tight text-primary-strong">¿A qué puerta toco?</h1>
        <p className="mt-2 text-lg text-muted">Cuéntanos tu problema con tus palabras. Te decimos a dónde ir, qué llevar y por qué.</p>
      </section>

      {/* Micrófono */}
      <section className="flex flex-col items-center gap-3">
        <div className="relative grid place-items-center">
          {mic.listening && (
            <>
              <span className="absolute size-36 rounded-full bg-danger/30 animate-pulse-ring" />
              <span className="absolute size-36 rounded-full bg-danger/20 animate-pulse-ring [animation-delay:0.8s]" />
            </>
          )}
          <button
            onClick={mic.listening ? mic.stop : mic.start}
            disabled={!mic.supported}
            aria-pressed={mic.listening}
            aria-label={mic.listening ? "Detener grabación" : "Hablar: contar mi problema con la voz"}
            className={`relative grid size-36 place-items-center rounded-full text-white shadow-card transition active:scale-95 disabled:opacity-40 ${
              mic.listening ? "bg-danger" : "bg-primary hover:bg-primary-strong"
            }`}
          >
            <Icon name={mic.listening ? "stop" : "mic"} className="size-16" strokeWidth={1.8} />
          </button>
        </div>
        <p className="text-center font-semibold text-ink" aria-live="polite">
          {!mic.supported
            ? "Tu navegador no permite dictar. Escribe tu caso abajo."
            : mic.listening
              ? "Te escucho… toca otra vez para terminar"
              : "Toca y habla"}
        </p>
        {mic.listening && mic.interim && (
          <p className="w-full rounded-2xl bg-surface p-4 text-center italic text-muted shadow-card">“{mic.interim}”</p>
        )}
      </section>

      {/* Texto */}
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (canSend) onSubmit(text.trim());
        }}
      >
        <label htmlFor="relato" className="font-semibold">
          O escríbelo aquí
        </label>
        <textarea
          id="relato"
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={4}
          maxLength={4000}
          placeholder="Ejemplo: el dueño del apartamento no me quiere devolver el depósito…"
          className="w-full resize-none rounded-card border-2 border-line bg-surface p-4 outline-none transition focus:border-primary"
        />
        <p className="text-sm text-muted">No escribas nombres, cédulas ni teléfonos: no los necesitamos.</p>
        <Button type="submit" icon="send" disabled={!canSend} className="min-h-14 text-lg">
          Buscar mi puerta
        </Button>
      </form>

      {/* Ejemplos */}
      <section>
        <p className="mb-2 text-sm font-semibold text-muted">Prueba con un ejemplo</p>
        <div className="flex flex-wrap gap-2">
          {DEMO_EXAMPLES.map((ex) => (
            <button
              key={ex.key}
              onClick={() => setText(ex.relato)}
              className="rounded-full border-2 border-line bg-surface px-4 py-2 text-sm font-semibold hover:border-primary hover:text-primary"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </section>

      <button onClick={onGuided} className="flex items-center gap-4 rounded-card border-2 border-dashed border-primary/30 bg-primary-soft/50 p-4 text-left">
        <span className="grid size-12 shrink-0 place-items-center rounded-full bg-surface text-primary">
          <Icon name="grid" />
        </span>
        <span>
          <span className="block font-bold text-primary-strong">Prefiero elegir mi tema</span>
          <span className="text-sm text-muted">Modo guiado: escoge entre familia, arriendo, trabajo, salud y más.</span>
        </span>
        <Icon name="chevron" className="ml-auto size-5 text-primary" />
      </button>

      <ul className="grid grid-cols-3 gap-2 text-center text-sm">
        {[
          ["clock", "Menos de 2 minutos"],
          ["shield", "Sin datos personales"],
          ["scale", "Con la norma citada"],
        ].map(([icon, label]) => (
          <li key={label} className="flex flex-col items-center gap-1 rounded-2xl bg-surface p-3 text-muted shadow-card">
            <Icon name={icon as "clock"} className="size-5 text-primary" />
            {label}
          </li>
        ))}
      </ul>
    </div>
  );
}
