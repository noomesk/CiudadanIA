"""Cliente mínimo de Supabase (PostgREST) con httpx.

Solo se usa si DB_BACKEND=supabase. Evita depender del SDK `supabase` para
mantener la instalación liviana. Las tablas están en db/migrations/.
"""
from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings


class SupabaseClient:
    def __init__(self, url: str | None = None, key: str | None = None) -> None:
        s = get_settings()
        self.url = (url or s.supabase_url).rstrip("/")
        self.key = key or s.supabase_service_key
        if not self.url or not self.key:
            raise RuntimeError("Faltan SUPABASE_URL o SUPABASE_SERVICE_KEY")
        self._headers = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}

    def insert(self, table: str, rows: list[dict[str, Any]], upsert: bool = True) -> None:
        headers = dict(self._headers)
        if upsert:
            headers["Prefer"] = "resolution=merge-duplicates"
        r = httpx.post(f"{self.url}/rest/v1/{table}", headers=headers, json=rows, timeout=60)
        r.raise_for_status()

    def rpc(self, fn: str, params: dict[str, Any]) -> Any:
        """Llama funciones SQL, p. ej. `nearest_offices` o `match_documents` (ver migrations)."""
        r = httpx.post(f"{self.url}/rest/v1/rpc/{fn}", headers=self._headers, json=params, timeout=30)
        r.raise_for_status()
        return r.json()
