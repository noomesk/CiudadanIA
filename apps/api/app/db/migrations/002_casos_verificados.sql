-- Ciclo de refinamiento (specs 03 R4 y 05 R4): entradas nuevas halladas en fuentes oficiales.
-- Solo guarda datos públicos del registro nacional de trámites (SUIT). Nunca el relato ni palabras de la persona.
create table if not exists casos_verificados (
    id           text primary key,              -- suit:1139
    datos        jsonb not null,                -- Procedure: nombre, entidad, propósito, enlace oficial
    estado       text not null default 'verificado_auto' check (estado in ('verificado_auto', 'retirado')),
    herramienta  text not null,                 -- de dónde salió (procedencia)
    version      int not null default 1,
    embedding    vector(1024) not null,
    creado       timestamptz not null default now(),
    consultado   timestamptz not null default now()
);
create index if not exists casos_verificados_embedding_idx on casos_verificados using hnsw (embedding vector_cosine_ops);
