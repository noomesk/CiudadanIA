import normas from "../data/normas-verificadas.json";
import { Icon } from "./Icon";

/** Resumen verificado por el equipo de Derecho (data/croma/verificacion_normas_croma.csv). */
type NormaInfo = { resumen: string; vigente: string; cita_corregida: string | null; fp_id: string | null };
const NORMAS = normas as Record<string, NormaInfo>;

const norm = (t: string) =>
  t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/\(.*?\)/g, " ").replace(/\bpolitica\b/g, " ").replace(/\s+/g, " ").trim();

const INDEX = Object.entries(NORMAS).map(([name, info]) => ({ key: norm(name), name, info }));

/** Busca la cita exacta; si no está, la ley general que la contiene (p. ej. "Ley 2220 de 2022"). */
function lookup(cita: string): { info: NormaInfo; general: string | null } | null {
  const n = norm(cita);
  const exact = INDEX.find((x) => x.key === n);
  if (exact) return { info: exact.info, general: null };
  const parent = INDEX.filter((x) => n.startsWith(`${x.key} `)).sort((a, b) => b.key.length - a.key.length)[0];
  return parent ? { info: parent.info, general: parent.name } : null;
}

const VIGENCIA: Record<string, string> = { "sí": "Vigente", modificada: "Vigente, con modificaciones" };
const fpUrl = (id: string) => `https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=${id}`;

export function NormaDesplegable({ cita }: { cita: string }) {
  const found = lookup(cita);
  return (
    <details className="group rounded-[1.25rem] bg-mist transition-colors open:bg-white open:ring-1 open:ring-night/15">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 py-2 pl-4 pr-2 [&::-webkit-details-marker]:hidden">
        <span className="text-[0.95rem]">{cita}</span>
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-night text-white transition-transform duration-300 group-open:rotate-45" aria-hidden="true">
          <Icon name="plus" className="size-4" strokeWidth={2} />
        </span>
        <span className="sr-only">Ver de qué trata esta norma</span>
      </summary>
      <div className="grid gap-2 px-4 pb-4 text-[0.95rem]">
        {found ? (
          <>
            {found.general && <p className="text-sm text-muted">Sobre la {found.general}, en general:</p>}
            {found.info.resumen && <p className="text-base leading-snug">{found.info.resumen}</p>}
            <p className="text-sm text-muted">Estado: {VIGENCIA[found.info.vigente] ?? "Vigencia por confirmar"}</p>
            {found.info.cita_corregida && !found.general && (
              <p className="rounded-xl bg-cream px-3 py-2 text-sm">Precisión: {found.info.cita_corregida}</p>
            )}
            {found.info.fp_id && (
              <a href={fpUrl(found.info.fp_id)} target="_blank" rel="noreferrer" className="group/link inline-flex items-center gap-1.5 self-start font-medium link-line hover:opacity-70">
                Leer la norma completa (Función Pública)
                <Icon name="arrow" className="size-4 -rotate-45" strokeWidth={1.8} />
              </a>
            )}
            <p className="text-xs text-muted">Resumen verificado por el equipo de Derecho.</p>
          </>
        ) : (
          <p className="text-muted">Aún no tenemos el resumen verificado de esta norma. En la personería o en un consultorio jurídico te la pueden explicar gratis.</p>
        )}
      </div>
    </details>
  );
}
