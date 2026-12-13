"""POST /v1/explicar: preguntas de seguimiento sobre la ruta ya entregada (LLM simulado, sin red)."""
import pytest

from app.pipeline import verify_log
from fastapi.testclient import TestClient

from app.api import explicar, security
from app.llm.schemas import ExplicacionLLM
from app.main import app
from app.schemas.models import Door, RouteCard


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())
    with TestClient(app) as c:
        yield c


def _card() -> dict:
    return RouteCard(submateria_id="CIV01", submateria="Arriendo", rama="Civil", certeza="alta",
                     primera_puerta=[Door(codigo="CC", nombre="Centro de conciliación")],
                     que_llevar=["Contrato de arriendo", "Recibos de pago"]).model_dump()


class FakeLLM:
    def __init__(self, out: ExplicacionLLM):
        self.out, self.calls = out, []

    async def explain(self, card, pregunta, historial, voice=False, habla=""):
        self.calls.append({"pregunta": pregunta, "historial": historial, "voice": voice, "habla": habla})
        return self.out


def test_responde_con_la_tarjeta_y_pasa_voz_habla_e_historial(client, monkeypatch):
    llm = FakeLLM(ExplicacionLLM(respuesta="Conciliar es sentarse a hablar con un conciliador. Lleve el contrato.",
                                 nuevo_caso=False, seccion="conciliacion"))
    monkeypatch.setattr(explicar, "get_llm", lambda: llm)
    r = client.post("/v1/explicar", json={"pregunta": " ¿Qué es conciliar? ", "card": _card(), "via": "voz_tiempo_real",
                                          "habla": "paisa", "trato": "tu",
                                          "historial": [{"pregunta": "¿Dónde?", "respuesta": "En el centro."}]})
    assert r.status_code == 200
    assert r.json() == {"respuesta": "Conciliar es sentarse a hablar con un conciliador. Lleve el contrato.",
                        "nuevo_caso": False, "emergencia": None, "seccion": "conciliacion", "fuentes": [], "rehacer_ruta": False,
                        # 1.11.0: "¿qué es conciliar?" lleva a la parte de conciliar en "Tus puertas"
                        "acciones": [{"tipo": "ir", "destino": "puertas", "datos": {}},
                                     {"tipo": "resaltar", "destino": "conciliacion", "datos": {}}]}
    c = llm.calls[0]
    assert c["pregunta"] == "¿Qué es conciliar?" and c["voice"] and c["habla"] == "paisa; trato: tu"
    assert c["historial"] == [{"pregunta": "¿Dónde?", "respuesta": "En el centro."}]


def test_quita_frases_con_telefonos_o_normas_que_no_estan_en_la_tarjeta(client, monkeypatch):
    out = ExplicacionLLM(respuesta="Vaya al centro de conciliación. Llame al 601 555 1234. Según el artículo 35 de la Ley 640 de 2001 debe ir.",
                         nuevo_caso=False)
    monkeypatch.setattr(explicar, "get_llm", lambda: FakeLLM(out))
    assert client.post("/v1/explicar", json={"pregunta": "¿A dónde voy?", "card": _card()}).json()["respuesta"] == \
        "Vaya al centro de conciliación."


def test_peligro_responde_las_lineas_sin_modelo(client, monkeypatch):
    llm = FakeLLM(ExplicacionLLM(respuesta="no", nuevo_caso=False))
    monkeypatch.setattr(explicar, "get_llm", lambda: llm)
    body = client.post("/v1/explicar", json={"pregunta": "Es que mi pareja me quiere matar", "card": _card()}).json()
    assert body["nuevo_caso"] and "123" in body["respuesta"] and body["emergencia"]["lineas"][0]["tel_url"]
    assert llm.calls == []


def test_ia_caida_da_503_con_mensaje(client, monkeypatch):
    class Caida:
        async def explain(self, *a, **k):
            raise explicar.LLMError("x")
    monkeypatch.setattr(explicar, "get_llm", lambda: Caida())
    r = client.post("/v1/explicar", json={"pregunta": "¿Qué llevo?", "card": _card()})
    assert r.status_code == 503 and "consultorio" in r.json()["detail"]


def test_limites(client, monkeypatch):
    monkeypatch.setattr(explicar.get_settings(), "explicar_por_minuto", 2)
    body = {"pregunta": "¿Qué llevo?", "card": _card()}
    assert [client.post("/v1/explicar", json=body).status_code for _ in range(3)] == [200, 200, 429]
    assert client.post("/v1/explicar", json={**body, "pregunta": "x" * 501}).status_code == 422
    assert client.post("/v1/explicar", json={**body, "pregunta": "   "}).status_code == 422


def test_llm_simulado_responde_con_la_puerta(client):
    r = client.post("/v1/explicar", json={"pregunta": "No entendí", "card": _card()})
    assert r.status_code == 200 and "Centro de conciliación" in r.json()["respuesta"]


def test_en_voz_como_mucho_cuatro_frases(client, monkeypatch):
    largo = " ".join(f"Frase número {i}." for i in range(1, 8))
    monkeypatch.setattr(explicar, "get_llm", lambda: FakeLLM(ExplicacionLLM(respuesta=largo, nuevo_caso=False)))
    body = {"pregunta": "Explícame", "card": _card()}
    assert client.post("/v1/explicar", json={**body, "via": "voz_tiempo_real"}).json()["respuesta"].count(".") == 4
    assert client.post("/v1/explicar", json=body).json()["respuesta"].count(".") == 7


def test_caso_nuevo_no_lleva_a_ninguna_seccion(client, monkeypatch):
    llm = FakeLLM(ExplicacionLLM(respuesta="Eso es otro tema; lo reviso como un caso nuevo.", nuevo_caso=True, seccion="sede"))
    monkeypatch.setattr(explicar, "get_llm", lambda: llm)
    body = client.post("/v1/explicar", json={"pregunta": "Y mi jefe no me paga", "card": _card()}).json()
    assert body["nuevo_caso"] and body["seccion"] is None


class _ConCliente(FakeLLM):
    client = object()


def test_pregunta_por_leyes_consulta_croma_por_mcp_y_devuelve_las_fuentes_citadas(client, monkeypatch):
    from app.llm import fuentes_mcp
    from app.llm.fuentes_mcp import FuenteOficial

    async def mcp(llm, card, pregunta, historial, voice, habla):
        return ("Tu caso se rige por la Ley 820 de 2003, sobre arrendamiento de vivienda urbana. "
                "También la sentencia T-153 de 2026 habla del tema. La Ley 999 de 2020 dice otra cosa."), [
            FuenteOficial(titulo="Ley 820 de 2003", url="https://www.funcionpublica.gov.co/n?i=1", tipo="norma"),
            FuenteOficial(titulo="T-153/26", url="https://www.corteconstitucional.gov.co/relatoria/2026/T-153-26.htm", tipo="sentencia"),
            FuenteOficial(titulo="Ley 1708 de 2014", url="https://www.funcionpublica.gov.co/n?i=2", tipo="norma")]
    monkeypatch.setattr(fuentes_mcp, "disponible", lambda: True)
    monkeypatch.setattr(fuentes_mcp, "explicar", mcp)
    monkeypatch.setattr(explicar, "get_llm", lambda: _ConCliente(ExplicacionLLM(respuesta="no", nuevo_caso=False)))
    body = client.post("/v1/explicar", json={"pregunta": "¿Qué ley me respalda?", "card": _card()}).json()
    # La frase con una norma que no salió de las fuentes oficiales se quita; solo se devuelven las citadas.
    assert "999" not in body["respuesta"] and "Ley 820 de 2003" in body["respuesta"]
    assert [f["titulo"] for f in body["fuentes"]] == ["Ley 820 de 2003", "T-153/26"]
    assert body["seccion"] == "explicacion" and not body["nuevo_caso"]


def test_si_croma_falla_responde_con_la_tarjeta(client, monkeypatch):
    from app.llm import fuentes_mcp
    from app.llm.client import LLMError

    async def falla(*a, **k):
        raise LLMError("TimeoutError")
    monkeypatch.setattr(fuentes_mcp, "disponible", lambda: True)
    monkeypatch.setattr(fuentes_mcp, "explicar", falla)
    llm = _ConCliente(ExplicacionLLM(respuesta="Tu ruta trae la Ley 820 de 2003.", nuevo_caso=False))
    monkeypatch.setattr(explicar, "get_llm", lambda: llm)
    card = {**_card(), "normas": ["Ley 820 de 2003"]}
    r = client.post("/v1/explicar", json={"pregunta": "¿Qué norma aplica?", "card": card})
    assert r.status_code == 200 and r.json()["fuentes"] == [] and llm.calls


def test_respuesta_sin_markdown_ni_articulos():
    from app.api.explicar import _limpia
    assert _limpia("Normas:\n\n- **Ley 1751 de 2015**: salud.\n- Ley 1122 de 2007 art. 41, modificada.") == \
        "Normas: Ley 1751 de 2015: salud. Ley 1122 de 2007, modificada."


@pytest.mark.parametrize("pregunta", ["¿Eso es legal?", "¿Es ilegal lo que hizo mi jefe?", "¿Mi arrendador cometió un delito?",
                                      "¿Voy a ganar?", "¿Tengo la razón?", "¿eso es delito?", "¿Está permitido que me descuenten?"])
def test_pedir_que_califique_da_respuesta_fija_sin_ia(client, monkeypatch, pregunta):
    llm = FakeLLM(ExplicacionLLM(respuesta="Sí, es legal.", nuevo_caso=False))
    monkeypatch.setattr(explicar, "get_llm", lambda: llm)
    body = client.post("/v1/explicar", json={"pregunta": pregunta, "card": _card()}).json()
    r = body["respuesta"].lower()
    # R5 (Derecho): en afirmativo; quién decide y con qué criterio, una vez, y enseguida la acción siguiente
    assert r.startswith("si algo está permitido y cómo termina lo decide la autoridad") and "consultorio jurídico" in r
    assert "tu siguiente paso es ir a" in r and not verify_log.abre_en_negativo(body["respuesta"])
    for vetada in ("delito", "ilegal", "es legal", "vas a ganar", "razón"):
        assert vetada not in r


@pytest.mark.parametrize("pregunta", ["¿Qué tengo que llevar?", "¿Qué ley me respalda?", "¿Necesito asesoría legal?",
                                      "¿Dónde queda la inspección?",
                                      "¿Qué dice la ley sobre el delito de inasistencia alimentaria?",
                                      "¿Dónde denuncio el delito de hurto?"])
def test_preguntas_normales_no_se_toman_como_calificar(pregunta):
    assert not explicar.pide_calificar(pregunta)
