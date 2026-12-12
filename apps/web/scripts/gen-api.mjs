// Genera los tipos TypeScript desde el OpenAPI de FastAPI.
// Uso: npm run gen:api   (la API debe estar corriendo)
import { execFileSync } from "node:child_process";
import { readFileSync, existsSync } from "node:fs";

let base = process.env.VITE_API_URL;
if (!base && existsSync(".env")) {
  const m = readFileSync(".env", "utf8").match(/^VITE_API_URL=(.*)$/m);
  if (m) base = m[1].trim();
}
base = (base || "http://localhost:8000").replace(/\/$/, "");
const url = `${base}/openapi.json`;
console.log(`Generando tipos desde ${url}`);
execFileSync("npx", ["openapi-typescript", url, "-o", "src/api/schema.d.ts"], {
  stdio: "inherit",
  shell: process.platform === "win32",
});
