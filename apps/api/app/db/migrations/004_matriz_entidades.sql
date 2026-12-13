-- Qué atiende cada entidad en cada materia del DANE (data/json/matriz_materias_entidades.json).
-- Datos públicos y curados por el equipo. La API la lee con consultas parametrizadas y cae al JSON si no hay base.
create table if not exists matriz_materias_entidades (
    materia_id          text not null check (materia_id ~ '^[A-Z]{2,5}$'),
    materia             text not null check (length(materia) between 3 and 80),
    entidad_id          text not null check (entidad_id ~ '^[A-Z]{2,5}$'),
    entidad             text not null check (length(entidad) between 3 and 120),
    rol                 text not null check (rol in ('Primera puerta', 'Aplica', 'Solo orienta', 'No aplica')),
    condicion           text not null default '' check (length(condicion) <= 300),
    base_normativa      text not null default '' check (length(base_normativa) <= 300),
    rutas               text[] not null default '{}',
    columna_directorio  text not null default '',
    fuente              text not null default 'data/json/matriz_materias_entidades.json',
    cargado             timestamptz not null default now(),
    primary key (materia_id, entidad_id)
);
create index if not exists matriz_entidad_idx on matriz_materias_entidades (entidad_id);
create index if not exists matriz_rutas_idx on matriz_materias_entidades using gin (rutas);
