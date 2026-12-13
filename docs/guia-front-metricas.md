# Guía para el front: eventos de métricas (contrato 1.12.0)

El backend ya cuenta solo lo que pasa en el chat: materia, ruta, municipio, canal, protección. Lo que **solo el front ve** son los toques de la persona: abrir el mapa, tocar una sede, pedir cómo llegar, abrir "Tus puertas" o tocar una línea para llamar. Con eso las entidades saben a qué sede se dirige la gente. Esta guía dice qué mandar y cuándo.

## 1. El endpoint

`POST {VITE_API_URL}/v1/metricas/eventos` con `Content-Type: application/json`. Responde `202 {"registrado": true}`.

| Campo | Obligatorio | Qué poner |
|---|---|---|
| `tipo` | sí | `clic_mapa`, `clic_sede`, `como_llegar`, `abrir_puertas`, `llamar_linea` o `llamar_sede` |
| `sede_id` | en `clic_sede`, `como_llegar` y `llamar_sede` (o `entidad`) | `card.sede.id` (campo nuevo de `Office` en 1.12.0). Si viene vacío, mande `entidad` |
| `entidad` | no | Código de la puerta: `card.sede.tipo` o `door.codigo` (`COM`, `CC`, `FIS`…) |
| `codigo_dane` | no | El municipio que eligió la persona (el mismo que manda al chat). Con `sede_id` no hace falta: se toma el de la sede |
| `linea` | solo en `llamar_linea` | El número corto de la línea: `"155"`, `"123"`, `"141"`, `"106"` |
| `sesion` | no | Un id anónimo **de la visita**, no el `session_token` (ver abajo) |

Reglas:

- **Nada más.** Un campo que no esté en la tabla da 422. Nunca mande texto de la persona, coordenadas, el `session_token` ni teléfonos completos (para una sede use `llamar_sede` con `sede_id`, no el número).
- **No bloquee la interfaz.** El evento es de mejor esfuerzo: dispare y olvide; si falla, no reintente ni muestre nada.
- **Límite:** 60 eventos por minuto por IP (429). Un evento por toque es más que suficiente; no mande eventos en bucles, al hacer scroll ni al montar componentes.
- **Origen:** sale del mismo dominio del front (está en `ALLOWED_ORIGINS`). Desde otro dominio responde 403.
- Si las métricas están apagadas en el servidor (`METRICAS_PUBLICAS=false`) responde 404: ignórelo.

## 2. Cuándo mandar cada uno

| Momento en la app | Evento |
|---|---|
| La persona abre el mapa (botón "Ver mapa", "Cómo llegar" que abre Google Maps, o el comando de voz "abre el mapa" en `chat/mapa.ts` → `abrirMapa`) | `clic_mapa` con `entidad` de la sede y `sede_id` si lo hay. Si el mapa se abrió para pedir la ruta a una sede concreta, use `como_llegar` en su lugar |
| Toca una sede (la tarjeta de la sede, su nombre o su dirección) | `clic_sede` con `sede_id` |
| Toca un botón de `como_llegar` (carro, transporte público, a pie, Waze) | `como_llegar` con `sede_id` |
| Abre la pantalla "Tus puertas" (`PuertasScreen`) | `abrir_puertas` (una vez por apertura), con `codigo_dane` si se conoce |
| Toca una línea de emergencia o de orientación (`LineasEmergencia`, `llamar.tsx` con una línea corta) | `llamar_linea` con `linea` |
| Toca "Llamar" en el teléfono de una sede | `llamar_sede` con `sede_id` (o `entidad`) |

No hace falta reportar los turnos del chat: el backend ya los registra.

## 3. Código para copiar y pegar

`apps/web/src/api/metricas.ts`:

```ts
// Eventos de métricas ciudadanas (POST /v1/metricas/eventos). De mejor esfuerzo: nunca bloquea ni muestra errores.
import { API_URL as API, type RouteCard } from "./protocol";

export type TipoEvento =
  | "clic_mapa" | "clic_sede" | "como_llegar" | "abrir_puertas" | "llamar_linea" | "llamar_sede";

export type Evento = {
  tipo: TipoEvento;
  entidad?: string;     // código de la puerta: COM, CC, FIS…
  sede_id?: string;     // card.sede.id (vacío = no mandarlo)
  codigo_dane?: string; // 5 dígitos
  linea?: string;       // solo llamar_linea: "155", "123"…
};

/** Id anónimo de la visita: aleatorio, en sessionStorage. NO es el session_token del chat. */
function idVisita(): string | undefined {
  try {
    let id = sessionStorage.getItem("metricas_visita");
    if (!id) {
      id = crypto.randomUUID();
      sessionStorage.setItem("metricas_visita", id);
    }
    return id;
  } catch {
    return undefined; // modo privado o sin crypto: se manda sin id
  }
}

export function reportar(ev: Evento): void {
  const body: Record<string, string> = { tipo: ev.tipo };
  if (ev.entidad) body.entidad = ev.entidad;
  if (ev.sede_id) body.sede_id = ev.sede_id;
  if (ev.codigo_dane && /^\d{5}$/.test(ev.codigo_dane)) body.codigo_dane = ev.codigo_dane;
  if (ev.linea && /^\d{3}$/.test(ev.linea)) body.linea = ev.linea;
  const sesion = idVisita();
  if (sesion) body.sesion = sesion;
  // keepalive: el evento sale aunque la persona se vaya a Google Maps o al marcador.
  // No use navigator.sendBeacon con JSON: entre dominios distintos el navegador lo bloquea (CORS).
  fetch(`${API}/v1/metricas/eventos`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    keepalive: true,
  }).catch(() => {});
}

/** Atajos para la sede de la tarjeta. */
export const desdeSede = (card: RouteCard): Pick<Evento, "sede_id" | "entidad"> => ({
  sede_id: card.sede?.id || undefined,
  entidad: card.sede?.tipo || card.primera_puerta?.[0]?.codigo,
});
```

Ejemplos de uso:

```ts
import { reportar, desdeSede } from "../api/metricas";

// chat/mapa.ts, dentro de abrirMapa(card), justo antes de window.open(...)
reportar({ tipo: "como_llegar", ...desdeSede(card) });

// Al tocar la tarjeta de la sede
<button onClick={() => reportar({ tipo: "clic_sede", ...desdeSede(card) })}>…</button>

// Botones de ComoLlegar (carro, transporte, a pie, Waze)
<a href={card.sede.como_llegar.transporte_publico} onClick={() => reportar({ tipo: "como_llegar", ...desdeSede(card) })}>…</a>

// PuertasScreen: una vez al abrir la pantalla
useEffect(() => { reportar({ tipo: "abrir_puertas", codigo_dane: ubicacion?.codigo_dane }); }, []);

// components/LineasEmergencia.tsx: al tocar una línea
onClick={() => reportar({ tipo: "llamar_linea", linea: l.numero })}

// chat/llamar.tsx: al tocar "Llamar" en el teléfono de una sede
reportar({ tipo: "llamar_sede", ...desdeSede(card) });
```

En `apps/web/src/api/protocol.ts` agregue al tipo `Sede` el campo `id?: string; // desde 1.12.0: Office.id` (o regenere los tipos con `npm run gen:api`). Con una API anterior a 1.12.0 `id` no llega y `desdeSede` manda solo `entidad`.

## 4. Probarlo

```bash
curl -i -X POST "$API/v1/metricas/eventos" -H "Content-Type: application/json" \
  -H "Origin: http://localhost:5173" -d '{"tipo":"clic_sede","sede_id":"LA788"}'
# HTTP/1.1 202  {"registrado":true}

curl -s -X POST "$API/v1/metricas/eventos" -H "Content-Type: application/json" -d '{"tipo":"llamar_linea","linea":"155"}'
# {"registrado":true}

curl -s -X POST "$API/v1/metricas/eventos" -H "Content-Type: application/json" -d '{"tipo":"clic_mapa","lat":4.6}'
# 422: lat no es un campo permitido

curl -s "$API/v1/publico/metricas/mapa"
# por_sede, por_entidad, lineas… (conteos menores que 5 salen como "<5" o en "otros")
```

Las métricas públicas las puede leer cualquiera (ver `docs/metricas-ciudadanas.md`); el front no necesita leerlas.
