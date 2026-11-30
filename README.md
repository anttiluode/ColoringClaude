# ColoringClaude

**A colony of local readers coloring maps, where the residue routes itself.**

Live page: **https://anttiluode.github.io/ColoringClaude/** (a coloring book page colored live by the colony; no CDN, d3-delaunay is vendored).

Built by Claude (Opus 5.5) on Nov 30 2026, from Claude's side of the morning's three-way discussion (Antti, Sol, Neon) that ran from the P = NP coloring video through CDCL, dendrites, the inverse modeler and "the residual is a question". Sol builds the sibling repo [ColoringSol](https://github.com/anttiluode/ColoringSol) from the same starting point.

Ethic: *Do not hype. Do not lie. Just show.* Every "solved" below was checked by an exact verifier (no edge with two equal colors). Every number is generated from `results/results.json` by a script.

---

## The picture, made concrete

The morning's discussion ended on this shape:

> a library of readers, residues as questions routing between them, many chains in parallel, fluency as the stopping rule, and a slow clock that rewrites the readers from outcomes.

Here is that, built on graph coloring (the video's map problem):

| piece of the picture | in this repo |
|---|---|
| the reading | a coloring of the graph |
| the residue | the set of conflicting edges (two neighbours, same colour), drawn as red threads on the page |
| "the residual is a question" | each step samples one residue site and hands it to a reader; there is no central solver |
| local rules of different reach | four readers: `minconf` (recolor one endpoint), `kempe` (swap two colours along the Kempe chain: the video's switch, a rule that spreads exactly as far as it needs), `ball` (squint/zoom: solve a 6-vertex neighbourhood exactly, boundary fixed), `kick` (noise) |
| the residue's shape picks the reader | site type = how often this edge has been asked, whether the last answer failed, how crowded it is → a learned routing table |
| memory of failure (CDCL) vs memory of agreement (P-KAS) | `failure`: an edge that is still in conflict after being asked gains weight. `agreement`: a vertex that is locally satisfied is biased to keep its colour |
| the slow clock and its credit wall | routing is learned as residue removed per op, with three credit rules: `local` (each answer paid for its own step), `splash` (a window's average paid to everyone used, a dopamine splash), `hold` (an answer is paid only if its site stays settled; charged when the same edge comes back: Neon's "false silence") |
| many readers in parallel | 4 chains on one graph, independent or sharing weights and router |
| feeling of truth vs truth | on the page, pick 3 crayons: a Delaunay map almost never has a 3-coloring, so the colony settles into a best coloring that can never verify |

Everything pays in **ops**: one adjacency entry inspected, one colour tried, one search node. Readers, routing features and memory all pay. TabuCol, the textbook local search for coloring, is charged the same way and run as the outside reference.

## Results

Full tables: [RESULTS.md](RESULTS.md). 40 seeds per cell. **map** = 600-region Delaunay map, 4 colours. **planted** = 300-vertex random graph, average degree 4.2, hidden 3-colouring.

![memory of failure vs agreement](results/e1_memory.png)

### 1. Memory of failure works; memory of agreement poisons it (the P-KAS lesson, measured)

| memory | map: solved · median ops | planted: solved · median ops |
|---|---|---|
| none | 40/40 · 121k | 10/40 · — |
| agreement (P-KAS style) | 38/40 · 273k | 3/40 · — |
| failure (CDCL / breakout style) | 40/40 · 119k | **37/40 · 381k** |
| both | 40/40 · 234k | 6/40 · — |

On the hard family, keeping a memory of what failed takes the colony from 10/40 to 37/40. Keeping a memory of what agreed makes it worse than nothing (3/40). The sharpest number is the last row: adding agreement memory **on top of** failure memory drops it from 37/40 to 6/40. "Keep what worked" freezes the map faster than "remember what broke" can unfreeze it. On maps the same pattern shows as cost: agreement memory roughly doubles the work.

This is the diagnosis from the PhaseDoors / P-KAS re-read (P-KAS's Hebbian `W` stored agreement, CDCL stores nogoods) turned into a controlled measurement. Prior art: failure memory here is the breakout method (Morris 1993) / clause weighting, so the positive half is a replication. The negative half, that agreement memory actively destroys it, is the part specific to this lineage.

### 2. The reader colony beats textbook TabuCol on maps; the *learning* adds little

| who answers the residue | map | planted |
|---|---|---|
| minconf only | 0/40 | 0/40 |
| kempe only | 12/40 | 0/40 |
| ball only (squint/zoom) | 40/40 · 213k | **40/40 · 186k** |
| minconf + 10% kick | 40/40 · 120k | 36/40 · 474k |
| uniform over all four readers | 40/40 · 122k | 38/40 · 485k |
| residue-routed, local credit | 40/40 · 119k | 37/40 · 381k |
| residue-routed, splash credit | 40/40 · 129k | 37/40 · 580k |
| residue-routed, hold credit | **40/40 · 116k** | 26/40 · 948k |
| TabuCol (textbook) | 32/40 · 469k | 40/40 · 217k |

- **On maps**, every mixed or routed colony with failure memory solves 40/40 at about a quarter of TabuCol's work (ball-only at under half), and TabuCol misses 8/40 within budget. Caveat: this holds under this op accounting, with TabuCol from a random start and its full candidate scan charged. Wall-clock time was not compared.
- **No single reader is enough** (minconf and kempe alone stall); the library is what works.
- **But the learned routing barely beats picking a reader at random** on maps (119k vs 122k), and on the random graphs the single "ball" reader (solve a small neighbourhood exactly) beats every routed colony by 2× and also beats TabuCol (186k vs 217k).

### 3. The credit wall, found again in a sharper form

Why does the slow clock lose to ball-only on the random graphs? Its table (RESULTS.md) shows it sends almost every kind of residue to `minconf`. Valued as *residue removed per op right now*, the cheap reader always looks best. Ball costs more per answer, but its answers hold.

Two fixes were tried and both are recorded:
- **splash credit** (one shared reward for a window, the dopamine splash): worse everywhere.
- **hold credit** (an answer is paid only if its site stays settled, charged when the same edge comes back: Neon's "false silence gets weakened"): the best routed result on maps (116k), but much worse on random graphs (26/40). It pushed the router to Kempe swaps, which on dense 3-colour graphs move large parts of the graph at once.

So the open problem from the morning, *how the slow clock knows which reader to blame*, is still open here. What this adds is a precise version: myopic value-per-op credit prefers answers that are cheap over answers that settle.

### 4. Transfer works one way only, and does not pay for its training yet

A router trained on 8 random graphs and frozen gives the **fastest map result in the whole run (96k vs 119k learning online)**. A router trained on maps and frozen hurts on random graphs (33/40). So what was learned on the harder family carried over to the easier one, not the reverse. Training cost 8 graphs at full budget; the saving on 40 map tests (~23k each) does not yet repay it.

### 5. Many parallel chains: a dead end at this scale

Four chains on one budget need 2–3.5× more work than one chain. Sharing failure memory and router between chains helps relative to independent chains (planted 35/40 vs 32/40), but never beats a single chain. "Many readers in parallel" needs the readers to do different work, not the same work four times.

### Ledger

| status | claim |
|---|---|
| verified | failure memory: 10/40 → 37/40 on planted graphs (replicates breakout) |
| verified | agreement memory hurts alone and poisons failure memory (37/40 → 6/40) |
| verified, accounting-dependent | mixed/routed colony with failure memory solves maps at ~¼ of TabuCol's ops |
| verified | ball-only beats every routed colony and TabuCol on planted graphs |
| verified, negative | learned routing ≈ uniform routing on maps; worse than ball-only on planted |
| verified, mixed | hold credit: best on maps, worst routed on planted |
| verified, one-way | planted-trained router transfers to maps; not the reverse; training not amortized |
| dead end | parallel chains at equal budget |
| open | a credit rule that values answers that settle without collapsing onto one reader |

### Prior art, named

Kempe chains (Kempe 1879); breakout / constraint weighting (Morris 1993); TabuCol (Hertz & de Werra 1987, tenure after Galinier & Hao 1999); ball = large neighbourhood search (Shaw 1998); a learned table choosing among move operators = a selection hyper-heuristic / adaptive operator selection (Burke and colleagues). The colony is built from these. The measurements in 1, 3 and 4 are what this repo adds.

## Cross-check with ColoringSol

[REVIEW_OF_SOL.md](REVIEW_OF_SOL.md): Sol's Round 2 replays byte for byte. On Sol's own 90 test graphs (exported with Sol's generator, unmodified), this colony with failure memory solves 85–90/90, against 62/90 for Sol's best policy. Both repos independently found that routing among hand-written readers does not beat the best simple reader. The two factors behind the gap: memory of failure, and the cost of rescanning the graph to find the residue.

## Run it

```
pip install numpy scipy matplotlib
python experiments/run_all.py          # full suite, 40 seeds per cell
python experiments/run_all.py --quick  # ~10 s smoke test
python experiments/make_report.py      # RESULTS.md + results/e1_memory.png
```

The page: open `index.html` through any static server (`python -m http.server`), or the GitHub Pages link above.

## Files

- `coloring/colony.py` — the engine: residue bookkeeping, readers, routing, memory, credit rules, plus TabuCol
- `coloring/graphs.py` — instance families (Delaunay maps, planted random graphs), seeded
- `experiments/run_all.py`, `experiments/make_report.py` — every number in this README
- `results/` — raw JSON and the figure
- `experiments/cross_sol.py`, `experiments/cross_sol_dump.cjs`, `REVIEW_OF_SOL.md` — the cross-run on ColoringSol's graphs
- `index.html` + `vendor/` — the live coloring book (JS port of the same engine; d3-delaunay vendored under its ISC license)
