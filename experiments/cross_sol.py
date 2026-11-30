"""Cross-check: ColoringClaude's colony on ColoringSol's Round 2 test graphs.

The graphs are exported with Sol's own generator code, unmodified:
    node experiments/cross_sol_dump.cjs <path-to-ColoringSol>/round2.cjs > results/sol_graphs.json
    python experiments/cross_sol.py

Two accountings, both at Sol's budget of 60,000:
  native   - this repo's ops (the residue set is kept incrementally, as each
             vertex knows its own conflicts)
  sol-scan - additionally charge one op per edge every step, i.e. Sol's
             `observe`, which rescans the whole graph to find the residue
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from coloring.colony import Colony  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
G = json.load(open(os.path.join(ROOT, "results", "sol_graphs.json")))
BUDGET = 60_000
CONFIGS = {
    "minconf+kick, no memory": dict(memory="none", router="mix", mix=[0.9, 0, 0, 0.1]),
    "minconf+kick, failure memory": dict(memory="failure", router="mix", mix=[0.9, 0, 0, 0.1]),
    "ball only, failure memory": dict(memory="failure", router="fixed:ball"),
    "routed, no memory": dict(memory="none", router="learned"),
    "routed, failure memory": dict(memory="failure", router="learned"),
}
# Sol's Round 2 numbers for the same graphs (runs/round2.json summary), for reference
SOL = {"single": (60, 36263), "memory (Sol's learned patches)": (62, 34386), "random3": (61, 38849),
       "exact2": (57, 35556)}


def run(g, seed, scan, kw):
    edges = [tuple(e) for e in g["edges"]]
    c = Colony(g["n"], edges, 3, seed, **kw)
    extra = len(edges) if scan else 0
    while c.ops < BUDGET:
        if not c.conf:
            ok = all(c.col[a] != c.col[b] for a, b in edges)  # independent check
            return ok, c.ops
        c.step()
        c.ops += extra
    return False, BUDGET


out = {"budget": BUDGET, "sol_reference": SOL, "results": {}}
for acc in ("native", "sol-scan"):
    out["results"][acc] = {}
    for name, kw in CONFIGS.items():
        fam = {}
        works = []
        for g in G:
            if g["family"] == "K4control":
                continue
            ok, w = run(g, g["seed"] + 1, acc == "sol-scan", kw)
            fam.setdefault(g["family"], 0)
            fam[g["family"]] += ok
            works.append(w)
        ctrl = sum(run(g, g["seed"] + 1, acc == "sol-scan", kw)[0] for g in G if g["family"] == "K4control")
        out["results"][acc][name] = {"solved": sum(fam.values()), "by_family": fam,
                                     "mean_work": round(sum(works) / len(works)),
                                     "K4_controls_accepted": ctrl}
        print(acc, name, out["results"][acc][name], flush=True)
json.dump(out, open(os.path.join(ROOT, "results", "cross_sol.json"), "w"), indent=1)
