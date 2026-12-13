import type { Foto } from "../api/protocol";

/** Límite de la API: 1,5 MB ya decodificada (contrato §4.4). Se deja margen. */
const MAX_BYTES = 1_400_000;
const LADO_MAX = 1600;

/** La foto pesa mucho aun comprimida, o el archivo no es una imagen que el navegador pueda abrir. */
export class FotoError extends Error {
  name = "FotoError";
}

/**
 * Prepara la foto de un documento para la API: la reduce (lado mayor ≤ 1600 px), la pasa a JPEG
 * y devuelve el base64 sin el prefijo `data:…;base64,`. Todo pasa en el teléfono.
 */
export async function prepararFoto(file: File): Promise<Foto> {
  let bmp: ImageBitmap;
  try {
    bmp = await createImageBitmap(file); // respeta la orientación de la cámara
  } catch {
    throw new FotoError("No pude abrir esa foto. Prueba con otra o tómala de nuevo.");
  }
  const escala = Math.min(1, LADO_MAX / Math.max(bmp.width, bmp.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bmp.width * escala);
  canvas.height = Math.round(bmp.height * escala);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new FotoError("No pude preparar la foto en este navegador.");
  ctx.fillStyle = "#fff"; // fondo blanco para PNG con transparencia
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(bmp, 0, 0, canvas.width, canvas.height);
  bmp.close();
  for (const calidad of [0.82, 0.68, 0.5]) {
    const blob = await new Promise<Blob | null>((ok) => canvas.toBlob(ok, "image/jpeg", calidad));
    if (blob && blob.size <= MAX_BYTES) {
      const dataUrl = await new Promise<string>((ok, mal) => {
        const r = new FileReader();
        r.onload = () => ok(r.result as string);
        r.onerror = () => mal(new FotoError("No pude leer la foto."));
        r.readAsDataURL(blob);
      });
      return { mime: "image/jpeg", base64: dataUrl.slice(dataUrl.indexOf(",") + 1) };
    }
  }
  throw new FotoError("La foto pesa mucho. Tómala más de cerca o con menos detalle.");
}
