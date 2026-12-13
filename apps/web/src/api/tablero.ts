// Métricas ciudadanas públicas (GET /v1/publico/metricas/*, contrato 1.12.0) para el tablero de impacto.
// Son agregados anónimos: un conteo menor que k (5; 10 en protección) llega como texto "<5" o junto en "otros".
import { API_URL } from "./protocol";

export type Conteo = number | string;

export type Meta = { desde: string; hasta: string; k_minimo: number; generado: string; fuente: string; nota?: string };
type Resp<T> = { meta: Meta; datos: T };

export type Resumen = {
  consultas: Conteo; con_ruta: Conteo; con_pregunta_de_aclaracion: Conteo; proteccion_o_emergencia: Conteo;
  con_croma: Conteo; con_municipio: Conteo;
  por_canal: { canal: string; consultas: Conteo; otros?: boolean }[];
};
export type Serie = { periodo: string; puntos: { inicio: string; consultas: Conteo }[] };
export type FilaEntidad = { entidad: string; nombre: string; consultas: Conteo; otros?: boolean };
export type Entidades = { primera: FilaEntidad[]; siguientes: FilaEntidad[] };
export type Materias = {
  materias: { materia: string; nombre: string; consultas: Conteo; otros?: boolean }[];
  submaterias: { submateria: string; nombre: string; materia?: string; consultas: Conteo; otros?: boolean }[];
};
export type Municipios = {
  lugares: { codigo_dane: string; municipio?: string; departamento?: string; consultas: Conteo; otros?: boolean }[];
  sin_ubicacion: Conteo;
};
export type Mapa = {
  interacciones: Conteo;
  por_tipo: { tipo: string; interacciones: Conteo; otros?: boolean }[];
  por_entidad: { entidad: string; nombre: string; interacciones: Conteo; otros?: boolean }[];
  por_sede: { sede_id: string; nombre?: string; entidad?: string; municipio?: string; interacciones: Conteo; otros?: boolean }[];
  lineas: { linea: string; llamadas: Conteo; otros?: boolean }[];
  por_periodo: { inicio: string; interacciones: Conteo }[];
};

export type Tablero = {
  meta: Meta; resumen: Resumen; series: Serie; entidades: Entidades; materias: Materias; municipios: Municipios;
  mapa: Mapa | null;
};

async function get<T>(ruta: string, q: string, signal: AbortSignal): Promise<Resp<T>> {
  const r = await fetch(`${API_URL}/v1/publico/metricas/${ruta}?${q}`, { signal });
  if (!r.ok) throw new Error(r.status === 503 ? "El almacén de métricas está despertando. Intenta en unos segundos."
    : r.status === 429 ? "Demasiadas consultas seguidas. Espera un minuto." : `Error ${r.status}`);
  return r.json() as Promise<Resp<T>>;
}

/** Las 6 consultas del tablero en paralelo. Los toques (mapa) son opcionales: si fallan, el resto se muestra. */
export async function cargarTablero(desde: string, hasta: string, signal: AbortSignal): Promise<Tablero> {
  const q = new URLSearchParams({ desde, hasta }).toString();
  const [resumen, series, entidades, materias, municipios, mapa] = await Promise.all([
    get<Resumen>("resumen", q, signal), get<Serie>("series", q, signal), get<Entidades>("entidades", q, signal),
    get<Materias>("materias", q, signal), get<Municipios>("municipios", q, signal),
    get<Mapa>("mapa", q, signal).catch(() => null),
  ]);
  return { meta: resumen.meta, resumen: resumen.datos, series: series.datos, entidades: entidades.datos,
    materias: materias.datos, municipios: municipios.datos, mapa: mapa?.datos ?? null };
}

/** Un conteo como número para la barra (un "<5" no tiene largo) y como texto para leer. */
export const num = (c: Conteo | undefined): number => (typeof c === "number" ? c : 0);
export const texto = (c: Conteo | undefined): string =>
  typeof c === "number" ? c.toLocaleString("es-CO") : c ? `menos de ${c.replace("<", "")}` : "—";
