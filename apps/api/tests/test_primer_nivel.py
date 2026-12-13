"""Capa de primer nivel (app/pipeline/primer_nivel.py): reglas 1, 2 y 3, y su registro en cada turno."""
import asyncio

import pytest

from app.llm.client import LLMError, MockLLM
from app.llm.fuentes_mcp import FuenteOficial
from app.pipeline import orchestrator, primer_nivel, verify_log
from app.rag.retriever import LexicalRetriever
from app.schemas.models import Extraction


def _run(store, llm, **kw):
    deps = orchestrator.Deps(store, llm, LexicalRetriever(store))

    async def go():
        return [m async for m in orchestrator.run(orchestrator.PipelineInput(**kw), deps)]
    return asyncio.run(go())


@pytest.fixture
def eventos(monkeypatch):
    """Los eventos de turno que se guardan (anonimizados; para auditar qué regla aplicó en `rules_applied`)."""
    from app.observability.anonymize import safe_event
    out: list[dict] = []
    monkeypatch.setattr(verify_log, "log_event", lambda e: out.append(safe_event(e)) if "rules_version" in e else None)
    return out


def _tipos(msgs):
    return [m.type for m in msgs]


# ---------------------------------------------------------------- Regla 1: ruta solo con problema claro
@pytest.mark.parametrize("texto,regla", [
    ("hola", "saludo"), ("Buenas noches", "saludo"), ("prueba", "saludo"), ("ok gracias", "saludo"),
    ("necesito ayuda", "vago"), ("tengo un problema", "vago"), ("necesito un abogado urgente", "vago"),
    ("Hola, quisiera hacer una consulta jurídica por favor", "vago"),
    ("me pueden ayudar con algo legal?", "vago"),
    ("asdfgh", "sin_sentido"), ("jajaja", "sin_sentido"), ("123", "sin_sentido"), ("???", "sin_sentido"),
])
def test_sin_problema_no_hay_ruta_solo_una_pregunta(store, eventos, texto, regla):
    assert primer_nivel.decidir(texto).regla == regla
    msgs = _run(store, MockLLM(store), text=texto)
    assert "route_card" not in _tipos(msgs) and "token" not in _tipos(msgs) and _tipos(msgs)[-1] == "done"
    q = next(m for m in msgs if m.type == "clarifying_question")
    assert q.questions[0].startswith(primer_nivel.PREGUNTA[regla]) and q.motivo == regla
    assert "usted" not in q.questions[0].lower()  # trato en tú
    assert not verify_log.abre_en_negativo(q.questions[0])  # R5: abre en afirmativo
    assert eventos[-1]["rules_applied"] == [f"primer_nivel:{regla}"] and eventos[-1]["primer_nivel"] == regla


@pytest.mark.parametrize("texto", ["El papá de mi hija no le da la cuota", "hola, me despidieron sin pagarme la liquidación",
                                   "Mi arrendador no me devuelve el depósito", "necesito un abogado porque me despidieron"])
def test_con_un_hecho_si_hay_relato(texto):
    assert primer_nivel.decidir(texto).regla == "relato"


def test_las_respuestas_cuentan(store):
    """El front reenvía el relato con `answers`: "hola" + "No sé" sigue sin problema; con un hecho ya hay ruta."""
    assert primer_nivel.decidir("hola", ["No sé"]).sin_ruta
    msgs = _run(store, MockLLM(store), text="hola", answers=["No sé"])
    assert "route_card" not in _tipos(msgs)
    msgs = _run(store, MockLLM(store), text="hola", answers=["El papá de mi hija no le da la cuota de alimentos"])
    assert "route_card" in _tipos(msgs)


def test_caso_claro_de_la_taxonomia_da_ruta_y_registra_la_regla(store, eventos):
    msgs = _run(store, MockLLM(store), text="El papá de mi hija no le da la cuota de alimentos", codigo_dane="11001")
    card = next(m.card for m in msgs if m.type == "route_card")
    assert card.submateria_id == "FAM01" and card.tipo == "coincidencia"
    assert "primer_nivel:relato" in eventos[-1]["rules_applied"]


class _SinProblema(MockLLM):
    """La IA dice que el mensaje no trae un problema concreto."""
    async def extract(self, relato, answers):
        ext = await super().extract(relato, answers)
        return ext.model_copy(update={"problema_claro": False})


def test_la_ia_tampoco_ve_problema_en_un_mensaje_corto(store, eventos):
    msgs = _run(store, _SinProblema(store), text="Quiero preguntarte por lo del otro día con la plata")
    assert "route_card" not in _tipos(msgs)
    q = next(m for m in msgs if m.type == "clarifying_question")
    assert q.motivo == "vago_llm" and eventos[-1]["rules_applied"] == ["primer_nivel:vago_llm"]


def test_un_relato_largo_no_lo_frena_la_ia(store):
    """La duda de la IA solo cuenta en mensajes cortos: un relato largo ya trae hechos."""
    relato = ("Hace tres meses entregué el apartamento que tenía arrendado en buen estado, con el paz y salvo de servicios, "
              "y el arrendador no me ha devuelto el depósito que le di al firmar el contrato")
    msgs = _run(store, _SinProblema(store), text=relato)
    assert "route_card" in _tipos(msgs)


# ---------------------------------------------------------------- Regla 2: violencia contra la persona, siempre
def test_me_estan_pegando_es_emergencia_sin_preguntas(store, eventos):
    msgs = _run(store, MockLLM(store), text="me están pegando")
    card = next(m.card for m in msgs if m.type == "route_card")
    assert card.submateria_id == "EMERGENCIA" and "123" in [l.numero for l in card.emergencia.lineas]
    assert [d.codigo for d in card.primera_puerta + card.otras_puertas] == ["FIS", "POL", "COM"]  # líneas y entidades
    assert "clarifying_question" not in _tipos(msgs)
    assert "primer_nivel:proteccion_urgente" in eventos[-1]["rules_applied"]


@pytest.mark.parametrize("texto", ["mi expareja me amenaza", "Mi pareja me humilla y me amenaza",
                                   "mi exesposo me pegaba y quiero el divorcio", "sufro violencia intrafamiliar",
                                   "mi jefe me acosa sexualmente"])
def test_violencia_contra_la_persona_da_ruta_con_lineas_y_sin_preguntas(store, eventos, texto):
    d = primer_nivel.decidir(texto)
    assert d.regla == "proteccion" and not d.sin_ruta  # gana sobre la regla 1
    msgs = _run(store, MockLLM(store), text=texto)
    assert "clarifying_question" not in _tipos(msgs)  # no se piden más datos antes de orientar
    card = next(m.card for m in msgs if m.type == "route_card")
    assert card.emergencia and "123" in [l.numero for l in card.emergencia.lineas]
    assert "primer_nivel:proteccion" in eventos[-1]["rules_applied"]


@pytest.mark.parametrize("texto", ["el arrendador me amenaza con demandarme", "mi jefe me amenazó con echarme",
                                   "No me amenaza, pero no paga la cuota", "nunca me pegaba, solo no paga",
                                   "me tocó pagar la multa"])
def test_amenazas_que_no_son_violencia_y_negaciones(texto):
    assert primer_nivel.decidir(texto).regla != "proteccion"


class _SinIA(MockLLM):
    async def extract(self, relato, answers):
        raise LLMError("caída")


def test_proteccion_no_depende_de_la_ia(store, eventos):
    """Sin la IA, la regla 2 igual entrega líneas y puertas de protección (antes: error y modo guiado)."""
    msgs = _run(store, _SinIA(store), text="mi expareja me amenaza")
    assert "error" not in _tipos(msgs)
    card = next(m.card for m in msgs if m.type == "route_card")
    assert card.emergencia and {"123"} <= {l.numero for l in card.emergencia.lineas} and card.primera_puerta
    assert "proteccion_sin_ia" in eventos[-1]["rules_applied"]
    # Sin violencia, la caída de la IA sigue siendo un error con modo guiado.
    msgs = _run(store, _SinIA(store), text="Mi arrendador no me devuelve el depósito")
    assert "error" in _tipos(msgs)


# ---------------------------------------------------------------- Regla 3: si la base no basta, Croma
class _FueraDeLaBase(MockLLM):
    name = "anthropic"
    client = object()  # lo que pide la consulta con Croma (fuentes_mcp.explicar está simulado)

    async def extract(self, relato, answers):
        return Extraction(submateria_id="FUERA_DE_ALCANCE", rama_id="", confianza=0.9, hechos=["dron retenido en aduana"],
                          busqueda="importación dron", problema_claro=True)


def test_caso_claro_fuera_de_la_base_va_a_croma(store, eventos, monkeypatch):
    from app.llm import fuentes_mcp
    pedido = {}

    async def primera(llm, card, relato, voice, habla):
        pedido["pregunta"] = relato
        await asyncio.sleep(0.05)
        return ("La DIAN atiende la retención de mercancías en la aduana. La norma es el Decreto 1165 de 2019. "
                "Eso es ilegal.", [FuenteOficial(titulo="Decreto 1165 de 2019", url="https://www.funcionpublica.gov.co/x", tipo="norma")])

    monkeypatch.setattr(fuentes_mcp, "disponible", lambda: True)
    monkeypatch.setattr(fuentes_mcp, "primera_respuesta", primera)
    msgs = _run(store, _FueraDeLaBase(store), text="La aduana me retuvo un dron que compré afuera y no me lo entregan",
                codigo_dane="11001")
    card = next(m.card for m in msgs if m.type == "route_card")
    texto = "".join(m.text for m in msgs if m.type == "token")
    assert "dron" in pedido["pregunta"] and card.tipo == "mas_cercano"
    assert "Decreto 1165 de 2019" in texto and "ilegal" not in texto  # verificado frase por frase
    # Respuesta parcial: la tarjeta y una primera frase salen antes de que Croma termine; luego sus fuentes.
    tipos = _tipos(msgs)
    assert tipos.index("route_card") < tipos.index("token") and "Lo más parecido" in msgs[tipos.index("token")].text
    fuentes = next(m for m in msgs if m.type == "fuentes").fuentes
    assert fuentes[0].titulo == "Decreto 1165 de 2019" and fuentes[0].url.startswith("https://")
    assert "primer_nivel:croma" in eventos[-1]["rules_applied"]


def test_sin_croma_queda_la_explicacion_normal_y_se_registra(store, eventos):
    msgs = _run(store, _FueraDeLaBase(store), text="La aduana me retuvo un dron que compré afuera y no me lo entregan",
                codigo_dane="11001")
    assert "route_card" in _tipos(msgs) and "token" in _tipos(msgs)
    assert "primer_nivel:croma_no_disponible" in eventos[-1]["rules_applied"]


def test_en_la_base_no_se_va_a_croma():
    assert not primer_nivel.necesita_croma("coincidencia", "FAM01")
    assert not primer_nivel.necesita_croma("mas_cercano", "ASESORIA")
    assert primer_nivel.necesita_croma("mas_cercano", "FUERA_DE_ALCANCE")


# ---------------------------------------------------------------- Preguntas con "delito"
@pytest.mark.parametrize("texto", ["¿Qué dice la ley sobre el delito de inasistencia alimentaria?",
                                   "Me robaron el celular, ¿dónde denuncio el delito?"])
def test_delito_no_es_saludo_ni_vago(texto):
    assert primer_nivel.decidir(texto).regla == "relato"
