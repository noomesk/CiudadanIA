"""Fuentes oficiales en la tarjeta (1.9.0), cuándo se consulta Croma y las citas de Croma por MCP."""
from app.config import get_settings
from app.db.local_store import get_store
from app.llm.fuentes_mcp import FuenteOficial, citadas, pide_fuentes
from app.pipeline import contrast, retrieve
from app.rag.retriever import Doc
from app.schemas.models import Extraction, Source


def _ext(**kw) -> Extraction:
    base = dict(submateria_id="SSO01", rama_id="SSO", confianza=0.9, hechos=["eps no autoriza"], busqueda="eps autorizacion")
    return Extraction(**{**base, **kw})


def test_la_tarjeta_trae_sentencias_ancla_y_normas_con_enlace_oficial():
    store = get_store()
    oficiales = retrieve.official_sources(store.submaterias["SSO01"])
    assert oficiales and all(s.url.startswith("https://") and ".gov.co" in s.url for s in oficiales)
    assert any(s.titulo.startswith("Función Pública · ") for s in oficiales)
    js = retrieve.anchors(store, "SSO01")
    assert js and js[0].numero and "corteconstitucional.gov.co" in js[0].url and js[0].resumen
    assert [j.fecha for j in js] == sorted((j.fecha for j in js), reverse=True)


def test_legalapp_solo_si_no_hay_fuentes_oficiales():
    doc = Doc(id="1", title="Guía", url="https://legalapp.gov.co/x", normas="", requisitos="", categoria="", score=1.0, ref="legalapp")
    con = retrieve.Retrieved(sources=[Source(titulo="Función Pública · Ley 1", ref="x", url="https://www.funcionpublica.gov.co/a")], docs=[doc])
    sin = retrieve.Retrieved(sources=[Source(titulo="Taxonomía", ref="x")], docs=[doc])
    assert not any("LegalApp" in s.titulo for s in con.all_sources())
    assert any("LegalApp" in s.titulo for s in sin.all_sources())


def test_cuando_se_consulta_croma(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "croma_encaje_min", 0.65)
    monkeypatch.setattr(s, "croma_confianza_min", 0.8)
    assert contrast.needs_official(_ext(submateria_id="FUERA_DE_ALCANCE"), 0.99)
    assert contrast.needs_official(_ext(), 0.6) and not contrast.needs_official(_ext(), 0.7)
    # Sin Jev: con confianza alta basta la taxonomía; con confianza media se busca en fuentes oficiales.
    assert not contrast.needs_official(_ext(confianza=0.9), None)
    assert contrast.needs_official(_ext(confianza=0.7), None)


def test_citadas_reconoce_normas_y_sentencias_escritas_de_varias_formas():
    cands = [FuenteOficial(titulo="Ley 820 de 2003", url="https://a.gov.co/1", tipo="norma"),
             FuenteOficial(titulo="T-153/26", url="https://b.gov.co/2", tipo="sentencia"),
             FuenteOficial(titulo="Ley 1708 de 2014", url="https://c.gov.co/3", tipo="norma")]
    out = citadas("Según la ley 820 de 2003 y la sentencia T-153 de 2026.", cands)
    assert [c.titulo for c in out] == ["Ley 820 de 2003", "T-153/26"]


def test_preguntas_que_piden_fuentes():
    assert pide_fuentes("¿Qué ley me protege?") and pide_fuentes("¿hay jurisprudencia?")
    assert pide_fuentes("¿Qué dice la Corte Constitucional?")
    assert not pide_fuentes("¿Dónde queda?") and not pide_fuentes("No entiendo qué es conciliar")


def test_sin_jev_se_usa_un_caso_muy_parecido_de_la_base(monkeypatch):
    import asyncio
    from app.integrations.croma import Procedure
    from app.pipeline import contrast as c

    async def sin_jev(*a, **k):
        return None
    monkeypatch.setattr(c.jev, "ask", sin_jev)
    monkeypatch.setattr(get_settings(), "base_similitud_min", 0.85)
    cerca = Procedure(id="caso:1", nombre="A", entidad="X", url="https://a.gov.co", similitud=0.91)
    lejos = Procedure(id="caso:2", nombre="B", entidad="Y", url="https://b.gov.co", similitud=0.6)
    croma = Procedure(id="9", nombre="C", entidad="Z", url="https://c.gov.co")
    _, procs = asyncio.run(c.official(_ext(), [], [lejos, cerca, croma]))
    assert [p.id for p in procs] == ["caso:1"]


def test_la_misma_pregunta_dicha_distinto_usa_la_misma_respuesta_guardada():
    from app.api.explicar import _clave_fuentes
    from app.schemas.models import RouteCard
    card = RouteCard(submateria_id="SSO01", submateria="Salud", rama="Salud", certeza="alta")
    a = _clave_fuentes(card, "¿Hay sentencias de la Corte sobre mi caso?", False)
    assert a == _clave_fuentes(card, "hay sentencias sobre mi caso de la corte", False)
    assert a != _clave_fuentes(card, "¿Qué ley me respalda?", False)
    assert a != _clave_fuentes(card.model_copy(update={"submateria_id": "CIV01"}), "¿Hay sentencias de la Corte sobre mi caso?", False)
