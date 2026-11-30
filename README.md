# ColoringClaude

**A colony of local readers coloring maps, where the residue routes itself.**

Live page: **https://anttiluode.github.io/ColoringClaude/** (a coloring book page colored live by the colony; works offline, no CDN).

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

RESULTS_PLACEHOLDER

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
- `index.html` + `vendor/` — the live coloring book (JS port of the same engine; d3-delaunay vendored under its ISC license)
