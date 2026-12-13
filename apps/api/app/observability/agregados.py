"""Agregados públicos de las métricas ciudadanas, con supresión de celdas pequeñas (k-anonimato).

Reglas (docs/metricas-ciudadanas.md):
- Ningún conteo entre 1 y k-1 se publica: sale como "<k" (k = 5; 10 en protección y violencia).
- En las listas, las celdas pequeñas se juntan en "otros". Si "otros" queda por debajo de k, se le suman las celdas
  publicadas más pequeñas hasta pasar k (supresión secundaria): así nadie despeja una celda restando del total.
- En las series de tiempo pasa lo mismo, pero los periodos suprimidos salen como "<k" (no hay "otros").
- Solo códigos de la taxonomía, del DANE y de la matriz de sedes. Nunca relatos, IPs, sesiones ni coordenadas de la
  persona; las coordenadas de una sede, que es un lugar público, sí.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

Conteo = int | str  # entero, o "<5" si está suprimido

NOMBRES_ESPECIALES = {
    "": "Sin ruta (saludo, mensaje vago o sin problema claro)",
    "EMERGENCIA": "Protección y emergencia (sin detalle)",
    "FUERA_DE_ALCANCE": "Fuera de alcance (trámite sin conflicto)",
    "ASESORIA": "Asesoría jurídica gratuita",
}
TIPOS_INTERACCION = ("clic_mapa", "clic_sede", "como_llegar", "abrir_puertas", "llamar_linea", "llamar_sede")


@dataclass(frozen=True)
class Filtros:
    desde: date
    hasta: date
    municipio: str | None = None
    departamento: str | None = None
    materia: str | None = None
    submateria: str | None = None
    entidad: str | None = None
    canal: str | None = None
    regla: str | None = None
    proteccion: bool | None = None
    croma: bool | None = None
    etapa: str | None = None
    tipo: str | None = None  # solo interacciones

    @property
    def sensible(self) -> bool:
        """Pide solo casos de protección o emergencia (por cualquier filtro): se publica con k = 10 y sin días."""
        return bool(self.proteccion) or self.regla in ("proteccion", "proteccion_urgente") \
            or self.submateria == "EMERGENCIA" or self.materia == "EMERGENCIA"

    def aplicados(self) -> dict[str, Any]:
        d = asdict(self)
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in d.items() if v is not None}


def valor(n: int, k: int) -> Conteo:
    return n if n == 0 or n >= k else f"<{k}"


def _suprimir(items: list[tuple[Any, int]], k: int, umbral: Callable[[Any], int] | None = None,
              ) -> tuple[list[tuple[Any, int]], list[tuple[Any, int]]]:
    """(publicados, suprimidos). Los suprimidos suman k o más, o son todos. `umbral(celda)` sube k para las celdas
    sensibles (protección y emergencia: 10)."""
    umbral = umbral or (lambda c: k)
    items = [(c, n) for c, n in items if n > 0]
    pub = sorted([x for x in items if x[1] >= umbral(x[0])], key=lambda x: x[1])
    sup = [x for x in items if x[1] < umbral(x[0])]
    # "otros" debe llegar al umbral más alto de lo que junta: una celda de protección sola no se despeja restando
    while sup and sum(n for _, n in sup) < max(umbral(c) for c, _ in sup) and pub:
        sup.append(pub.pop(0))
    return pub, sup


SENSIBLES = {"EMERGENCIA", "proteccion", "proteccion_urgente"}  # celdas de protección: k más alto


def lista(conteos: Counter, k: int, campo: str, fila: Callable[[Any], dict[str, Any]],
          k_prot: int | None = None) -> list[dict[str, Any]]:
    """Filas ordenadas de mayor a menor; las pequeñas van juntas en "otros"."""
    umbral = (lambda c: k_prot if c in SENSIBLES else k) if k_prot else None
    pub, sup = _suprimir(list(conteos.items()), k, umbral)
    out = [{**fila(c), campo: n} for c, n in sorted(pub, key=lambda x: (-x[1], str(x[0])))]
    if sup:  # la fila "otros" tiene las mismas claves que las demás, con "otros" en la primera
        primera = next(iter(fila(sup[0][0])))
        out.append({primera: "otros", "otros": True, campo: valor(sum(n for _, n in sup), k)})
    return out


def serie(conteos: dict[str, int], k: int, campo: str) -> list[dict[str, Any]]:
    pub, sup = _suprimir(list(conteos.items()), k)
    ocultos = {c for c, _ in sup}
    return [{"inicio": c, campo: (f"<{k}" if c in ocultos else n)} for c, n in sorted(conteos.items())]


# ---------------------------------------------------------------- filtros

def filtrar(rows: Iterable[dict[str, Any]], f: Filtros) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        if f.municipio and r.get("codigo_dane") != f.municipio:
            continue
        if f.departamento and r.get("departamento") != f.departamento:
            continue
        if f.materia and r.get("materia") != f.materia:
            continue
        if f.submateria and r.get("submateria_id") != f.submateria:
            continue
        if f.entidad and f.entidad not in (r.get("primary_doors") or []) + (r.get("other_doors") or []) \
                and r.get("entidad") != f.entidad:
            continue
        if f.canal and r.get("canal") != f.canal:
            continue
        if f.regla and r.get("primer_nivel") != f.regla:
            continue
        if f.proteccion is not None and bool(r.get("proteccion")) != f.proteccion:
            continue
        if f.croma is not None and bool(r.get("croma")) != f.croma:
            continue
        if f.etapa is not None and (r.get("etapa") or "ninguna") != f.etapa:
            continue
        if f.tipo and r.get("tipo") != f.tipo:
            continue
        out.append(r)
    return out


def _suma(rows: Iterable[dict[str, Any]], cond: Callable[[dict[str, Any]], bool] = lambda r: True) -> int:
    return sum(r["_n"] for r in rows if cond(r))


def _contar(rows: Iterable[dict[str, Any]], clave: Callable[[dict[str, Any]], Iterable[Any]]) -> Counter:
    c: Counter = Counter()
    for r in rows:
        for v in clave(r):
            c[v] += r["_n"]
    return c


# ---------------------------------------------------------------- nombres (datos públicos de data/)

@lru_cache
def _store():
    from app.db.local_store import get_store

    return get_store()


def nombre_entidad(code: str) -> str:
    return _store().door_name(code)


def nombre_materia(code: str) -> str:
    if code in NOMBRES_ESPECIALES:
        return NOMBRES_ESPECIALES[code]
    return _store().ramas.get(code, {}).get("rama", code)


def nombre_submateria(sid: str) -> str:
    if sid in NOMBRES_ESPECIALES:
        return NOMBRES_ESPECIALES[sid]
    return _store().submaterias.get(sid, {}).get("submateria", sid)


def lugar(codigo_dane: str) -> dict[str, str]:
    row = _store().directorio.get(codigo_dane) or {}
    return {"codigo_dane": codigo_dane, "municipio": row.get("municipio", ""), "departamento": row.get("departamento", "")}


@lru_cache
def _departamentos() -> dict[str, str]:
    out: dict[str, str] = {}
    for dane, row in _store().directorio.items():
        out.setdefault(dane[:2], row.get("departamento", ""))
    return out


def nombre_departamento(code: str) -> str:
    return _departamentos().get(code, "")


@lru_cache
def _sedes() -> dict[str, tuple[str, dict[str, Any]]]:
    return {rec["id"]: (code, rec) for code, recs in _store().sedes.items() for rec in recs}


def sede(sede_id: str) -> tuple[str, dict[str, Any]] | None:
    """(código de la entidad, registro de la matriz) de una sede pública, o None."""
    return _sedes().get(sede_id)


def entidad_existe(code: str) -> bool:
    return code in _store().entidades or code in _store().sedes


def municipio_existe(codigo_dane: str) -> bool:
    return codigo_dane in _store().directorio


# ---------------------------------------------------------------- agregados de turnos

def resumen(rows: list[dict[str, Any]], k: int, k_prot: int) -> dict[str, Any]:
    reglas = _contar(rows, lambda r: [r.get("primer_nivel") or "sin_dato"])
    return {
        "consultas": valor(_suma(rows), k),
        "con_ruta": valor(_suma(rows, lambda r: bool(r["primary_doors"]) and not r["clarify_count"]), k),
        "con_pregunta_de_aclaracion": valor(_suma(rows, lambda r: r["clarify_count"] > 0), k),
        "proteccion_o_emergencia": valor(_suma(rows, lambda r: r.get("proteccion")), k_prot),
        "con_croma": valor(_suma(rows, lambda r: r.get("croma")), k),
        "con_municipio": valor(_suma(rows, lambda r: bool(r.get("codigo_dane"))), k),
        "por_canal": lista(_contar(rows, lambda r: [r.get("canal") or "texto"]), k, "consultas",
                           lambda c: {"canal": c}),
        "por_regla_primer_nivel": lista(reglas, k, "consultas", lambda c: {"regla": c}, k_prot),
        "por_etapa": lista(_contar(rows, lambda r: [r.get("etapa") or "ninguna"]), k, "consultas",
                           lambda c: {"etapa": c}),
    }


def _inicio(dia: str, periodo: str) -> str:
    d = date.fromisoformat(dia)
    if periodo == "semana":
        d -= timedelta(days=d.weekday())  # lunes
    elif periodo == "mes":
        d = d.replace(day=1)
    return d.isoformat()


def series(rows: list[dict[str, Any]], f: Filtros, periodo: str, k: int, campo: str = "consultas") -> list[dict[str, Any]]:
    buckets: dict[str, int] = {}
    d = f.desde
    while d <= f.hasta:  # todos los periodos del rango, también los que tienen 0
        buckets.setdefault(_inicio(d.isoformat(), periodo), 0)
        d += timedelta(days=1)
    for r in rows:
        key = _inicio(r["dia"], periodo)
        if key in buckets:
            buckets[key] += r["_n"]
    return serie(buckets, k, campo)


def entidades(rows: list[dict[str, Any]], k: int) -> dict[str, Any]:
    fila = lambda c: {"entidad": c, "nombre": nombre_entidad(c)}  # noqa: E731
    pasos = _contar(rows, lambda r: {(a, b) for a in r["primary_doors"][:1] for b in r["other_doors"]})
    return {
        "primera": lista(_contar(rows, lambda r: set(r["primary_doors"])), k, "consultas", fila),
        "siguientes": lista(_contar(rows, lambda r: set(r["other_doors"])), k, "consultas", fila),
        "pasos": lista(pasos, k, "consultas", lambda c: {"de": c[0], "de_nombre": nombre_entidad(c[0]),
                                                           "a": c[1], "a_nombre": nombre_entidad(c[1])}),
    }


def materias(rows: list[dict[str, Any]], k: int, k_prot: int | None = None) -> dict[str, Any]:
    return {
        "materias": lista(_contar(rows, lambda r: [r.get("materia") or ""]), k, "consultas",
                          lambda c: {"materia": c, "nombre": nombre_materia(c)}, k_prot),
        "submaterias": lista(_contar(rows, lambda r: [r["submateria_id"]]), k, "consultas",
                             lambda c: {"submateria": c, "nombre": nombre_submateria(c),
                                        "materia": _materia(c)}, k_prot),
    }


def _materia(sid: str) -> str:
    from app.observability.campos import materia_de

    return materia_de(sid)


def municipios(rows: list[dict[str, Any]], k: int, nivel: str) -> dict[str, Any]:
    con = [r for r in rows if r.get("codigo_dane")]
    if nivel == "departamento":
        filas = lista(_contar(con, lambda r: [r["departamento"]]), k, "consultas",
                      lambda c: {"departamento_codigo": c, "departamento": nombre_departamento(c)})
    else:
        filas = lista(_contar(con, lambda r: [r["codigo_dane"]]), k, "consultas", lugar)
    return {"nivel": nivel, "lugares": filas, "sin_ubicacion": valor(_suma(rows, lambda r: not r.get("codigo_dane")), k)}


# ---------------------------------------------------------------- interacciones del front (mapa)

def _fila_sede(sid: str) -> dict[str, Any]:
    hit = sede(sid)
    if not hit:
        return {"sede_id": sid}
    code, rec = hit
    return {"sede_id": sid, "nombre": rec["nombre"], "entidad": code, "entidad_nombre": nombre_entidad(code),
            **lugar((rec.get("codigo_dane") or "").zfill(5)), "lat": rec["lat"], "lon": rec["lon"]}


def mapa(rows: list[dict[str, Any]], f: Filtros, k: int) -> dict[str, Any]:
    return {
        "interacciones": valor(_suma(rows), k),
        "por_tipo": lista(_contar(rows, lambda r: [r.get("tipo") or ""]), k, "interacciones", lambda c: {"tipo": c}),
        "por_entidad": lista(_contar(rows, lambda r: [r["entidad"]] if r.get("entidad") else []), k, "interacciones",
                             lambda c: {"entidad": c, "nombre": nombre_entidad(c)}),
        "por_sede": lista(_contar(rows, lambda r: [r["sede_id"]] if r.get("sede_id") else []), k, "interacciones",
                          _fila_sede),
        "por_municipio": lista(_contar(rows, lambda r: [r["codigo_dane"]] if r.get("codigo_dane") else []), k,
                               "interacciones", lugar),
        "lineas": lista(_contar(rows, lambda r: [r["linea"]] if r.get("linea") else []), k, "llamadas",
                        lambda c: {"linea": c}),
        "por_periodo": series(rows, f, "dia" if (f.hasta - f.desde).days <= 62 else "semana", k, "interacciones"),
    }
