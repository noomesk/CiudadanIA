"""Naturaleza conciliable en lo laboral (equipo de Derecho, R1). Extiende lo que ya estaba en main:
la nota de LAB01, LAB03, LAB04 y LAB05 (60d4857, 8b8ce11, b1ee94d: "solo se concilia lo que está en discusión",
CST arts. 13 a 15, verificados en Croma, Función Pública 199983).

Lo nuevo: antes de sugerir conciliar se mira QUÉ se reclama.
- Derechos ciertos e indiscutibles (salario mínimo, salarios ya trabajados, prestaciones causadas, aportes a la seguridad
  social): no se ofrece conciliar; se dice claro que ese derecho no se negocia (art. 53 de la Constitución, art. 14 del
  CST) y se da la alternativa: Ministerio de Trabajo (inspección) y juez laboral.
- Inciertos y discutibles (contrato realidad, causa del despido, indemnización): se puede conciliar, aclarando que en lo
  laboral no es requisito para demandar (eso ya lo dice la taxonomía).
- Si aparecen los dos, `depende`: se concilia solo lo discutible.
Normas: la Constitución (Función Pública 4125) y el CST (Función Pública 199983), ya verificadas en el repo.
TODO: validar las frases con el equipo de Derecho.
"""
from __future__ import annotations

from app.schemas.models import Door, NaturalezaLaboral, RouteDecision, Source
from app.utils.text import norm

CIERTOS = ["salario minimo", "el minimo", "me deben el salario", "me deben el sueldo", "no me han pagado el sueldo",
           "no me han pagado el salario", "no me pagan el sueldo", "no me pagan el salario", "me deben sueldos",
           "me deben salarios", "salarios atrasados", "sueldos atrasados", "me deben la quincena", "quincenas", "la prima",
           "las primas", "cesantias", "intereses de cesantias", "vacaciones", "aportes", "seguridad social",
           "no me afilio", "no me afiliaron", "no me pagan la salud", "no me pagan la pension", "pension no me la pagan",
           "no cotizo", "no cotizaron", "la liquidacion", "mi liquidacion", "no me liquidaron", "no me pago la liquidacion",
           "dotacion", "auxilio de transporte", "horas trabajadas"]
DISCUTIBLES = ["contrato realidad", "no habia contrato", "no hay contrato", "no tenia contrato", "dice que no habia contrato",
               "dice que no era empleado", "dice que no soy empleado", "prestacion de servicios", "contratista",
               "sin justa causa", "justa causa", "causa del despido", "porque me despidieron", "indemnizacion",
               "horas extra", "acoso laboral", "me quieren despedir", "renuncia obligada", "me obligaron a renunciar"]
NORMAS = ["Constitución Política art. 53", "Código Sustantivo del Trabajo arts. 13, 14 y 15"]
FUENTES = [Source(titulo="Constitución Política de 1991 (art. 53)", ref="Función Pública 4125",
                  url="https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=4125"),
           Source(titulo="Código Sustantivo del Trabajo (arts. 13, 14 y 15)", ref="Función Pública 199983 (verificado en Croma)",
                  url="https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=199983")]


def naturaleza(texto: str) -> NaturalezaLaboral | None:
    t = norm(texto)
    cierto = [f for f in CIERTOS if f in t]
    discutible = [f for f in DISCUTIBLES if f in t]
    if cierto and not discutible:
        return NaturalezaLaboral(
            conciliable="no",
            motivo=("El salario, las prestaciones ya causadas y los aportes a la seguridad social son derechos ciertos e "
                    "indiscutibles: la ley no permite negociarlos ni rebajarlos en una conciliación (Constitución art. 53, "
                    "Código Sustantivo del Trabajo art. 14)."),
            alternativa=("Puedes pedir al Ministerio de Trabajo (inspección de trabajo) que requiera al empleador, y "
                         "reclamar el pago completo ante el juez laboral."),
            normas=NORMAS, fuentes=FUENTES)
    if discutible and not cierto:
        return NaturalezaLaboral(
            conciliable="si",
            motivo=("Lo que reclamas está en discusión (por ejemplo, si había contrato o la causa del despido): eso sí se "
                    "puede conciliar. En lo laboral, conciliar es voluntario y no es requisito para demandar."),
            alternativa="Si no hay acuerdo, el juez laboral decide.", normas=NORMAS, fuentes=FUENTES)
    if cierto and discutible:
        return NaturalezaLaboral(
            conciliable="depende",
            motivo=("Parte de lo que reclamas es cierto e indiscutible (como el salario o las prestaciones causadas) y no se "
                    "negocia; lo que está en discusión sí se puede conciliar (Constitución art. 53, Código Sustantivo del "
                    "Trabajo arts. 13 a 15)."),
            alternativa="Si no hay acuerdo sobre lo discutible, el juez laboral decide.", normas=NORMAS, fuentes=FUENTES)
    return None


def aplicar(d: RouteDecision, nat: NaturalezaLaboral | None, door_name) -> RouteDecision:
    """Con derechos ciertos no se ofrece conciliar: la primera puerta pasa a ser el Ministerio de Trabajo y el juez laboral."""
    if nat is None or not d.submateria_id.startswith("LAB"):
        return d
    upd = d.model_copy(deep=True)
    upd.normas = list(dict.fromkeys(upd.normas + nat.normas))
    if nat.conciliable == "no":
        upd.conciliacion_previa = "No se concilia: " + nat.motivo[0].lower() + nat.motivo[1:]
        upd.requisito_previo = nat.alternativa
        itr = next((p for p in d.primera_puerta + d.otras_puertas if p.codigo == "ITR"), None) or Door(codigo="ITR", nombre=door_name("ITR"))
        itr = itr.model_copy(update={"que_atiende": "Inspección: puede requerir al empleador y sancionar el incumplimiento; "
                                                    "no declara derechos (eso lo hace el juez laboral)"})
        jla = Door(codigo="JLA", nombre=door_name("JLA"), que_atiende="Ordena el pago de lo que se debe")
        upd.primera_puerta = [itr, jla]
        upd.otras_puertas = [p for p in d.primera_puerta + d.otras_puertas if p.codigo not in ("ITR", "JLA", "CC")]
        upd.notas = [nat.motivo] + [n for n in upd.notas if "concilia" not in n.lower()]
    else:
        upd.notas = [nat.motivo] + upd.notas
    upd.reglas_aplicadas.append(f"laboral:conciliable={nat.conciliable} (pendiente validar con abogado)")
    return upd
