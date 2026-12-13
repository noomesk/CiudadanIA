"""Carga la base de conocimiento de data/ en Postgres (tabla `documentos`).

Uso, desde apps/api y con DATABASE_URL y VOYAGE_API_KEY en el entorno:
    uv run python ../../scripts/ingest_documentos.py              # aplica la migración, carga y calcula vectores
    uv run python ../../scripts/ingest_documentos.py --verificar  # solo compara data/ con la base

Se puede repetir: solo recalcula los vectores de lo que cambió y borra lo que ya no está en data/.
El ritmo por defecto respeta el límite de Voyage sin método de pago (3 llamadas y 10.000 tokens por minuto).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.config import get_settings  # noqa: E402
from app.db.local_store import get_store  # noqa: E402
from app.db.postgres import vector_literal  # noqa: E402
from app.rag.embeddings import VoyageEmbeddings  # noqa: E402
from app.utils.text import norm  # noqa: E402

MIGRATIONS = sorted((ROOT / "apps" / "api" / "app" / "db" / "migrations").glob("*.sql"))
CHARS_PER_TOKEN = 3  # por lo bajo, para no pasarse del límite


def documents() -> list[dict]:
    store, out = get_store(), []
    for r in store.legalapp_rutas:
        text = f"{r['titulo']}\n{r.get('tema', '')}. {r.get('subcategoria', '')}\n{' '.join(r.get('pasos', '').split())[:350]}"
        out.append({"id": f"legalapp:{r['id']}", "tipo": "ruta", "titulo": r["titulo"],
                    "categoria": r.get("categoria", ""), "url": r.get("url", ""), "normas": r.get("normas", ""),
                    "requisitos": r.get("requisitos", ""), "ref": f"data/json/legalapp_rutas.json id {r['id']}",
                    "contenido": text, "datos": r})
    for sid, s in store.submaterias.items():
        out.append({"id": f"submateria:{sid}", "tipo": "submateria", "titulo": s["submateria"],
                    "categoria": s["id_rama"], "url": s.get("tramite_suit_url", ""), "normas": s.get("norma_base", ""),
                    "requisitos": s.get("req_documentos_para_llevar", ""), "ref": f"data/json/taxonomia.json#{sid}",
                    "contenido": f"{s['submateria']}\n{s['ejemplos']}", "datos": s})
    for code, e in store.entidades.items():
        out.append({"id": f"entidad:{code}", "tipo": "entidad", "titulo": e["nombre"], "categoria": "", "url": "",
                    "normas": "", "requisitos": "", "ref": f"data/json/taxonomia.json#entidades.{code}",
                    "contenido": e["nombre"], "datos": e})
    for d in out:
        d["contenido_hash"] = hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        d["datos"] = json.dumps(d["datos"], ensure_ascii=False)
        d["busqueda"] = norm(f"{d['titulo']} {d['contenido']}")
    return out


def verify(conn: psycopg.Connection, docs: list[dict]) -> bool:
    db = dict(conn.execute("select id, contenido_hash from documentos").fetchall())
    missing = [d["id"] for d in docs if d["id"] not in db]
    stale = [d["id"] for d in docs if d["id"] in db and db[d["id"]] != d["contenido_hash"]]
    extra = sorted(set(db) - {d["id"] for d in docs})
    for tipo, n, con in conn.execute("select tipo, count(*), count(embedding) from documentos group by 1 order by 1"):
        print(f"  {tipo}: {n} en la base de {sum(d['tipo'] == tipo for d in docs)} en data/ · {con} con vector")
    print(f"  faltan {len(missing)} · desactualizados {len(stale)} · sobran {len(extra)}")
    return not (missing or stale or extra)


def embed_pending(conn: psycopg.Connection, tokens_per_min: int, calls_per_min: int) -> None:
    emb = VoyageEmbeddings()
    while True:
        rows = conn.execute("select id, contenido from documentos where embedding is null and tipo <> 'entidad' order by tipo desc, id").fetchall()
        if not rows:
            return
        batch, budget = [], tokens_per_min // calls_per_min * CHARS_PER_TOKEN
        for row in rows:
            if batch and (len(row[1]) > budget or len(batch) == 100):
                break
            batch.append(row)
            budget -= len(row[1])
        try:
            vectors = emb.embed([c for _, c in batch], "document")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 429:
                raise
            print("  límite de Voyage, espero 60 s", flush=True)
            time.sleep(60)
            continue
        with conn.transaction(), conn.cursor() as cur:
            cur.executemany("update documentos set embedding = %s::vector where id = %s",
                            [(vector_literal(v), i) for v, (i, _) in zip(vectors, batch, strict=True)])
        print(f"  vectores: faltan {len(rows) - len(batch)}", flush=True)
        time.sleep(60 / calls_per_min + 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--tpm", type=int, default=9000)
    ap.add_argument("--rpm", type=int, default=3)
    args = ap.parse_args()
    docs = documents()
    with psycopg.connect(get_settings().database_url, connect_timeout=15, autocommit=True) as conn:
        if not args.verificar:
            for path in MIGRATIONS:
                conn.execute(path.read_text(encoding="utf-8"))
            with conn.transaction(), conn.cursor() as cur:
                cur.executemany(
                    """insert into documentos (id, tipo, titulo, categoria, url, normas, requisitos, ref, contenido, contenido_hash, datos, tsv)
                       values (%(id)s, %(tipo)s, %(titulo)s, %(categoria)s, %(url)s, %(normas)s, %(requisitos)s, %(ref)s,
                               %(contenido)s, %(contenido_hash)s, %(datos)s::jsonb, to_tsvector('spanish', %(busqueda)s))
                       on conflict (id) do update set tipo = excluded.tipo, titulo = excluded.titulo,
                         categoria = excluded.categoria, url = excluded.url, normas = excluded.normas,
                         requisitos = excluded.requisitos, ref = excluded.ref, contenido = excluded.contenido,
                         contenido_hash = excluded.contenido_hash, datos = excluded.datos, tsv = excluded.tsv, actualizado = now(),
                         embedding = case when documentos.contenido = excluded.contenido then documentos.embedding end
                       where documentos.contenido_hash <> excluded.contenido_hash""", docs)
                cur.execute("delete from documentos where id <> all(%s)", ([d["id"] for d in docs],))
            print("Datos cargados")
            verify(conn, docs)
            embed_pending(conn, args.tpm, args.rpm)
        ok = verify(conn, docs)
    print("La base coincide con data/" if ok else "La base NO coincide con data/")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
