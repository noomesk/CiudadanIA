# Una consulta, paso a paso (backend)

Qué pasa en `apps/api` desde que la persona cuenta su problema hasta que recibe la respuesta.
El mismo flujo corre por WebSocket (`/v1/ws`) y por SSE (`POST /v1/chat/stream`); cambia solo el transporte.

```mermaid
sequenceDiagram
    autonumber
    actor P as Persona
    participant W as Front (apps/web)
    participant A as API FastAPI
    participant R as Redis (Upstash)
    participant L as Claude Haiku
    participant G as Postgres + Voyage
    participant J as Jev
    participant C as Croma (SUIT)
    participant S as Claude Sonnet
    participant K as ClickHouse

    P->>W: Cuenta su problema (texto, voz o foto de un documento)
    W->>A: start_session
    A->>R: Crea la sesión anónima (2 h, sin relato)
    A-->>W: session
    W->>A: text {text, foto?, answers?}
    A->>R: Límite por sesión y por IP (con hash)
    A-->>W: status "recibido" (menos de 300 ms)

    opt Trae foto (máx. 1,5 MB)
        A-->>W: status "leyendo_foto"
        A->>L: Imagen: ¿qué documento es? (sin datos personales)
        L-->>A: tipo, entidad emisora, asunto, ¿menciona plazo?
        Note over A: La imagen se descarta aquí. No se guarda en ningún lado.
    end

    A->>A: Triage de riesgo (reglas, sin IA)
    alt Hay riesgo (violencia, amenaza, menor en peligro)
        A-->>W: route_card con líneas de emergencia
        A-->>W: done
    else Sin riesgo
        A->>L: Extracción: tema, hechos sin nombres, búsqueda
        L-->>A: submateria + hechos
        A-->>W: status "buscando"
        A->>G: Búsqueda híbrida en la taxonomía y LegalApp
        A->>J: ¿El tema encaja? ¿Qué guías sirven? (solo hechos)
        J-->>A: Probabilidades por pregunta
        opt El tema no encaja o está fuera de la taxonomía
            A->>G: ¿Ya hay una entrada verificada parecida?
            alt No la hay
                A->>C: Trámites oficiales (SUIT)
                C-->>A: Fichas de trámites
                A->>J: ¿Cuál le sirve? (umbral 0,70)
                A--)G: Guarda la ficha que pasó la verificación (en segundo plano)
            end
            A-->>W: status "consultando_fuentes" (uno distinto cada 6 s)
        end
        A->>A: Reglas de Derecho (YAML): puerta, requisito previo, norma
        alt Falta un dato que cambia la puerta
            A-->>W: clarifying_question (máx. 3)
            A-->>W: done (el turno termina, sin tarjeta)
            W->>A: nuevo turno: el mismo relato con answers
        end
        A->>A: Sede más cercana (directorio y matriz de puntos)
        A-->>W: route_card (puertas y normas salen de los datos, nunca del modelo)
        A-->>W: status "redactando"
        A->>S: Redacta en lenguaje sencillo con la tarjeta
        loop Cada frase
            S-->>A: texto
            A->>A: Valida normas, teléfonos y frases prohibidas
            A-->>W: token
        end
        A--)K: Evento anónimo (lista blanca de campos), en segundo plano
        A-->>W: done
    end
```

## Reglas que sostienen el diagrama

- **La puerta no la decide la IA.** Claude elige el tema y redacta; la autoridad, el requisito previo y las normas salen de `data/json/taxonomia.json` y de las reglas en `apps/api/app/rules/*.yaml`. Una frase con una norma o un teléfono que no está en la tarjeta no se muestra.
- **Jev solo puede bajar la confianza.** Nunca cambia la puerta. Sin Jev no se muestran guías ni trámites sin confirmar.
- **Ciclo de refinamiento.** Si la taxonomía no cubre el caso, se busca primero en `casos_verificados`; si no hay, se consulta SUIT. Solo se guarda una ficha de un trámite nacional, publicado, con enlace `gov.co` y que Jev confirmó. Se guarda la ficha pública y su vector, nunca el relato.
- **La base de casos crece (spec 05).** Si ningún caso guardado respondió, después de responder y en segundo plano se consulta Croma en paralelo (normas de SIDN, páginas oficiales, SUIT y Corte Constitucional, 12 s cada una, caché de 24 h). Haiku arma un caso con la estructura de la base y el código lo verifica: cada autoridad aparece con su nombre en una página oficial de la evidencia, cada norma está en SIDN y no está derogada, la rama es de la taxonomía. Lo que no se comprueba se descarta. Se guarda como `caso:` en `casos_verificados` (`verificado_auto`); si ya hay uno con similitud de 0,92 o más, sube su versión. Cada intento queda en `enriquecimientos`. La siguiente persona con ese problema lo recibe desde la base, con la tarjeta en unos 5 s. La tarjeta muestra solo lo comprobado (autoridades, para qué sirven, normas); el criterio de remisión y los requisitos que redactó el modelo quedan para la curaduría.
- **Datos personales.** A Jev y Croma solo van hechos sin nombres. La foto y el relato no se guardan. ClickHouse recibe un evento con campos permitidos (sin texto libre). La sesión se borra con `delete_session` (WS) o `POST /v1/session/delete`.
- **Tiempos.** Primer aviso en menos de 300 ms. Las fuentes externas tienen 30 s; si no responden, se usa lo más cercano con los datos locales (`tipo: "mas_cercano"`). La redacción se corta para no pasar de 55 s por turno.

## Medido el 12 de diciembre de 2026

| Prueba | Resultado |
|---|---|
| Pruebas automáticas (`uv run pytest`) | 99 pasan |
| 86 casos del equipo, primera puerta | 91,9 % (aceptable 100 %) |
| 120 casos de Derecho, primera puerta | 95,8 % (tema exacto 87,5 %) |
| Primer aviso al front | 0,3 s |
| Tarjeta | 3,6 a 7,5 s |
| Respuesta completa | 12 a 15 s |

Los casos del equipo sirvieron para ajustar las reglas, así que esas cifras no miden casos nuevos.

## Frente a los specs (`.kiro/specs`)

**Cumple:** protocolo único por WS y SSE con mensajes `status`; sesiones en Redis con 2 h de vida; límite por sesión y por IP; Claude Haiku para extraer y leer fotos, Sonnet para redactar; búsqueda híbrida con Voyage y pgvector; contraste con Jev en bandas 0,80 y 0,50; trámites oficiales con Croma y lista de dominios oficiales; ciclo de refinamiento con `casos_verificados`; tarjeta con `tipo`; validador por frase con frases prohibidas; plazos solo como regla general; borrado de la sesión; eventos anónimos en ClickHouse.

**Diferencias acordadas:** el backend es Python con FastAPI (los specs asumían Node); Postgres en ClickHouse Managed en lugar de Supabase; se mantuvo el protocolo del repositorio y solo se agregaron mensajes.

**Choques con la guía de Derecho, para decidir en equipo:** `data/guia_respuesta.md` pide las líneas de emergencia primero y remitir a una persona en ciertos casos; los specs piden una línea discreta al final y nunca remitir. Hoy manda la guía de Derecho.

**Pendiente:** interrupciones (`aside`/`retomando`), reconexión con `seq`, guardar el hilo en Redis y una copia sin datos en Postgres por 7 días, la tabla `parametros_interaccion`, curaduría automática, borrador de correo y vCard, observatorio, jurisprudencia de altas cortes, y la respuesta amable fuera de alcance que pide el spec. Las reglas tienen `validated: false` hasta que las revise un abogado.
