"""Paso 4 · Recuperación de fuentes (RAG sobre LegalApp y la taxonomía)."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.db.local_store import LocalStore
from app.rag.retriever import Doc, Retriever, split_items
from app.schemas.models import Extraction, Source


@dataclass
class Retrieved:
    sources: list[Source] = field(default_factory=list)
    docs: list[Doc] = field(default_factory=list)
    que_llevar: list[str] = field(default_factory=list)


def run(retriever: Retriever, store: LocalStore, ext: Extraction, relato: str, k: int = 3) -> Retrieved:
    out = Retrieved()
    sub = store.submaterias.get(ext.submateria_id)
    if not sub:  # ASESORIA / FUERA_DE_ALCANCE: no se citan rutas de LegalApp
        out.sources.append(Source(titulo="Asesoría gratuita", ref="data/json/taxonomia.json#asesoria_gratuita"))
        return out
    if sub:
        out.sources.append(Source(titulo=f"Taxonomía · {sub['submateria']}",
                                  ref=f"data/json/taxonomia.json#{sub['id_submateria']}"))
        if sub.get("tramite_suit_url"):
            out.sources.append(Source(titulo=sub.get("tramite_suit") or "Trámite SUIT",
                                      ref="data/json/taxonomia.json (Croma/SUIT)", url=sub["tramite_suit_url"]))
    rama = store.ramas.get(ext.rama_id, {})
    categoria = (rama.get("legalapp_categoria") or "").split(";")[0].strip() or None
    query = f"{relato} {sub['submateria'] if sub else ''} {sub['ejemplos'] if sub else ''}"
    out.docs = retriever.search(query, categoria=categoria, k=k)
    for d in out.docs:
        out.sources.append(Source(titulo=f"LegalApp · {d.title}", ref=d.ref, url=d.url or None))
    for d in out.docs:  # "qué llevar" del documento más relevante que tenga requisitos
        if d.requisitos:
            out.que_llevar = split_items(d.requisitos)
            break
    return out
