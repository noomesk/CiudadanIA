"""Puente con el motor de ENTIAPP (data/entiapp): regla de alcance y datos del caso.

1. `alcance(relato)` corre ANTES de clasificar. Un trámite sin conflicto ni derecho en juego (registrar una
   marca, una patente, una obra o una empresa) no recibe ruta de puertas: se da el enlace oficial del trámite.
   Así "quiero registrar la marca de mi emprendimiento" ya no cae en Negocio propio (COM06).
2. `hechos(...)` arma los datos del caso como "clave=valor" (lo que mande el front, lo que venga en `answers`
   con esa forma y lo que el relato diga con palabras claras, según data/entiapp/hechos_api.json).
   Sin esos datos las reglas de familia del motor no se disparan.
3. `ruta(...)` pide al motor la ruta de la situación que eligió la API, con esos datos.

Nada de derecho se escribe aquí: todo sale de data/entiapp. Si faltan los archivos, la API sigue igual.
"""
from __future__ import annotations

import importlib.util
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import get_settings

log = logging.getLogger(__name__)

HECHO_RE = re.compile(r"^[a-z0-9_]{1,40}=[a-z0-9_<>=.,ñ ]{1,40}$")


def _dir() -> Path:
    return get_settings().data_dir / "entiapp"


@lru_cache(maxsize=1)
def _modulo() -> Any | None:
    """El motor de referencia (solo librería estándar). None si el paquete no está."""
    path = _dir() / "motor_entiapp.py"
    if not path.exists():
        log.warning("No está data/entiapp/motor_entiapp.py: sin regla de alcance ni ruta del motor")
        return None
    spec = importlib.util.spec_from_file_location("motor_entiapp", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@lru_cache(maxsize=1)
def motor() -> Any | None:
    mod = _modulo()
    return mod.Motor.desde_carpeta(_dir()) if mod else None


@lru_cache(maxsize=1)
def _config() -> dict:
    path = _dir() / "hechos_api.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"puentes": {}, "senales": []}


def _mnorm(text: str) -> str:
    """La misma normalización del motor (minúsculas, sin tildes ni signos)."""
    mod = _modulo()
    return mod.norm(text) if mod else text.lower()


def alcance(relato: str) -> dict | None:
    """Devuelve el aviso de trámite sin conflicto, o None si el relato sí está en el alcance."""
    m = motor()
    if m is None or not relato.strip():
        return None
    try:
        al = m.alcance(relato)
    except Exception:  # noqa: BLE001 - la regla de alcance nunca tumba la conversación
        log.exception("Falló la regla de alcance")
        return None
    return None if al.get("en_alcance", True) else al


def hechos(relato: str, answers: list[str] | None = None, enviados: list[str] | None = None) -> list[str]:
    """Datos del caso como "clave=valor". Lo enviado por el front gana; luego `answers`; luego el relato."""
    inferidos: dict[str, set[str]] = {}
    texto = f" {_mnorm(relato)} "
    for item in _config().get("senales", []):
        if any(f" {_mnorm(x)} " in texto for x in item.get("excepto", [])):
            continue
        if any(f" {_mnorm(x)} " in texto for x in item["senales"]):
            k, v = item["hecho"].split("=", 1)
            inferidos.setdefault(k, set()).add(v)
    out = {k: next(iter(v)) for k, v in inferidos.items() if len(v) == 1}  # dos valores = sin dato
    for h in list(answers or []) + list(enviados or []):  # en orden: lo último gana
        h = h.strip().lower()
        if HECHO_RE.match(h):
            k, v = h.split("=", 1)
            out[k] = v.strip()
    return [f"{k}={v}" for k, v in sorted(out.items())]


def _resumen(r: dict, hs: list[str], puente: str | None) -> dict:
    r = {k: v for k, v in r.items() if not k.startswith("_")}
    r["hechos_usados"] = hs
    if puente:
        r["puente_desde"] = puente
    return r


def ruta(submateria_id: str, relato: str, hs: list[str]) -> dict | None:
    """Ruta del motor para la situación que eligió la API. None si el motor no conoce esa situación."""
    m = motor()
    if m is None or submateria_id not in m.sit:
        return None
    try:
        entrada = _config().get("puentes", {}).get(submateria_id)
        if entrada and hs and entrada in m.sit:
            claves = {h.split("=", 1)[0] for h in hs}
            # se sabe el vínculo pero no lo que la persona quiere: regla FX-R05 (viven aparte sin trámite)
            hs_motor = hs + ["quiere=desconocido"] if "estado_vinculo" in claves and "quiere" not in claves else hs
            r = m.decidir(entrada, None, relato, hechos=hs_motor)
            con_datos = {g["regla_id"] for g in m.reglas if "respuesta_pregunta" in (g.get("condicion") or {})}
            if con_datos & set(r.get("reglas_aplicadas", [])):
                return _resumen(r, hs_motor, submateria_id)
        return _resumen(m.decidir(submateria_id, None, relato, hechos=hs), hs, None)
    except Exception:  # noqa: BLE001 - la ruta del motor complementa; si falla, queda la de la API
        log.exception("Falló el motor de ENTIAPP en %s", submateria_id)
        return None


def tarjeta(al: dict):
    """Tarjeta para un trámite sin conflicto: sin puertas, con el mensaje y el enlace oficial del trámite."""
    from app.schemas.models import AlcanceInfo, RouteCard, Source, TramiteInfo

    t = al.get("tramite") or None
    info = AlcanceInfo(en_alcance=False, motivo=al.get("motivo", "tramite_sin_conflicto"), mensaje=al.get("mensaje", ""),
                       regla=al.get("regla", ""), tramite=TramiteInfo(**t) if t else None)
    fuentes = [Source(titulo="Regla de alcance de ENTIAPP", ref="data/entiapp/alcance.json")]
    if info.tramite:
        fuentes.insert(0, Source(titulo=f"Trámite oficial · {info.tramite.tramite} ({info.tramite.nombre})",
                                 ref="data/entiapp/alcance.json#tramites", url=info.tramite.url))
    return RouteCard(
        submateria_id="FUERA_DE_ALCANCE", submateria="Trámite sin conflicto", rama="Fuera de alcance", certeza="alta",
        normas=[info.tramite.norma] if info.tramite and info.tramite.norma else [], notas=[info.mensaje],
        fuentes=fuentes, estado_validacion="alcance.json (decidido por el equipo)", alcance=info,
    )


def alcance_sin_tramite():
    """`alcance` para cuando el clasificador decide FUERA_DE_ALCANCE sin que la regla reconozca un trámite (§7.10):
    así la tarjeta siempre trae el mensaje y el front no queda con una tarjeta vacía."""
    from app.schemas.models import AlcanceInfo

    d = getattr(motor(), "alcance_def", None) or {}
    return AlcanceInfo(en_alcance=False, motivo="sin_conflicto", regla=d.get("regla", ""),
                       mensaje="Lo que cuentas no parece un conflicto ni un derecho afectado. ENTIAPP orienta cuando hay un "
                               "conflicto o un derecho en juego. Si alguien te está afectando, cuéntame qué pasó.")


def texto_tarjeta(al: dict) -> str:
    """Texto fijo (sin LLM) para el trámite sin conflicto."""
    t = al.get("tramite") or {}
    partes = [al.get("mensaje", "")]
    if t:
        partes.append(f"El trámite es: {t['tramite']}, en la {t['nombre']}. Enlace oficial: {t['url']}")
    return " ".join(p for p in partes if p)


def explicacion(r: dict | None, submateria_id: str):
    """La explicación del equipo de Derecho: si el motor confirmó la misma situación o si el puente la reemplazó."""
    from app.schemas.models import Explicacion

    if not r or not r.get("explicacion"):
        return None
    if r.get("id_situacion") != submateria_id and r.get("puente_desde") != submateria_id:
        return None
    e = r["explicacion"]
    return Explicacion(titulo=e.get("titulo", ""), texto=e.get("texto", ""),
                       lo_que_puedes_solicitar=e.get("lo_que_puedes_solicitar", ""),
                       norma=e.get("norma", "") if e.get("norma_verificada") else "")


_CONCILIAR = {"si": "requisito", "no": "opcional", "no_aplica": "no aplica"}


def aplicar_puente(decision, r: dict | None, store):
    """Cuando los datos del caso dispararon una regla de familia (ruta con `puente_desde`), el motor sabe más que la
    taxonomía: sus puertas, su conciliación y su remisión pasan a la tarjeta, para que lo que se ve y lo que se lee
    digan lo mismo. Sin puente, la decisión de la API queda igual."""
    from app.schemas.models import Door, Referral

    if not r or not r.get("puente_desde") or not r.get("pasos"):
        return decision
    pasos = sorted(r["pasos"], key=lambda p: p["orden"])
    primero = pasos[0]["orden"]

    def puerta(p: dict) -> Door:
        nombre = store.door_name(p["puerta"])
        if nombre == p["puerta"]:  # la API no tiene esa entidad: el nombre que usa el motor
            nombre = p.get("nombre_ciudadano") or nombre
        return Door(codigo=p["puerta"], nombre=nombre,
                    que_atiende=p.get("que_haces", ""),
                    norma=p.get("norma", "") if p.get("norma_verificada") else "")

    vistos: set[str] = set()
    primera, otras = [], []
    for p in pasos:
        if p["puerta"] in vistos:
            continue
        vistos.add(p["puerta"])
        (primera if p["orden"] == primero else otras).append(puerta(p))
    upd = decision.model_copy(deep=True)
    upd.primera_puerta, upd.otras_puertas = primera, otras
    upd.conciliacion_previa = _CONCILIAR.get(r.get("conciliar", ""), upd.conciliacion_previa)
    # La puerta siguiente si no hay acuerdo: la del motor ("si_no_te_resuelven") o, si no la trae, la de la taxonomía.
    # Sin ella el avance del caso ("ya concilié y no cumplió") no tendría a dónde mover la ruta (rehacer_ruta).
    upd.si_no_hay_acuerdo = (r.get("checklist") or {}).get("si_no_te_resuelven") or upd.si_no_hay_acuerdo
    if r.get("remitir_a_persona") and upd.remitir_a_persona is None:
        upd.remitir_a_persona = Referral(motivo="La ruta puede terminar ante un juez: un consultorio jurídico o la Defensoría "
                                                "del Pueblo asesoran gratis.",
                                         a_quien="Consultorio jurídico o Defensoría del Pueblo")
    upd.reglas_aplicadas.append("entiapp:" + ",".join(dict.fromkeys(r.get("reglas_aplicadas", []))))
    return upd
