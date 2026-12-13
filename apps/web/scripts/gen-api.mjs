// Genera src/api/schema.d.ts desde el contrato de la API (contracts/openapi.json en la raíz del repo).
// Uso: npm run gen:api              (desde el archivo del contrato, sin API corriendo)
//      npm run gen:api -- --live    (desde la API en VITE_API_URL, para probar cambios sin exportar)
//
// openapi-typescript necesita la API de JavaScript de TypeScript 5; TypeScript 7 ya no la trae.
// Por eso corre con npx en una carpeta temporal, sin tocar las dependencias del proyecto.
import { execSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";

let source = resolve("../../contracts/openapi.json");
if (process.argv.includes("--live")) {
  let base = process.env.VITE_API_URL;
  if (!base && existsSync(".env")) base = readFileSync(".env", "utf8").match(/^VITE_API_URL=(.*)$/m)?.[1]?.trim();
  source = `${(base || "http://localhost:8000").replace(/\/$/, "")}/openapi.json`;
}
const out = resolve("src/api/schema.d.ts");
console.log(`Generando tipos desde ${source}`);
const q = (s) => `"${s}"`;
execSync(
  ["npx --yes -p openapi-typescript@7.13.0 -p typescript@5.9.3 openapi-typescript",
   q(source), "-o", q(out), "--default-non-nullable false"].join(" "),
  { stdio: "inherit", cwd: tmpdir() },
);
