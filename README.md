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

**Corrected after cross-review (Nov 30, round 2).** Sol (ColoringSol Round 3) and Neon read `colony.py` and found three real defects: the ball reader's exact search pruned unsoundly when agreement memory made costs negative; the ball's candidate ranking scanned neighbours without charging them; hold credit punished conflicts that only existed mid-patch. All three are fixed, a solve that finishes past the cap no longer counts, and every number below is from the corrected run. What changed is listed under [Corrections](#corrections).

![memory of failure vs agreement](results/e1_memory.png)

### 1. Memory of failure works; memory of agreement poisons it, even when weak

| memory | map: solved · median ops | planted: solved · median ops |
|---|---|---|
| none | 40/40 · 128k | 15/40 · — |
| agreement (P-KAS style) | 1/40 · — | 0/40 · — |
| failure (CDCL / breakout style) | 40/40 · 131k | **38/40 · 372k** |
| both | 4/40 · — | 1/40 · — |

On the hard family, keeping a memory of what failed takes the colony from 15/40 to 38/40. Keeping a memory of what agreed is worse than nothing, and adding it **on top of** failure memory wipes failure memory out (38/40 → 1/40).

Neon asked whether that is just a rate artifact: agreement bias grows +1 on every satisfied vertex a step touches, while a failure weight grows only when its own edge fails. So agreement strength was swept (E1b):

| agreement strength | agreement alone: map · planted | with failure memory: map · planted |
|---|---|---|
| 1.0 | 1/40 · 0/40 | 4/40 · 1/40 |
| 0.1 | 40/40 at 189k · 8/40 | 40/40 at 164k · 30/40 |
| 0.01 | 40/40 at 178k · 6/40 | 40/40 at 164k · 34/40 |

Mostly yes: at full strength the collapse is about strength. But the harm does not go away. At 1% strength agreement memory still solves fewer planted graphs than no memory (6 vs 15), still costs ~40% more work on maps, and still drags failure memory down (34 vs 38 solved, 640k vs 372k median). "Keep what worked" is harmful at every strength tried; how harmful depends on strength.

This is the P-KAS diagnosis (its Hebbian `W` stored agreement; CDCL stores nogoods) turned into a controlled measurement. Prior art: failure memory is the breakout method (Morris 1993) / clause weighting, so the positive half is a replication.

### 2. The reader colony beats TabuCol on maps; every reader depends on failure memory; the *learning* adds little

| who answers the residue | map | planted |
|---|---|---|
| minconf only | 0/40 | 0/40 |
| kempe only | 12/40 | 0/40 |
| ball only (squint/zoom) | 40/40 · 260k | 40/40 · 255k |
| ball only, **no failure memory** | 0/40 | 0/40 |
| minconf + 10% kick | **40/40 · 120k** | 36/40 · 474k |
| uniform over all four readers | 40/40 · 130k | 38/40 · 503k |
| residue-routed, local credit | 40/40 · 131k | 38/40 · 372k |
| residue-routed, splash credit | 40/40 · 137k | 35/40 · 638k |
| residue-routed, hold credit | 40/40 · 126k | 34/40 · 414k |
| TabuCol (textbook) | 32/40 · 469k | **40/40 · 217k** |

- **On maps**, the mixed and routed colonies with failure memory solve 40/40 at about a quarter of TabuCol's work; TabuCol misses 8/40 within budget. This holds under this op accounting, with TabuCol from a random start and its full candidate scan charged. Wall-clock time was not compared.
- **On planted graphs TabuCol is the best thing in the table** (40/40 at 217k). The earlier claim that ball-only beat TabuCol there was an accounting artifact (uncharged ranking scans) and is retracted.
- **The ball reader is nothing without failure memory** (Sol's requested control): 40/40 with it, 0/40 without, on both families.
- **Learned routing ≈ random choice of reader** on maps (131k vs 130k), and the plain minconf + kick mix is cheaper than both there. On planted graphs ball-only still solves more than any routed colony (40 vs 38).

### 3. The credit wall, found again in a sharper form

The slow clock sends almost every kind of residue to `minconf` (table in RESULTS.md). Valued as *residue removed per op right now*, the cheap reader always looks best, even where a costlier answer would hold.

- **splash credit** (one shared reward per window, a dopamine splash): worse everywhere.
- **hold credit** (an answer is paid only if its site stays settled; Neon's "false silence gets weakened"): best routed result on maps (126k), worse than local credit on planted (34 vs 38). After Sol's fix it no longer collapses there (it was 26/40 when mid-patch conflicts were wrongly charged), but it still doesn't win.

So the morning's open question, *how the slow clock knows which reader to blame*, stays open here, in a precise form: myopic value-per-op credit prefers answers that are cheap over answers that settle.

### 4. Frozen routers beat learning online on maps; training is not amortized

On maps, either frozen router beats learning from scratch: trained on maps 99k, trained on planted 101k, versus 131k online. The router trained on maps hurts on planted graphs (34/40 vs 38/40 online). Training cost 8 graphs at full budget, which 40 test maps do not repay.

### 5. Many parallel chains: a dead end at this scale

Four chains on one budget need 1.6–3.4× more work than one chain. Sharing failure memory and router helps relative to independent chains (planted 34/40 vs 31/40), but never beats a single chain.

### 6. Probe: let the unease set the zoom (no router at all)

After the corrected run, Antti's thought: the thing that zooms in and out is a lens, maybe what a soma does when it sets how wide to look. The colony already has the knob: `minconf` looks 1 vertex wide, `ball` 6. So instead of a learned router, let each residue site's own failure weight set its aperture: read 1 wide while the site is fresh, and a ball of `2 + w` vertices (capped) once failures have piled up there (`experiments/zoom_probe.py`, `results/zoom_probe.txt`; same graphs and seeds as E2, one run, not yet in the main suite).

| | map | planted |
|---|---|---|
| residue-routed, local credit | 40/40 · 131k | 38/40 · 372k |
| minconf + kick | **40/40 · 120k** | 36/40 · 474k |
| **zoom by unease, cap 6** | 40/40 · 127k | **40/40 · 211k** |
| **zoom by unease, cap 8** | 40/40 · 127k | 39/40 · **163k** |
| TabuCol | 32/40 · 469k | 40/40 · 217k |

On the hard family, letting the unease choose the width beats the learned router by about 2× and matches TabuCol (cap 6: 40/40, 211k vs 217k; cap 8: faster median, one miss). On maps it's in the pack. It needs no credit assignment: the failure memory *is* the zoom controller, which sidesteps the wall in section 3 instead of solving it. Prior art: widening the neighbourhood when stuck is variable neighbourhood search (Mladenović & Hansen 1997). What's specific here is that the width is set per site by that site's own accumulated failure.

### 7. Fovea: is the bottleneck the input or the constraints?

From Antti's nap voice chat: human vision is sharp only in the centre, so we move our eyes. A machine that took the whole map in at once might be far faster. And how much detail stays independently accessible at once (the "counting matches" question)? `coloring/fovea.py` gives the zoom-by-unease solver a fovea: it sees only the conflicts in one tile of W regions. Looking at a tile costs that tile's adjacency, and it moves its eye when the tile is clean or after 64 steps. Its periphery is either nothing, a coarse count of conflicts per tile, or the summed unease per tile. Everything spent looking is counted separately (`experiments/fovea_exp.py`, `results/fovea.json`, 40 seeds).

| vision | map: solved · median · share of work spent looking | planted: solved · median · looking |
|---|---|---|
| whole map at once, free | 40/40 · 127k · 0% | 40/40 · 211k · 0% |
| whole map, paid: rescan every step | **0/40** · — · 97% | **26/40** · 1,236k · 82% |
| fovea 16, no periphery | 40/40 · 162k · 24% | 39/40 · 277k · 15% |
| fovea 16, coarse periphery | 40/40 · 153k · 8% | 37/40 · 242k · 6% |
| fovea 64, coarse periphery | 40/40 · **127k** · 9% | 39/40 · 224k · 7% |
| fovea 64, unease periphery | 40/40 · 140k · 9% | 40/40 · **174k** · 7% |

(Windows 8, 32 and 128 are in the JSON; they fall in the same range.)

- **Seeing everything at once is only fast if seeing is free.** If "the whole picture" has to be read serially, it is by far the worst option: 97% of the work goes to looking, and the map never gets solved.
- **A narrow eye with a crude periphery is enough.** With just a conflict count per tile, the foveal solver spends 6–9% of its work looking and lands in the same range as the all-seeing solver (maps: 127k vs 127k at W=64). In this toy the bottleneck is resolving constraints, not taking in input.
- **Peripheral vision is what matters, not window size.** No periphery means 3–15× more eye movements and usually 5–30% more work (one exception: planted, W=128). Window size from 8 to 128 regions makes no consistent difference. So the "matches" knob, how much detail is held at once, barely matters here once a cheap blur says where to look. Whether the periphery reports conflict counts or unease shows no consistent winner.
- **I looked for a focus effect and didn't find one.** A 6-seed pilot suggested the fovea beat full input. The control said otherwise: with looking made free and dwell swept from 1 to 256 steps, dwell 1 (nearly the full-input solver) matches full input (124k vs 127k maps, 193k vs 211k planted). Longer dwell doesn't help, and for minconf + kick it hurts badly (planted 474k → 813k at dwell 64). The pilot's lead was noise. As a rough guide, the dwell-1 vs full-input gaps (2–10%) are the size of run-to-run wobble here.

### Ledger

| status | claim |
|---|---|
| verified | failure memory: 15/40 → 38/40 on planted graphs (replicates breakout) |
| verified | agreement memory hurts at every strength tried (1.0, 0.1, 0.01); at full strength it wipes out failure memory (38/40 → 1/40) |
| verified | ball reader: 40/40 with failure memory, 0/40 without |
| verified, accounting-dependent | mixed/routed colony with failure memory solves maps at ~¼ of TabuCol's ops |
| **retracted** | ~~ball-only beats TabuCol on planted graphs~~ (uncharged ranking scans; TabuCol 217k vs ball 255k once charged) |
| verified, negative | learned routing ≈ uniform routing on maps; fewer solves than ball-only on planted |
| verified, mixed | hold credit: best routed on maps, behind local credit on planted |
| verified | frozen routers beat online learning on maps; map-trained router hurts on planted; training not amortized |
| dead end | parallel chains at equal budget |
| probe, one run | zoom by unease: planted 40/40 at 211k, matching TabuCol and ~2× better than the learned router |
| verified | paid whole-view scanning is the worst option (maps 0/40); a fovea with a coarse periphery spends 6–9% looking and matches the free all-seeing solver |
| verified, negative | window size (8–128) and dwell length give no consistent gain; the 6-seed "focus helps" pilot was noise |
| open | a credit rule that values answers that settle without collapsing onto one reader |

### Corrections

Credit to Sol (ColoringSol `ROUND3.md`) and Neon for the source review.

| defect | effect of the fix |
|---|---|
| ball's branch-and-bound pruned on negative costs under agreement memory | agreement arms got **worse**, not better (map 38/40 → 1/40). The bug had been hiding part of the damage: once the ball optimizes the sticky objective correctly, stickiness binds harder |
| ball's candidate ranking was uncharged | ball-only went from 186k to 255k on planted; the "beats TabuCol" claim is retracted |
| hold credit charged conflicts that existed only mid-patch | hold credit on planted 26/40 → 34/40 |
| solves past the cap counted | now they don't (negligible change) |

### Prior art, named

Kempe chains (Kempe 1879); breakout / constraint weighting (Morris 1993); TabuCol (Hertz & de Werra 1987, tenure after Galinier & Hao 1999); ball = large neighbourhood search (Shaw 1998); a learned table choosing among move operators = a selection hyper-heuristic / adaptive operator selection (Burke and colleagues). The colony is built from these. The measurements in 1 and 3 are what this repo adds.

## Cross-check with ColoringSol

[REVIEW_OF_SOL.md](REVIEW_OF_SOL.md). Sol's Rounds 2 and 3 replay from source. On Sol's own Round 2 test graphs (exported with Sol's generator, unmodified), the best configurations of this colony with failure memory solve 90/90 under this repo's accounting and 87/90 when charged Sol's full scan per step, against 62/90 for Sol's best Round 2 policy. Sol's Round 3 then added failure weights and reached 87/90 with weighted exact2. Both repos independently found that routing among hand-written readers does not beat the best simple reader.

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
- `coloring/fovea.py`, `experiments/fovea_exp.py` — the foveal solver (section 7)
- `experiments/zoom_probe.py` — unease sets the aperture (section 6)
- `experiments/cross_sol.py`, `experiments/cross_sol_dump.cjs`, `REVIEW_OF_SOL.md` — the cross-run on ColoringSol's graphs
- `index.html` + `vendor/` — the live coloring book (JS port of the same engine; d3-delaunay vendored under its ISC license)
