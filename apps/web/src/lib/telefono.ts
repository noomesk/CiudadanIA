/**
 * Teléfonos de Colombia según el plan de numeración vigente (Resolución CRC 5826 de 2019, desde el
 * 1 de septiembre de 2021): los fijos se marcan con 10 dígitos, 60 + indicativo de la región +
 * 7 dígitos (Bogotá 601 ...), y los celulares con 10 dígitos que empiezan por 3.
 * Los directorios traen formatos viejos ("(574)5116517", "5714837000", "8943512") y extensiones;
 * aquí se lleva todo al formato actual. Solo cambia el formato, nunca el número.
 */

import type { TelefonoApi } from "../api/protocol";

/** Indicativo de cada departamento (código DANE de 2 dígitos) en el plan vigente. */
const INDICATIVO_POR_DEPTO: Record<string, string> = {
  "11": "601", "25": "601", // Bogotá D.C. y Cundinamarca
  "19": "602", "52": "602", "76": "602", // Cauca, Nariño, Valle del Cauca
  "05": "604", "23": "604", "27": "604", // Antioquia, Córdoba, Chocó
  "08": "605", "13": "605", "20": "605", "44": "605", "47": "605", "70": "605", // Caribe
  "17": "606", "63": "606", "66": "606", // Caldas, Quindío, Risaralda
  "54": "607", "68": "607", "81": "607", // Norte de Santander, Santander, Arauca
  "15": "608", "18": "608", "41": "608", "50": "608", "73": "608", "85": "608", "86": "608",
  "88": "608", "91": "608", "94": "608", "95": "608", "97": "608", "99": "608", // Boyacá, Huila, Meta, Tolima, Orinoquía, Amazonía y San Andrés (antes indicativo 8)
};

export const REGION_POR_INDICATIVO: Record<string, string> = {
  "601": "Bogotá y Cundinamarca",
  "602": "Valle del Cauca, Cauca y Nariño",
  "604": "Antioquia, Córdoba y Chocó",
  "605": "Costa Caribe",
  "606": "Eje Cafetero",
  "607": "Santanderes y Arauca",
  "608": "Boyacá, Huila, Meta, Tolima, Orinoquía, Amazonía y San Andrés",
};

export type Telefono = {
  /** Para leer: "601 483 7000", "300 123 4567", "01 8000 91 0383", "155". */
  display: string;
  /** Para el enlace tel:. */
  tel: string;
  tipo: "fijo" | "celular" | "gratuita" | "corta" | "sin_indicativo";
  indicativo?: string;
  ext?: string;
  /** Enlace listo del backend (`tel:+57…,ext`); si no viene, se arma con `tel`. */
  href?: string;
};

/**
 * Número que ya normalizó el backend (contrato 1.4.0, §7.4.1). Es la fuente preferida: el backend
 * no ofrece para marcar lo que no puede interpretar con seguridad.
 */
export function fromApi(t: TelefonoApi): Telefono {
  const tipo = t.tipo === "linea_gratuita" ? "gratuita" : t.tipo === "corto" ? "corta" : t.tipo;
  const m = t.marcar.match(/^\+57(60\d)(\d{7})$/);
  return {
    display: t.texto.replace(/\s*ext\.?\s*\d+$/i, ""),
    tel: t.marcar,
    tipo,
    indicativo: m?.[1],
    ext: t.ext || undefined,
    href: t.tel_url,
  };
}

export function indicativoDe(codigoDane?: string | null): string | undefined {
  return codigoDane ? INDICATIVO_POR_DEPTO[codigoDane.slice(0, 2)] : undefined;
}

const group = (d: string, sizes: number[]) => {
  const out: string[] = [];
  let i = 0;
  for (const n of sizes) { out.push(d.slice(i, i + n)); i += n; }
  if (i < d.length) out.push(d.slice(i));
  return out.filter(Boolean).join(" ");
};

const fijo = (ind: string, siete: string, ext?: string): Telefono => ({
  display: `${ind} ${group(siete, [3, 4])}`, tel: `+57${ind}${siete}`, tipo: "fijo", indicativo: ind, ext,
});

/**
 * Primer número marcable del texto del directorio, en formato actual.
 * `codigoDane` (del municipio de la sede o de la persona) da el indicativo a los números de 7 dígitos.
 */
export function parseTelefono(raw: string, codigoDane?: string | null): Telefono | null {
  if (!raw || !/\d/.test(raw)) return null;
  const extMatch = raw.match(/ext\.?\s*(\d+)/i);
  const ext = extMatch?.[1];
  // Primer número: antes de la extensión, de "opción" y de otros números separados por , ; / o " - ".
  let seg = raw.split(/ext|opc|conmutador/i)[0].split(/[,;/]|\s+-\s+|\by\b/)[0];
  let d = seg.replace(/\D/g, "");
  // "6042660053-2664540": varios números pegados con guion.
  if (d.length > 10 && seg.includes("-") && !/^0?1800/.test(d)) { seg = seg.split("-")[0]; d = seg.replace(/\D/g, ""); }

  if (/^0?1800/.test(d)) {
    const n = d.startsWith("0") ? d : `0${d}`;
    return { display: group(n, [2, 4, 2, 4]), tel: n, tipo: "gratuita", ext };
  }
  if (d.length >= 3 && d.length <= 4) return { display: d, tel: d, tipo: "corta" };
  if (d.length === 12 && d.startsWith("57")) d = d.slice(2); // +57 delante
  if (d.length === 10 && d.startsWith("60")) return fijo(d.slice(0, 3), d.slice(3), ext);
  if (d.length === 10 && d.startsWith("3")) {
    return { display: group(d, [3, 3, 4]), tel: `+57${d}`, tipo: "celular", ext };
  }
  // Formato viejo con el 57 del país: "5714837000" o "(574)5116517" → 60 + indicativo viejo.
  if (d.length === 10 && d.startsWith("57") && /[1-8]/.test(d[2])) return fijo(`60${d[2]}`, d.slice(3), ext);
  // Formato viejo con indicativo de un dígito: "(1) 4837000".
  if (d.length === 8 && /[1-8]/.test(d[0])) return fijo(`60${d[0]}`, d.slice(1), ext);
  if (d.length === 7) {
    const ind = indicativoDe(codigoDane);
    if (ind) return fijo(ind, d, ext);
    return { display: group(d, [3, 4]), tel: d, tipo: "sin_indicativo", ext };
  }
  return null;
}
