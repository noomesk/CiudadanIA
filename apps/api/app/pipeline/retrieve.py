"""Paso 4 · Recuperación de fuentes (RAG sobre LegalApp y la taxonomía)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.db.local_store import LocalStore
from app.integrations.croma import is_official
from app.rag.retriever import Doc, Retriever
from app.schemas.models import Extraction, Sentencia, Source

SUIT_REF = "data/json/taxonomia.json (Croma/SUIT)"


@dataclass
class Retrieved:
    sources: list[Source] = field(default_factory=list)
    docs: list[Doc] = field(default_factory=list)
    que_llevar: list[str] = field(default_factory=list)
    jurisprudencia: list[Sentencia] = field(default_factory=list)

    def all_sources(self) -> list[Source]:
        """Primero las fuentes oficiales (gov.co). LegalApp se cita solo si no hay ninguna oficial."""
        if any(is_official(s.url) for s in self.sources) or self.jurisprudencia:
            return self.sources
        return self.sources + [Source(titulo=f"LegalApp · {d.title}", ref=d.ref, url=d.url or None) for d in self.docs]


# "Croma funcion_publica_norm 90185 (Ley 1949 de 2019) https://www.funcionpublica.gov.co/..." en req_fuente.
FUENTE_RE = re.compile(r"Croma\s+(\w+)\s+(\S+)\s+\(([^)]+)\)\s+(https://\S+)")
ORIGEN = {"funcion_publica_norm": "Función Pública", "sidn_norm": "Rama Judicial (SIDN)", "suit_procedure": "SUIT",
          "corte_constitucional_ruling": "Corte Constitucional", "gov_pages_page": "Página oficial"}


def official_sources(sub: dict) -> list[Source]:
    """Normas con enlace oficial que el equipo verificó con Croma para esta submateria."""
    out, seen = [], set()
    for tool, ident, titulo, url in FUENTE_RE.findall(sub.get("req_fuente") or ""):
        url = url.rstrip(".,;)")
        if is_official(url) and url not in seen:
            seen.add(url)
            out.append(Source(titulo=f"{ORIGEN.get(tool, 'Fuente oficial')} · {titulo}", ref=f"Croma {tool} {ident}", url=url))
    return out


def anchors(store: LocalStore, submateria_id: str, k: int = 3) -> list[Sentencia]:
    """Sentencias ancla de la Corte Constitucional (las más recientes primero)."""
    rows = sorted(store.anclas.get(submateria_id, []), key=lambda r: r.get("fecha", ""), reverse=True)
    return [Sentencia(numero=r["sentencia"], fecha=r.get("fecha", ""), resumen=r.get("que_dice_util", ""), url=r["url"])
            for r in rows if is_official(r.get("url"))][:k]


def guides(retriever: Retriever, ext: Extraction, k: int = 6) -> list[Doc]:
    """Guías de LegalApp sin pasar por la taxonomía, para temas que ella no cubre."""
    query = " ".join([ext.busqueda, ext.busqueda, *ext.hechos]).strip()
    return retriever.search(query, k=k) if query else []


def run(retriever: Retriever, store: LocalStore, ext: Extraction, relato: str, k: int = 3) -> Retrieved:
    out = Retrieved()
    sub = store.submaterias.get(ext.submateria_id)
    if not sub:  # ASESORIA / FUERA_DE_ALCANCE: no se citan rutas de LegalApp
        out.sources.append(Source(titulo="Asesoría gratuita", ref="data/json/taxonomia.json#asesoria_gratuita"))
        return out
    out.sources.append(Source(titulo=f"Taxonomía · {sub['submateria']}",
                              ref=f"data/json/taxonomia.json#{sub['id_submateria']}"))
    if sub.get("tramite_suit_url"):
        out.sources.append(Source(titulo=sub.get("tramite_suit") or "Trámite SUIT",
                                  ref=SUIT_REF, url=sub["tramite_suit_url"]))
    out.sources += official_sources(sub)
    out.jurisprudencia = anchors(store, sub["id_submateria"])
    rama = store.ramas.get(ext.rama_id, {})
    categoria = (rama.get("legalapp_categoria") or "").split(";")[0].strip() or None
    # Con servicios externos solo viajan los hechos ya limpios, nunca el relato.
    if retriever.external and ext.hechos:
        query = " ".join([ext.busqueda, *ext.hechos, sub["submateria"]])
    else:
        query = f"{'' if retriever.external else relato} {sub['submateria']} {sub['ejemplos']}"
    out.docs = retriever.search(query, categoria=categoria, k=k, submateria_id=ext.submateria_id)
    # "Qué llevar": requisitos validados por Derecho para esta submateria, no los de la ruta parecida de LegalApp.
    # Máximo 4 (data/guia_respuesta.md).
    out.que_llevar = [x.strip() for x in sub.get("req_documentos_para_llevar", "").split(";") if x.strip()][:4]
    return out
