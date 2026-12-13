/**
 * Líneas de emergencia y de ayuda que se muestran en el bloque rojo del inicio.
 * Solo números publicados en sitios oficiales (gov.co); revisados el 13-dic-2026.
 * Las nacionales coinciden con data/guia_respuesta.md ("Líneas que se muestran primero"), más la 122 (Fiscalía).
 * TODO: validar con el equipo de Derecho y revisar cada tanto: las líneas locales cambian.
 */

export type Linea = {
  numero: string;
  /** Para qué es, en pocas palabras. */
  para: string;
  /** "whatsapp": se abre el chat (wa.me) en vez de marcar. */
  canal?: "whatsapp";
};

export type Ciudad = { ciudad: string; lineas: Linea[] };

/** Gratuitas, desde celular o fijo, en todo el país. */
export const LINEAS_NACIONALES: Linea[] = [
  // NUSE: número único de seguridad y emergencias (también es el de cada ciudad).
  { numero: "123", para: "Emergencias: policía, bomberos y ambulancia" },
  { numero: "155", para: "Violencia contra la mujer" },
  // https://literalmente.saludcapital.gov.co/salud-mental/que-tipo-de-ayuda-necesitas/lineas-de-atencion/
  { numero: "141", para: "Niños, niñas y adolescentes en riesgo (ICBF)" },
  // Minsalud: nacional, salvo donde hay 106 local (Bogotá, Medellín), que se marca igual.
  // https://minsalud.gov.co/salud/publica/salud-mental/Paginas/linea-106.aspx
  { numero: "106", para: "Salud mental y apoyo emocional" },
  // https://www.bucaramanga.gov.co/noticias/asi-puede-reportar-casos-de-violencia-contra-la-mujer-en-bucaramanga/
  { numero: "122", para: "Denunciar un delito (Fiscalía)" },
  { numero: "165", para: "Secuestro y extorsión (GAULA)" },
];

/** Líneas propias de las ciudades principales (además del 123). */
export const LINEAS_CIUDADES: Ciudad[] = [
  {
    // https://literalmente.saludcapital.gov.co/salud-mental/que-tipo-de-ayuda-necesitas/lineas-de-atencion/
    ciudad: "Bogotá",
    lineas: [
      { numero: "01 8000 112 137", para: "Línea Púrpura: mujeres" },
      { numero: "300 755 1846", para: "Línea Púrpura", canal: "whatsapp" },
      { numero: "300 754 8933", para: "Línea 106: salud mental", canal: "whatsapp" },
    ],
  },
  {
    // https://www.medellin.gov.co/es/secretaria-de-salud/linea-amiga/
    ciudad: "Medellín",
    lineas: [{ numero: "604 444 4448", para: "Línea Amiga: salud mental" }],
  },
  {
    // https://www.cali.gov.co/boletines/publicaciones/188346/alcaldia-de-cali-lanza-linea-facil-247-para-mujeres-victimas-de-violencias-basadas-en-genero/
    ciudad: "Cali",
    lineas: [{ numero: "311 612 0000", para: "Línea Fácil 24/7: mujeres" }],
  },
  {
    // https://www.bucaramanga.gov.co/noticias/asi-puede-reportar-casos-de-violencia-contra-la-mujer-en-bucaramanga/
    ciudad: "Bucaramanga",
    lineas: [{ numero: "312 674 0066", para: "Apoyo psicológico", canal: "whatsapp" }],
  },
];

/** Ciudades grandes sin una línea local confirmada en su sitio oficial: ahí se marca el 123. */
export const CIUDADES_SOLO_123 = ["Barranquilla", "Cartagena"];
