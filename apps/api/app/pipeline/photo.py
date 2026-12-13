"""Foto de un documento (specs 00 R2 y 03 R1.3): un modelo con visión dice qué es, sin datos personales.

La imagen vive solo en memoria durante la consulta: no va a Redis, Postgres, ClickHouse, logs ni a Croma o Jev.
"""
from __future__ import annotations

import base64
import binascii

from app.observability.anonymize import scrub
from app.schemas.models import Photo, PhotoReading

MAX_BYTES = 1_500_000
_MAGIC = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG", "image/webp": b"RIFF"}


class PhotoError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code)
        self.code, self.message = code, message


def check(photo: Photo) -> None:
    try:
        raw = base64.b64decode(photo.base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise PhotoError("bad_photo", "No pudimos abrir la foto. Tómela de nuevo.") from exc
    if len(raw) > MAX_BYTES:
        raise PhotoError("photo_too_big", "La foto pesa mucho. Envíela con menos tamaño.")
    if not raw.startswith(_MAGIC[photo.mime]):
        raise PhotoError("bad_photo", "Ese archivo no es una foto que podamos leer.")


def clean(r: PhotoReading) -> PhotoReading:
    return PhotoReading(tipo_documento=scrub(r.tipo_documento)[:120], entidad_emisora=scrub(r.entidad_emisora)[:120],
                        asunto_general=scrub(r.asunto_general)[:400], menciona_plazo=r.menciona_plazo)


def as_text(r: PhotoReading) -> str:
    quien = f", emitido por {r.entidad_emisora}" if r.entidad_emisora else ""
    return f"Recibí este documento: {r.tipo_documento}{quien}. Trata de: {r.asunto_general}"
