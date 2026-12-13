import taxonomia from "../mocks/taxonomia-guiada.json";
import type { RouteCard } from "../api/protocol";
import { Orb } from "../components/Orb";
import { Button, Card, Eyebrow, Pill } from "../components/ui";
import { useReadAloud } from "../hooks/useSpeech";
import { CERTEZA, Documento, Normas, TopBar, UrgenciaBanner, shareRoute, tipoRuta, type TipoRuta } from "./ruta";
import { Seguimiento, type SeguirProps } from "./Seguimiento";

type Rama = { id: string; rama: string; que_cubre: string };
const RAMAS = (taxonomia as { ramas: Rama[] }).ramas;

const PREVIEW: Record<TipoRuta, (c: RouteCard) => string> = {
  una: () => "Tu puerta",
  alternativas: () => "Tu puerta y otra opción",
  secuencia: (c) => `${1 + (c.si_no_hay_acuerdo ? 2 : 1)} pasos en orden`,
  paralelo: () => "Dos puertas al mismo tiempo",
  persona: () => "Una persona te acompaña y tu ruta",
};

type Props = { card: RouteCard; onNext: () => void; onNotMine: () => void; onBack: () => void; onRestart: () => void; seguir: SeguirProps };

/** En voz pasan a "Tus puertas": una respuesta corta ("sí", "dale", "sigamos") o pedirlo ("ver mis opciones"). */
const A_PUERTAS = [
  /^(si|dale|listo|bueno|ok|okey|sigamos|seguir|continuar|continuemos|siguiente)\b[^?]{0,15}$/,
  /\b(ver|muestrame|mostrar|ir a|vamos a)\s+(mis\s+|las\s+)?(opciones|puertas)\b/,
];

/**
 * Pantalla 2 · Tu situación. Explicación imparcial: dice en qué figura se puede
 * enmarcar lo que contó, sin calificar los hechos. Solo usa datos verificados.
 */
/** Lo que se lee de "Tu situación" (también se precarga su audio apenas llega la ruta). */
export function textoSituacion(card: RouteCard) {
  const rama = RAMAS.find((r) => r.id === card.submateria_id.slice(0, 3)) ?? RAMAS.find((r) => r.rama === card.rama);
  const exp = card.explicacion;
  const fuera = card.submateria_id === "FUERA_DE_ALCANCE";
  const cercano = !fuera && card.tipo === "mas_cercano";
  const sub = card.submateria.toLowerCase();
  const titulo = exp?.titulo
    ?? (fuera ? "No encontramos una ruta clara para tu caso."
      : cercano ? `Lo más parecido a tu caso es ${sub}.`
      : `Lo que cuentas se relaciona con ${sub}.`);
  const deRama = rama ? `Hace parte de los temas de ${rama.rama.toLowerCase()}: ${rama.que_cubre.charAt(0).toLowerCase()}${rama.que_cubre.slice(1)}` : "";
  const texto = exp?.texto
    ?? (fuera ? `${card.remitir_a_persona?.motivo ?? ""} Te mostramos dónde te orientan gratis.`.trim()
      : cercano ? `Es lo más parecido que encontramos: confírmalo con quien te atienda. ${deRama}`.trim()
      : deRama);
  const leer = [titulo, texto, exp?.lo_que_puedes_solicitar ? `Lo que puedes solicitar: ${exp.lo_que_puedes_solicitar}` : ""].filter(Boolean).join(" ");
  return { titulo, texto, leer };
}

/** La intro que se dice al llegar a "Tu situación" en una conversación por voz. */
export const introSituacion = (card: RouteCard) => `${textoSituacion(card).leer} Para ver a dónde ir, di: ver mis opciones.`;

export function SituacionScreen({ card, onNext, onNotMine, onBack, onRestart, seguir }: Props) {
  const voice = useReadAloud();
  const tipo = tipoRuta(card);
  const rama = RAMAS.find((r) => r.id === card.submateria_id.slice(0, 3)) ?? RAMAS.find((r) => r.rama === card.rama);
  const exp = card.explicacion;
  const cert = CERTEZA[card.certeza];
  // FUERA_DE_ALCANCE: no es un tema que se oriente aquí. mas_cercano: mostrar con cautela (contrato §7.1).
  const fuera = card.submateria_id === "FUERA_DE_ALCANCE";
  const cercano = !fuera && card.tipo === "mas_cercano";
  const { titulo, texto, leer } = textoSituacion(card);
  const sub = card.submateria.toLowerCase();

  return (
    <div className="mx-auto flex max-w-[900px] flex-col gap-3 px-3 pb-3 sm:gap-4 sm:px-10">
      <TopBar onBack={onBack} onRestart={onRestart} onShare={() => void shareRoute(card)} backLabel="Volver al asistente" />
      <UrgenciaBanner card={card} compact />
      <Orb size="xs" />

      <Card tone="night" className="sm:!p-10">
        <div className="flex flex-wrap items-center gap-2">
          <Eyebrow className="text-white">Tu situación</Eyebrow>
          <Pill tone={cert.tone} className="ml-auto">{cert.label}</Pill>
        </div>
        <h1 className="mt-4 text-[clamp(1.9rem,5vw,3.4rem)] font-normal leading-[1.02] tracking-[-0.035em]">
          {exp ? titulo
            : fuera ? <>No encontramos una <span className="serif-em text-lime">ruta clara</span> para tu caso.</>
            : cercano ? <>Lo más parecido a tu caso es <span className="serif-em text-lime">{sub}</span>.</>
            : <>Lo que cuentas se relaciona con <span className="serif-em text-lime">{sub}</span>.</>}
        </h1>
        {texto && <p className="mt-4 max-w-2xl text-lg text-white/75">{texto}</p>}
        {exp?.lo_que_puedes_solicitar && (
          <p className="mt-4 max-w-2xl text-lg"><span className="font-medium text-lime">Lo que puedes solicitar:</span> {exp.lo_que_puedes_solicitar}</p>
        )}
      </Card>

      <Documento card={card} />

      {card.normas.length > 0 && (
        <Card>
          <Normas card={card} />
        </Card>
      )}

      <Card tone="lime">
        <p className="text-lg">Te vamos a mostrar: <strong className="font-medium">{PREVIEW[tipo](card)}</strong>, con el por qué, la norma y qué llevar.</p>
        <Button trailing="arrow" onClick={onNext} className="mt-5 min-h-14 w-full text-base sm:w-auto sm:px-9">Ver mis opciones</Button>
      </Card>

      <div className="flex flex-wrap justify-center gap-2 pt-2">
        <Button variant="secondary" onClick={onNotMine} className="min-h-11 text-sm">No es mi caso</Button>
        {voice.supported && (
          <Button variant="secondary" icon={voice.speaking ? "stop" : "speaker"} onClick={() => (voice.speaking ? voice.cancel() : voice.speak(leer, seguir.habla))} className="min-h-11 text-sm">
            {voice.speaking ? "Detener" : "Leer en voz alta"}
          </Button>
        )}
      </div>
      <p className="px-2 pt-2 text-center text-sm text-muted">EntiApp no da asesoría legal ni califica conductas: te dice a qué puerta ir.</p>
      <Seguimiento {...seguir} donde="situacion" intro={introSituacion(card)}
        comandos={A_PUERTAS.map((patron) => ({ patron, accion: onNext }))} siguiente={{ label: "Ver mis opciones", onClick: onNext }} />
    </div>
  );
}
