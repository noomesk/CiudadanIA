"""Paso 6 · Sede más cercana.

- Con lat/lon: distancia haversine en memoria sobre la matriz data/geo/salida/matriz_puntos_*.csv.
- Sin ubicación: datos del municipio en data/json/directorio_puertas.json (codigo_dane) y, si faltan, la matriz.
La sede es de la primera puerta. Si no hay una cerca, se ofrece la de otra puerta y la nota lo dice.
Nunca se inventa una dirección: si no hay dato, se devuelve None.
"""
from __future__ import annotations

import math

from app.db.local_store import LocalStore
from app.pipeline import contacto
from app.schemas.models import Office, RouteDecision

MAX_KM = 50.0  # más lejos que esto se prefiere otra puerta cercana
# Coordenadas que solo indican el pueblo, no la sede (data/geo/README.md).
APPROX = {"cabecera_municipal", "centro_poblado", "centroide_municipio"}
APPROX_PENALTY_KM = 5.0  # un punto aproximado no le gana a una sede ubicada de verdad

# Código -> prefijo de columnas en directorio_puertas.json (fuente preferida por la guía).
DIRECTORY_PREFIX = {"COM": "comisaria", "INS": "inspeccion", "PER": "personeria", "ALC": "alcaldia"}
DIRECTORY_NOTES = {
    "INS": "Datos de 2020: confirma la sede con la alcaldía.",  # data/guia_respuesta.md
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _usable(rec: dict, code: str) -> bool:
    name = rec["nombre"].upper()
    if "otro municipio" in rec["alerta"]:  # sede registrada en un municipio dudoso
        return False
    if code == "JCM" and "CIRCUITO" in name:  # la puerta es el juzgado municipal
        return False
    if code == "SNS" and "NOTARIADO" in name:  # error de la matriz: Supernotariado no es Supersalud
        return False
    return True


def _join(*notes: str) -> str:
    return " ".join(n.strip() for n in notes if n and n.strip())


def _office_from_rec(rec: dict, code: str, dist: float | None = None) -> Office:
    approx = rec["precision"] in APPROX
    office = Office(
        nombre=rec["nombre"], tipo=code, direccion=rec["direccion"], telefono=rec["telefono"],
        horario=rec["horario"], municipio=rec["municipio"], correo=rec["correo"],
        distancia_km=round(dist, 1) if dist is not None else None,
        lat=None if approx else rec["lat"], lon=None if approx else rec["lon"],
        mapa_url=rec["google_maps_busqueda"] if approx else rec["google_maps"],
        fuente=f"data/geo/salida/matriz_puntos (id {rec['id']}, {rec['fuente_registro']})",
        nota="La distancia es aproximada: confirme la dirección antes de ir." if approx and dist is not None else "",
        id=rec["id"],
    )
    return contacto.completar(office, rec.get("codigo_dane"), rec["precision"])


def nearest(store: LocalStore, code: str, lat: float, lon: float, limit: int = 1,
            max_km: float | None = None) -> list[Office]:
    cands = []
    for rec in store.sedes.get(code, []):
        if rec["lat"] is None or not _usable(rec, code):
            continue
        d = haversine_km(lat, lon, rec["lat"], rec["lon"])
        if max_km is None or d <= max_km:
            cands.append((d + (APPROX_PENALTY_KM if rec["precision"] in APPROX else 0), d, rec))
    cands.sort(key=lambda x: x[0])
    return [_office_from_rec(rec, code, d) for _, d, rec in cands[:limit]]


def from_directory(store: LocalStore, code: str, codigo_dane: str) -> Office | None:
    row = store.directorio.get(codigo_dane)
    if not row:
        return None
    if code == "JFA" and row.get("puerta_familia_juzgado"):
        return contacto.completar(Office(nombre=row["puerta_familia_juzgado"], tipo=code, municipio=row["municipio"],
                      fuente="data/json/directorio_puertas.json (puerta_familia_juzgado)",
                      correo=row.get("puerta_familia_correo", ""), nota=row.get("puerta_familia_nota", "")), codigo_dane)
    local = [r for r in store.sedes.get(code, []) if r["codigo_dane"] == codigo_dane and _usable(r, code)]
    many = (f"Hay {len(local)} sedes en su municipio: comparta su ubicación para ver la más cercana."
            if len(local) > 1 else "")
    prefix = DIRECTORY_PREFIX.get(code)
    if prefix:
        name = row.get(f"{prefix}_nombre") or row.get(f"{prefix}_principal") or ""
        addr = row.get(f"{prefix}_direccion", "")
        if name or addr:
            note = DIRECTORY_NOTES.get(code, "")
            if code == "PER" and row.get("personeria_validacion"):
                note = "Confirma el correo en la página de la alcaldía."  # data/guia_respuesta.md
            return contacto.completar(Office(nombre=name, tipo=code, direccion=addr, telefono=row.get(f"{prefix}_telefono", ""),
                          horario=row.get(f"{prefix}_horario", ""), municipio=row["municipio"],
                          fuente=f"data/json/directorio_puertas.json ({row.get(f'{prefix}_fuente', prefix)})",
                          nota=_join(note, many)), codigo_dane)
    if not local:
        return None
    office = _office_from_rec(local[0], code)
    return office.model_copy(update={"nota": _join(office.nota, many)})


def run(store: LocalStore, decision: RouteDecision, codigo_dane: str | None,
        lat: float | None, lon: float | None) -> Office | None:
    doors = [d.codigo for d in decision.primera_puerta]
    first = doors
    others = [d.codigo for d in decision.otras_puertas]
    if decision.remitir_a_persona:  # se le recomienda hablar con una persona: esa sede va primero
        first = ["PER", "CJU", *doors]

    def label(office: Office) -> Office:
        if office.tipo in doors:
            return office
        note = f"Esta sede es de otra puerta que también puede orientarle: {store.door_name(office.tipo)}."
        return office.model_copy(update={"nota": _join(note, office.nota)})

    if lat is not None and lon is not None:
        for codes, max_km in ((first, MAX_KM), (others, MAX_KM), (first, None)):
            for code in codes:
                if found := nearest(store, code, lat, lon, max_km=max_km):
                    return label(found[0])
    if codigo_dane:
        for codes in (first, others):
            for code in codes:
                if office := from_directory(store, code, codigo_dane):
                    return label(office)
    return None
