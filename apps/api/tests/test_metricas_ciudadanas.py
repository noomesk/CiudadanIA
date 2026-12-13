"""Métricas ciudadanas (contrato 1.12.0): registro por turno, agregados públicos con supresión, POST de eventos,
límites por IP, CORS abierto, tablero interno de /monitor y modo local sin ClickHouse."""
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import publico, security
from app.config import get_settings
from app.main import app
from app.observability import agregados, almacen, campos, meter, tablero
from app.observability.agregados import Filtros
from app.observability.almacen import BOGOTA, Local, normalizar
from app.observability.clickhouse import JsonlSink
from app.pipeline import locate, verify_log

HOY = datetime.now(BOGOTA).date()
RELATO = "Me llamo Ana Pérez, mi celular es 3001234567 y mi correo ana@correo.com. Mi expareja no paga la cuota de alimentos"


def _ts(dias_atras: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=dias_atras)).isoformat()


def _turno(**kw) -> dict:
    base = {"ts": _ts(), "session_hash": "s" * 16, "mode": "text", "via": "texto", "submateria_id": "FAM01",
            "primary_doors": ["CC", "COM"], "other_doors": ["JFA"], "codigo_dane": "11001", "clarify_count": 0,
            "rules_applied": ["primer_nivel:relato"], "latency_ms": {"total": 900}}
    return {**base, **kw}


@pytest.fixture
def archivos(tmp_path, monkeypatch):
    """Almacén local en archivos temporales, límites altos, caché vacía y sesiones en memoria nuevas."""
    ev, inter = tmp_path / "events.jsonl", tmp_path / "interacciones.jsonl"
    s = get_settings()
    monkeypatch.setattr(s, "metricas_por_minuto", 10_000)
    monkeypatch.setattr(s, "metricas_eventos_por_minuto", 10_000)
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())
    monkeypatch.setattr(publico, "get_almacen", lambda: Local(ev, inter))
    monkeypatch.setattr(publico, "get_interaction_sink", lambda: JsonlSink(inter))
    publico.limpiar_cache()

    def escribir(filas: list[dict], path=ev) -> None:
        with path.open("a", encoding="utf-8") as fh:
            for f in filas:
                fh.write(json.dumps(f, ensure_ascii=False) + "\n")
        publico.limpiar_cache()

    return SimpleNamespace(eventos=ev, interacciones=inter, escribir=escribir)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------- supresión (k-anonimato)

def test_counts_below_k_are_never_published():
    assert agregados.valor(0, 5) == 0 and agregados.valor(4, 5) == "<5" and agregados.valor(5, 5) == 5
    filas = agregados.lista(Counter({"A": 40, "B": 7, "C": 3, "D": 1}), 5, "n", lambda c: {"id": c})
    # C y D suman 4: no alcanza k, así que B (la más pequeña publicada) se junta en "otros" (supresión secundaria)
    assert filas == [{"id": "A", "n": 40}, {"id": "otros", "otros": True, "n": 11}]


def test_small_cells_cannot_be_recovered_by_subtracting_from_the_total():
    for conteos in ({"A": 9, "B": 1}, {"A": 20, "B": 6, "C": 2}, {"A": 3}, {"A": 4, "B": 4}):
        filas = agregados.lista(Counter(conteos), 5, "n", lambda c: {"id": c})
        publicados = [f for f in filas if not f.get("otros")]
        otros = [f for f in filas if f.get("otros")]
        assert all(f["n"] >= 5 for f in publicados)
        assert not otros or otros[0]["n"] == "<5" or otros[0]["n"] >= 5
        if otros and isinstance(otros[0]["n"], int):  # "otros" junta al menos dos celdas
            assert sum(1 for k, v in conteos.items() if k not in {f["id"] for f in publicados}) >= 2


def test_protection_cells_need_k10_inside_any_list():
    filas = agregados.lista(Counter({"FAM01": 30, "EMERGENCIA": 7, "LAB01": 6}), 5, "n", lambda c: {"id": c}, 10)
    assert filas == [{"id": "FAM01", "n": 30}, {"id": "otros", "otros": True, "n": 13}]
    m = agregados.materias([normalizar(_turno(submateria_id="EMERGENCIA")) for _ in range(7)]
                           + [normalizar(_turno()) for _ in range(6)], 5, 10)
    assert "EMERGENCIA" not in json.dumps(m["submaterias"]) and "EMERGENCIA" not in json.dumps(m["materias"])


def test_series_hide_small_periods_with_secondary_suppression():
    puntos = agregados.serie({"2026-12-01": 10, "2026-12-02": 2, "2026-12-03": 0, "2026-12-04": 6}, 5, "n")
    vals = {p["inicio"]: p["n"] for p in puntos}
    assert vals["2026-12-01"] == 10 and vals["2026-12-02"] == "<5" and vals["2026-12-03"] == 0
    assert vals["2026-12-04"] == "<5"  # 2 sola se despejaría restando del total: se oculta también la más pequeña


# ---------------------------------------------------------------- agregación y filtros

def _rows() -> list[dict]:
    filas = [_turno() for _ in range(6)]
    filas += [_turno(codigo_dane="05001", via="nota_voz", submateria_id="LAB01", primary_doors=["INT"],
                     other_doors=["JLA"]) for _ in range(5)]
    filas += [_turno(submateria_id="EMERGENCIA", primary_doors=["FIS"], other_doors=[], triage_triggered=True,
                     rules_applied=["triage", "primer_nivel:proteccion_urgente"]) for _ in range(12)]
    filas += [_turno(submateria_id="", primary_doors=[], other_doors=[], clarify_count=1,
                     rules_applied=["primer_nivel:saludo"]) for _ in range(2)]
    filas += [_turno(etapa="acuerdo_incumplido", calls={"croma:/co/suit/procedures-search/v1": 1}) for _ in range(5)]
    filas += [{"ts": _ts(), "mode": "curaduria", "resultado": "ok"}]  # no es una consulta
    return [normalizar(r) for r in filas if almacen.es_turno(normalizar(r))]


def test_summary_counts_turns_and_breakdowns():
    rows = _rows()
    r = agregados.resumen(rows, 5, 10)
    assert r["consultas"] == 30 and r["con_ruta"] == 28 and r["con_pregunta_de_aclaracion"] == "<5"
    assert r["proteccion_o_emergencia"] == 12 and r["con_croma"] == 5
    assert {f["canal"]: f["consultas"] for f in r["por_canal"]} == {"texto": 25, "voz": 5}
    # saludo (2) no alcanza k: se junta con la más pequeña publicada (proteccion_urgente, 12) en "otros"
    assert r["por_regla_primer_nivel"] == [{"regla": "relato", "consultas": 16},
                                           {"regla": "otros", "otros": True, "consultas": 14}]


def test_entities_materias_and_places_have_names_from_public_data():
    rows = _rows()
    e = agregados.entidades(rows, 5)
    primera = {f["entidad"]: f for f in e["primera"]}
    assert primera["CC"]["consultas"] == 11 and primera["FIS"]["consultas"] == 12 and primera["CC"]["nombre"]
    assert {f["entidad"]: f["consultas"] for f in e["siguientes"]}["JFA"] == 11
    assert any(p.get("de") == "CC" and p.get("a") == "JFA" for p in e["pasos"])
    m = agregados.materias(rows, 5)
    materias = {f["materia"]: f for f in m["materias"]}
    assert materias["FAM"]["consultas"] == 11 and materias["FAM"]["nombre"] == "Familia"
    assert materias["EMERGENCIA"]["nombre"].startswith("Protección")
    sub = {f["submateria"]: f for f in m["submaterias"]}
    assert sub["FAM01"]["materia"] == "FAM" and sub["FAM01"]["nombre"] == "Cuota de alimentos"
    lugares = agregados.municipios(rows, 5, "municipio")["lugares"]
    bog = next(f for f in lugares if f["codigo_dane"] == "11001")
    assert bog["consultas"] == 25 and bog["municipio"].startswith("BOGOT")
    deps = agregados.municipios(rows, 5, "departamento")["lugares"]
    assert {f["departamento_codigo"]: f["consultas"] for f in deps} == {"11": 25, "05": 5}


@pytest.mark.parametrize("filtro, esperado", [
    ({"municipio": "05001"}, 5), ({"departamento": "11"}, 25), ({"materia": "LAB"}, 5), ({"submateria": "FAM01"}, 11),
    ({"entidad": "JFA"}, 11), ({"canal": "voz"}, 5), ({"regla": "saludo"}, 2), ({"proteccion": True}, 12),
    ({"croma": True}, 5), ({"etapa": "acuerdo_incumplido"}, 5), ({"etapa": "ninguna"}, 25),
])
def test_filters(filtro, esperado):
    f = Filtros(desde=HOY - timedelta(days=1), hasta=HOY, **filtro)
    assert agregados._suma(agregados.filtrar(_rows(), f)) == esperado


# ---------------------------------------------------------------- registro por turno

def test_campos_derive_metrics_without_personal_data():
    ub = campos.ubicacion(None, 4.6097, -74.0817)  # centro de Bogotá
    assert ub == {"codigo_dane": "11001", "departamento": "11", "ubicacion": "coordenadas"}
    assert campos.ubicacion("05001") == {"codigo_dane": "05001", "departamento": "05", "ubicacion": "dane"}
    d = campos.derivar({"via": "voz_tiempo_real", "submateria_id": "LAB02", "rules_applied": ["primer_nivel:vago"],
                        "calls": {"croma:mcp:x": 1}})
    assert d["canal"] == "voz" and d["materia"] == "LAB" and d["primer_nivel"] == "vago" and d["croma"]
    assert campos.de_la_tarjeta(SimpleNamespace(otras_puertas=[SimpleNamespace(codigo="PER")], etapa="sin_acuerdo",
                                                contraparte_rol="empleador", acciones=["denunciar", "un texto libre!"])) \
        == {"other_doors": ["PER"], "etapa": "sin_acuerdo", "contraparte_rol": "empleador", "acciones": ["denunciar"]}


def test_a_turn_records_the_metric_fields_and_never_the_person(monkeypatch, client, tmp_path):
    path = tmp_path / "ev.jsonl"
    monkeypatch.setattr(verify_log, "get_sink", lambda: JsonlSink(path))
    r = client.post("/v1/chat/stream", json={"text": RELATO, "lat": 6.2442, "lon": -75.5812, "via": "nota_voz"})
    assert r.status_code == 200
    filas = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    ev = next(e for e in filas if e["mode"] not in campos.MODOS_NO_TURNO)
    assert ev["codigo_dane"] == "05001" and ev["departamento"] == "05" and ev["ubicacion"] == "coordenadas"
    assert ev["canal"] == "voz" and ev["materia"] == "FAM" and ev["primer_nivel"] == "relato"
    assert ev["proteccion"] is False and isinstance(ev["other_doors"], list) and "croma" in ev
    crudo = path.read_text(encoding="utf-8")
    for dato in ("Ana", "3001234567", "ana@correo.com", "6.2442", "-75.5812"):
        assert dato not in crudo
    # El rol de la contraparte (1.11.0) es una categoría permitida: "expareja" solo puede estar como ese valor,
    # nunca como parte del relato
    assert ev.get("contraparte_rol") in (None, "", "expareja")
    assert "expareja" not in crudo.replace('"contraparte_rol": "expareja"', "")


def test_metrics_know_the_first_level_rules_and_count_croma_only_when_consulted():
    # Reglas de la fase 3 (primer_nivel.py) que vienen solo en rules_applied
    for regla in ("mecanismo", "ajeno", "abogado_gratis", "amenaza_sin_contexto", "contraparte", "acuerdo"):
        assert campos.derivar({"rules_applied": [f"primer_nivel:{regla}"]})["primer_nivel"] == regla
    # primer_nivel.campos_evento: "usado" y "sin_respuesta" consultaron Croma; "no_disponible" no
    assert campos.derivar({"croma": "usado"})["croma"] is True
    assert campos.derivar({"croma": "sin_respuesta"})["croma"] is True
    assert campos.derivar({"croma": "no_disponible"})["croma"] is False
    # La tarjeta no pisa con vacío el rol ni las acciones que ya registró el primer nivel
    ev = {"contraparte_rol": "empleador", "acciones": ["llamar"]}
    ev.update(campos.de_la_tarjeta(SimpleNamespace(otras_puertas=[], etapa=None)))
    assert ev["contraparte_rol"] == "empleador" and ev["acciones"] == ["llamar"]


def test_meter_counts_claude_calls_latency_and_errors():
    m = meter.start()
    meter.tokens("claude-haiku-5-5", SimpleNamespace(input_tokens=10, output_tokens=5))
    meter.latency("croma", 120)
    from app.observability import usage

    usage.fallback("croma")
    assert m.llm_calls == {"claude-haiku-5-5": 1} and m.calls_ms == {"croma": 120} and m.calls_err == {"croma": 1}


def test_offices_carry_the_public_sede_id(store):
    office = locate.nearest(store, "COM", 4.6097, -74.0817)[0]
    assert office.id and publico.agregados.sede(office.id)[0] == "COM"


# ---------------------------------------------------------------- API pública

def test_public_endpoints_aggregate_and_suppress(archivos, client):
    archivos.escribir([_turno() for _ in range(7)] + [_turno(codigo_dane="05001", submateria_id="LAB01") for _ in range(6)]
                      + [_turno(codigo_dane="76001", submateria_id="LAB01") for _ in range(2)])
    r = client.get("/v1/publico/metricas/resumen")
    assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
    body = r.json()
    assert body["datos"]["consultas"] == 15 and body["meta"]["k_minimo"] == 5 and body["meta"]["fuente"] == "local"
    lugares = client.get("/v1/publico/metricas/municipios").json()["datos"]["lugares"]
    # Cali (2) no se publica; para que no se despeje restando, Medellín (6) va con ella en "otros"
    assert [(x["codigo_dane"], x["consultas"]) for x in lugares] == [("11001", 7), ("otros", 8)]
    serie = client.get("/v1/publico/metricas/series", params={"periodo": "semana"}).json()["datos"]
    assert serie["periodo"] == "semana" and all(date.fromisoformat(p["inicio"]).weekday() == 0 for p in serie["puntos"])
    lab = client.get("/v1/publico/metricas/materias", params={"materia": "LAB", "municipio": "76001"}).json()
    assert lab["datos"]["materias"][0]["consultas"] == "<5" and lab["meta"]["filtros"]["municipio"] == "76001"
    assert client.get("/v1/publico/metricas/entidades").json()["datos"]["primera"][0]["entidad"] in ("CC", "COM")


def test_protection_uses_k10_and_never_daily(archivos, client):
    archivos.escribir([_turno(submateria_id="EMERGENCIA", triage_triggered=True, triage_reasons=["violencia_sexual"],
                              rules_applied=["triage", "primer_nivel:proteccion_urgente"])
                       for _ in range(8)])
    body = client.get("/v1/publico/metricas/series", params={"proteccion": "true", "periodo": "dia"}).json()
    assert body["meta"]["k_minimo"] == 10 and body["datos"]["periodo"] == "semana"
    resumen = client.get("/v1/publico/metricas/resumen").json()["datos"]
    assert resumen["proteccion_o_emergencia"] == "<10"
    for otro in ({"regla": "proteccion_urgente"}, {"submateria": "EMERGENCIA"}, {"materia": "EMERGENCIA"}):
        body = client.get("/v1/publico/metricas/resumen", params=otro).json()
        assert body["meta"]["k_minimo"] == 10 and body["datos"]["consultas"] == "<10", otro
    assert "violencia_sexual" not in json.dumps(resumen)


def test_public_responses_never_leak_personal_data(archivos, client, monkeypatch):
    monkeypatch.setattr(verify_log, "get_sink", lambda: JsonlSink(archivos.eventos))
    for _ in range(6):
        assert client.post("/v1/chat/stream", json={"text": RELATO, "lat": 4.6097, "lon": -74.0817}).status_code == 200
    sesion = "a1b2c3d4e5f6a7b8c9d0"
    for _ in range(6):
        client.post("/v1/metricas/eventos", json={"tipo": "llamar_linea", "linea": "155", "sesion": sesion})
    publico.limpiar_cache()
    hashes = {json.loads(x).get("session_hash") for x in archivos.eventos.read_text(encoding="utf-8").splitlines()}
    hashes |= {json.loads(x).get("session_hash") for x in archivos.interacciones.read_text(encoding="utf-8").splitlines()}
    salida = ""
    for ruta in ("resumen", "series", "entidades", "materias", "municipios", "mapa"):
        r = client.get(f"/v1/publico/metricas/{ruta}")
        assert r.status_code == 200, ruta
        salida += r.text
    assert '"consultas":6' in salida.replace(" ", "")
    for dato in ("Ana", "3001234567", "ana@correo.com", "4.6097", "-74.0817", "expareja", "alimentos de", "testclient",
                 sesion, *(h for h in hashes if h)):
        assert dato not in salida, dato
    for campo in ("session", "triage_reasons", "codigo_dane\":\"\"", "\"lat\":4", "127.0.0.1"):
        i = salida.find(campo)
        assert i < 0, salida[max(0, i - 80):i + 80]


def test_public_get_has_open_cors_and_the_rest_does_not(archivos, client):
    r = client.get("/v1/publico/metricas/resumen", headers={"Origin": "https://datos.minjusticia.gov.co"})
    assert r.headers["access-control-allow-origin"] == "*"
    pre = client.options("/v1/publico/metricas/resumen", headers={
        "Origin": "https://otra.org", "Access-Control-Request-Method": "GET"})
    assert pre.status_code == 204 and pre.headers["access-control-allow-origin"] == "*"
    r = client.get("/health", headers={"Origin": "https://otra.org"})
    assert "access-control-allow-origin" not in r.headers


def test_public_get_validates_parameters(archivos, client):
    assert client.get("/v1/publico/metricas/resumen", params={"municipio": "Bogota"}).status_code == 422
    assert client.get("/v1/publico/metricas/resumen", params={"desde": "2026-12-10", "hasta": "2026-12-01"}).status_code == 422
    assert client.get("/v1/publico/metricas/resumen", params={"desde": "2024-01-01", "hasta": "2026-01-01"}).status_code == 422
    assert client.get("/v1/publico/metricas/resumen", params={"regla": "inventada"}).status_code == 422


def test_public_get_is_rate_limited_per_ip(archivos, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "metricas_por_minuto", 3)
    codes = [client.get("/v1/publico/metricas/resumen").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_public_metrics_can_be_turned_off(archivos, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "metricas_publicas", False)
    assert client.get("/v1/publico/metricas/resumen").status_code == 404
    assert client.post("/v1/metricas/eventos", json={"tipo": "abrir_puertas"}).status_code == 404


def test_503_when_the_store_does_not_answer(archivos, client, monkeypatch):
    monkeypatch.setattr(publico, "get_almacen", lambda: SimpleNamespace(nombre="clickhouse", turnos=lambda d, h: None))
    assert client.get("/v1/publico/metricas/resumen").status_code == 503


# ---------------------------------------------------------------- POST de eventos

def test_events_are_validated_strictly(archivos, client, store):
    sede_id, rec = next((r["id"], r) for r in store.sedes["COM"] if r.get("codigo_dane"))
    ok = [{"tipo": "abrir_puertas"}, {"tipo": "clic_mapa", "entidad": "COM", "codigo_dane": "11001"},
          {"tipo": "clic_sede", "sede_id": sede_id, "sesion": "f47ac10b-58cc-4372-a567-0e02b2c3d479"},
          {"tipo": "llamar_linea", "linea": "155"}]
    for body in ok:
        r = client.post("/v1/metricas/eventos", json=body)
        assert r.status_code == 202 and r.json() == {"registrado": True}, body
    malos = [{"tipo": "otro"}, {"tipo": "abrir_puertas", "texto": "me pegan"}, {"tipo": "clic_mapa", "entidad": "XYZ"},
             {"tipo": "clic_sede", "sede_id": "NOEXISTE"}, {"tipo": "clic_sede"}, {"tipo": "llamar_linea"},
             {"tipo": "llamar_linea", "linea": "3001234567"}, {"tipo": "clic_mapa", "codigo_dane": "99999"},
             {"tipo": "clic_mapa", "lat": 4.6, "lon": -74.0}, {"tipo": "abrir_puertas", "sesion": "corto"},
             {"tipo": "clic_sede", "sede_id": sede_id, "entidad": "FIS"}]
    for body in malos:
        assert client.post("/v1/metricas/eventos", json=body).status_code == 422, body
    guardados = [json.loads(x) for x in archivos.interacciones.read_text(encoding="utf-8").splitlines()]
    assert len(guardados) == 4
    sede = guardados[2]
    assert sede["entidad"] == "COM" and sede["codigo_dane"] == rec["codigo_dane"].zfill(5)
    assert sede["session_hash"] and "f47ac10b" not in json.dumps(guardados)


def test_events_from_other_origins_are_refused(archivos, client):
    r = client.post("/v1/metricas/eventos", json={"tipo": "abrir_puertas"}, headers={"Origin": "https://malo.org"})
    assert r.status_code == 403
    r = client.post("/v1/metricas/eventos", json={"tipo": "abrir_puertas"}, headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 202


def test_events_are_rate_limited_per_ip(archivos, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "metricas_eventos_por_minuto", 2)
    codes = [client.post("/v1/metricas/eventos", json={"tipo": "abrir_puertas"}).status_code for _ in range(3)]
    assert codes == [202, 202, 429]


def test_map_endpoint_shows_the_public_sede_location(archivos, client, store):
    sede_id = next(r["id"] for r in store.sedes["CC"] if r["lat"] is not None and r.get("codigo_dane"))
    for _ in range(6):
        client.post("/v1/metricas/eventos", json={"tipo": "clic_sede", "sede_id": sede_id})
    for _ in range(2):
        client.post("/v1/metricas/eventos", json={"tipo": "llamar_linea", "linea": "123"})
    publico.limpiar_cache()
    d = client.get("/v1/publico/metricas/mapa").json()["datos"]
    assert d["interacciones"] == 8
    sede = d["por_sede"][0]
    assert sede["sede_id"] == sede_id and sede["entidad"] == "CC" and sede["lat"] is not None and sede["municipio"]
    assert d["lineas"] == [{"linea": "otros", "otros": True, "llamadas": "<5"}]
    solo = client.get("/v1/publico/metricas/mapa", params={"tipo": "llamar_linea"}).json()["datos"]
    assert solo["interacciones"] == "<5"


# ---------------------------------------------------------------- tablero interno y modo local

def test_dashboard_is_computed_locally_without_clickhouse():
    ahora = datetime.now(BOGOTA)
    filas = [normalizar(r) for r in [
        _turno(session_hash="a" * 16, calls={"croma:/co/suit/procedures-search/v1": 2}, calls_ms={"croma": 800},
               llm_calls={"claude-haiku-5-5": 2}, tokens={"claude-haiku-5-5|in": 100}, cost_usd=0.01,
               latency_ms={"total": 1000, "extract": 300}),
        _turno(session_hash="a" * 16, latency_ms={"total": 3000}, calls_err={"anthropic": 1}, error_code="llm_unavailable"),
        _turno(ts=_ts(2), session_hash="b" * 16, clarify_count=1, primary_doors=[], rules_applied=["primer_nivel:vago"]),
        _turno(session_hash="a" * 16, rules_applied=["primer_nivel:relato", "primer_nivel:croma"], contraparte_rol="empleador",
               acciones=["denunciar"]),
        {"ts": _ts(), "mode": "voz", "resultado": "cache", "latency_ms": {"total": 40}},
        {"ts": _ts(), "mode": "voz", "resultado": "generado", "latency_ms": {"total": 4000}},
        {"ts": _ts(), "mode": "voz", "resultado": "no_disponible"},
        {"ts": _ts(), "mode": "explicar", "resultado": "rehacer_ruta"},
        {"ts": _ts(), "mode": "curaduria", "resultado": "alta"},
    ]]
    t = tablero.calcular(filas, ahora)
    assert t["uso"]["turnos"] == 4 and t["uso"]["casos"] == 2 and t["uso"]["sesiones_activas"] == 1
    assert sum(x["n"] for x in t["uso"]["casos_nuevos_por_dia"]) == 2
    assert t["proceso"]["preguntas_de_aclaracion"] == 1 and t["proceso"]["rutas_dadas"] == 3
    assert t["proceso"]["rehacer_ruta"] == 1 and {"regla": "vago", "n": 1} in t["proceso"]["primer_nivel"]
    assert t["proceso"]["croma_regla_3"] == [{"resultado": "croma", "n": 1}]
    assert t["proceso"]["contraparte_rol"] == [{"rol": "empleador", "n": 1}]
    assert t["croma"]["llamadas"] == 2 and t["croma"]["latencia_p50_ms"] == 400
    assert t["claude"]["llamadas"] == [{"modelo": "claude-haiku-5-5", "n": 2}] and t["claude"]["errores"] == 1
    assert t["voz"] == {**t["voz"], "audios": 3, "cache": 1, "generados": 1, "errores": 1}
    total = next(x for x in t["latencias"] if x["paso"] == "total")
    assert total["p50_ms"] == 900 and total["p95_ms"] == 3000  # 900, 900, 1000, 3000
    assert "a" * 16 not in json.dumps(t)


def test_monitor_shows_the_dashboard_from_the_local_file(archivos, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "monitor_password", "clave-de-prueba")
    from app.api import monitor

    monkeypatch.setattr(monitor, "get_almacen", lambda: Local(archivos.eventos, archivos.interacciones))
    archivos.escribir([_turno() for _ in range(3)])
    assert client.get("/monitor/datos").status_code == 401
    assert client.get("/monitor/datos", auth=("monitor", "otra")).status_code == 401
    r = client.get("/monitor/datos", auth=("monitor", "clave-de-prueba"))
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert d["clickhouse_configurado"] is False and d["tablero"]["fuente"] == "local"
    assert d["tablero"]["uso"]["turnos"] == 3
    assert "Tablero de uso y proceso" in client.get("/monitor", auth=("monitor", "clave-de-prueba")).text


def test_monitor_dashboard_is_hidden_without_password(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "monitor_password", "")
    assert client.get("/monitor/datos").status_code == 404


def test_local_store_skips_bad_lines_and_old_rows(tmp_path):
    ev = tmp_path / "e.jsonl"
    ev.write_text("no es json\n" + json.dumps({"ts": _ts(), "mode": "text", "submateria_id": "PEN01",
                                                "rules_applied": ["primer_nivel:relato"]}) + "\n", encoding="utf-8")
    rows = Local(ev, tmp_path / "nada.jsonl").turnos(HOY - timedelta(days=1), HOY)
    assert len(rows) == 1 and rows[0]["materia"] == "PEN" and rows[0]["canal"] == "texto"
    assert Local(ev, tmp_path / "nada.jsonl").interacciones(HOY, HOY) == []


def test_clickhouse_reader_groups_without_session_hash(monkeypatch):
    sent = {}

    def fake_post(url, auth, timeout, params):
        sent.update(params)
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"data": [
            {"dia": HOY.isoformat(), "mode": "text", "submateria_id": "FAM01", "primary_doors": ["CC"], "_n": 7,
             "croma_llamada": 1, "pregunta": 0}]})

    monkeypatch.setattr(almacen.httpx, "post", fake_post)
    rows = almacen.ClickHouse("http://ch", "u", "p").turnos(HOY, HOY)
    assert rows[0]["_n"] == 7 and rows[0]["croma"] and rows[0]["materia"] == "FAM"
    assert "session_hash" not in sent["query"] and "GROUP BY" in sent["query"]
    assert sent["param_desde"] == HOY.isoformat()


def test_explicar_is_recorded_without_the_question(client, monkeypatch):
    sent = []
    monkeypatch.setattr(verify_log, "get_sink", lambda: SimpleNamespace(emit=sent.append))
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())
    card = {"submateria_id": "FAM01", "submateria": "Cuota de alimentos", "rama": "Familia", "certeza": "alta",
            "primera_puerta": [{"codigo": "ICBF", "nombre": "Defensoría de familia (ICBF)"}],
            "si_no_hay_acuerdo": "Juzgado de familia (o municipal donde no hay)"}
    r = client.post("/v1/explicar", json={"pregunta": "Ya concilié pero no ha cumplido", "card": card})
    assert r.status_code == 200 and r.json()["rehacer_ruta"]
    assert client.post("/v1/explicar", json={"pregunta": "", "card": card}).status_code == 422
    ev = [e for e in sent if e.get("mode") == "explicar"]
    assert [e["resultado"] for e in ev] == ["rehacer_ruta", "error_422"]
    assert "concili" not in json.dumps(ev) and all(e["latency_ms"]["total"] >= 0 for e in ev)


def test_voice_requests_are_recorded_without_the_text(client, monkeypatch):
    sent = []
    monkeypatch.setattr(verify_log, "get_sink", lambda: SimpleNamespace(emit=sent.append))
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())
    monkeypatch.setattr(get_settings(), "voz_url", "")
    r = client.post("/v1/voz", json={"texto": "Vaya a la comisaría de familia", "session_token": "tok-secreto-123"})
    assert r.status_code == 503
    ev = [e for e in sent if e.get("mode") == "voz"]
    assert len(ev) == 1 and ev[0]["resultado"] == "no_configurada"
    assert "comisar" not in json.dumps(ev) and "tok-secreto-123" not in json.dumps(ev)


def test_monitor_muestra_impacto_y_toques_exactos(archivos, client, monkeypatch):
    """/monitor trae lo mismo que la API pública, pero sin suprimir (es interno): 2 consultas y 1 toque se ven."""
    monkeypatch.setattr(get_settings(), "monitor_password", "clave-de-prueba")
    from app.api import monitor

    monkeypatch.setattr(monitor, "get_almacen", lambda: Local(archivos.eventos, archivos.interacciones))
    archivos.escribir([_turno() for _ in range(2)])
    archivos.escribir([{"ts": _ts(), "tipo": "llamar_linea", "entidad": "", "sede_id": "", "codigo_dane": "",
                        "departamento": "", "linea": "155", "session_hash": "x" * 16}], archivos.interacciones)
    i = client.get("/monitor/datos?horas=24", auth=("monitor", "clave-de-prueba")).json()["impacto"]
    assert i["resumen"]["consultas"] == 2 and i["toques"]["interacciones"] == 1
    assert i["entidades"]["primera"][0]["consultas"] == 2 and i["toques"]["lineas"] == [{"linea": "155", "llamadas": 1}]
    assert "<" not in json.dumps(i)  # nada suprimido
    # La API pública, con los mismos datos, sí suprime
    assert client.get("/v1/publico/metricas/resumen").json()["datos"]["consultas"] == "<5"
    assert "Impacto ciudadano" in client.get("/monitor", auth=("monitor", "clave-de-prueba")).text


def test_sql_del_tablero_filtra_por_la_columna_y_no_por_el_alias():
    """En ClickHouse, "toString(ts) AS ts" tapa la columna: "WHERE ts >= now()" comparaba texto con fecha y /monitor
    decía "El almacén de eventos no respondió". El filtro y el orden van sobre e.ts."""
    assert "WHERE e.ts >=" in almacen.SQL_FILAS and "ORDER BY e.ts" in almacen.SQL_FILAS
