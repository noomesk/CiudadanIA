// Tablero de impacto (prototipo): entidades a las que se remite, casos, categorías, municipios y lo que la gente
// toca en la app. Lee solo /v1/publico/metricas/* (agregados anónimos con supresión de conteos pequeños).
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { cargarTablero, num, texto, type Conteo, type Tablero } from "../api/tablero";
import { Card, Eyebrow } from "../components/ui";

const RANGOS = [
  { dias: 7, label: "7 días" },
  { dias: 30, label: "30 días" },
  { dias: 90, label: "90 días" },
] as const;

const TOQUES: Record<string, string> = {
  clic_mapa: "Abrió el mapa", clic_sede: "Tocó una sede", como_llegar: "Pidió cómo llegar",
  abrir_puertas: "Abrió sus opciones", llamar_linea: "Llamó a una línea", llamar_sede: "Llamó a una sede",
};

const hoyBogota = () => new Date(Date.now() - 5 * 3600_000).toISOString().slice(0, 10);
const menosDias = (iso: string, d: number) => new Date(Date.parse(iso) - d * 86_400_000).toISOString().slice(0, 10);
const pct = (a: Conteo, b: Conteo) => (typeof a === "number" && typeof b === "number" && b > 0 ? `${Math.round((100 * a) / b)} %` : null);
const titulo = (s: string) => s.toLowerCase().replace(/(^|[\s(-])\S/g, (m) => m.toUpperCase());
const diaCorto = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("es-CO", { day: "numeric", month: "short" });

type Fila = { clave: string; nombre: string; detalle?: string; valor: Conteo; otros?: boolean };

/** Barras horizontales de una sola serie (magnitud por categoría), con la cifra escrita al lado y tabla accesible. */
function Barras({ filas, unidad, max = 10, vacio = "Aún no hay datos en este periodo." }: { filas: Fila[]; unidad: string; max?: number; vacio?: string }) {
  const visibles = filas.filter((f) => !f.otros).slice(0, max);
  const otros = filas.find((f) => f.otros);
  const tope = Math.max(...visibles.map((f) => num(f.valor)), 1);
  if (!visibles.length && !otros) return <p className="mt-3 text-muted">{vacio}</p>;
  return (
    <>
      <ul className="mt-4 grid gap-3" aria-label={`Lista de ${unidad}`}>
        {visibles.map((f) => (
          <li key={f.clave} className="group" title={`${f.nombre}: ${texto(f.valor)} ${unidad}`}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="min-w-0 truncate">{f.nombre}{f.detalle && <span className="text-muted"> · {f.detalle}</span>}</span>
              <span className="shrink-0 font-medium tabular-nums">{texto(f.valor)}</span>
            </div>
            <div className="mt-1 h-2.5 rounded-[4px] bg-fog" aria-hidden="true">
              {typeof f.valor === "number"
                ? <div className="h-full rounded-[4px] bg-night transition-[width] duration-500 group-hover:bg-night-3" style={{ width: `${Math.max(2, (100 * f.valor) / tope)}%` }} />
                : <div className="h-full w-[3%] rounded-[4px] bg-ash" />}
            </div>
          </li>
        ))}
      </ul>
      {otros && <p className="mt-3 text-sm text-muted">Otros, agrupados para proteger la privacidad: {texto(otros.valor)} {unidad}.</p>}
    </>
  );
}

/** Columnas por día con la cifra en el tooltip (y en un texto oculto para lectores de pantalla). */
function Columnas({ puntos, unidad }: { puntos: { inicio: string; valor: Conteo }[]; unidad: string }) {
  const [activo, setActivo] = useState<number | null>(null);
  const tope = Math.max(...puntos.map((p) => num(p.valor)), 1);
  const total = puntos.reduce((s, p) => s + num(p.valor), 0);
  if (!puntos.length || total === 0) return <p className="mt-3 text-muted">Aún no hay datos en este periodo.</p>;
  const pico = puntos.reduce((a, p, i) => (num(p.valor) > num(puntos[a].valor) ? i : a), 0);
  const p = activo != null ? puntos[activo] : null;
  return (
    <div className="mt-4">
      <p className="h-5 text-sm tabular-nums" aria-live="polite">
        {p ? <><strong className="font-medium">{texto(p.valor)}</strong> {unidad} el {diaCorto(p.inicio)}</>
          : <span className="text-muted">Día con más {unidad}: {diaCorto(puntos[pico].inicio)} ({texto(puntos[pico].valor)})</span>}
      </p>
      <div className="mt-2 flex h-40 items-end gap-[2px] border-b border-line" onMouseLeave={() => setActivo(null)}>
        {puntos.map((pt, i) => (
          <button key={pt.inicio} type="button" className="flex h-full min-w-0 flex-1 items-end justify-center focus-visible:outline-offset-0"
            onMouseEnter={() => setActivo(i)} onFocus={() => setActivo(i)} onBlur={() => setActivo(null)}
            aria-label={`${diaCorto(pt.inicio)}: ${texto(pt.valor)} ${unidad}`}>
            <span className={`block w-full max-w-14 rounded-t-[4px] ${activo === i ? "bg-night-3" : "bg-night"} ${typeof pt.valor === "string" ? "bg-ash" : ""}`}
              style={{ height: typeof pt.valor === "number" ? `${pt.valor === 0 ? 0 : Math.max(2, (100 * pt.valor) / tope)}%` : "3%" }} />
          </button>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-muted tabular-nums">
        <span>{diaCorto(puntos[0].inicio)}</span><span>{diaCorto(puntos[puntos.length - 1].inicio)}</span>
      </div>
    </div>
  );
}

function Cifra({ valor, label, nota, tono }: { valor: Conteo; label: string; nota?: string | null; tono?: "alerta" }) {
  return (
    <div className="rounded-[1.5rem] bg-surface p-5">
      {/* Un conteo suprimido se escribe corto ("<5") y se explica debajo, para que no parta la cifra en dos líneas. */}
      <p className="text-[clamp(2rem,4vw,2.75rem)] leading-none tracking-[-0.03em] tabular-nums" aria-label={texto(valor)}>
        {typeof valor === "number" ? valor.toLocaleString("es-CO") : valor}
      </p>
      <p className="mt-2 flex items-center gap-2 text-sm">
        {tono === "alerta" && <span className="inline-block size-2 shrink-0 rounded-full bg-flame" aria-hidden="true" />}
        {label}
      </p>
      {(nota || typeof valor === "string") && (
        <p className="mt-0.5 text-xs text-muted">{typeof valor === "string" && valor.startsWith("<") ? "Muy pocos para publicarlos" : nota}</p>
      )}
    </div>
  );
}

const Panel = ({ titulo: t, nota, children, className = "" }: { titulo: string; nota?: ReactNode; children: ReactNode; className?: string }) => (
  <Card className={className}>
    <Eyebrow>{t}</Eyebrow>
    {nota && <p className="mt-1 text-sm text-muted">{nota}</p>}
    {children}
  </Card>
);

export function TableroScreen() {
  const [dias, setDias] = useState<number>(7);
  const [datos, setDatos] = useState<Tablero | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(true);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    const hasta = hoyBogota();
    setCargando(true); setError(null);
    cargarTablero(menosDias(hasta, dias - 1), hasta, ctrl.signal)
      .then((d) => setDatos(d))
      .catch((e: unknown) => { if (!ctrl.signal.aborted) setError(e instanceof Error ? e.message : "No se pudo cargar."); })
      .finally(() => { if (!ctrl.signal.aborted) setCargando(false); });
    return () => ctrl.abort();
  }, [dias, intento]);

  const v = useMemo(() => {
    if (!datos) return null;
    const { resumen: r, entidades, materias, municipios, mapa } = datos;
    return {
      r,
      entidades: entidades.primera.map((e): Fila => ({ clave: e.entidad, nombre: e.nombre, valor: e.consultas, otros: e.otros })),
      siguientes: entidades.siguientes.map((e): Fila => ({ clave: e.entidad, nombre: e.nombre, valor: e.consultas, otros: e.otros })),
      materias: materias.materias.filter((m) => m.materia !== "").map((m): Fila => ({ clave: m.materia || "-", nombre: m.nombre, valor: m.consultas, otros: m.otros })),
      casos: materias.submaterias.filter((s) => s.submateria).map((s): Fila => ({ clave: s.submateria, nombre: s.nombre, valor: s.consultas, otros: s.otros })),
      lugares: municipios.lugares.map((l): Fila => ({ clave: l.codigo_dane, nombre: titulo(l.municipio ?? l.codigo_dane), detalle: l.departamento && l.departamento !== l.municipio ? titulo(l.departamento) : undefined, valor: l.consultas, otros: l.otros })),
      sinUbicacion: municipios.sin_ubicacion,
      serie: datos.series.puntos.map((p) => ({ inicio: p.inicio, valor: p.consultas })),
      mapa,
      toques: mapa?.por_tipo.map((t): Fila => ({ clave: t.tipo, nombre: TOQUES[t.tipo] ?? t.tipo, valor: t.interacciones, otros: t.otros })) ?? [],
      sedes: mapa?.por_sede.map((s): Fila => ({ clave: s.sede_id, nombre: s.nombre ?? s.sede_id, detalle: s.municipio ? titulo(s.municipio) : undefined, valor: s.interacciones, otros: s.otros })) ?? [],
      lineas: mapa?.lineas.map((l): Fila => ({ clave: l.linea, nombre: `Línea ${l.linea}`, valor: l.llamadas, otros: l.otros })) ?? [],
      canal: r.por_canal.map((c): Fila => ({ clave: c.canal, nombre: c.canal === "voz" ? "Por voz" : "Por texto", valor: c.consultas, otros: c.otros })),
    };
  }, [datos]);

  return (
    <div className="mx-auto max-w-[1440px] px-3 pb-28 pt-6 sm:px-10">
      <header className="flex flex-col gap-5 px-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Eyebrow>Tablero de impacto · prototipo</Eyebrow>
          <h1 className="mt-3 max-w-3xl text-[clamp(2.2rem,5vw,4rem)] leading-[0.95] tracking-[-0.04em]">
            A qué <span className="serif-em">puertas</span> estamos llevando a la gente
          </h1>
          <p className="mt-3 max-w-2xl text-muted">
            Consultas atendidas por EntiApp, las entidades a las que se remitió cada caso, los temas y los municipios.
            Datos anónimos y agregados: ninguna cifra menor que {datos?.meta.k_minimo ?? 5} se publica.
          </p>
        </div>
        {/* Filtro de periodo: una sola fila, arriba de las gráficas. */}
        <div className="flex shrink-0 gap-1 self-start rounded-full bg-surface p-1 sm:self-end" role="group" aria-label="Periodo">
          {RANGOS.map((r) => (
            <button key={r.dias} type="button" onClick={() => setDias(r.dias)} aria-pressed={dias === r.dias}
              className={`min-h-11 rounded-full px-4 text-sm transition ${dias === r.dias ? "bg-night text-white" : "hover:bg-fog"}`}>
              {r.label}
            </button>
          ))}
        </div>
      </header>

      {error && (
        <div className="mt-6 flex flex-wrap items-center gap-3 rounded-[1.5rem] bg-cream p-5" role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => setIntento((n) => n + 1)} className="min-h-11 rounded-full bg-night px-4 text-sm text-white">Reintentar</button>
        </div>
      )}

      {!v && !error && <p className="mt-10 px-2 text-muted" aria-live="polite">Cargando métricas…</p>}

      {v && (
        <div className={`mt-6 grid gap-3 transition-opacity sm:gap-4 ${cargando ? "opacity-60" : ""}`} aria-busy={cargando}>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
            <Cifra valor={v.r.consultas} label="consultas" />
            <Cifra valor={v.r.con_ruta} label="con ruta a una entidad" nota={pct(v.r.con_ruta, v.r.consultas)} />
            <Cifra valor={v.r.proteccion_o_emergencia} label="protección o emergencia" tono="alerta" nota="orientadas a líneas de ayuda" />
            <Cifra valor={v.r.con_municipio} label="con municipio" nota={pct(v.r.con_municipio, v.r.consultas)} />
            <Cifra valor={v.mapa?.interacciones ?? "—"} label="toques en la app" nota="mapa, sedes, llamadas" />
          </div>

          <Panel titulo="Consultas por día">
            <Columnas puntos={v.serie} unidad="consultas" />
          </Panel>

          <div className="grid gap-3 sm:gap-4 lg:grid-cols-2">
            <Panel titulo="Entidades impactadas" nota="Primera puerta a la que se remitió la consulta">
              <Barras filas={v.entidades} unidad="consultas" />
            </Panel>
            <Panel titulo="Categorías" nota="Rama del derecho del caso">
              <Barras filas={v.materias} unidad="consultas" />
            </Panel>
            <Panel titulo="Casos más frecuentes" nota="Submateria de la taxonomía">
              <Barras filas={v.casos} unidad="consultas" />
            </Panel>
            <Panel titulo="Municipios" nota={<>Donde la persona dijo estar · sin ubicación: {texto(v.sinUbicacion)}</>}>
              <Barras filas={v.lugares} unidad="consultas" />
            </Panel>
            <Panel titulo="Lo que la gente toca en la app" nota="Después de recibir su ruta">
              <Barras filas={v.toques} unidad="toques" vacio="Aún no hay suficientes toques para publicarlos sin riesgo." />
            </Panel>
            <Panel titulo="Sedes más buscadas" nota="Sedes tocadas, con cómo llegar o llamadas">
              <Barras filas={v.sedes} unidad="toques" vacio="Aún no hay suficientes toques en sedes para publicarlos sin riesgo." />
            </Panel>
            <Panel titulo="Entidades siguientes" nota="Si la primera puerta no resuelve, a dónde sigue el caso">
              <Barras filas={v.siguientes} unidad="consultas" max={8} />
            </Panel>
            <Panel titulo="Canal y líneas" nota="Cómo escribió la persona y qué líneas llamó desde la app">
              <Barras filas={v.canal} unidad="consultas" />
              <Barras filas={v.lineas} unidad="llamadas" vacio="Aún no hay suficientes llamadas a líneas para publicarlas." />
            </Panel>
          </div>

          <p className="px-2 text-xs text-muted">
            Del {diaCorto(datos!.meta.desde)} al {diaCorto(datos!.meta.hasta)} · Cada consulta es un turno de conversación;
            una persona puede hacer varias. Las cifras menores que {datos!.meta.k_minimo} salen como «menos de {datos!.meta.k_minimo}» o se agrupan en «otros».
          </p>
        </div>
      )}
    </div>
  );
}
