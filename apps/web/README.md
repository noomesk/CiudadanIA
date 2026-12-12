# CiudadanIA · web (PWA)

Front móvil-first de "¿A qué puerta toco?": React + TypeScript + Vite + Tailwind v4 + `vite-plugin-pwa`.

## Correr

```bash
cp .env.example .env      # en Windows: copy .env.example .env
npm install
npm run dev               # http://localhost:5173
```

La API debe estar en `VITE_API_URL` (por defecto `http://localhost:8000`).

## Scripts

- `npm run dev` · servidor de desarrollo
- `npm run build` · build de producción (incluye el service worker)
- `npm run preview` · sirve el build (para probar la PWA e instalarla)
- `npm run gen:api` · genera `src/api/schema.d.ts` desde el OpenAPI de FastAPI (la API debe estar corriendo)

## Estructura

- `src/api/protocol.ts` · tipos del protocolo (espejo de los modelos Pydantic; ver `docs/ws-protocol.md`)
- `src/api/sse.ts` · cliente SSE (`POST /v1/chat/stream`), el que usa la pantalla por defecto
- `src/api/ws.ts` · cliente WebSocket (`/v1/ws`) para texto y voz
- `src/index.css` · tokens de diseño en `@theme` (mandan en Tailwind v4); `tailwind.config.ts` es un espejo de referencia
- Voz: dictado con la Web Speech API del navegador (`es-CO`), gratis y sin claves
