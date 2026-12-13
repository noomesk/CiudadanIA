-- Enriquecimiento con Croma (spec 05): bitácora de cada intento, con o sin entrada guardada.
-- Solo el tema abstraído (rama y 2 a 6 palabras genéricas), nunca el relato ni datos de la persona.
create table if not exists enriquecimientos (
    id            bigserial primary key,
    creado        timestamptz not null default now(),
    clave         text not null,                 -- hash de rama + tema
    rama          text not null default '',
    resultado     text not null check (resultado in ('nuevo', 'version_nueva', 'sin_fuente_oficial', 'error')),
    caso_id       text,
    herramientas  text[] not null default '{}',  -- endpoints de Croma que respondieron
    autoridades   int not null default 0,        -- las que pasaron la verificación
    normas        int not null default 0,
    descartadas   int not null default 0,        -- autoridades o normas que el código no pudo comprobar
    ms            int not null default 0
);
create index if not exists enriquecimientos_creado_idx on enriquecimientos (creado desc);
