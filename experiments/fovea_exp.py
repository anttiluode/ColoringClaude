"""E7 · fovea: is the bottleneck the input or the constraints? (Antti's Nov 30 nap question)

Part A - vision sweep: full input (free) / full input paid by scanning / a fovea of W
         vertices with no, coarse, or unease-weighted peripheral vision.
Part B - why does the fovea do well? Looking made free, dwell swept from 1 step (which
         is nearly the full-input solver: choose a tile by its conflict count, then a
         conflict in it) to 256 steps. Two readers: zoom-by-unease and minconf+kick.

    python experiments/fovea_exp.py            # 40 seeds
    python experiments/fovea_exp.py --quick
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from coloring.fovea import Foveal  # noqa: E402
from coloring.graphs import planted, delaunay  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--quick", action="store_true"); a = ap.parse_args()
SEEDS = 6 if a.quick else 40
FAM = {"map": (lambda s: delaunay(600, 1000 + s), 4, 600_000),
       "planted": (lambda s: planted(300, 4.2, 3, 2000 + s), 3, 1_500_000)}
READ = {"zoom": dict(router="fixed:zoom", readers=("zoom",)),
        "minconf+kick": dict(router="mix", mix=[0.9, 0, 0, 0.1])}


def runs(fam, reader="zoom", **kw):
    g, k, B = FAM[fam]
    out = []
    for s in range(SEEDS):
        n, E = g(s)
        c = Foveal(n, E, k, 7 * s + 1, memory="failure", **READ[reader], **kw)
        ok, ops, best = c.run(B)
        out.append(dict(ok=ok, ops=ops, acq=c.acq, sacc=c.saccades, wasted=c.wasted))
    solved = [r for r in out if r["ok"]]
    ops = sorted(r["ops"] if r["ok"] else float("inf") for r in out)
    med = ops[len(ops) // 2]
    tot_ops = sum(r["ops"] for r in out)
    return {"solved": len(solved), "runs": len(out),
            "median_ops": None if med == float("inf") else med,
            "acq_share": round(sum(r["acq"] for r in out) / max(1, tot_ops), 3),
            "mean_saccades": round(sum(r["sacc"] for r in out) / len(out), 1)}


R = {"A_vision": {}, "B_focus": {}}
t0 = time.time()
for fam in FAM:
    A = R["A_vision"][fam] = {}
    A["full input, free"] = runs(fam, vision="full")
    A["full input, paid scan each step"] = runs(fam, vision="scan")
    for W in (8, 16, 32, 64, 128):
        for per in ("none", "coarse", "unease"):
            A[f"fovea W={W}, periphery {per}"] = runs(fam, vision="fovea", W=W, periphery=per)
            print("A", fam, W, per, A[f"fovea W={W}, periphery {per}"], flush=True)
    B = R["B_focus"][fam] = {}
    for rd in READ:
        B[f"{rd}: full input"] = runs(fam, rd, vision="full")
        for d in (1, 4, 16, 64, 256):
            B[f"{rd}: free-look fovea W=16, dwell {d}"] = runs(fam, rd, vision="fovea", W=16, periphery="coarse",
                                                            dwell=d, free_look=True)
            print("B", fam, rd, d, B[f"{rd}: free-look fovea W=16, dwell {d}"], flush=True)
R["meta"] = {"seeds": SEEDS, "seconds": round(time.time() - t0, 1)}
out = os.path.join(os.path.dirname(__file__), "..", "results", "fovea_quick.json" if a.quick else "fovea.json")
json.dump(R, open(out, "w"), indent=1)
print("done", R["meta"])
