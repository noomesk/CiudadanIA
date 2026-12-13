/**
 * La API manda la procedencia de los datos con rutas de archivos internos (sirven para auditar, no para la persona):
 *   sede.fuente:        "data/geo/salida/matriz_puntos (id LA19088, LegalApp (MinJusticia))"
 *                       "data/json/directorio_puertas.json (Directorio de correos de la Rama Judicial (vía Croma), 7-dic-2026)"
 *   estado_validacion:  "verificada (taxonomia.json)", "verificado_auto (registro oficial SUIT)", "guia_respuesta.md"…
 * Aquí se traducen a lenguaje claro. Si no se puede, se oculta (nunca se muestra una ruta de archivo).
 */

/** ¿Parece un nombre interno? (ruta, archivo, clave con guiones bajos). */
const INTERNO = /(^|[\s(])data\/|\.(json|csv|md|ya?ml)\b|^[a-z0-9]+(_[a-z0-9]+)+$/i;

/** De dónde sale el dato de la sede, para la persona: "LegalApp (MinJusticia)". Null si solo hay datos internos. */
export function fuenteSede(fuente?: string | null): string | null {
  let s = (fuente ?? "").trim();
  // "data/… (lo de adentro)": se queda lo de adentro de los paréntesis externos (solo si lo de afuera es una ruta).
  const m = s.match(/^(?=[\w.#-]*[/.])([\w./#-]+)\s*\(([\s\S]*)\)\s*$/);
  const ruta = m?.[1] ?? "";
  if (m) s = m[2].trim();
  s = s.replace(/^id\s+[^,]+,?\s*/i, "").trim(); // "id LA19088, LegalApp…" -> "LegalApp…"
  s = s.replace(/^modificad[oa]\s+/i, "actualizado "); // "modificado 26/12/2020" (legalapp_instituciones)
  if (INTERNO.test(s)) s = "";
  // El archivo dice de dónde sale aunque lo de adentro no lo diga: "data/json/legalapp_instituciones (id 7437, …)".
  if (/legalapp/i.test(ruta) && !/legalapp/i.test(s)) s = s ? `LegalApp (MinJusticia), ${s}` : "LegalApp (MinJusticia)";
  return s || null;
}

/** Qué tanto está revisada la ruta, en lenguaje claro. Null si no hay nada que decir. */
export function validacionLegible(estado?: string | null): string | null {
  const e = (estado ?? "").trim().toLowerCase();
  if (!e) return null;
  if (e.startsWith("verificado_auto")) return "Ruta armada con fuentes oficiales";
  if (e.startsWith("verificada")) return "Ruta revisada por el equipo de Derecho";
  if (e.startsWith("nueva") || e.startsWith("propuesta")) return "Ruta pendiente de revisión jurídica";
  if (e.includes("guia_respuesta")) return "Líneas de atención definidas por el equipo de Derecho";
  if (e.includes("asesoria_gratuita") || e.includes("alcance")) return "Orientación definida por el equipo de Derecho";
  return null; // un valor nuevo que no conocemos: mejor no mostrar nada que mostrar un nombre interno
}
