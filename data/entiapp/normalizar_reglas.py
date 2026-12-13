"""Lleva las condiciones y acciones de las reglas a un VOCABULARIO CERRADO que el motor ejecuta.
Lo que no es ejecutable (avisos, restricciones, ramas que dependen de un hecho que la app debe preguntar)
queda estructurado en campos propios, y el original se guarda en *_original para auditoría.
"""
import re
CODIGO = re.compile(r"^[A-Z]{2,5}$")
SIT = re.compile(r"^([A-Z]{3}\d{2}|FX\d{2}|CP\d{2}|TR\d{2})$")
COND_OK = {"situacion", "bloque", "respuesta", "respuesta_pregunta", "senal_alguna", "senal_ninguna",
           "enfoque", "municipio_sin", "ruta_incluye"}
ACC_OK = {"urgencia", "lineas", "situacion", "variante", "tipo_ruta", "puerta_1", "puertas_siguientes",
          "agregar", "agregar_al_inicio", "agregar_antes_de", "agregar_despues_de", "quitar", "reemplazar",
          "conciliar", "remitir_a_persona", "preguntar", "segun_situacion", "segun_respuesta"}
A_AGREGAR = {"opcional_primero", "al_final", "luego", "via_siguiente", "sugerir", "alternativa", "opcional", "concilian", "mantener"}
A_INICIO = {"agregar_antes_de_puerta_1"}

def codigos(v):
    v = v if isinstance(v, list) else [v]
    return [x for x in v if isinstance(x, str) and CODIGO.match(x)]

def accion(a: dict) -> dict:
    out = {"condicionales": [], "restricciones": [], "avisos": [], "tambien_situaciones": []}
    for k, v in a.items():
        if k in ACC_OK:
            if k == "puerta_1" and isinstance(v, list):
                out["puerta_1_una_de"] = codigos(v)  # una de estas según la situación: no es literal
            elif k == "segun_respuesta" and isinstance(v, dict):
                out[k] = {r: (accion(x) if isinstance(x, dict) else x) for r, x in v.items()}
            elif k == "segun_situacion" and isinstance(v, dict):
                out[k] = {s: accion(x) for s, x in v.items() if isinstance(x, dict)}
            else:
                out[k] = v
        elif k in A_AGREGAR and codigos(v):
            out.setdefault("agregar", []).extend(codigos(v))
        elif k in A_INICIO and codigos(v):
            out.setdefault("agregar_al_inicio", []).extend(codigos(v))
        elif k == "despues":
            if codigos(v): out.setdefault("agregar", []).extend(codigos(v))
            out["tambien_situaciones"] += [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and SIT.match(x)]
        elif k in ("agregar_situaciones", "orden_situaciones"):
            out["tambien_situaciones"] += [x for x in v if SIT.match(x)]
        elif k == "puerta_1_segun_situacion" and isinstance(v, dict):
            out.setdefault("segun_situacion", {}).update({s: {"puerta_1": p} for s, p in v.items()})
        elif k == "mostrar_linea_gaula":
            out.setdefault("lineas", []).append(str(v))
        elif k.startswith(("nunca", "no_")):
            out["restricciones"].append({"tipo": k, "valor": v})
        elif k.startswith(("si_", "en_", "excepto_", "cuando_")) or k in ("independiente", "telecomunicaciones", "con_alguien_de_afuera", "segun_tema", "en_paralelo"):
            if isinstance(v, dict) and all(isinstance(x, dict) for x in v.values()) and k in ("segun_tema", "en_paralelo"):
                for sub, x in v.items(): out["condicionales"].append({"hecho": f"{k}:{sub}", "entonces": accion(x)})
            elif isinstance(v, dict) and k == "en_paralelo":
                for sub, x in v.items(): out["condicionales"].append({"hecho": f"{k}:{sub}", "entonces": {"agregar": codigos(x)}})
            elif isinstance(v, dict):
                out["condicionales"].append({"hecho": k, "entonces": accion(v)})
            elif codigos(v):
                out["condicionales"].append({"hecho": k, "entonces": {"agregar": codigos(v)}})
            else:
                out["avisos"].append(f"{k}: {v}")
        else:  # mostrar_aviso, prioridad, misma_ruta, canal_*, etc.
            out["avisos"].append(v if k == "mostrar_aviso" else f"{k}: {v}")
    return {k: v for k, v in out.items() if v not in ([], {}, None)}

def condicion(c: dict) -> dict:
    out, hechos = {}, []
    for k, v in c.items():
        if k in COND_OK: out[k] = v
        else: hechos.append(k if v is True else f"{k}={v}")
    if hechos: out["hechos_requeridos"] = hechos
    return out
