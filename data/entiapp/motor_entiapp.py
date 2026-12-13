"""Motor de referencia de ENTIAPP (determinista, sin IA, solo librería estándar).

Entrada: id_situacion (la que devuelve el clasificador y confirma la persona),
la respuesta a la pregunta de desempate (si la hubo) y el relato (para señales).
Salida: la ruta completa que la app muestra: explicación, tipo de ruta, pasos con
por qué / para qué / norma, conciliación, urgencia, remisión y checklist.

Todo sale de situaciones.json y reglas.json. Aquí no se escribe derecho.
"""
from __future__ import annotations
import copy, json, re, unicodedata
from pathlib import Path

AQUI = Path(__file__).parent


def lista(x) -> list:
    if x is None:
        return []
    out = []
    for e in (x if isinstance(x, list) else [x]):
        out.extend(lista(e) if isinstance(e, list) else (e.split() if isinstance(e, str) and " " in e and e.isupper() else [e]))
    return out


def norm(t: str) -> str:
    t = unicodedata.normalize("NFD", (t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ]", " ", t)).strip()


class Motor:
    def __init__(self, situaciones: list[dict], reglas: list[dict], entidades: list[dict] | None = None):
        self.sit = {s["id"]: s for s in situaciones}
        self.reglas = reglas
        # Cruce de funciones: cada entidad trae funciones, atribuciones y los temas (situaciones) donde la ley le da competencia
        self.ent = {e["codigo"]: e for e in (entidades or [])}
        self.compet: dict[str, set] = {}
        for e in self.ent.values():
            for sid in e.get("temas", []):
                self.compet.setdefault(sid, set()).add(e["codigo"])
        for s in situaciones:  # las puertas que la propia situación ya usa también son competentes
            for v in s["variantes"]:
                for ps in v["pasos"]:
                    self.compet.setdefault(s["id"], set()).add(ps["puerta"])

    def competente(self, codigo: str, sid: str) -> bool:
        """True si la entidad tiene funciones para esa situación (o si no hay ficha con temas para juzgarlo)."""
        e = self.ent.get(codigo)
        if not e or not e.get("temas") or e.get("transversal"):
            return True
        return codigo in self.compet.get(sid, set())

    def entidades_para(self, sid: str) -> list[str]:
        """Entidades con competencia para la situación: sirve para identificar la puerta rápido."""
        return sorted(self.compet.get(sid, set()))

    @classmethod
    def desde_carpeta(cls, carpeta: Path | str = AQUI) -> "Motor":
        carpeta = Path(carpeta)
        s = json.loads((carpeta / "situaciones.json").read_text(encoding="utf-8"))
        r = json.loads((carpeta / "reglas.json").read_text(encoding="utf-8"))
        fe = carpeta / "entidades.json"
        e = json.loads(fe.read_text(encoding="utf-8")) if fe.exists() else []
        m = cls(s, r, e)
        fa = carpeta / "alcance.json"
        m.alcance_def = json.loads(fa.read_text(encoding="utf-8")) if fa.exists() else None
        return m

    alcance_def: dict | None = None

    def alcance(self, relato: str) -> dict:
        """Regla de alcance: sin conflicto ni derecho en juego, el caso no entra en el reto (no recibe ruta).
        Devuelve {"en_alcance": bool, ...}; si es un trámite conocido, trae la entidad y el enlace oficial."""
        d = self.alcance_def
        rel = norm(relato)
        if not d or not rel:
            return {"en_alcance": True}
        # desde el inicio de una palabra: "robo" no coincide con "microbo"; "me amenaz" sí cubre "me amenazó"
        rel_b = f" {rel}"
        def esta(x: str) -> bool:
            return f" {norm(x)}" in rel_b
        if any(esta(x) for x in d["senales_conflicto"]):
            return {"en_alcance": True}
        for tr in d["tramites"]:
            if any(esta(x) for x in tr["senales"]):
                info = {k: tr[k] for k in ("entidad", "nombre", "tramite", "url")}
                if tr.get("norma_verificada"):
                    info.update(norma=tr["norma"], norma_fuente=tr["norma_fuente"])
                return {"en_alcance": False, "motivo": "tramite_sin_conflicto", "regla": d["regla"],
                        "mensaje": d["mensaje"], "tramite": info}
        return {"en_alcance": True}

    # 1. variante base
    def _variante(self, s: dict, respuesta: str | None):
        p = s.get("pregunta")
        if p and respuesta:
            for o in p["opciones"]:
                if o["valor"] == respuesta:
                    if o.get("ir_a_situacion") and o["ir_a_situacion"] in self.sit:
                        return self.sit[o["ir_a_situacion"]], None
                    return s, next(v for v in s["variantes"] if v["id"] == o["variante"])
        if p and not respuesta:
            ns = next((o for o in p["opciones"] if o["valor"] == "no_se"), None)
            if ns:
                return s, next(v for v in s["variantes"] if v["id"] == ns["variante"])
        return s, s["variantes"][0]

    @staticmethod
    def _hechos_cumplen(req: dict, hechos: set) -> bool:
        """Una condición sobre datos del caso (estado_vinculo, hijos_menores, plazo_vencido...) solo se cumple si esos datos
        se conocen: llegan en `hechos` como "clave=valor". Sin el dato, la regla no se dispara (antes bastaba un "sí" cualquiera)."""
        conocidos = {}
        for h in hechos:
            if "=" in h:
                k, v = h.split("=", 1); conocidos[k] = v
        if not conocidos:
            return False
        for k, v in req.items():
            if k not in conocidos:
                return False
            vals = [str(x) for x in (v if isinstance(v, list) else [v])]
            got = conocidos[k]
            ok = False
            for x in vals:
                if x.startswith((">=", "<=", "<", ">")):
                    num = re.findall(r"[0-9.]+", x); gn = re.findall(r"[0-9.]+", got)
                    if num and gn:
                        a, b = float(gn[0]), float(num[0])
                        ok = (a >= b if x.startswith(">=") else a <= b if x.startswith("<=") else a < b if x.startswith("<") else a > b)
                elif got == x:
                    ok = True
                if ok:
                    break
            if not ok:
                return False
        return True

    def _coincide(self, c: dict, sid: str, respuesta: str | None, relato_n: str, enfoques: set, sin: set,
                  hechos: set, puertas: list) -> bool:
        if "situacion" in c and sid not in lista(c["situacion"]):
            return False
        if "bloque" in c and not any(sid.startswith(b) for b in lista(c["bloque"])):
            return False
        if "respuesta_pregunta" in c and not self._hechos_cumplen(c["respuesta_pregunta"], hechos):
            return False
        if "ruta_incluye" in c and not set(lista(c["ruta_incluye"])) & set(puertas):
            return False
        if "hechos_requeridos" in c and not set(c["hechos_requeridos"]) <= hechos:
            return False
        if "respuesta" in c and (respuesta or "") not in lista(c["respuesta"]):
            return False
        if "senal_alguna" in c and not any(norm(x) in relato_n for x in c["senal_alguna"]):
            return False
        if "senal_ninguna" in c and any(norm(x) in relato_n for x in c["senal_ninguna"]):
            return False
        if "enfoque" in c and not set(lista(c["enfoque"])) & enfoques:
            return False
        if "municipio_sin" in c and not set(lista(c["municipio_sin"])) & sin:
            return False
        return True

    def decidir(self, id_situacion: str, respuesta: str | None = None, relato: str = "",
                enfoques: list[str] | None = None, municipio_sin: list[str] | None = None,
                solo_reglas: list[str] | None = None, hechos: list[str] | None = None, _saltos: int = 0) -> dict:
        if _saltos == 0 and relato:
            al = self.alcance(relato)
            if not al["en_alcance"]:
                return {"id_situacion": None, "fuera_de_alcance": True, "alcance": al, "tipo_ruta": "fuera_de_alcance",
                        "puerta_1": None, "puertas_siguientes": [], "pasos": [], "conciliar": "no_aplica",
                        "remitir_a_persona": False, "urgencia": False, "lineas": [], "reglas_aplicadas": ["ALCANCE"]}
        s = self.sit[id_situacion]
        s2, v = self._variante(s, respuesta)
        if v is None:  # la respuesta manda a otra situación
            return self.decidir(s2["id"], None, relato, enfoques, municipio_sin, solo_reglas, hechos, _saltos + 1)
        s = s2
        urg = s.get("urgencia", {})
        r = {
            "id_situacion": s["id"], "tipo": s.get("tipo"), "nombre": s.get("nombre"),
            "explicacion": s["explicacion"], "id_variante": v["id"],
            "tipo_ruta": v["tipo_ruta"], "conciliar": v["conciliar"],
            "remitir_a_persona": v["remitir_a_persona"],
            "urgencia": bool(urg.get("aplica")), "lineas": list(urg.get("lineas", [])),
            "pasos": copy.deepcopy(sorted(v["pasos"], key=lambda p: p["orden"])),
            "vigilancia": v.get("vigilancia", []), "checklist": v.get("checklist", {}),
            "remitir_si": s.get("remitir_si", []), "reglas_aplicadas": [],
            "_por_respuesta": bool(respuesta and s.get("pregunta") and s.get("tipo") == "compleja"),
            "preguntas": [], "avisos": [], "restricciones": [], "tambien_situaciones": [],
        }
        rel, enf, sin, hs = norm(relato), set(enfoques or []), set(municipio_sin or []), set(hechos or [])
        self._hechos, self._sid, self._resp = hs, s["id"], respuesta or ""
        lista_reglas = self.reglas if solo_reglas is None else \
            [g for rid in solo_reglas for g in self.reglas if g["regla_id"] == rid]
        for g in lista_reglas:
            if solo_reglas is None and not self._coincide(g["condicion"], s["id"], respuesta, rel, enf, sin, hs, [p["puerta"] for p in r["pasos"]]):
                continue
            a = g["accion"]
            if r["_por_respuesta"]:
                # la persona ya eligió la variante al responder: la regla no reescribe la ruta, solo la complementa
                a = {k: v for k, v in a.items() if k not in ("puerta_1", "puerta_1_una_de", "puertas_siguientes", "tipo_ruta", "situacion", "variante")}
            if a.get("situacion") and a["situacion"] != s["id"] and a["situacion"] in self.sit and _saltos < 2:
                out = self.decidir(a["situacion"], a.get("respuesta"), relato, enfoques, municipio_sin, solo_reglas, hechos, _saltos + 1)
                if a.get("variante"):
                    out = self._forzar_variante(out, a["variante"])
                out["reglas_aplicadas"].insert(0, g["regla_id"])
                return out
            self._aplicar(r, a)
            # convención: una regla de varios temas fija el tipo de ruta si no lo dice
            if "tipo_ruta" not in a and g["tipo"] == "varios_temas":
                r["tipo_ruta"] = "varios_temas"
            r["reglas_aplicadas"].append(g["regla_id"])
        r.pop("_por_respuesta", None)
        r["puerta_1"] = r["pasos"][0]["puerta"] if r["pasos"] else None
        r["puertas_siguientes"] = [p["puerta"] for p in r["pasos"][1:]]
        return r

    def _forzar_variante(self, out: dict, vid: str) -> dict:
        s = self.sit[out["id_situacion"]]
        v = next((v for v in s["variantes"] if v["id"] == vid), None)
        if v:
            out.update(id_variante=v["id"], tipo_ruta=v["tipo_ruta"], conciliar=v["conciliar"],
                       remitir_a_persona=v["remitir_a_persona"], checklist=v.get("checklist", {}),
                       pasos=copy.deepcopy(sorted(v["pasos"], key=lambda p: p["orden"])))
            out["puerta_1"] = out["pasos"][0]["puerta"]
            out["puertas_siguientes"] = [p["puerta"] for p in out["pasos"][1:]]
        return out

    def _paso(self, cod: str) -> dict:
        """Paso que agrega una regla: se llena con la ficha de funciones de la entidad."""
        e = self.ent.get(cod, {})
        p = {"orden": 0, "puerta": cod, "agregado_por_regla": True, "nombre_ciudadano": e.get("nombre", cod)}
        if e.get("funciones"):
            p["por_que_aqui"] = e["funciones"][0]
        if e.get("norma"):
            p.update(norma=e["norma"], norma_fuente=e.get("fuente"), norma_verificada=bool(e.get("norma_verificada")))
        return p

    def _filtrar(self, codigos: list) -> list:
        return [c for c in codigos if self.competente(c, self._sid)]

    def _aplicar(self, r: dict, a: dict) -> None:
        if a.get("urgencia"):
            r["urgencia"] = True
        for l in lista(a.get("lineas")):
            if l not in r["lineas"]:
                r["lineas"].append(l)
        if "conciliar" in a:
            r["conciliar"] = a["conciliar"]
        if "remitir_a_persona" in a:
            r["remitir_a_persona"] = bool(a["remitir_a_persona"])
        if "tipo_ruta" in a:
            r["tipo_ruta"] = a["tipo_ruta"]
        if a.get("preguntar"):
            r["preguntas"].append(a["preguntar"])
        for k in ("avisos", "restricciones", "tambien_situaciones"):
            r[k].extend(a.get(k, []))
        pasos = r["pasos"]
        for viejo, nuevo in (a.get("reemplazar") or {}).items():
            nuevos = lista(nuevo)
            i = next((i for i, p in enumerate(pasos) if p["puerta"] == viejo), None)
            if i is not None:
                pasos[i:i + 1] = [self._paso(c) for c in nuevos if all(p["puerta"] != c for p in pasos)]
        a = dict(a)
        for k in ("agregar_al_inicio", "agregar", "puerta_1_una_de"):
            if a.get(k):
                a[k] = self._filtrar(lista(a[k]))
        if a.get("puerta_1") and not self.competente(a["puerta_1"], self._sid):
            r.setdefault("descartadas_por_competencia", []).append(a.pop("puerta_1"))
        for c in reversed(lista(a.get("agregar_al_inicio"))):
            pasos[:] = [p for p in pasos if p["puerta"] != c]
            pasos.insert(0, self._paso(c))
        for ref, nuevos in (a.get("agregar_antes_de") or {}).items():
            i = next((i for i, p in enumerate(pasos) if p["puerta"] == ref), None)
            if i is not None:
                for c in reversed(lista(nuevos)):
                    if all(p["puerta"] != c for p in pasos):
                        pasos.insert(i, self._paso(c))
        for q in lista(a.get("quitar")):
            pasos[:] = [p for p in pasos if p["puerta"] != q]
        una = lista(a.get("puerta_1_una_de"))
        if una and (not pasos or pasos[0]["puerta"] not in una):
            presentes = [p["puerta"] for p in pasos if p["puerta"] in una]
            a = {**a, "puerta_1": presentes[0] if presentes else una[0]}
        if a.get("puerta_1"):
            c = a["puerta_1"]
            ex = [p for p in pasos if p["puerta"] == c]
            pasos[:] = [p for p in pasos if p["puerta"] != c]
            pasos.insert(0, ex[0] if ex else self._paso(c))
        for ref, nuevos in (a.get("agregar_despues_de") or {}).items():
            idx = next((i for i, p in enumerate(pasos) if p["puerta"] == ref), len(pasos) - 1)
            for k, c in enumerate(lista(nuevos)):
                if all(p["puerta"] != c for p in pasos):
                    pasos.insert(idx + 1 + k, self._paso(c))
        for c in lista(a.get("agregar")):
            if all(p["puerta"] != c for p in pasos):
                pasos.append(self._paso(c))
        if "puertas_siguientes" in a:  # orden explícito después de la puerta 1
            orden = lista(a["puertas_siguientes"]) if not isinstance(a["puertas_siguientes"], str) else a["puertas_siguientes"].split()
            idx = {p["puerta"]: p for p in pasos}
            first = pasos[:1]
            pasos[:] = first + [idx.get(c, self._paso(c)) for c in orden if not first or c != first[0]["puerta"]]
        sub = (a.get("segun_situacion") or {}).get(self._sid)
        if isinstance(sub, dict):
            self._aplicar(r, sub)
        sub = (a.get("segun_respuesta") or {}).get(self._resp)
        if isinstance(sub, dict):
            self._aplicar(r, sub)
        for cond in a.get("condicionales", []):
            if cond["hecho"] in self._hechos:
                self._aplicar(r, cond["entonces"])
        for i, p in enumerate(pasos, 1):
            p["orden"] = i
