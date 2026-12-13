import taxonomia from "../mocks/taxonomia-guiada.json";
import { BottomNav } from "../components/BottomNav";
import { DoorArt } from "../components/DoorArt";
import { LineasEmergencia } from "../components/LineasEmergencia";
import { ArrowRow, Button, Eyebrow } from "../components/ui";
import { openChat } from "../lib/router";
import { vozSoportada } from "../hooks/useSpeech";

type Props = { onGuided: (ramaId?: string) => void };

const RAMAS = (taxonomia as { ramas: { id: string; rama: string; que_cubre: string }[] }).ramas;

const STEPS = [
  { t: "Cuentas lo que pasó", d: "Con tus palabras, escribiendo o hablando. No necesitas saber de leyes." },
  { t: "Te preguntamos lo justo", d: "Si falta un dato clave, te hacemos una sola pregunta corta." },
  { t: "Te damos tu primera puerta", d: "La autoridad que te atiende, si hay que conciliar antes y la norma que lo respalda." },
  { t: "Sabes a dónde ir", d: "La sede más cercana, qué llevar y, si no estamos seguros, una persona que te ayude." },
];

export function HomeScreen({ onGuided }: Props) {
  // El relato se cuenta en el asistente (/chat): con voz por defecto; con teclado desde ahí mismo.
  const hablar = () => openChat({ voz: vozSoportada });
  const micIcon = vozSoportada ? ("mic" as const) : undefined;

  return (
    <div className="pb-32">
      {/* ── Hero ─────────────────────────────────────────────── */}
      {/* pb-28: deja libre la franja de la barra inferior fija para que no tape la nota al pie. */}
      <section className="relative mx-auto flex min-h-[calc(100svh-5rem)] max-w-[1440px] flex-col px-5 pb-28 pt-6 sm:px-10 xl:pb-10">
        {/* Espacios duros: si no cabe, corta en "Orientación jurídica / gratuita · Colombia" y no deja el punto colgando. */}
        <Eyebrow>Orientación jurídica gratuita · Colombia</Eyebrow>

        <div className="relative flex flex-1 flex-col justify-center py-8 sm:py-10 lg:py-0">
          {/* En celular la puerta va en el flujo, encima del título (nunca lo tapa); desde sm flota a la derecha. */}
          <DoorArt className="pointer-events-none -mb-2 w-24 self-end animate-float sm:absolute sm:-right-4 sm:top-2 sm:mb-0 sm:w-40 md:w-52 lg:right-[3%] lg:top-1/2 lg:w-[min(24vw,22rem)] lg:-translate-y-1/2" />
          <h1 className="billboard relative z-10 text-[clamp(3.4rem,10.5vw,9rem)] font-normal leading-[0.92] tracking-[-0.045em]">
            {/* Lectores de pantalla: leen ambos mensajes una sola vez, sin animación. */}
            <span className="sr-only">¿A qué puerta toco? ¿Tienes un problema? Aquí vas a entender a dónde acudir.</span>
            <span className="billboard-card" aria-hidden="true">
              <span className="billboard-face block max-w-[9ch] self-center lg:max-w-[70%]">
                ¿A qué <span className="serif-em">puerta</span> toco?<span className="relative -top-[0.9em] ml-1 text-[0.35em]">*</span>
              </span>
              <span className="billboard-face billboard-back block max-w-[13ch] self-center text-[0.5em] leading-[0.98] lg:max-w-[60%] lg:text-[0.55em]">
                ¿Tienes un problema? Aquí vas a entender <span className="serif-em whitespace-nowrap">a dónde acudir.</span>
              </span>
            </span>
          </h1>
          <p className="relative mt-8 max-w-md text-lg leading-relaxed text-muted sm:text-xl">
            Cuéntanos qué te pasó y te decimos a qué autoridad acudir, qué norma te respalda y qué llevar.
          </p>
          <div className="relative mt-8 flex flex-wrap gap-3">
            <Button icon={micIcon} trailing="arrow" onClick={hablar} className="min-h-14 px-7 text-base">Contar mi caso</Button>
            <Button variant="secondary" onClick={() => onGuided()} className="min-h-14 px-7 text-base">Elegir mi tema</Button>
          </div>
        </div>

        <p className="max-w-xs text-sm leading-snug text-muted">
          * Orienta, no reemplaza a un abogado. Sin registro y sin pedirte datos personales.
        </p>
      </section>

      {/* ── Contar el caso: el relato se cuenta en el chat (/chat) ── */}
      <section id="contar" className="mx-auto max-w-[1440px] scroll-mt-24 px-3 sm:px-10">
        <div className="rounded-card bg-surface p-5 sm:p-10 lg:grid lg:grid-cols-12 lg:items-end lg:gap-12">
          <div className="lg:col-span-7">
            <Eyebrow>Paso 1</Eyebrow>
            <h2 className="mt-3 text-4xl font-normal leading-[1.02] tracking-[-0.03em] sm:text-6xl">
              Cuéntanos <span className="serif-em">qué pasó</span>
            </h2>
            <p className="mt-4 max-w-sm text-muted">Escríbelo o díctalo como se lo contarías a un vecino. Entre más detalles, mejor la ruta.</p>
          </div>
          <div className="mt-6 flex flex-col gap-3 lg:col-span-5 lg:mt-0 lg:items-end">
            <Button trailing="arrow" onClick={() => openChat()} className="min-h-14 text-base sm:self-start sm:px-9 lg:self-end">
              Ir al chat
            </Button>
            <p className="text-sm text-muted">Sin registro. No guardamos tu relato ni tu voz.</p>
          </div>
        </div>
      </section>

      {/* ── Marquesina de temas ──────────────────────────────── */}
      <div className="mt-20 overflow-hidden border-y border-night/10 py-6" aria-hidden="true">
        <div className="flex w-max animate-marquee gap-10 whitespace-nowrap text-4xl tracking-tight sm:text-6xl">
          {[...RAMAS, ...RAMAS].map((r, i) => (
            <span key={i} className="flex items-center gap-10">
              <span className={i % 2 ? "serif-em" : ""}>{r.rama}</span>
              <span className="text-2xl">✳</span>
            </span>
          ))}
        </div>
      </div>

      {/* ── Manifiesto oscuro ────────────────────────────────── */}
      <section className="on-dark mx-3 mt-20 rounded-card bg-night px-6 py-16 text-white sm:mx-10 sm:px-14 sm:py-24">
        <Eyebrow className="text-white">Por qué EntiApp</Eyebrow>
        <p className="mt-6 max-w-5xl text-[clamp(2rem,4.6vw,4.2rem)] font-normal leading-[1.08] tracking-[-0.03em]">
          Tocar la puerta equivocada cuesta <span className="serif-em text-lime">tiempo</span>, plata y paciencia. Te orientamos con{" "}
          <span className="serif-em text-lime">claridad</span>, datos <span className="serif-em text-lime">verificados</span> y sin juzgar.
        </p>
        <div className="mt-12 grid gap-px overflow-hidden rounded-[1.25rem] bg-white/10 sm:grid-cols-3">
          {[
            ["Gratis", "Siempre. Nunca te pediremos pagar."],
            ["Con norma", "Cada ruta cita la ley que la respalda."],
            ["Sin datos", "No guardamos tu relato ni tu voz."],
          ].map(([k, v]) => (
            <div key={k} className="bg-night p-6">
              <p className="text-2xl">{k}</p>
              <p className="mt-1 text-white/65">{v}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Así funciona ─────────────────────────────────────── */}
      <section className="mx-auto mt-24 max-w-[1440px] px-5 sm:px-10">
        <div className="grid gap-10 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <Eyebrow>Nuestro enfoque</Eyebrow>
            <h2 className="mt-3 text-5xl font-normal leading-none tracking-[-0.035em] sm:text-7xl">
              Así <span className="serif-em">funciona</span>
            </h2>
          </div>
          <ol className="lg:col-span-8">
            {STEPS.map((s, i) => (
              <li key={s.t} className="grid grid-cols-[3rem_1fr] gap-x-4 border-t border-night/15 py-7 sm:grid-cols-[5rem_1fr_1fr] sm:gap-x-8">
                <span className="text-sm tabular-nums text-muted">0{i + 1}</span>
                <p className="text-2xl leading-tight tracking-tight sm:text-3xl">{s.t}</p>
                <p className="col-start-2 mt-2 text-muted sm:col-start-3 sm:mt-0">{s.d}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* ── Temas ────────────────────────────────────────────── */}
      <section className="mx-auto mt-24 max-w-[1440px] px-5 sm:px-10">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <Eyebrow>¿Prefieres elegir?</Eyebrow>
            <h2 className="mt-3 text-5xl font-normal leading-none tracking-[-0.035em] sm:text-7xl">
              Temas <span className="serif-em">frecuentes</span>
            </h2>
          </div>
          <Button variant="ghost" trailing="arrow" onClick={() => onGuided()} className="px-0">Ver los {RAMAS.length} temas</Button>
        </div>
        <div className="border-b border-night/15">
          {RAMAS.slice(0, 6).map((r, i) => (
            <ArrowRow key={r.id} index={`0${i + 1}`} title={r.rama} hint={r.que_cubre} onClick={() => onGuided(r.id)} />
          ))}
        </div>
      </section>

      {/* ── Cierre en bloque rojo ────────────────────────────── */}
      <section className="on-dark mx-3 mt-24 overflow-hidden rounded-card bg-flame px-6 py-16 text-white sm:mx-10 sm:px-14 sm:py-24">
        <p className="max-w-4xl text-[clamp(2.4rem,6vw,5.5rem)] font-normal leading-[0.98] tracking-[-0.04em]">
          ¿No sabes a qué puerta tocar? <span className="serif-em">Empecemos.</span>
        </p>
        <p className="mt-6 max-w-lg text-lg text-white/85">
          Si tu vida o la de alguien corre peligro, llama ya a una de estas líneas. Si nos cuentas tu caso, también te las mostramos primero.
        </p>
        <Button variant="light" icon={micIcon} trailing="arrow" onClick={hablar} className="mt-8 min-h-14 px-8 text-base">Contar mi caso</Button>
        <LineasEmergencia />
      </section>

      <BottomNav
        tabs={[
          { key: "caso", label: "Contar mi caso", onClick: () => openChat() },
          { key: "tema", label: "Elegir tema", onClick: () => onGuided() },
        ]}
        active="caso"
        action={vozSoportada ? { icon: "mic", label: "Hablar con el asistente", onClick: hablar } : undefined}
      />
    </div>
  );
}
