"""Contrato de la API: el OpenAPI de FastAPI más los mensajes de WebSocket y SSE.

OpenAPI no describe WebSockets, así que los mensajes van como esquemas (`ClientMessage`, `ServerMessage`)
y `/v1/ws` aparece como una ruta documentada. El front genera sus tipos de aquí (apps/web: npm run gen:api).
El archivo publicado es contracts/openapi.json; tests/test_contract.py falla si se desfasa del código.
"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic import TypeAdapter

from app.schemas.ws import CONTRACT_VERSION, ClientMessage, ServerMessage

REF = "#/components/schemas/{model}"

WS_DESCRIPTION = """WebSocket para texto, voz y foto. Se abre con el header `Origin` de un dominio permitido.

1. Cliente: `start_session` → servidor: `session` (guarde `session_token`).
2. Opcional: `location` con coordenadas o código DANE; vale para toda la sesión.
3. Cliente: `text` (relato, foto o ambos) o `audio_chunk`… `audio_end`.
4. Servidor, en este orden: `status`* → `route_card` → `status` → `token`* → `done`.
   Si falta un dato: `status`* → `clarifying_question` → `done`; luego `text` con el mismo relato y `answers`.
   Con riesgo para la vida: `route_card` (líneas de emergencia) → `token` (texto fijo, sin IA) → `done`. Si algo falla: `error` → `done`.
5. `delete_session` borra la sesión (`session_deleted`).

Un mensaje inválido responde `error` con `bad_message` y la conexión sigue abierta.
Cada mensaje es un JSON de `ClientMessage` (cliente) o `ServerMessage` (servidor)."""

SSE_DESCRIPTION = """Mismo flujo que el WebSocket, sin voz. Cada evento es una línea `data: <ServerMessage>` seguida de
una línea en blanco. El primero es `session` y el último siempre `done`."""


def _message_schemas() -> dict[str, Any]:
    out: dict[str, Any] = {}
    # Lo que envía el cliente puede omitir los campos con valor por defecto; lo que envía el servidor los trae siempre.
    for name, typ, mode in (("ClientMessage", ClientMessage, "validation"), ("ServerMessage", ServerMessage, "serialization")):
        schema = TypeAdapter(typ).json_schema(ref_template=REF, mode=mode)
        defs = schema.pop("$defs", {})
        if mode == "serialization":  # el servidor envía todos los campos, también los que tienen valor por defecto
            for d in defs.values():
                if "properties" in d:
                    d["required"] = list(d["properties"])
        out.update(defs)
        out[name] = schema
    return out


def build(app: FastAPI) -> dict[str, Any]:
    spec = get_openapi(title=app.title, version=CONTRACT_VERSION, description=app.description, routes=app.routes)
    schemas = spec.setdefault("components", {}).setdefault("schemas", {})
    schemas.update(_message_schemas())  # mismos modelos; la versión de los mensajes dice qué llega siempre

    stream = spec["paths"]["/v1/chat/stream"]["post"]
    stream["description"] = SSE_DESCRIPTION
    stream["responses"]["200"]["content"] = {
        "text/event-stream": {"schema": {"$ref": REF.format(model="ServerMessage")}}}

    spec["paths"]["/v1/ws"] = {"get": {
        "tags": ["chat"], "summary": "WebSocket /v1/ws", "operationId": "websocket", "description": WS_DESCRIPTION,
        "responses": {"101": {"description": "Cambio a WebSocket. Mensajes: ClientMessage y ServerMessage.",
                              "content": {"application/json": {"schema": {"$ref": REF.format(model="ServerMessage")}}}}},
        "x-client-messages": {"$ref": REF.format(model="ClientMessage")},
    }}
    return spec


def install(app: FastAPI) -> None:
    def openapi() -> dict[str, Any]:
        if not app.openapi_schema:
            app.openapi_schema = build(app)
        return app.openapi_schema
    app.openapi = openapi  # type: ignore[method-assign]
