# EntiApp · web (PWA)

App de "¿A qué puerta toco?", pensada primero para el celular: React 19 + TypeScript 7 + Vite 8 + Tailwind 4 + `vite-plugin-pwa`.

Publicada en **https://enti-app.vercel.app** (proyecto de Vercel `enti-app`; cada commit a `main` se publica solo).

## Correr

```bash
cp .env.example .env      # en Windows: copy .env.example .env
npm ci
npm run dev               # http://localhost:5173
```

| Variable | Valor | Efecto |
|---|---|---|
| `VITE_USE_MOCK` | sin definir | Datos de ejemplo, sin red (aparece el aviso "Maqueta"). Sirve para revisar el diseño. |
| `VITE_USE_MOCK` | `false` | Usa la API real. |
| `VITE_API_URL` | `http://localhost:8000` o `https://ciudadania-api.vercel.app` | Dirección de la API. |

Contra la API en la nube, sin tocar el `.env`:

```bash
VITE_USE_MOCK=false VITE_API_URL=https://ciudadania-api.vercel.app npx vite --port 5175
```

## Scripts

- `npm run dev` · servidor de desarrollo
- `npm run build` · revisa los tipos y arma el build de producción (incluye el service worker)
- `npm run preview` · sirve el build (para probar la PWA e instalarla)
- `npm run gen:api` · genera `src/api/schema.d.ts` desde el OpenAPI de la API

## Qué hay en la app

- **Inicio:** "Ir al chat", "Elegir mi tema" (modo guiado, sin escribir) y la tarjeta roja de **líneas de emergencia**: nacionales (123, 155, 141, 106, 122, 165) y de Bogotá, Medellín, Cali y Bucaramanga, con su fuente gov.co. No dependen de la API.
- **Chat:** relato por voz, texto o foto de un documento; confirmación del tema; aviso de peligro con botones para llamar; tarjetas de la ruta y preguntas de seguimiento en un solo hilo.
- **Tu situación** y **Tus puertas:** la ruta completa, la sede más cercana con "Cómo llegar" y "Llamar", lo que ha dicho la Corte y las fuentes oficiales.
- **Accesibilidad:** letra grande (se recuerda en el teléfono), uso completo por voz, botones grandes, nombres accesibles en los botones de ícono.
- **Responsive:** móvil primero; se adapta a tableta y computador. En computador, "Llamar" abre una ventana con "Copiar número".

## Estructura

- `src/screens/` · inicio (`HomeScreen`) y modo guiado (`GuidedScreen`)
- `src/chat/` · asistente, "Tu situación", "Tus puertas", hilo de preguntas (`useHilo`), tarjetas, intenciones sin IA, mapa, llamar
- `src/components/` · encabezado, barra inferior, líneas de emergencia, selector de municipio, ilustraciones
- `src/hooks/` · orientación por SSE (`useOrientation`), dictado y voz (`useSpeech`), preferencias (`usePrefs`)
- `src/api/` · cliente SSE (`POST /v1/chat/stream`, el que usa la app), cliente WebSocket (no se usa en el build) y tipos del contrato (`protocol.ts`, espejo de los modelos Pydantic)
- `src/data/` · líneas de emergencia y normas verificadas
- `src/lib/` · fuentes legibles (`fuentes.ts`: nunca se muestran rutas ni claves internas), teléfonos, preparación de la foto, navegación
- `src/mocks/` · datos de ejemplo, municipios y temas del modo guiado
- `src/index.css` · tokens de diseño en `@theme` (mandan en Tailwind 4); `tailwind.config.ts` es un espejo de referencia

Cómo usa el front cada campo de la API: [`docs/contrato-front.md`](../../docs/contrato-front.md).

## Privacidad

No se guarda el relato, la voz ni la foto. El dictado lo hace el navegador (Web Speech API, `es-CO`) y a la API solo llega el texto. La ubicación vive en memoria mientras la página está abierta. En el teléfono solo quedan la preferencia de letra grande y las casillas de "Qué llevar".
