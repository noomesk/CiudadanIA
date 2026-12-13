"""Primera puerta = acción en nombre propio (equipo de Derecho, R4).

Cuando lo primero no es ir a una entidad sino un acto que la persona hace (impugnar una tutela, contestar una demanda,
un recurso), la respuesta empieza por ahí, en este orden: 1) el término y el requisito (solo si están verificados en
una fuente oficial; si no, se dice que hay que confirmarlo), 2) el enlace oficial de radicación con su estado
(data/entidades), 3) el acompañamiento gratuito. Datos en app/conocimiento/acciones_propias.yaml.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from app.db import directorio
from app.schemas.models import AccionPropia, Canal
from app.utils.text import norm


@lru_cache(maxsize=1)
def _datos() -> dict:
    return yaml.safe_load((Path(__file__).resolve().parents[1] / "conocimiento" / "acciones_propias.yaml")
                          .read_text(encoding="utf-8"))


def _canal(plataforma_id: str | None) -> Canal | None:
    if not plataforma_id:
        return None
    try:
        plataformas = directorio.current().plataformas
    except Exception:  # noqa: BLE001 - sin directorio, la acción sigue sin enlace
        return None
    p = next((p for p in plataformas if p.id == plataforma_id), None)
    if p is None or not p.mostrable:
        return None
    return Canal(nombre=p.nombre, url=p.url_radicacion or p.url_informativa or "", tipo="radicar" if p.url_radicacion else "informacion",
                 costo=p.costo, requiere_abogado=p.requiere_abogado,
                 verificado_en=f"{p.verificado_en} (verificación {p.verificacion}, riesgo {p.riesgo_url or 'sin dato'})")


def detectar(texto: str) -> AccionPropia | None:
    t = " ".join(norm(texto).replace("¿", " ").replace("?", " ").split())
    for a in _datos()["acciones"].values():
        if any(norm(f) in t for f in a["frases"]):
            return AccionPropia(
                accion=a["accion"], ante_quien=a["ante_quien"], termino=a["termino"] if a["verificado"] else "",
                desde_cuando=a["desde_cuando"], norma=a.get("norma", "") if a["verificado"] else "",
                norma_url=a.get("norma_url") if a["verificado"] else None, verificado=bool(a["verificado"]),
                radicacion=_canal(a.get("plataforma")), acompanamiento=list(_datos()["acompanamiento"]))
    return None


def texto(a: AccionPropia) -> str:
    """Frases fijas (sin IA), en el orden de R4: término y requisito, enlace de radicación, acompañamiento."""
    partes = []
    if a.verificado and a.termino:
        partes.append(f"Lo primero es {a.accion[0].lower() + a.accion[1:]}: tienes {a.termino} {a.desde_cuando} "
                      f"({a.norma}). Se presenta ante {a.ante_quien[0].lower() + a.ante_quien[1:]}.")
    else:
        partes.append(f"Lo primero es {a.accion[0].lower() + a.accion[1:]}, ante {a.ante_quien[0].lower() + a.ante_quien[1:]}. "
                      f"El término corre {a.desde_cuando}: confírmalo en la notificación o con el despacho, porque es corto.")
    if a.radicacion:
        partes.append(f"Puedes radicarlo en línea en {a.radicacion.nombre} (enlace oficial, verificado el "
                      f"{a.radicacion.verificado_en.split(' ')[0]}).")
    partes.append(f"Te acompañan gratis la {a.acompanamiento[0]}, la {a.acompanamiento[1]} o un {a.acompanamiento[2].lower()}.")
    return " ".join(partes)
