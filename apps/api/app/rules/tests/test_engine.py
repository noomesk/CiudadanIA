"""Tests del motor de reglas: la decisión sale de la taxonomía y de los YAML, nunca del LLM."""
from pathlib import Path

import pytest

from app.rules.engine import RULES_DIR, decide, load_rules, rescue
from tests.helpers import make_ext


def test_all_rules_have_source_and_todo_marker():
    rules = load_rules()
    assert len(rules.rules) >= 5
    for r in rules.rules:
        assert r.source.strip(), f"{r.id} sin fuente"
    for path in Path(RULES_DIR).glob("*.yaml"):
        assert "TODO: validar con abogado" in path.read_text(encoding="utf-8"), path.name


def test_base_comes_from_taxonomy(store):
    d = decide(store, make_ext("FAM01"), "mi ex no le da plata a la niña")
    sub = store.submaterias["FAM01"]
    assert [x.codigo for x in d.primera_puerta] == sub["primera_puerta_codigos"].split()
    assert d.conciliacion_previa == sub["conciliacion_previa"]
    assert "taxonomia:FAM01" in d.reglas_aplicadas


def test_arriendo_restitucion_no_conciliation_required(store):
    d = decide(store, make_ext("CIV01"), "El inquilino no me paga el arriendo y no se va")
    assert "No es obligatoria" in d.conciliacion_previa
    assert d.primera_puerta[0].codigo == "JCM"
    assert any(r.startswith("arriendo_restitucion") for r in d.reglas_aplicadas)
    assert "Ley 2220 de 2022 art. 68 inc. 2" in d.normas


def test_arriendo_deposito_keeps_conciliation(store):
    d = decide(store, make_ext("CIV01"), "el arrendador no me devuelve el depósito")
    assert d.conciliacion_previa == "requisito"
    assert any(r.startswith("arriendo_deposito") for r in d.reglas_aplicadas)


def test_ruido_convivencia(store):
    d = decide(store, make_ext("POL01"), "el vecino del apartamento de arriba pone música en el conjunto")
    assert d.primera_puerta[0].codigo == "INS"
    assert "Ley 1801 de 2016" in d.normas
    assert any(r.startswith("ruido_en_conjunto") for r in d.reglas_aplicadas)


def test_medicamentos_eps_persona_mayor(store):
    d = decide(store, make_ext("SSO01"), "a mi papá la EPS no le da las pastillas de la tensión")
    assert d.primera_puerta[0].codigo == "SNS"
    applied = " ".join(d.reglas_aplicadas)
    assert "eps_medicamento_tutela" in applied and "eps_persona_mayor" in applied


def test_proceso_en_curso_refers_to_person(store):
    d = decide(store, make_ext("CIV01"), "me notificaron de una audiencia por el arriendo")
    assert d.remitir_a_persona is not None
    assert d.certeza != "alta"


def test_unverified_submateria_caps_certainty(store):
    unverified = next(sid for sid, s in store.submaterias.items() if s["estado"] != "verificada")
    d = decide(store, make_ext(unverified, conf=0.99), "relato")
    assert d.certeza == "media"
    assert any("pendiente de validación" in n for n in d.notas)


@pytest.mark.parametrize("sid", ["ASESORIA", "FUERA_DE_ALCANCE", "XYZ99"])
def test_special_ids_go_to_free_help(store, sid):
    d = decide(store, make_ext(sid, conf=0.3), "relato")
    assert d.rama == "ASESORIA"
    assert d.remitir_a_persona is not None
    assert {x.codigo for x in d.primera_puerta + d.otras_puertas} <= {"CJU", "DEF", "PER", "CJ"}


def test_low_confidence_adds_disambiguation_question(store):
    d = decide(store, make_ext("LAB01", conf=0.3), "me echaron")
    assert d.certeza == "baja"
    assert "¿Del trabajo o de la casa?" in d.preguntas


@pytest.mark.parametrize("sid,relato,puerta", [
    ("ADM02", "Me llegó una carta de la DIAN diciendo que no declaré renta", "DIAN"),
    ("ADM02", "Me llegó una carta de la UGPP por unos aportes", "UGPP"),
    ("ADM02", "Me pusieron un comparendo mediante una cámara", "TTO"),  # "mediante" contiene "dian"
    ("ADM02", "Soy estudiante y me llegó una fotomulta", "TTO"),
    ("CIV02", "Me firmó un pagaré y no me paga", "JCM"),
    ("CIV02", "Un amigo no me paga", "CC"),
    ("SSO06", "En el hospital público operaron mal a mi esposo", "PRO"),
    ("LAB03", "Tengo contrato de prestación de servicios con la alcaldía", "JAD"),
    ("LAB03", "Tengo contrato de prestación de servicios con una empresa", "ITR"),
    ("FAM05", "Mi pareja falleció y su familia me saca de la casa", "JFA"),
])
def test_documented_exceptions_change_the_door(store, sid, relato, puerta):
    assert decide(store, make_ext(sid), relato).primera_puerta[0].codigo == puerta


def test_dian_does_not_show_traffic_requirements(store):
    d = decide(store, make_ext("ADM02"), "la DIAN dice que debo declarar renta")
    assert "DIAN" in d.primera_puerta[0].nombre and d.tramite and "dian" in d.tramite.titulo.lower()
    assert not d.requisito_previo and not any("769" in n for n in d.normas)


def test_habeas_corpus_note(store):
    d = decide(store, make_ext("PEN06"), "a mi hijo lo cogió la policía y no lo han llevado ante ningún juez")
    assert any("habeas corpus" in n and "36 horas" in n for n in d.notas)


def test_validated_requirements_reach_the_decision(store):
    d = decide(store, make_ext("CIV08"), "me llegó un papel del juzgado")
    assert d.requisito_previo and d.plazo and d.abogado


def test_rescue_only_recognized_topics():
    out = make_ext("FUERA_DE_ALCANCE", conf=0.3)
    assert rescue(out, "no sé si tengo que declarar renta").submateria_id == "ADM02"
    assert rescue(out, "quiero aprender a bailar").submateria_id == "FUERA_DE_ALCANCE"
    assert rescue(make_ext("FAM01"), "debo declarar renta").submateria_id == "FAM01"
