-- CiudadanIA · esquema inicial para Supabase (Postgres + pgvector + PostGIS)
-- Solo se usa con DB_BACKEND=supabase. Por defecto la API lee los JSON de data/.
-- Ningún dato personal: solo contenido institucional público.

create extension if not exists vector;
create extension if not exists postgis;

-- Fragmentos de LegalApp y normas para RAG
create table if not exists documents (
    id            text primary key,              -- p. ej. legalapp:175#pasos
    source_file   text not null,                 -- p. ej. data/json/legalapp_rutas.json
    source_url    text,
    title         text not null,
    categoria     text,
    subcategoria  text,
    section       text,                          -- pasos | requisitos | normas | tenga_en_cuenta ...
    content       text not null,
    normas        text,
    modified_at   date,
    embedding     vector(1024),                  -- dimensión de voyage-3.5
    created_at    timestamptz default now()
);
create index if not exists documents_embedding_idx on documents using hnsw (embedding vector_cosine_ops);

-- Entidades (puertas) de la taxonomía
create table if not exists entities (
    code          text primary key,              -- COM, ICBF, INS, CC ...
    name          text not null,
    where_address text,                          -- directorio | canal nacional | ...
    source        text not null default 'data/json/taxonomia.json#entidades'
);

-- Sedes físicas (LegalApp instituciones + directorio)
create table if not exists offices (
    id               text primary key,
    name             text not null,
    office_type      text not null,              -- tipo_institucion de LegalApp
    entity_code      text references entities(code),
    departamento     text,
    municipio        text,
    codigo_dane      text,
    address          text,
    phone            text,
    email            text,
    schedule         text,
    geom             geography(point, 4326),
    source           text not null,
    modified_at      text
);
create index if not exists offices_geom_idx on offices using gist (geom);
create index if not exists offices_type_idx on offices (office_type);

-- Versiones del motor de reglas (trazabilidad de qué regla decidió)
create table if not exists rules_versions (
    id           bigserial primary key,
    version      text not null,                  -- p. ej. taxonomia.json version + hash de rules/*.yaml
    taxonomy_ver text,
    rules_hash   text not null,
    notes        text,
    created_at   timestamptz default now()
);

-- Sedes más cercanas de ciertos tipos
create or replace function nearest_offices(lat double precision, lon double precision, types text[], max_results int default 3)
returns table (id text, name text, office_type text, address text, phone text, schedule text, municipio text, distance_km double precision, source text)
language sql stable as $$
    select o.id, o.name, o.office_type, o.address, o.phone, o.schedule, o.municipio,
           st_distance(o.geom, st_makepoint(lon, lat)::geography) / 1000.0 as distance_km, o.source
    from offices o
    where o.office_type = any(types) and o.geom is not null
    order by o.geom <-> st_makepoint(lon, lat)::geography
    limit max_results;
$$;

-- Búsqueda semántica
create or replace function match_documents(query_embedding vector(1024), match_count int default 5)
returns table (id text, title text, content text, source_file text, source_url text, normas text, similarity double precision)
language sql stable as $$
    select d.id, d.title, d.content, d.source_file, d.source_url, d.normas,
           1 - (d.embedding <=> query_embedding) as similarity
    from documents d
    where d.embedding is not null
    order by d.embedding <=> query_embedding
    limit match_count;
$$;
