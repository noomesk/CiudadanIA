-- Directorio de entidades que se cruza con la ruta (data/entidades, aportado por el equipo jurídico).
-- centros_conciliacion: directorio SICAAC (datos.gov.co), cruzado con el código DANE de nuestro directorio.
-- plataformas_radicacion: canales en línea por entidad; solo se muestran los de verificación oficial.
create table if not exists centros_conciliacion (
    id            text primary key check (id ~ '^cc:[0-9a-f]{16}$'),
    nombre        text not null check (length(nombre) between 3 and 300),
    clase         text not null check (clase in ('consultorio_juridico', 'entidad_publica', 'privado_sin_animo_lucro', 'notaria')),
    gratuito      boolean not null,
    municipio     text not null,
    departamento  text not null,
    codigo_dane   text check (codigo_dane ~ '^[0-9]{5}$'),
    direccion     text not null default '',
    telefono      text not null default '',
    correo        text not null default '',
    fuente        text not null default 'data/entidades/centros_conciliacion_sicaac_datosgovco.json',
    cargado       timestamptz not null default now()
);
create index if not exists centros_conciliacion_dane_idx on centros_conciliacion (codigo_dane, gratuito);

create table if not exists plataformas_radicacion (
    id                text primary key check (id ~ '^[a-z0-9_]{3,60}$'),
    nombre            text not null,
    entidad           text not null,
    puertas           text[] not null default '{}',   -- códigos de puerta (matriz) a los que sirve
    solo_dane         text check (solo_dane ~ '^[0-9]{5}$'),  -- si solo aplica en un municipio
    url_radicacion    text check (url_radicacion ~ '^https://'),
    url_informativa   text check (url_informativa ~ '^https://'),
    costo             text not null default '',
    requiere_abogado  text not null default '',
    verificacion      text not null check (verificacion in ('oficial', 'secundaria', 'no_verificado')),
    riesgo_url        text not null default '' check (riesgo_url in ('', 'bajo', 'medio', 'alto')),
    verificado_en     text not null default '',
    datos             jsonb not null,                  -- el registro completo, tal cual
    cargado           timestamptz not null default now()
);
create index if not exists plataformas_puertas_idx on plataformas_radicacion using gin (puertas);
