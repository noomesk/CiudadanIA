"""Mide el acierto del backend: triage -> extracción -> fuentes y Jev -> reglas, sin la redacción (más barata).

Uso, desde apps/api y con ANTHROPIC_API_KEY en el entorno:
    uv run python ../../eval/run_eval.py                          # eval/casos_equipo.jsonl
    uv run python ../../eval/run_eval.py --ids E51,E87 --detalle
    uv run python ../../eval/run_eval.py --casos ../../data/json/casos_taxonomia.json   # 120 de Derecho

Una puerta esperada cuenta si aparece en la tarjeta. Códigos especiales:
"aceptable" suma las otras puertas y el juez de "si no hay acuerdo".
PREV = reclamo previo a la empresa o entidad (paso_previo); TUT = tutela (notas o paso previo).
Escribe eval/results/<archivo>.csv (carpeta ignorada por git).
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.db.local_store import get_store  # noqa: E402
from app.llm.client import LLMError, get_llm  # noqa: E402
from app.pipeline import extract, orchestrator, refine, route, triage  # noqa: E402
from app.rag.retriever import get_retriever  # noqa: E402
from app.utils.text import norm  # noqa: E402


def doors(card, store) -> tuple[set[str], set[str]]:
    first = {d.codigo for d in card.primera_puerta}
    if card.paso_previo:
        first.add("PREV")
    if "tutela" in norm(" ".join([*card.notas, card.paso_previo or ""])):
        first.add("TUT")
    later = {code for code, e in store.entidades.items()
             if card.si_no_hay_acuerdo and norm(e["nombre"].split(" (")[0]) in norm(card.si_no_hay_acuerdo)}
    return first, {d.codigo for d in card.otras_puertas} | later


async def evaluate(case: dict, store, llm) -> dict:
    ev, reglas = None, "triage"
    t0 = time.perf_counter()
    tri = triage.run(case["relato"])
    if tri.triggered:
        card, sid, conf = triage.emergency_card(store, tri), "EMERGENCIA", 1.0
    else:
        for attempt in range(3):
            try:
                ext = await extract.run(llm, case["relato"])
                break
            except LLMError:
                if attempt == 2:
                    raise
                await asyncio.sleep(2 * (attempt + 1))
        ev = await orchestrator.gather_evidence(orchestrator.Deps(store, llm, get_retriever()), ext, case["relato"])
        decision = refine.apply(route.run(store, ev.ext, case["relato"]), ev.case)
        reglas = " ".join(r.split(" (")[0] for r in decision.reglas_aplicadas)
        card, sid, conf = orchestrator.assemble_card(decision, ev, None), ev.ext.submateria_id, ev.ext.confianza
    first, others = doors(card, store)
    want = set(case["codigos_esperados"])
    return {"id": case["id"], "materia": case["materia"], "relato": case["relato"], "submateria": sid,
            "tema": int(sid in case["submaterias"]) if "submaterias" in case else "",
            "confianza": conf, "certeza": card.certeza, "primera": " ".join(sorted(first)),
            "otras": " ".join(sorted(others)), "esperados": " ".join(case["codigos_esperados"]),
            "sin_codigo": "; ".join(case["sin_codigo"]), "puerta": int(bool(first & want)),
            "aceptable": int(bool((first | others) & want)), "evaluable": int(bool(want)),
            "jev": "" if ev is None or ev.fit is None else round(ev.fit, 2),
            "reglas": reglas,
            "fuentes": " | ".join(s.titulo for s in card.fuentes if s.url), "notas": " ".join(card.notas),
            "segundos": round(time.perf_counter() - t0, 1)}


def load_cases(path: Path, store) -> list[dict]:
    if path.suffix == ".jsonl":
        return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    # Casos de Derecho: traen la submateria; la puerta esperada es la de su ficha.
    out = []
    for c in json.loads(path.read_text(encoding="utf-8")):
        valid = c["submaterias_validas"].replace(";", " ").replace(",", " ").split()
        codes = " ".join(store.submaterias.get(v, {}).get("primera_puerta_codigos", "CJU") for v in valid).split()
        out.append({"id": c["id"], "materia": c["rama_esperada"], "relato": c["relato"], "completo": True,
                    "codigos_esperados": sorted(set(codes)), "sin_codigo": [], "submaterias": valid})
    return out


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", type=Path, default=ROOT / "eval" / "casos_equipo.jsonl")
    ap.add_argument("--ids", default="")
    ap.add_argument("--detalle", action="store_true", help="muestra todos los casos, no solo los fallos")
    args = ap.parse_args()
    only = {i for i in args.ids.split(",") if i}
    store, llm, sem = get_store(), get_llm(), asyncio.Semaphore(6)
    cases = load_cases(args.casos, store)
    cases = [c for c in cases if c["completo"] and (not only or c["id"] in only)]

    async def one(c):
        async with sem:
            return await evaluate(c, store, llm)

    rows = [await one(cases[0])] + list(await asyncio.gather(*map(one, cases[1:])))  # el primero llena la caché
    out = ROOT / "eval" / "results" / f"{args.casos.stem}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    ev = [r for r in rows if r["evaluable"]]
    print(f"IA: {llm.name} · {len(rows)} casos · {len(rows) - len(ev)} sin ninguna puerta en la taxonomía")
    if ev:
        print(f"  Primera puerta: {100 * sum(r['puerta'] for r in ev) / len(ev):.1f} %"
              f" · Aceptable: {100 * sum(r['aceptable'] for r in ev) / len(ev):.1f} % (sobre {len(ev)})")
    if rows[0]["tema"] != "":
        print(f"  Tema exacto: {100 * sum(r['tema'] for r in rows) / len(rows):.1f} %")
    by = collections.defaultdict(lambda: [0, 0])
    for r in ev:
        by[r["materia"]][0] += r["puerta"]
        by[r["materia"]][1] += 1
    print("  Por materia:", ", ".join(f"{m} {a}/{n}" for m, (a, n) in sorted(by.items())))
    for r in rows:
        if args.detalle or not r["puerta"]:
            tag = "ok" if r["puerta"] else "parcial" if r["aceptable"] else "FALLA" if r["evaluable"] else "sin código"
            print(f"  {r['id']} [{tag}] {r['relato'][:75]} | {r['submateria']} {r['confianza']} | da {r['primera']}"
                  f" | espera {r['esperados'] or '-'} | fuera: {r['sin_codigo'] or '-'}")


if __name__ == "__main__":
    asyncio.run(main())
