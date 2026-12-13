-- CiudadanIA · base de conocimiento en Postgres (pgvector). Solo se usa con DB_BACKEND=postgres.
-- Idempotente: la aplica scripts/ingest_documentos.py. Sin datos personales: solo contenido institucional público.
create extension if not exists vector;

create table if not exists documentos (
    id          text primary key,               -- legalapp:175 | submateria:CIV01 | entidad:COM
    tipo        text not null check (tipo in ('ruta', 'submateria', 'entidad')),
    titulo      text not null,
    categoria   text not null default '',
    url         text not null default '',
    normas      text not null default '',
    requisitos  text not null default '',
    ref         text not null,                  -- archivo y llave en data/
    contenido   text not null,                  -- texto que se convierte en vector
    contenido_hash text not null,
    datos       jsonb not null default '{}',    -- registro completo de data/, tal cual
    tsv         tsvector not null,              -- texto sin tildes (app/utils/text.norm)
    embedding   vector(1024),                   -- voyage-4-lite; null = pendiente
    actualizado timestamptz not null default now()
);
create index if not exists documentos_embedding_idx on documentos using hnsw (embedding vector_cosine_ops);
create index if not exists documentos_tsv_idx on documentos using gin (tsv);

-- Búsqueda híbrida: RRF de vector y texto. Con q null ordena solo por texto.
drop function if exists buscar_documentos(vector, tsquery, int);
create function buscar_documentos(q vector(1024), q_texto tsquery, k int default 6)
returns table (id text, titulo text, categoria text, url text, normas text, requisitos text, ref text,
               autoridad text,               puntaje double precision, similitud double precision)
language sql stable as $$
    with v as (
        select d.id, row_number() over (order by d.embedding <=> q) as pos
        from documentos d where q is not null and d.tipo = 'ruta' and d.embedding is not null
        order by d.embedding <=> q limit 30
    ), t as (
        select d.id, row_number() over (order by ts_rank_cd(d.tsv, q_texto, 1) desc, d.id) as pos
        from documentos d where d.tipo = 'ruta' and d.tsv @@ q_texto
        order by ts_rank_cd(d.tsv, q_texto, 1) desc, d.id limit 30
    )
    select d.id, d.titulo, d.categoria, d.url, d.normas, d.requisitos, d.ref,
           coalesce(d.datos->>'autoridad', ''),           (coalesce(1.0 / (60 + v.pos), 0) + coalesce(1.0 / (60 + t.pos), 0))::double precision as puntaje,
           1 - (d.embedding <=> q) as similitud
    from v full join t using (id) join documentos d using (id)
    order by puntaje desc, d.id limit k;
$$;
