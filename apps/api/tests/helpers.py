from app.schemas.models import Extraction


def make_ext(sid: str, conf: float = 0.9, **kw) -> Extraction:
    rama = sid[:3] if sid not in ("ASESORIA", "FUERA_DE_ALCANCE") else ""
    return Extraction(submateria_id=sid, rama_id=rama, confianza=conf, **kw)
