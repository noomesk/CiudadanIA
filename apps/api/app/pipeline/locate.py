"""Paso 6 · Sede más cercana.

- Con lat/lon: distancia haversine en memoria sobre las sedes de LegalApp con coordenadas
  (en Supabase se usa la función `nearest_offices` de PostGIS).
- Sin ubicación: datos del municipio en data/json/directorio_puertas.json (codigo_dane).
Nunca se inventa una dirección: si no hay dato, se devuelve None.
"""
from __future__ import annotations

import math

from app.db.local_store import LocalStore
from app.schemas.models import Office, RouteDecision
from app.utils.text import norm

# Código de puerta (taxonomía) -> tipo_institucion en legalapp_instituciones.
# Es un mapeo de nombres de datos, no contenido jurídico. CEQ se omite: sin datos de contacto.
OFFICE_TYPES: dict[str, list[str]] = {
    "COM": ["COMISARÍA DE FAMILIA"],
    "ICBF": ["DEFENSORÍA DE FAMILIA", "INSTITUTO COLOMBIANO DE BIENESTAR FAMILIAR ICBF"],
    "INS": ["INSPECCIÓN DE POLICÍA"],
    "PER": ["PERSONERÍA MUNICIPAL"],
    "CJ": ["CASA DE JUSTICIA", "CENTRO DE CONVIVENCIA CIUDADANA"],
    "CC": ["CENTRO DE CONCILIACIÓN"],
    "CJU": ["CONSULTORIO JURÍDICO"],
    "NOT": ["NOTARÍA"],
    "JFA": ["JUZGADO DE FAMILIA", "JUZGADO PROMISCUO MUNICIPAL"],
    "JCM": ["JUZGADO CIVIL", "JUZGADO PROMISCUO MUNICIPAL", "JUZGADO DE PEQUEÑAS CAUSAS"],
    "JLA": ["JUZGADO LABORAL"],
    "ITR": ["INSPECCIÓN DE TRABAJO"],
    "FIS": ["FISCALÍA GENERAL DE LA NACIÓN.DENUNCIAS-"],
    "DEF": ["DEFENSORÍA DEL PUEBLO"],
    "PRO": ["PROCURADURÍA GENERAL DE LA NACIÓN"],
    "ALC": ["ALCALDÍA MUNICIPAL"],
    "TTO": ["SECRETARIA DE TRANSITO MUNICIPAL O DISTRITAL", "OFICINA DE TRÁNSITO"],
    "SSM": ["SECRETARIA DE SALUD"],
    "SED": ["SECRETARIA DE EDUCACION"],
    "REG": ["REGISTRADURIA NACIONAL DEL ESTADO CIVIL"],
    "UV": ["UNIDAD ADMINISTRATIVA ESPECIAL PARA LA ATENCIÓN Y "],
    "URT": ["UNIDAD DE RESTITUCIÓN DE TIERRAS"],
    "ANT": ["AGENCIA NACIONAL DE TIERRAS"],
    "MIG": ["MIGRACIÓN COLOMBIA"],
    "CAR": ["CORPORACIÓN AUTONÓMA REGIONAL"],
    "SSP": ["SUPERINTENDENCIA DE SERVICIOS PÚBLICOS"],
}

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


def _office_from_inst(rec: dict, code: str, dist: float | None = None) -> Office:
    return Office(
        nombre=rec.get("nombre", ""), tipo=code, direccion=rec.get("direccion", ""),
        telefono=rec.get("telefono", ""), horario=rec.get("horario", ""), municipio=rec.get("municipio", ""),
        distancia_km=round(dist, 1) if dist is not None else None,
        fuente=f"data/json/legalapp_instituciones (id {rec.get('id')}, modificado {rec.get('modificado', '')})",
    )


def nearest(store: LocalStore, codes: list[str], lat: float, lon: float) -> Office | None:
    for code in codes:
        types = set(OFFICE_TYPES.get(code, []))
        if not types:
            continue
        best, best_d = None, float("inf")
        for rec in store.instituciones:
            if rec["lat"] is None or rec.get("tipo_institucion") not in types:
                continue
            d = haversine_km(lat, lon, rec["lat"], rec["lon"])
            if d < best_d:
                best, best_d = rec, d
        if best is not None:
            return _office_from_inst(best, code, best_d)
    return None


def from_directory(store: LocalStore, codes: list[str], codigo_dane: str) -> Office | None:
    row = store.directorio.get(codigo_dane)
    if not row:
        return None
    for code in codes:
        if code == "JFA" and row.get("puerta_familia_juzgado"):
            return Office(nombre=row["puerta_familia_juzgado"], tipo=code, municipio=row["municipio"],
                          fuente="data/json/directorio_puertas.json (puerta_familia_juzgado)",
                          nota=row.get("puerta_familia_nota", "") + (f" Correo: {row['puerta_familia_correo']}"
                                                                     if row.get("puerta_familia_correo") else ""))
        prefix = DIRECTORY_PREFIX.get(code)
        if prefix:
            name = row.get(f"{prefix}_nombre") or row.get(f"{prefix}_principal") or ""
            addr = row.get(f"{prefix}_direccion", "")
            if name or addr:
                note = DIRECTORY_NOTES.get(code, "")
                if code == "PER" and row.get("personeria_validacion"):
                    note = "Confirma el correo en la página de la alcaldía."  # data/guia_respuesta.md
                return Office(nombre=name, tipo=code, direccion=addr, telefono=row.get(f"{prefix}_telefono", ""),
                              horario=row.get(f"{prefix}_horario", ""), municipio=row["municipio"],
                              fuente=f"data/json/directorio_puertas.json ({row.get(f'{prefix}_fuente', prefix)})",
                              nota=note)
        types = set(OFFICE_TYPES.get(code, []))
        if types:
            muni = norm(row["municipio"])
            for rec in store.instituciones:
                if rec.get("tipo_institucion") in types and norm(rec.get("municipio")) == muni:
                    return _office_from_inst(rec, code)
    return None


def run(store: LocalStore, decision: RouteDecision, codigo_dane: str | None,
        lat: float | None, lon: float | None) -> Office | None:
    codes = [d.codigo for d in decision.primera_puerta + decision.otras_puertas]
    if decision.remitir_a_persona:
        codes = ["PER", "CJU", *codes]
    if lat is not None and lon is not None:
        office = nearest(store, codes, lat, lon)
        if office:
            return office
    if codigo_dane:
        return from_directory(store, codes, codigo_dane)
    return None
