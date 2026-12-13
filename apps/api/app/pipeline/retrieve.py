"""Paso 4 · Recuperación de fuentes (RAG sobre LegalApp y la taxonomía)."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.db.local_store import LocalStore
from app.rag.retriever import Doc, Retriever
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
    # "Qué llevar": requisitos validados por Derecho para esta submateria, no los de la ruta parecida de LegalApp.
    # Máximo 4 (data/guia_respuesta.md).
    out.que_llevar = [x.strip() for x in sub.get("req_documentos_para_llevar", "").split(";") if x.strip()][:4]
    return out
