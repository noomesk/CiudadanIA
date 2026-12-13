-- Preguntas y respuestas redactadas, para revisar la calidad desde /monitor (decisión del 13-dic: 7 días).
-- El texto pasa antes por anonymize.scrub (correos, teléfonos, cédulas y nombres presentados).
-- La sesión es el hash de 16 caracteres que ya usa ClickHouse: no hay forma de volver a la persona.
create table if not exists turnos (
    id             bigserial primary key,
    creado         timestamptz not null default now(),
    sesion         text not null check (sesion ~ '^[0-9a-f]{16}$'),
    via            text not null default 'texto' check (via in ('texto', 'nota_voz', 'voz_tiempo_real')),
    submateria_id  text not null default '' check (length(submateria_id) <= 40),
    certeza        text not null default '' check (length(certeza) <= 10),
    tipo           text not null default '' check (length(tipo) <= 30),
    puertas        text[] not null default '{}',
    pregunta       text not null check (length(pregunta) <= 4000),
    respuesta      text not null default '' check (length(respuesta) <= 8000),
    ms             int not null default 0
);
create index if not exists turnos_creado_idx on turnos (creado desc);
