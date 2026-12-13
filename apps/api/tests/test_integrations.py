"""Redis, Jev y Croma con respuestas simuladas: lo que importa es qué pasa cuando fallan o dudan."""
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.api import security
from app.integrations import croma, jev
from app.integrations.redis_store import RedisStore
from app.pipeline import contrast, orchestrator, retrieve, route
from app.pipeline.contrast import cap_confidence
from app.rag.retriever import Doc, LexicalRetriever
from tests.helpers import make_ext


class BrokenRedis:
    calls = 0

    async def get(self, *_a, **_k):
        self.calls += 1
        raise RedisConnectionError("caído")

    expire = set = get

    def pipeline(self, **_k):
        raise RedisConnectionError("caído")


async def test_sessions_survive_redis_down(monkeypatch):
    client = BrokenRedis()
    monkeypatch.setattr(security, "get_redis", lambda store=RedisStore(client): store)
    s = security.Sessions()
    token = await s.ensure(None)
    assert await s.ensure(token) == token and await s.allow(token)
    assert client.calls == 1  # tras el primer fallo no insiste en cada consulta


async def test_rate_limit_in_memory(monkeypatch):
    monkeypatch.setattr(security.get_settings(), "rate_limit_per_min", 2)
    s = security.Sessions()
    token = await s.ensure(None)
    assert [await s.allow(token) for _ in range(3)] == [True, True, False]


@pytest.mark.parametrize("fit,expected", [(None, 0.9), (0.85, 0.9), (0.6, 0.79), (0.2, 0.55)])
def test_jev_only_lowers_confidence(fit, expected):
    assert cap_confidence(make_ext("FAM01", conf=0.9), fit).confianza == expected
    assert cap_confidence(make_ext("FAM01", conf=0.4), fit).confianza == 0.4


@pytest.mark.parametrize("url,ok", [
    ("https://www.gov.co/ficha-tramites-y-servicios/T4076", True), ("https://dian.gov.co/x", True),
    ("http://www.gov.co/x", False), ("https://gov.co.malo.com/x", False), ("https://migov.co/x", False), (None, False)])
def test_only_official_urls(url, ok):
    assert croma.is_official(url) is ok


def _doc(i: str, autoridad: str = "DIAN") -> Doc:
    return Doc(id=i, title=f"Guía {i}", url="", normas="", requisitos="", categoria="", score=1, ref=i, autoridad=autoridad)


async def test_without_jev_nothing_unconfirmed_is_shown(monkeypatch):
    async def down(*_a):
        return None
    monkeypatch.setattr(jev, "ask", down)
    ext = make_ext("FUERA_DE_ALCANCE", hechos=["quiere declarar renta"], busqueda="declaración de renta")
    assert await contrast.official(ext, [_doc("a")], []) == ([], [])


async def test_out_of_taxonomy_uses_confirmed_guides(store, mock_llm, monkeypatch):
    async def ask(state, questions):
        return {k: 0.95 if "Guía a" in q["instructions"] else 0.1 for k, q in questions.items()}

    class Guides(LexicalRetriever):
        def search(self, *a, **k):
            return [_doc("a"), _doc("b", "Otra")]

    monkeypatch.setattr(jev, "ask", ask)
    ext = make_ext("FUERA_DE_ALCANCE", hechos=["quiere declarar renta"], busqueda="declaración de renta")
    deps = orchestrator.Deps(store, mock_llm, Guides(store))
    ev = await orchestrator.gather_evidence(deps, ext, "relato")
    card = orchestrator.assemble_card(route.run(store, ev.ext, "relato"), ev, None)
    assert any("Guía a" in n and "DIAN" in n for n in card.notas) and not any("Guía b" in n for n in card.notas)


async def test_external_search_never_gets_the_story(store):
    class Spy(LexicalRetriever):
        external = True

        def search(self, query, *a, **k):
            self.query = query
            return []

    spy = Spy(store)
    retrieve.run(spy, store, make_ext("CIV02", hechos=["le deben plata"]), "me llamo Ana y vivo en la calle 5")
    assert "Ana" not in spy.query and "le deben plata" in spy.query
    retrieve.run(spy, store, make_ext("CIV02"), "me llamo Ana")
    assert "Ana" not in spy.query
