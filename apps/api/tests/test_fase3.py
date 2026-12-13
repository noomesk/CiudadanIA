"""Fase 3 del primer nivel (Edwin, 13-dic) y reglas R1 a R5 del equipo de Derecho."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from app.api import explicar, security
from app.llm.client import MockLLM
from app.llm.fuentes_mcp import FuenteOficial
from app.main import app
from app.pipeline import (
    accion_propia, acciones, compose, contraparte, espera, etapa, laboral, orchestrator, primer_nivel, verify_log,
)
from app.rag.retriever import LexicalRetriever
from app.schemas.models import Extraction, Office, RouteCard


def _run(store, llm, **kw):
    deps = orchestrator.Deps(store, llm, LexicalRetriever(store))

    async def go():
        return [m async for m in orchestrator.run(orchestrator.PipelineInput(**kw), deps)]
    return asyncio.run(go())


def _tipos(msgs):
    return [m.type for m in msgs]


def _q(msgs):
    return next(m for m in msgs if m.type == "clarifying_question")


def _card(msgs):
    return next(m.card for m in msgs if m.type == "route_card")


def _texto(msgs):
    return "".join(m.text for m in msgs if m.type == "token")


class Fijo(MockLLM):
    """Extracción fija (el tema lo decide la prueba) y registro de lo que recibe el modelo."""
    def __init__(self, store, sid: str, rol: str = "", tipo: str = "problema", conf: float = 0.9):
        super().__init__(store)
        self.sid, self.rol, self.tipo, self.conf, self.vistos = sid, rol, tipo, conf, []

    async def extract(self, relato, answers):
        self.vistos.append(" ".join([relato, *answers]))
        rama = "ASESORIA" if self.sid == "ASESORIA" else self.store.submaterias.get(self.sid, {}).get("id_rama", "")
        return Extraction(submateria_id=self.sid, rama_id=rama, confianza=self.conf, hechos=["x"], busqueda="x",
                          contraparte_rol=self.rol, tipo_mensaje=self.tipo, problema_claro=True)


@pytest.fixture
def eventos(monkeypatch):
    from app.observability.anonymize import safe_event
    out: list[dict] = []
    monkeypatch.setattr(verify_log, "log_event", lambda e: out.append(safe_event(e)) if "rules_version" in e else None)
    return out


# ---------------------------------------------------------------- 2. Saludos y temas ajenos
@pytest.mark.parametrize("texto", ["hol1", "Hola!", "holaa 👋", "buenas", "HOLAAA", "ola k ase"])
def test_saludos_robustos(store, texto):
    msgs = _run(store, MockLLM(store), text=texto)
    q = _q(msgs)
    assert "route_card" not in _tipos(msgs) and q.motivo == "saludo"
    assert q.questions[0].startswith("Hola, ¿en qué te puedo ayudar?") and primer_nivel.AVISO in q.questions[0]


def test_saludo_repetido_en_la_sesion(store):
    primero = _q(_run(store, MockLLM(store), text="hola", session_token="sesion-saludo")).questions[0]
    segundo = _q(_run(store, MockLLM(store), text="Hola!", session_token="sesion-saludo")).questions[0]
    assert primero.startswith(primer_nivel.SALUDO_PRIMERO) and primer_nivel.AVISO in primero
    assert segundo == primer_nivel.SALUDO_OTRA_VEZ  # sin repetir el aviso


@pytest.mark.parametrize("texto", ["qué clima hace hoy", "cuéntame un chiste 😂", "kien gano el partido de futbol",
                                   "¿cuál es la capital de Francia?"])
def test_tema_ajeno_reconduce_sin_ruta(store, eventos, texto):
    msgs = _run(store, MockLLM(store), text=texto)
    q = _q(msgs)
    assert "route_card" not in _tipos(msgs) and q.motivo == "ajeno"
    assert not verify_log.abre_en_negativo(q.questions[0]) and "cuéntame qué pasó" in q.questions[0]
    assert eventos[-1]["primer_nivel"] == "ajeno"


def test_tema_ajeno_segun_la_ia(store):
    msgs = _run(store, Fijo(store, "FUERA_DE_ALCANCE", tipo="ajeno"), text="y vos que opinas de la vida pues")
    assert _q(msgs).motivo == "ajeno_llm" and "route_card" not in _tipos(msgs)


# ---------------------------------------------------------------- 1. Rol de la contraparte y nombres propios
@pytest.mark.parametrize("texto,rol", [
    ("Mi expareja me amenaza", "expareja"), ("El arrendador no me devuelve el depósito", "arrendador"),
    ("Mi jefe no me paga", "empleador"), ("La guerrilla me cobra vacunas", "grupo_armado"),
    ("El banco me cobra una comisión", "banco"), ("Un cobrador me llama todos los días", "cobrador"),
    ("mi vecino me amenaza con llamar a la policía", "vecino"), ("Trabajo en Bancolombia y mi jefe no me paga", "empleador"),
])
def test_rol_de_la_contraparte(texto, rol):
    assert contraparte.detectar_rol(texto) == rol


@pytest.mark.parametrize("texto,esperado", [
    ("Juan me debe 2 millones y no me paga", "esa persona me debe 2 millones y no me paga"),
    ("Mi vecino Yeferson pone música a todo volumen", "Mi vecino pone música a todo volumen"),
    ("Mi expareja se llama Wilmer y me amenaza", "Mi expareja me amenaza"),
    ("Le presté plata a Rocío y no me paga", "Le presté plata a esa persona y no me paga"),
    ("La EPS Sanitas no me autoriza la cirugía en Medellín", "La EPS Sanitas no me autoriza la cirugía en Medellín"),
])
def test_nombres_propios_se_cambian_por_el_rol(texto, esperado):
    assert contraparte.quitar_nombres(texto, contraparte.detectar_rol(texto)) == esperado


def test_el_nombre_no_llega_al_modelo_ni_se_guarda(store, monkeypatch, eventos):
    from app.db import turnos
    guardados = []
    monkeypatch.setattr(turnos, "save_in_background", guardados.append)
    llm = Fijo(store, "CIV02", rol="desconocido")
    msgs = _run(store, llm, text="Juan Carlos Pérez me debe 2 millones desde marzo y no me paga", answers=["un conocido"])
    assert "route_card" in _tipos(msgs)
    assert "Juan" not in llm.vistos[0] and "Pérez" not in llm.vistos[0]
    assert guardados and all("Juan" not in g["pregunta"] and "Pérez" not in g["pregunta"] for g in guardados)
    assert "Juan" not in str(eventos)


def test_sin_rol_se_pregunta_la_relacion(store, eventos):
    msgs = _run(store, Fijo(store, "CIV02", rol="desconocido"), text="Wilmer me debe 2 millones desde marzo y no me paga")
    q = _q(msgs)
    assert q.motivo == "contraparte" and q.questions == [primer_nivel.CONTRAPARTE_Q] and "route_card" not in _tipos(msgs)


def test_el_rol_va_en_la_tarjeta_y_en_el_evento(store, eventos):
    card = _card(_run(store, Fijo(store, "CIV01"), text="El arrendador no me devuelve el depósito", codigo_dane="11001"))
    assert card.contraparte_rol == "arrendador" and eventos[-1]["contraparte_rol"] == "arrendador"


# ---------------------------------------------------------------- 3. Mecanismos: información, no ruta
@pytest.mark.parametrize("texto,mec", [("¿Qué es una tutela?", "tutela"), ("kiero saber ke es una tutela", "tutela"),
                                       ("como pongo un derecho de peticion", "peticion"),
                                       ("para qué sirve la acción de cumplimiento", "cumplimiento"),
                                       ("qué es el habeas data", "habeas_data"),
                                       ("¿Qué es una tutela y cuándo la puedo usar?", "tutela")])
def test_mecanismo_es_informacion_con_fuentes(store, texto, mec):
    msgs = _run(store, MockLLM(store), text=texto)
    info = next(m for m in msgs if m.type == "info")
    assert info.tema == f"mecanismo:{mec}" and info.fuentes and all(f.url.startswith("https://") for f in info.fuentes)
    assert "route_card" not in _tipos(msgs) and _q(msgs).motivo == "mecanismo"
    assert primer_nivel.INVITACION in info.texto and not verify_log.abre_en_negativo(info.texto)


def test_tutela_dice_que_es_gratis_y_sin_abogado():
    t = primer_nivel.informacion_mecanismo("tutela")
    assert "sin abogado" in t and "gratis" in t


def test_tutela_con_hechos_si_es_un_caso():
    assert primer_nivel.decidir("quiero poner una tutela porque la EPS no me da la cirugía").regla == "relato"


# ---------------------------------------------------------------- 4. Abogado gratis
@pytest.mark.parametrize("texto", ["necesito un abogado gratis", "necesito asesoría jurídica", "nesesito un abogado grátis"])
def test_abogado_gratis_es_una_necesidad(store, eventos, texto):
    msgs = _run(store, MockLLM(store), text=texto, codigo_dane="11001")
    card = _card(msgs)
    assert card.submateria_id == "ASESORIA" and {"CJU", "DEF", "PER"} <= {d.codigo for d in card.primera_puerta + card.otras_puertas}
    assert any("Ley 2113 de 2021" in f.titulo and f.url for f in card.fuentes)
    texto_r = _texto(msgs)
    assert texto_r.startswith("Si necesitas asesoría jurídica gratuita") and "consultorios jurídicos" in texto_r
    assert "primer_nivel:abogado_gratis" in eventos[-1]["rules_applied"]


def test_abogado_con_un_caso_sigue_la_ruta():
    assert primer_nivel.decidir("necesito un abogado gratis porque me despidieron").regla == "relato"


# ---------------------------------------------------------------- 5. Aviso breve, no repetitivo
def test_aviso_una_sola_vez_por_sesion(store):
    a = _run(store, MockLLM(store), text="¿Qué es una tutela?", session_token="sesion-aviso")
    b = _run(store, MockLLM(store), text="¿Qué es un derecho de petición?", session_token="sesion-aviso")
    assert primer_nivel.AVISO in _q(a).questions[0] and primer_nivel.AVISO not in _q(b).questions[0]
    assert next(m for m in b if m.type == "info").aviso == primer_nivel.AVISO  # el campo siempre, para mostrarlo pequeño


# ---------------------------------------------------------------- 6. Grupos armados: ruta + protección
@pytest.mark.parametrize("texto", ["La guerrilla me está cobrando vacunas", "un grupo armado me amenaza",
                                   "nos sacaron de la finca los paramilitares"])
def test_grupo_armado_ruta_y_lineas_sin_cortar(store, eventos, texto):
    msgs = _run(store, Fijo(store, "PEN02", rol="grupo_armado"), text=texto, codigo_dane="11001")
    card = _card(msgs)
    assert card.submateria_id != "EMERGENCIA" and "clarifying_question" not in _tipos(msgs)
    assert {"123", "165"} <= {l.numero for l in card.emergencia.lineas}
    assert "primer_nivel:proteccion" in eventos[-1]["rules_applied"]


def test_grupo_armado_con_peligro_en_curso_lineas_primero_y_ruta(store):
    msgs = _run(store, Fijo(store, "PEN02", rol="grupo_armado"), text="la guerrilla me va a matar si no pago la vacuna")
    card = _card(msgs)
    numeros = [l.numero for l in card.emergencia.lineas]
    assert card.submateria_id == "PEN02" and numeros[0] == "123" and "165" in numeros
    assert next(m for m in msgs if m.type == "route_card").acciones[1].tipo == "llamar"


# ---------------------------------------------------------------- 7. Amenaza o acoso sin contexto
@pytest.mark.parametrize("texto", ["me amenazan", "me acosa", "amenazas", "ayuda me amenazan"])
def test_amenaza_sin_contexto_pregunta_quien_y_por_que(store, eventos, texto):
    msgs = _run(store, MockLLM(store), text=texto)
    q = _q(msgs)
    assert q.motivo == "amenaza_sin_contexto" and "route_card" not in _tipos(msgs)
    assert "quién te hace esto" in q.questions[0] and "una deuda" in q.questions[0]
    assert q.emergencia and "123" in [l.numero for l in q.emergencia.lineas] and q.acciones[0].tipo == "llamar"


def test_amenaza_con_llamar_a_la_policia_ya_no_es_excepcion():
    assert primer_nivel.decidir("me amenaza con llamar a la policía").proteger  # antes era una excepción


def test_con_quien_y_por_que_sigue_la_ruta_con_proteccion(store):
    msgs = _run(store, Fijo(store, "CIV08", rol="vecino"), text="me amenazan", answers=["el vecino, por un lindero"])
    card = _card(msgs)
    assert card.emergencia and "clarifying_question" not in _tipos(msgs)


# ---------------------------------------------------------------- 8. Acuerdos: qué tipo de acuerdo fue
def test_acuerdo_sin_tipo_pregunta_y_luego_decide(store):
    relato = "Quedamos en que el papá de mi hijo me pagaba la cuota de alimentos y no ha pagado"
    q = _q(_run(store, Fijo(store, "FAM01"), text=relato, codigo_dane="11001"))
    assert q.motivo == "acuerdo" and q.questions == [etapa.PREGUNTA_ACUERDO]
    acta = _card(_run(store, Fijo(store, "FAM01"), text=relato, answers=["En un acta de conciliación"], codigo_dane="11001"))
    assert acta.etapa == "acuerdo_incumplido" and [d.codigo for d in acta.primera_puerta] == ["JFA"]
    palabra = _card(_run(store, Fijo(store, "FAM01"), text=relato, answers=["Fue de palabra"], codigo_dane="11001"))
    assert palabra.etapa is None and "JFA" not in [d.codigo for d in palabra.primera_puerta]


def test_las_opciones_del_acuerdo_salen_como_botones():
    """El front arma botones con las opciones de "¿…, … o …?" (AsistenteScreen.options): 4 opciones claras."""
    import re
    partes = re.split(r",\s*|\s+o\s+", re.search(r"¿(.+)\?", etapa.PREGUNTA_ACUERDO).group(1))
    assert len(partes) == 4


# ---------------------------------------------------------------- 9. Croma sin esperas muertas
class _Croma(Fijo):
    name = "anthropic"
    client = object()


def test_croma_lento_manda_mensajes_de_espera_y_respuesta_parcial(store, monkeypatch):
    from app.llm import fuentes_mcp

    async def primera(llm, card, relato, voice, habla):
        await asyncio.sleep(0.4)
        return "La Inspección de Policía atiende este conflicto de convivencia (Ley 1801 de 2016).", [
            FuenteOficial(titulo="Ley 1801 de 2016", url="https://www.funcionpublica.gov.co/x", tipo="norma")]

    monkeypatch.setattr(fuentes_mcp, "disponible", lambda: True)
    monkeypatch.setattr(fuentes_mcp, "primera_respuesta", primera)
    monkeypatch.setattr(orchestrator.get_settings(), "waiting_every_s", 0.05)
    msgs = _run(store, _Croma(store, "FUERA_DE_ALCANCE"), text="las abejas del vecino pican a mis hijos", codigo_dane="11001")
    tipos = _tipos(msgs)
    i_card, i_fuentes = tipos.index("route_card"), tipos.index("fuentes")
    espera_croma = [m for m in msgs[i_card:i_fuentes] if m.type == "status" and m.paso]
    assert len(espera_croma) >= 2 and len({m.text for m in espera_croma}) == len(espera_croma)  # sin repetir
    assert all(0 < m.progreso <= 0.9 for m in espera_croma)
    assert "Ley 1801 de 2016" in _texto(msgs) and msgs[i_card + 1].type == "token"  # respuesta parcial ya


def test_el_prompt_de_la_primera_respuesta_es_propio_y_en_tu():
    from app.llm.client import PROMPTS
    p = (PROMPTS / "primera_respuesta.md").read_text(encoding="utf-8")
    assert "tú" in p and "tu ruta" in p and "no puedo" in p  # prohíbe "tu ruta" y abrir con "no puedo"


def test_frases_de_espera_y_su_audio(monkeypatch, tmp_path):
    monkeypatch.setattr(espera, "DIR", tmp_path)
    espera._audio.clear()
    with TestClient(app) as c:
        lista = c.get("/v1/voz/espera").json()
        assert [f["id"] for f in lista] == [i for i, _, _ in espera.FRASES]
        assert c.get("/v1/voz/espera/e3").status_code == 404  # sin generar: el front lee el texto
        espera._audio["e3"] = (b"ID3audio", "audio/mpeg")
        r = c.get("/v1/voz/espera/e3")
        assert r.status_code == 200 and r.content == b"ID3audio" and "max-age" in r.headers["cache-control"]
    assert espera.mensaje("e3").audio_url == "/v1/voz/espera/e3"
    espera._audio.clear()


def test_frases_de_espera_en_tu_y_en_afirmativo():
    for _, _, t in espera.FRASES:
        assert not verify_log.abre_en_negativo(t) and "usted" not in t.lower()
    assert "No soy un abogado" in espera.POR_ID["e1"][1]


# ---------------------------------------------------------------- 10. Acciones de pantalla
def _card_con_sede():
    return RouteCard(submateria_id="FAM01", submateria="Cuota de alimentos", rama="Familia", certeza="alta",
                     sede=Office(tipo="CC", nombre="Centro X", direccion="Calle 1", lat=4.6, lon=-74.1, fuente="prueba"))


@pytest.mark.parametrize("pregunta,tipos", [
    ("muéstrame en el mapa", ["ir", "resaltar", "abrir_mapa"]),
    ("¿qué documentos llevo?", ["ir", "resaltar"]),
    ("llévame a mis opciones", ["ir"]),
    ("llama a la 155", ["llamar"]),
    ("léemelo", ["leer"]),
    ("para", ["detener"]),
    ("¿qué es mi caso?", ["ir"]),
    ("¿dónde queda?", ["ir", "resaltar"]),
    ("¿para qué sirve la conciliación?", ["ir", "resaltar"]),   # "para" no es "detener"
    ("¿cómo se llama la entidad?", []),                          # "se llama" no es "llamar"
])
def test_acciones_de_lo_que_pide_la_persona(pregunta, tipos):
    out = acciones.de_pregunta(pregunta, _card_con_sede())
    assert [a.tipo for a in out] == tipos
    if "abrir_mapa" in tipos:
        assert out[-1].datos["lat"] == 4.6
    if tipos == ["llamar"]:
        assert out[0].datos == {"numero": "155", "tel_url": "tel:155"}


def test_explicar_devuelve_acciones(monkeypatch):
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())

    class _Fake:
        async def explain(self, *a, **k):
            from app.llm.schemas import ExplicacionLLM
            return ExplicacionLLM(respuesta="Lleva tu cédula y el registro civil.", nuevo_caso=False, seccion="checklist")
    monkeypatch.setattr(explicar, "get_llm", lambda: _Fake())
    with TestClient(app) as c:
        body = c.post("/v1/explicar", json={"pregunta": "¿qué documentos llevo?", "card": _card_con_sede().model_dump()}).json()
    assert [(a["tipo"], a["destino"]) for a in body["acciones"]] == [("ir", "puertas"), ("resaltar", "checklist")]


def test_la_emergencia_ofrece_llamar(store):
    card = _card(_run(store, MockLLM(store), text="me están pegando"))
    msg_acc = acciones.de_tarjeta(card)
    assert msg_acc[0].tipo == "resaltar" and msg_acc[1].tipo == "llamar" and msg_acc[1].datos["numero"] == "123"


# ---------------------------------------------------------------- R1. Naturaleza conciliable (laboral)
def test_salario_minimo_no_se_concilia(store):
    msgs = _run(store, Fijo(store, "LAB01", rol="empleador"), text="me deben el salario mínimo de 3 meses, ¿concilio?",
                codigo_dane="11001")
    card = _card(msgs)
    assert card.naturaleza_laboral.conciliable == "no"
    assert [d.codigo for d in card.primera_puerta] == ["ITR", "JLA"] and card.conciliacion is None
    assert card.conciliacion_previa.startswith("No se concilia") and "CC" not in [d.codigo for d in card.otras_puertas]
    assert any("199983" in (f.url or "") for f in card.fuentes)


def test_contrato_realidad_si_se_puede_conciliar(store):
    card = _card(_run(store, Fijo(store, "LAB03", rol="empleador"), text="mi empleador dice que no había contrato",
                      codigo_dane="11001"))
    assert card.naturaleza_laboral.conciliable == "si" and "no es requisito" in card.naturaleza_laboral.motivo


def test_mezcla_de_cierto_y_discutible():
    assert laboral.naturaleza("me despidieron sin justa causa y me deben la prima").conciliable == "depende"


# ---------------------------------------------------------------- R2. Competencia paralela desarrollada
def test_incapacidad_desarrolla_cada_puerta(store):
    card = _card(_run(store, Fijo(store, "SSO04", rol="eps"), text="la EPS no me paga la incapacidad", codigo_dane="11001"))
    puertas = card.primera_puerta + card.otras_puertas
    assert all(d.detalle and d.detalle.como_activar for d in puertas)
    sns = next(d for d in puertas if d.codigo == "SNS")
    assert sns.detalle.puede and "no decide" in sns.detalle.no_puede  # la nota del equipo de Derecho
    assert next(d for d in puertas if d.codigo == "ITR").detalle.no_puede  # solo orienta


# ---------------------------------------------------------------- R3. Conciliación agotada
def test_ya_fui_a_conciliar_no_se_vuelve_a_sugerir(store):
    card = _card(_run(store, Fijo(store, "LAB01", rol="empleador"),
                      text="Me despidieron sin justa causa. Ya fui a conciliar y no hubo acuerdo", codigo_dane="11001"))
    assert card.etapa == "sin_acuerdo" and [d.codigo for d in card.primera_puerta] == ["JLA"]
    assert card.que_llevar[0].startswith("Constancia de no acuerdo") and "Ya intentaste conciliar" in card.conciliacion_previa


# ---------------------------------------------------------------- R4. Acción en nombre propio
def test_me_negaron_una_tutela_puedo_apelar(store):
    msgs = _run(store, Fijo(store, "CON02"), text="me negaron una tutela, ¿puedo apelar?", codigo_dane="11001")
    card = _card(msgs)
    a = card.accion_propia
    assert a.verificado and a.termino == "3 días" and a.norma == "Decreto 2591 de 1991 art. 31"
    assert a.radicacion and a.radicacion.url.startswith("https://") and "oficial" in a.radicacion.verificado_en
    primero = next(m.text for m in msgs if m.type == "token")
    i_termino, i_enlace, i_ayuda = primero.index("3 días"), primero.index("en línea"), primero.index("acompañan")
    assert primero.startswith("Lo primero es impugnar el fallo de tutela") and i_termino < i_enlace < i_ayuda


def test_sin_termino_verificado_se_dice_que_se_confirme():
    a = accion_propia.detectar("me demandaron, ¿qué hago?")
    assert not a.verificado and a.termino == "" and "confírmalo" in accion_propia.texto(a)


def test_explicar_responde_la_accion_propia(monkeypatch):
    monkeypatch.setattr(security.sessions, "memory", security.MemorySessions())
    with TestClient(app) as c:
        body = c.post("/v1/explicar", json={"pregunta": "me negaron la tutela, ¿puedo apelar?",
                                            "card": _card_con_sede().model_dump()}).json()
    assert "3 días" in body["respuesta"] and body["acciones"][0]["tipo"] == "abrir_enlace"
    assert body["fuentes"][0]["url"].endswith("i=5304")


# ---------------------------------------------------------------- R5. Redacción en afirmativo
@pytest.mark.parametrize("texto,neg", [("No puedo decirte si vas a ganar.", True), ("Lo siento, no tengo ese dato.", True),
                                       ("No es posible saberlo.", True), ("No te puedo asegurar nada.", True),
                                       ("En eso no te puedo ayudar.", True),
                                       ("No se concilia: el salario es irrenunciable.", False),
                                       ("Tu primera puerta es la comisaría.", False)])
def test_detecta_aperturas_negativas(texto, neg):
    assert verify_log.abre_en_negativo(texto) is neg


def test_reordena_en_tiempo_real():
    assert verify_log.afirmativo("No puedo decirte si vas a ganar. Tu puerta es la comisaría. Lleva la cédula.") == \
        "Tu puerta es la comisaría. No puedo decirte si vas a ganar. Lleva la cédula."


def test_textos_fijos_abren_en_afirmativo(store):
    from app.schemas.models import RouteCard as RC
    card = RC(submateria_id="X", submateria="x", rama="x", certeza="baja")
    fijos = list(primer_nivel.PREGUNTA.values()) + [primer_nivel.informacion_mecanismo(k) for k in primer_nivel.mecanismos()["mecanismos"]]
    fijos += [explicar.respuesta_sin_calificar(card), explicar.NO_PUDE, compose.template_text(card), compose.spoken_lead(card),
              etapa.PREGUNTA_ACUERDO, primer_nivel.mecanismos()["abogado_gratis"]["texto"]]
    malos = [t for t in fijos if verify_log.abre_en_negativo(t) or any(verify_log.abre_en_negativo(l) for l in t.splitlines())]
    assert malos == []


def test_los_prompts_piden_abrir_en_afirmativo():
    from app.llm.client import PROMPTS
    for nombre in ("compose.md", "compose_voz.md", "explicar.md", "explicar_fuentes.md", "primera_respuesta.md"):
        assert "no puedo" in (PROMPTS / nombre).read_text(encoding="utf-8").lower(), nombre


def test_grupo_armado_sin_ia_da_lineas_y_entidades_de_la_ruta(store):
    from app.llm.client import LLMError

    class _SinIA(MockLLM):
        async def extract(self, relato, answers):
            raise LLMError("sin crédito")
    card = _card(_run(store, _SinIA(store), text="La guerrilla me está cobrando vacunas"))
    assert [d.codigo for d in card.primera_puerta + card.otras_puertas] == ["FIS", "POL", "PER", "DEF"]
    assert {"123", "165"} <= {l.numero for l in card.emergencia.lineas}
