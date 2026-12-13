"""Avance del caso: "ya concilié y no cumplió" cambia a la puerta siguiente (si_no_hay_acuerdo)."""
import pytest
from fastapi.testclient import TestClient

from app.api import explicar, security
from app.db.local_store import get_store
from app.main import app
from app.pipeline import etapa, route
from app.schemas.models import Extraction


@pytest.mark.parametrize("texto,esperado", [
    ("Ya conciliamos en la defensoría pero el papá no cumple con la cuota", "acuerdo_incumplido"),
    ("Hicimos un acuerdo en el centro de conciliación y dejó de pagar", "acuerdo_incumplido"),
    ("Le fijaron la cuota y no paga desde hace tres meses", "acuerdo_incumplido"),
    ("Fuimos a conciliar pero no hubo acuerdo", "sin_acuerdo"),
    ("Nos citaron a la audiencia y él no se presentó", "sin_acuerdo"),
    ("El papá de mi hijo no paga la cuota", None),            # primera vez: la ruta normal (conciliar)
    ("Quiero conciliar con mi expareja", None),
])
def test_detecta_el_avance(texto, esperado):
    assert etapa.detectar(texto) == esperado


def _decision(relato: str, answers: list[str] = ()):
    store = get_store()
    ext = Extraction(submateria_id="FAM01", rama_id="FAM", confianza=0.9, hechos=["cuota de alimentos"], busqueda="cuota alimentos")
    texto = " ".join([relato, *answers])
    return etapa.aplicar(store, route.run(store, ext, texto), etapa.detectar(texto))


def test_alimentos_ya_conciliado_e_incumplido_va_al_juzgado_de_familia():
    antes = _decision("El papá de mi hijo no paga la cuota de alimentos")
    assert [p.codigo for p in antes.primera_puerta] == ["ICBF", "CC"] and antes.etapa is None
    d = _decision("El papá de mi hijo no paga la cuota de alimentos", ["Ya conciliamos en la defensoría y no cumplió"])
    assert [p.codigo for p in d.primera_puerta] == ["JFA"] and d.etapa == "acuerdo_incumplido"
    assert {"ICBF", "CC"} <= {p.codigo for p in d.otras_puertas}
    assert d.que_llevar[0].startswith("Acta de conciliación") and "conciliar" in d.conciliacion_previa
    assert any("Fiscalía" in n for n in d.notas)  # la regla de incumplimiento también ve lo que se agregó
    assert any(r.startswith("etapa:acuerdo_incumplido") for r in d.reglas_aplicadas)


def test_sin_puerta_siguiente_la_ruta_no_cambia():
    store = get_store()
    ext = Extraction(submateria_id="FAM01", rama_id="FAM", confianza=0.9, hechos=["x"], busqueda="x")
    d = route.run(store, ext, "no hubo acuerdo").model_copy(update={"si_no_hay_acuerdo": None})
    assert etapa.aplicar(store, d, "sin_acuerdo") == d


def test_explicar_pide_rehacer_la_ruta(monkeypatch):
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())
    card = {"submateria_id": "FAM01", "submateria": "Cuota de alimentos", "rama": "Familia", "certeza": "alta",
            "paso_previo": None, "conciliacion_previa": "requisito", "primera_puerta": [{"codigo": "ICBF", "nombre": "Defensoría de familia (ICBF)"}],
            "otras_puertas": [], "si_no_hay_acuerdo": "Juzgado de familia (o municipal donde no hay)", "que_llevar": [],
            "normas": [], "notas": [], "preguntas": [], "fuentes": [], "remitir_a_persona": None, "estado_validacion": "", "aviso": ""}
    with TestClient(app) as c:
        body = c.post("/v1/explicar", json={"pregunta": "Ya concilié pero no ha cumplido", "card": card}).json()
        assert body["rehacer_ruta"] and "juzgado de familia" in body["respuesta"] and body["seccion"] == "puertas"
        # Con la ruta ya en esa etapa, la misma frase es una pregunta normal.
        monkeypatch.setattr(explicar, "get_llm", lambda: _Fake())
        body = c.post("/v1/explicar", json={"pregunta": "Ya concilié pero no ha cumplido", "card": {**card, "etapa": "acuerdo_incumplido"}}).json()
        assert not body["rehacer_ruta"]


class _Fake:
    async def explain(self, *a, **k):
        from app.llm.schemas import ExplicacionLLM
        return ExplicacionLLM(respuesta="Ve al juzgado de familia.", nuevo_caso=False)


@pytest.mark.parametrize("texto", ["¿Qué dice la sentencia si no pago?", "¿Qué pasa si no hay acuerdo?",
                                   "Mi hermano no se presentó a trabajar y no le pagan"])
def test_preguntas_hipoteticas_no_son_avance_del_caso(texto):
    from app.pipeline.etapa import detectar
    assert detectar(texto) is None


@pytest.mark.parametrize("texto,esperado", [
    ("Ya agoté la conciliación con mi exjefe y nada", "sin_acuerdo"),
    ("Ya fuimos a la inspección de trabajo y no hubo arreglo", "sin_acuerdo"),
    ("Tengo la constancia de no acuerdo, ¿y ahora?", "sin_acuerdo"),
    ("Ya intenté conciliar y no se pudo", "sin_acuerdo"),
    ("El papá no fue a la citación de la comisaría", "sin_acuerdo"),
    ("Conciliamos la cuota y no está pagando", "acuerdo_incumplido"),
    ("¿Qué hago si ya concilié y no paga?", "acuerdo_incumplido"),
    ("¿Qué pasa si no hay acuerdo en la conciliación?", None),
    ("No estoy de acuerdo con la liquidación", None),
])
def test_conciliacion_agotada_dicha_de_muchas_formas(texto, esperado):
    assert etapa.detectar(texto) == esperado


def test_laboral_avisa_que_los_derechos_ciertos_no_se_concilian():
    store = get_store()
    for sid in ("LAB01", "LAB03", "LAB04", "LAB05"):
        assert "ciertos e indiscutibles" in store.submaterias[sid]["nota"]


def test_plantilla_desarrolla_las_puertas_paralelas():
    from app.pipeline.compose import template_text
    from app.schemas.models import Door, RouteCard
    card = RouteCard(submateria_id="FAM01", submateria="Cuota de alimentos", rama="Familia", certeza="alta",
                     primera_puerta=[Door(codigo="CC", nombre="Centro de conciliación")],
                     otras_puertas=[Door(codigo="CF", nombre="Comisaría de familia", que_atiende="Alimentos, custodia y visitas")])
    assert "Comisaría de familia: Alimentos, custodia y visitas" in template_text(card)


@pytest.mark.parametrize("texto,esperado", [
    # Una pregunta corta delante no borra el hecho que viene después (regresión del corte por pregunta).
    ("¿Qué hago? No hubo acuerdo en la conciliación con el papá de mi hijo", "sin_acuerdo"),
    ("¿Cómo cobro? En la conciliación acordamos la cuota y no paga", "acuerdo_incumplido"),
    ("que hago no hubo acuerdo en la conciliacion", "sin_acuerdo"),  # sin signos, como llega de la voz
    # Frases restauradas (Edwin, 13-dic). Sin el tipo de acuerdo no mueven la ruta: se pregunta (fase 3, punto 8).
    ("Acordamos que me pagaba 300 mil y no ha pagado", None),
    ("Quedamos en que me pagaba y no ha pagado", None),
    ("La sentencia fijó la cuota y no paga", "acuerdo_incumplido"),
    ("El acuerdo dice que paga cada mes y no cumple", None),
    ("Quedamos en que me pagaba y no ha pagado. Fue en un acta de conciliación", "acuerdo_incumplido"),
    ("Acordamos la cuota y no paga. Ante un juzgado u otra entidad", "acuerdo_incumplido"),
    ("Quedamos en que me pagaba y no ha pagado. Fue de palabra", None),
])
def test_pregunta_con_hechos_y_frases_restauradas(texto, esperado):
    assert etapa.detectar(texto) == esperado


def test_con_puente_del_motor_el_avance_igual_mueve_la_ruta():
    """El puente FAM04 -> FX04 cambia las puertas; el avance ("no hubo acuerdo") se aplica encima y no se pierde."""
    from app.pipeline import entiapp
    store = get_store()
    ext = Extraction(submateria_id="FAM04", rama_id="FAM", confianza=0.9, hechos=["divorcio"], busqueda="divorcio")
    texto = "Mi esposo y yo queremos divorciarnos. Fuimos a conciliar y no hubo acuerdo"
    hs = ["estado_vinculo=casados", "quiere=terminar", "acuerdo_en_todo=no"]
    paso = etapa.detectar(texto)
    d = etapa.aplicar(store, route.run(store, ext, texto), paso)
    r = entiapp.ruta("FAM04", texto, hs)
    d = entiapp.aplicar_puente(d, r, store)
    assert r["puente_desde"] and d.si_no_hay_acuerdo  # el puente ya no lo borra
    d = etapa.aplicar(store, d, paso)
    assert [p.codigo for p in d.primera_puerta] == ["JFA"] and d.etapa == "sin_acuerdo"
    assert len([n for n in d.notas if n.startswith("Con la constancia")]) == 1  # aplicar dos veces no repite la nota
