"""Casos que crecen (spec 05): solo se guarda lo que el código comprueba contra la evidencia oficial."""
import pytest

from app.db import postgres
from app.db.local_store import get_store
from app.integrations import croma
from app.llm.client import MockLLM
from app.pipeline import enrich, refine
from app.schemas.caso import AutoridadPropuesta, CasoPropuesta
from app.schemas.models import RouteDecision
from tests.helpers import make_ext

PAGE = "https://www.invima.gov.co/registro-sanitario"
NORM = {"titulo": "Resolución 2674 de 2013", "asunto": "requisitos sanitarios", "derogada": False,
        "url": "https://sidn.ramajudicial.gov.co/x.pdf"}
EVIDENCE = {"tramites": [], "paginas": [{"entidad": "Instituto Nacional de Vigilancia de Medicamentos y Alimentos",
                                         "titulo": "Registro sanitario", "url": PAGE}],
            "normas": [NORM, {"titulo": "Decreto 3075 de 1997", "asunto": "", "derogada": True, "url": "https://sidn.ramajudicial.gov.co/y"}]}


def _prop(**over) -> CasoPropuesta:
    a = {"nombre": "Instituto Nacional de Vigilancia de Medicamentos y Alimentos", "tipo_entidad": "salud",
         "para_que_sirve": "Expide el registro sanitario.", "norma_aplicable": NORM["titulo"], "evidencia_url": PAGE}
    return CasoPropuesta(tema="Vender mermeladas caseras", categoria="CIV", palabras_clave=["mermelada", "vender"],
                         casos_ejemplo=["Quiero vender lo que preparo en casa"],
                         autoridades=[AutoridadPropuesta(**{**a, **over})])


def _ext(**kw):
    return make_ext("FUERA_DE_ALCANCE", busqueda="registro sanitario alimentos", hechos=["vender comida"], **kw)


def test_verified_case_keeps_official_entity_and_valid_norm():
    store = get_store()
    caso, dropped = enrich.verify(_prop(), EVIDENCE, _ext(), store, [], ["gov_pages_search"])
    assert caso is not None and dropped == 0
    assert caso.categoria in store.ramas and caso.estado == "verificado_auto"
    assert caso.autoridades[0].norma_url == NORM["url"] and PAGE in caso.fuente.urls


@pytest.mark.parametrize("over, why", [
    ({"evidencia_url": "https://www.invima.gov.co/otra"}, "url que no está en la evidencia"),
    ({"nombre": "Superintendencia de Industria y Comercio"}, "entidad que la página no nombra"),
    ({"evidencia_url": "https://invima.com/registro"}, "dominio no oficial"),
])
def test_unverifiable_authority_is_dropped(over, why):
    caso, dropped = enrich.verify(_prop(**over), EVIDENCE, _ext(), get_store(), [], [])
    assert caso is None and dropped == 1, why


def test_repealed_or_invented_norm_is_dropped_but_authority_stays():
    for norma in ("Decreto 3075 de 1997", "Ley 9999 de 2030"):
        caso, dropped = enrich.verify(_prop(norma_aplicable=norma), EVIDENCE, _ext(), get_store(), [], [])
        assert caso is not None and dropped == 1
        assert caso.autoridades[0].norma_aplicable == "" and caso.autoridades[0].norma_url == ""


def test_category_must_be_from_the_closed_list():
    caso, _ = enrich.verify(_prop().model_copy(update={"categoria": "INVENTADA"}), EVIDENCE, _ext(), get_store(), [], [])
    assert caso is None


def test_same_entity_matching():
    assert enrich.same_entity("INVIMA", "INVIMA - Instituto Nacional de Vigilancia")
    assert enrich.same_entity("Superintendencia de Industria y Comercio", "SUPERINTENDENCIA DE INDUSTRIA Y COMERCIO")
    assert not enrich.same_entity("Policía Nacional", "Superintendencia de Salud")


@pytest.fixture
def offline(monkeypatch):
    """Croma, Voyage y Postgres falsos: se registra lo que se habría guardado."""
    saved, logged = [], []
    monkeypatch.setattr(refine, "enabled", lambda: True)
    monkeypatch.setattr(enrich, "get_redis", lambda: None)
    monkeypatch.setattr(refine, "embed", lambda text, kind, t: "[0.1]")
    monkeypatch.setattr(postgres, "nearest_case", lambda v: None)
    monkeypatch.setattr(postgres, "save_case", lambda *a: saved.append(a))
    monkeypatch.setattr(postgres, "log_enrichment", logged.append)

    async def pages(q, **kw):
        return [croma.Page(id="1", titulo="Registro sanitario", entidad="INVIMA", url=PAGE)]

    async def norms(q, **kw):
        return [croma.Norm(id="N1", titulo=NORM["titulo"], url=NORM["url"])]

    async def nothing(q, **kw):
        return []

    for name, fn in (("search_pages", pages), ("search_norms", norms), ("search_rulings", nothing),
                     ("search_procedures", nothing)):
        monkeypatch.setattr(croma, name, fn)
    return saved, logged


async def test_run_saves_a_new_case_and_logs_it(offline):
    saved, logged = offline
    row = await enrich.run(_ext(), MockLLM(), get_store())
    assert row["resultado"] == "nuevo" and row["caso_id"].startswith("caso:") and row["autoridades"] == 1
    assert len(saved) == 1 and saved[0][2] == "croma:enriquecimiento" and logged == [row]
    assert "vender comida" not in saved[0][1]  # nada del relato ni de los hechos se guarda


async def test_near_duplicate_becomes_a_new_version(offline, monkeypatch):
    monkeypatch.setattr(postgres, "nearest_case", lambda v: ("caso:abc", 0.95))
    row = await enrich.run(_ext(), MockLLM(), get_store())
    assert row["resultado"] == "version_nueva" and row["caso_id"] == "caso:abc"


async def test_without_official_source_nothing_is_saved(offline, monkeypatch):
    saved, _ = offline

    async def nothing(q, **kw):
        return []

    monkeypatch.setattr(croma, "search_pages", nothing)
    row = await enrich.run(_ext(), MockLLM(), get_store())
    assert row["resultado"] == "sin_fuente_oficial" and saved == []


async def test_one_enrichment_per_topic_at_a_time(offline):
    enrich._running.add(enrich.key(_ext()))
    try:
        assert await enrich.run(_ext(), MockLLM(), get_store()) is None
    finally:
        enrich._running.clear()


def test_saved_case_routes_the_next_person():
    caso, _ = enrich.verify(_prop(), EVIDENCE, _ext(), get_store(), [], [])
    proc = refine._row({"id": "caso:abc", "version": 2, "datos": caso.model_dump()})
    assert proc.caso and refine.verified(proc)
    decision = RouteDecision(submateria_id="FUERA_DE_ALCANCE", submateria="", rama="", certeza="baja", paso_previo=None,
                             conciliacion_previa="", primera_puerta=[], otras_puertas=[], si_no_hay_acuerdo=None,
                             normas=[], estado_validacion="")
    out = refine.apply(decision, proc)
    assert out.primera_puerta[0].nombre.startswith("Instituto Nacional") and out.normas == [NORM["titulo"]]
    assert "versión 2" in out.estado_validacion and out.tramite.ref == "casos_verificados caso:abc v2"
