// Simula el streaming de la API con casos reales generados por el backend
// (apps/api en modo mock, datos de data/). Sirve para maquetar sin servidor.
import demo from "./demo-cases.json";
import type { ChatStreamRequest, RouteCard, ServerEvent } from "../api/protocol";

type DemoCase = { relato: string; questions: string[]; card: RouteCard; text: string };
const CASES = demo as unknown as Record<string, DemoCase>;

export const DEMO_EXAMPLES: { key: string; label: string; relato: string }[] = [
  { key: "arriendo", label: "Arriendo", relato: CASES.arriendo.relato },
  { key: "eps", label: "EPS y medicamentos", relato: CASES.eps.relato },
  { key: "alimentos", label: "Cuota de los hijos", relato: CASES.alimentos.relato },
  { key: "ruido", label: "Ruido del vecino", relato: CASES.ruido.relato },
];

/** Relato de un caso demo (para el atajo ?demo=arriendo|eps|alimentos|ruido|violencia|dudoso). */
export function demoRelato(key: string | null): string | null {
  return key && CASES[key] ? CASES[key].relato : null;
}

const RULES: [RegExp, string][] = [
  [/pega|golpe|maltrat|amenaz|miedo/i, "violencia"],
  [/arriend|inquilin|arrendador|dep[oó]sito/i, "arriendo"],
  [/eps|medicament|pastilla|farmacia|salud|cita/i, "eps"],
  [/cuota|alimento|ni[ñn]a|ni[ñn]o|hij/i, "alimentos"],
  [/vecin|ruido|m[uú]sica|fiesta|conjunto/i, "ruido"],
];

function pick(text: string): string {
  return RULES.find(([re]) => re.test(text))?.[1] ?? "dudoso";
}

const wait = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const t = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(t);
      reject(new DOMException("Cancelado", "AbortError"));
    });
  });

export async function mockStream(
  body: ChatStreamRequest,
  onEvent: (ev: ServerEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const key = pick(`${body.text} ${(body.answers ?? []).join(" ")}`);
  const c = CASES[key];
  onEvent({ type: "session", session_token: "demo", version: "maqueta" });
  await wait(900, signal);
  if (c.questions.length && !(body.answers && body.answers.length)) {
    onEvent({ type: "clarifying_question", questions: c.questions });
    onEvent({ type: "done" });
    return;
  }
  await wait(700, signal);
  const card = body.answers?.length ? { ...c.card, certeza: "media" as const } : c.card;
  onEvent({ type: "route_card", card });
  for (const word of c.text.split(/(?<=\s)/)) {
    await wait(18, signal);
    onEvent({ type: "token", text: word });
  }
  onEvent({ type: "done" });
}
