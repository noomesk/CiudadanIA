import { useCallback, useRef, useState } from "react";
import { Icon } from "../components/Icon";
import { Button } from "../components/ui";
import { useDictation } from "../hooks/useSpeech";
import { DEMO_EXAMPLES } from "../mocks/mockStream";

type Props = { onSubmit: (text: string) => void; onGuided: () => void };

export function HomeScreen({ onSubmit, onGuided }: Props) {
  const [text, setText] = useState("");
  const textAreaRef = useRef<HTMLTextAreaElement>(null);
  const onFinal = useCallback((t: string) => setText((prev) => (prev ? `${prev} ${t}` : t)), []);
  const mic = useDictation(onFinal);
  const canSend = text.trim().length >= 8;

  return (
    <div className="grid gap-8 pb-8 lg:grid-cols-12 lg:items-center lg:gap-10 lg:py-10">
      <section className="lg:col-span-5">
        <p className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-surface px-3 py-1.5 text-sm font-semibold text-white">
          <span className="size-2 rounded-full bg-primary" /> ¿A qué puerta toco? · Colombia
        </p>
        <h1 className="mt-5 text-4xl font-bold leading-tight text-white sm:text-5xl">Cuéntenos qué le pasó.</h1>
        <p className="mt-5 text-lg leading-relaxed text-muted">
          Reciba orientación clara, gratuita y <span className="font-semibold text-primary">verificada</span> sobre a qué autoridad acudir, qué norma la respalda y qué documentos llevar.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={mic.start}
            disabled={!mic.supported || mic.listening}
            className="inline-flex min-h-14 items-center gap-2.5 rounded-full bg-[#E4E4E7] px-6 font-bold text-[#09090B] transition hover:bg-white disabled:opacity-50"
          >
            <Icon name="mic" className="size-5" /> Hablar ahora
          </button>
          <button
            type="button"
            onClick={() => textAreaRef.current?.focus()}
            className="inline-flex min-h-14 items-center gap-2 rounded-full border border-white/15 bg-surface px-6 font-semibold text-white transition hover:border-white/30"
          >
            Escribir mi caso <Icon name="arrow" className="size-4 text-muted" />
          </button>
        </div>
        <p className="mt-4 text-sm text-muted">
          {mic.listening ? "Te escucho… habla con naturalidad y vuelve a tocar para terminar." : "Sin registro y sin compartir datos personales."}
        </p>
      </section>

      <section className="rounded-2xl border border-white/10 bg-surface p-5 shadow-card sm:p-7 lg:col-span-7">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-white">Cuéntanos tu situación</h2>
            <p className="mt-1 text-sm text-muted">Puedes escribir o dictar tu caso.</p>
          </div>
          <button
            type="button"
            onClick={mic.listening ? mic.stop : mic.start}
            disabled={!mic.supported}
            aria-pressed={mic.listening}
            aria-label={mic.listening ? "Detener grabación" : "Dictar mi situación"}
            className={`grid size-12 shrink-0 place-items-center rounded-full transition active:scale-95 disabled:opacity-40 ${mic.listening ? "bg-[#3B181A] text-[#F87171]" : "bg-[#E4E4E7] text-[#09090B] hover:bg-white"}`}
          >
            <Icon name={mic.listening ? "stop" : "mic"} className="size-5" />
          </button>
        </div>
        {mic.listening && mic.interim && <p className="mt-4 rounded-xl border border-white/10 bg-canvas p-3 text-sm italic text-muted">“{mic.interim}”</p>}
        <form
          className="mt-5 flex flex-col gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (canSend) onSubmit(text.trim());
          }}
        >
          <label htmlFor="relato" className="text-sm font-semibold text-white">O escríbelo aquí</label>
          <textarea
            ref={textAreaRef}
            id="relato"
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={5}
            maxLength={4000}
            placeholder="Ejemplo: el dueño del apartamento no me quiere devolver el depósito…"
            className="w-full resize-y rounded-xl border border-white/10 bg-canvas p-4 text-white outline-none transition placeholder:text-muted/70 focus:border-primary"
          />
          <p className="text-sm text-muted">No incluyas nombres, cédulas ni teléfonos: no los necesitamos.</p>
          <Button type="submit" icon="arrow" disabled={!canSend} className="min-h-14 text-base">
            Buscar mi puerta
          </Button>
        </form>
      </section>

      <button onClick={onGuided} className="flex items-center gap-4 rounded-2xl border border-white/10 bg-surface p-4 text-left transition hover:border-primary/40 lg:col-span-5">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-primary-soft text-primary"><Icon name="grid" /></span>
        <span>
          <span className="block font-bold text-white">Prefiero elegir mi tema</span>
          <span className="text-sm text-muted">Explora familia, arriendo, trabajo, salud y más.</span>
        </span>
        <Icon name="chevron" className="ml-auto size-5 shrink-0 text-primary" />
      </button>

      <section className="lg:col-span-7">
        <p className="mb-3 text-sm font-semibold text-muted">Prueba con un ejemplo</p>
        <div className="flex flex-wrap gap-2">
          {DEMO_EXAMPLES.map((ex) => (
            <button
              key={ex.key}
              onClick={() => setText(ex.relato)}
              className="rounded-full border border-white/10 bg-surface px-4 py-2 text-sm font-semibold text-[#D4D4D8] transition hover:border-primary/60 hover:text-white"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
