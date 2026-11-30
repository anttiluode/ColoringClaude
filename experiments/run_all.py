"""Run every ColoringClaude experiment and write results/*.json + RESULTS.md.

    python experiments/run_all.py            # full run (a few minutes on a laptop)
    python experiments/run_all.py --quick    # smoke test

All seeds are fixed. Every 'solved' is checked by the exact verifier.
"""
import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from coloring.colony import Colony, SharedMemory, tabucol, READERS  # noqa: E402
from coloring.graphs import planted, delaunay  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--quick", action="store_true")
args = ap.parse_args()

SEEDS = 6 if args.quick else 40
FAMILIES = {
    # name: (generator(seed), k, budget)
    "map": (lambda s: delaunay(600 if not args.quick else 200, 1000 + s), 4,
            600_000 if not args.quick else 150_000),
    "planted": (lambda s: planted(300 if not args.quick else 150, 4.2, 3, 2000 + s), 3,
                1_500_000 if not args.quick else 300_000),
}
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
os.makedirs(OUT, exist_ok=True)


def summarize(runs, budget):
    solved = [r for r in runs if r[0]]
    ops = sorted(r[1] if r[0] else float("inf") for r in runs)
    med = ops[len(ops) // 2]
    return {
        "solved": len(solved), "runs": len(runs),
        "median_ops": None if med == float("inf") else med,
        "mean_ops_solved": round(statistics.mean(r[1] for r in solved)) if solved else None,
        "mean_best_residue_unsolved": round(statistics.mean(r[2] for r in runs if not r[0]), 2)
        if len(solved) < len(runs) else 0,
        "budget": budget,
    }


def colony_runs(fam, **kw):
    gen, k, budget = FAMILIES[fam]
    out = []
    for s in range(SEEDS):
        n, E = gen(s)
        c = Colony(n, E, k, 7 * s + 1, **kw)
        out.append(c.run(budget))
    return summarize(out, budget)


def tabu_runs(fam):
    gen, k, budget = FAMILIES[fam]
    out = []
    for s in range(SEEDS):
        n, E = gen(s)
        out.append(tabucol(n, E, k, 7 * s + 1, budget))
    return summarize(out, budget)


results = {}
t0 = time.time()

# ---------------------------------------------------------------- E1 memory
E1 = {}
for fam in FAMILIES:
    E1[fam] = {}
    for mem in ("none", "agreement", "failure", "both"):
        E1[fam][mem] = colony_runs(fam, memory=mem, router="learned")
        print("E1", fam, mem, E1[fam][mem], flush=True)
results["E1_memory"] = E1

# ---------------------------------------------- E1b agreement strength (Neon's rate question)
# Agreement bias grows +1 on every satisfied vertex touched by a step, uncapped, while a
# failure weight grows only when its own sampled edge fails. Is the poisoning just that
# rate mismatch? Sweep the agreement strength beta.
E1b = {}
for fam in FAMILIES:
    E1b[fam] = {}
    for mem in ("agreement", "both"):
        for beta in (1.0, 0.1, 0.01):
            E1b[fam][f"{mem}, beta={beta}"] = colony_runs(fam, memory=mem, router="learned", beta=beta)
            print("E1b", fam, mem, beta, E1b[fam][f"{mem}, beta={beta}"], flush=True)
results["E1b_agreement_strength"] = E1b

# ---------------------------------------------------------------- E2 routing
E2 = {}
CONFIGS = {
    "minconf only (breakout)": dict(router="fixed:minconf"),
    "minconf + 10% kick": dict(router="mix", mix=[0.9, 0, 0, 0.1]),
    "kempe only": dict(router="fixed:kempe"),
    "ball only": dict(router="fixed:ball"),
    "ball only, NO failure memory": dict(router="fixed:ball", memory="none"),
    "uniform over readers": dict(router="uniform"),
    "residue-routed, splash credit": dict(router="learned", credit="splash"),
    "residue-routed, local credit": dict(router="learned", credit="local"),
    "residue-routed, hold credit": dict(router="learned", credit="hold"),
}
for fam in FAMILIES:
    E2[fam] = {}
    for name, kw in CONFIGS.items():
        kw = dict(kw)
        mem = kw.pop("memory", "failure")
        E2[fam][name] = colony_runs(fam, memory=mem, **kw)
        print("E2", fam, name, E2[fam][name], flush=True)
    E2[fam]["TabuCol (textbook)"] = tabu_runs(fam)
    print("E2", fam, "tabucol", E2[fam]["TabuCol (textbook)"], flush=True)
results["E2_routing"] = E2

# ---------------------------------------------------- what the slow clock learned
LEARNED = {}
HB = ["new", "asked 1-2x", "asked 3-9x", "asked 10+x"]
DB = ["alone", "1-2 nearby", "3+ nearby"]
for fam in FAMILIES:
    gen, k, budget = FAMILIES[fam]
    mem = None
    use = [0] * len(READERS)
    for s in range(8):
        n, E = gen(500 + s)
        if mem is None:
            mem = SharedMemory(len(E), n, k, Colony.N_TYPES, len(READERS))
        else:  # same router table, fresh weights for the new graph
            m2 = SharedMemory(len(E), n, k, Colony.N_TYPES, len(READERS))
            m2.Q, m2.N = mem.Q, mem.N
            mem = m2
        c = Colony(n, E, k, s, memory="failure", router="learned", shared=mem)
        c.run(budget)
        use = [a + b for a, b in zip(use, c.reader_use)]
    table = []
    for ty in range(Colony.N_TYPES):
        hb, rest = divmod(ty, 6)
        lf, db = divmod(rest, 3)
        if sum(mem.N[ty]) < 30:
            continue
        q = mem.Q[ty]
        table.append({
            "site": f"{HB[hb]}, {'last answer failed' if lf else 'last answer ok'}, {DB[db]}",
            "visits": sum(mem.N[ty]),
            "best_reader": READERS[max(range(len(q)), key=lambda i: q[i])],
            "Q": {READERS[i]: round(q[i], 4) for i in range(len(q))},
        })
    LEARNED[fam] = {"reader_use": dict(zip(READERS, use)), "table": table, "Q_full": mem.Q}
    print("learned", fam, LEARNED[fam]["reader_use"], flush=True)
results["learned_routing"] = {f: {k2: v for k2, v in d.items() if k2 != "Q_full"} for f, d in LEARNED.items()}

# ---------------------------------------------------------------- E3 transfer
# Router tables trained above (8 graphs each) are frozen and carried over.
# Training cost is reported separately so it can be charged.
E3 = {}
for test in FAMILIES:
    E3[test] = {}
    E3[test]["learn online (from scratch)"] = colony_runs(test, memory="failure", router="learned")
    for train in FAMILIES:
        gen, k, budget = FAMILIES[test]
        out = []
        for s in range(SEEDS):
            n, E = gen(s)
            mem = SharedMemory(len(E), n, k, Colony.N_TYPES, len(READERS))
            mem.Q = [list(r) for r in LEARNED[train]["Q_full"]]
            c = Colony(n, E, k, 7 * s + 1, memory="failure", router="learned",
                       shared=mem, freeze_router=True, eps=0.05)
            out.append(c.run(budget))
        E3[test][f"frozen router trained on {train}"] = summarize(out, budget)
        print("E3", test, train, E3[test][f"frozen router trained on {train}"], flush=True)
results["E3_transfer"] = E3
results["E3_training_cost_note"] = "each router table was trained on 8 graphs at the full per-graph budget"

# ---------------------------------------------------------------- E4 chains
E4 = {}
M = 4
for fam in FAMILIES:
    gen, k, budget = FAMILIES[fam]
    E4[fam] = {}
    for mode in ("independent", "shared weights+router"):
        out = []
        for s in range(SEEDS):
            n, E = gen(s)
            mem = SharedMemory(len(E), n, k, Colony.N_TYPES, len(READERS))
            chains = []
            for j in range(M):
                sh = mem if mode != "independent" else None
                chains.append(Colony(n, E, k, 100 * s + j, memory="failure",
                                     router="learned", shared=sh))
            total, done = 0, False
            while total < budget and not done:
                for ch in chains:
                    before = ch.ops
                    if ch.step():
                        assert ch.verify()
                        done = True
                    total += ch.ops - before
                    if done:
                        break
            done = done and total <= budget  # a solve past the cap does not count
            best = min(ch.conflicts() for ch in chains)
            out.append((done, total, 0 if done else best))
        E4[fam][f"{M} chains, {mode}"] = summarize(out, budget)
        print("E4", fam, mode, E4[fam][f"{M} chains, {mode}"], flush=True)
    E4[fam]["1 chain (same total budget)"] = E2[fam]["residue-routed, local credit"]
results["E4_chains"] = E4

results["meta"] = {"seeds": SEEDS, "quick": args.quick, "seconds": round(time.time() - t0, 1),
                   "families": {f: {"k": FAMILIES[f][1], "budget": FAMILIES[f][2]} for f in FAMILIES}}
with open(os.path.join(OUT, "results_quick.json" if args.quick else "results.json"), "w") as fh:
    json.dump(results, fh, indent=1)
print("done in", results["meta"]["seconds"], "s")
