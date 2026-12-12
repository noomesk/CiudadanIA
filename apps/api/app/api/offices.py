"""GET /v1/offices · sedes cercanas por coordenadas o por municipio."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.db.local_store import get_store
from app.pipeline.locate import OFFICE_TYPES, from_directory, haversine_km, _office_from_inst
from app.schemas.models import Office

router = APIRouter(prefix="/v1", tags=["offices"])


@router.get("/offices", response_model=list[Office])
def offices(
    codigo: str = Query("PER", description="Código de puerta de la taxonomía (COM, INS, PER, CC, ...)"),
    lat: float | None = Query(None, ge=-5, le=14),
    lon: float | None = Query(None, ge=-82, le=-66),
    codigo_dane: str | None = Query(None, pattern=r"^\d{5}$"),
    limit: int = Query(3, ge=1, le=10),
) -> list[Office]:
    store = get_store()
    if codigo not in OFFICE_TYPES:
        raise HTTPException(404, f"Sin sedes para el código {codigo}")
    if lat is not None and lon is not None:
        types = set(OFFICE_TYPES[codigo])
        cands = [
            (haversine_km(lat, lon, r["lat"], r["lon"]), r)
            for r in store.instituciones
            if r["lat"] is not None and r.get("tipo_institucion") in types
        ]
        cands.sort(key=lambda x: x[0])
        return [_office_from_inst(r, codigo, d) for d, r in cands[:limit]]
    if codigo_dane:
        office = from_directory(store, [codigo], codigo_dane)
        return [office] if office else []
    raise HTTPException(422, "Envía lat y lon, o codigo_dane")
