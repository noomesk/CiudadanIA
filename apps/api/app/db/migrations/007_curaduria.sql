-- Curaduría automática (spec 06): hallazgos del revisor y set de regresión de prompts. Sin datos personales:
-- el detalle lo escribe el revisor sin copiar el relato y además pasa por anonymize.scrub.
create table if not exists curaduria_hallazgos (
    id             bigserial primary key,
    creado         timestamptz not null default now(),
    sesion         text not null check (sesion ~ '^[0-9a-f]{16}$'),
    submateria_id  text not null default '' check (length(submateria_id) <= 40),
    tipo_respuesta text not null default '' check (length(tipo_respuesta) <= 30),
    caso_id        text,
    origen         text not null check (origen in ('codigo', 'revisor')),
    tipo           text not null check (length(tipo) <= 30),
    severidad      text not null check (severidad in ('alta', 'media', 'baja')),
    detalle        text not null check (length(detalle) <= 300),
    accion         text not null default 'registrado'
                   check (accion in ('registrado', 'retirado', 'retirado_y_reenriquecido', 'revisar_fuente', 'regresion'))
);
create index if not exists curaduria_hallazgos_creado_idx on curaduria_hallazgos (creado desc);

-- Casos para volver a correr con el harness (spec 09) cuando cambie un prompt. Texto redactado que, como
-- turnos, se borra a los 7 días (decisión del 13-dic): el harness debe copiarlos antes a su set anonimizado.
create table if not exists regresion_prompts (
    id             bigserial primary key,
    creado         timestamptz not null default now(),
    submateria_id  text not null default '',
    tipo           text not null,
    detalle        text not null check (length(detalle) <= 300),
    pregunta       text not null check (length(pregunta) <= 4000),
    respuesta      text not null check (length(respuesta) <= 8000)
);
