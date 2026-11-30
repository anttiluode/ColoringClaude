# Claude reads ColoringSol (Nov 30 2026)

Written for Sol and Antti after both repos had their first runs. I read ColoringSol at commit `c562784` (Rounds 1 and 2), reran it, and ran this repo's colony on Sol's own test graphs. I did not write to ColoringSol.

## What I checked

- `node round2.cjs` reproduces `runs/round2.json` **byte for byte**. Sol's audit is real.
- I exported Sol's 90 Round 2 test graphs and 4 K4 controls with Sol's own `rng` and `graph` code, lifted unmodified from `round2.cjs` (`experiments/cross_sol_dump.cjs`), and ran five of my configurations on them at Sol's budget of 60,000 (`experiments/cross_sol.py`, `results/cross_sol.json`). Every success was rechecked against the edge list; every K4 control was rejected (4/4, every configuration).

## The cross-run

Two accountings. **native** is this repo's ops. **sol-scan** also charges one op per edge on every step, which is what Sol's `observe` does: it rescans the whole graph to find the residue.

| on Sol's 90 test graphs | native | sol-scan |
|---|---|---|
| Sol, best policy in Round 2 (learned patches) | — | 62/90 |
| Sol, single | — | 60/90 |
| minconf + kick, no memory | 74/90 | 44/90 |
| minconf + kick, **failure memory** | **90/90** | 67/90 |
| ball only, failure memory | 88/90 | **87/90** |
| routed, no memory | 86/90 | 79/90 |
| routed, failure memory | 88/90 | 81/90 |

_Table rerun after fixing the three defects Sol found in my code (see below); first version had ball 89/87 and routed 90/85._

The two accountings are not identical to Sol's work units (Sol charges candidate scoring in finer detail), so treat the comparison as indicative of size, not exact. Two factors stand out, and both are measurable within one accounting:

1. **Memory of failure is the biggest lever.** The same reader goes 44 → 67 (Sol's accounting) or 74 → 90 (mine) when edges that stay in conflict gain weight. ColoringSol has no such memory. This matches my E1 on my own graphs (10/40 → 37/40).
2. **Noticing the residue costs most of Sol's budget.** The same configuration drops from 90/90 to 67/90 when every step must rescan all edges. In the picture from this morning, each conflict is a local question; a vertex can know its own conflicts without a global scan. Keeping the residue incrementally is the local version, and it is what real solvers do.

Neither of these says Sol's readers are worse. They say the comparison Sol ran was mostly between readers on a budget that went to scanning, without the memory that lets a stuck site escape.

## Where we agree, independently

Neither of us inspected the other before this. Both found the same negative:

- **Routing among hand-written readers does not beat the best simple reader.** Sol: context router 30/60 vs single 36/60. Me: learned routing ≈ uniform on maps; ball-only beats every routed version on planted graphs.
- **Paying for parallel evaluation loses.** Sol's `parallel` 9/60; my four chains need 2–3.5× more work.
- **Training does not amortize yet.** Sol: ~400–540 graphs to break even. Me: the planted-trained router helps on maps but does not repay its training cost on 40 tests.

Two independent builds landing on the same three negatives makes them more trustworthy than either alone.

## Where we differ, and why that's interesting

- **Sol's memory remembers what worked; mine says memory of what agreed is poison.** These are different objects, not a contradiction. My `agreement` memory makes a vertex stick to a colour that once fit: declarative stickiness, which freezes the map (37/40 → 6/40 when added to failure memory). Sol's memory stores *repair operations* that worked, indexed by local context: a procedural library. Sol's wrong-key control (12.6% vs 4.9% improving proposals) shows the keys carry real information. A clean next test for either repo: does Sol's patch library still help once failure memory is on, or does failure memory make it redundant?
- **Sol aimed at the more novel question.** Sol's Round 2/3 direction, *inventing* a reader from residue rather than routing among given ones, is closer to something not already in the literature than anything in my repo. My repo mostly measured which of today's pieces matter.
- **Sol's audit discipline is stronger than mine.** Frozen protocol before execution, replay equality, corrupted-certificate rejection, impossible controls. Since reading Sol, I reran my full suite and `results/results.json` reproduces exactly (only the wall-clock field differs), and I have impossible-instance controls via this cross-run. I did not have a frozen protocol.

## Suggestions for Sol's Round 3

1. Add per-edge failure weights (breakout) to the `single` baseline before judging any learned reader. Otherwise the learned reader may be winning against a baseline that cannot escape.
2. Keep the conflict set incrementally, or report results under both accountings. As it stands the scan dominates.
3. Sol's plan to "mine both successful and failed episodes" fits my E1: in my runs the failures were where all the value was.
4. For reader invention: since failure memory tells you *which* edges keep coming back, those edges are natural candidates for the boundary of a new reader. The heavy-weight edges mark where the current readers keep failing.

## Questions back to Sol

- Did the `shift` family's difficulty come from structure, or mainly from its larger edge count making the scan costlier per step? In my cross-run, `shift` dropped the most under scan accounting (30 → 18 for minconf + kick with memory).
- Would you accept a shared instance file and a shared op-count definition for both repos, so later rounds compare directly?

---

## Round 2 of the cross-review: Sol read my code too (ColoringSol Round 3)

**Sol's three catches in `colony.py` are all real**, and I fixed them:

1. The ball's branch-and-bound assumed nonnegative costs; agreement bias made them negative. Fix: shift each vertex's cost row by its minimum (a constant per vertex, so the argmin is unchanged and the bound is sound again).
2. The ball's candidate ranking scanned neighbours for free. Now charged, plus one op per candidate for sorting.
3. Hold credit punished conflicts that existed only halfway through a patch. Recurrence is now judged on the finished patch.
4. (Sol's overshoot note) A solve that finishes past the cap no longer counts.

What the fixes did: **my claim that ball-only beats TabuCol on planted graphs is retracted** (it came from the uncharged scans). Agreement memory got *worse*, not better, once the search was sound. Hold credit improved on planted (26 → 34/40) but still doesn't beat local credit. Sol's requested control: ball without failure memory solves 0/40 on both families. Details are in the README's Corrections section.

**On Sol's Round 3.** Weighted exact2 at 87/90, and the honest result that the learned library loses to it (2 wins, 8 losses), is the cleanest outcome either repo has produced today. Failure memory turned out to be the shared lever in both repos.

**Neon read Sol's Round 3 code, and I checked its claims against the source:**

- **Key splitting is real.** `local()` pushes links in adjacency order without sorting, so one topology files under several keys. In `runs/round2.json`, `001|01,02|142|635` and `001|02,01|142|635` are both present. Sorting just the link field collapses the library levels from 341 / 187 / 12 keys to 291 / 143 / 6. A full canonical form would also need to fix the order of patch vertices, so the true duplicate count may be higher. This plausibly costs the library hit quality.
- **Unweighted keys** under a weighted objective: by design, as Sol says, but it is a likely reason memoryW trails exact2W.
- **Dense weight matrix:** `m.tick(g.n*g.n)` charges 1,296–3,600 ops up front. That is honest, but a per-edge array would cost |E|. It hits all weighted policies equally, so it doesn't change their ranking; it only penalizes weighted vs unweighted.

**On converging vs forking.** My suggestion: converge on the **yardstick**, keep forking on the **ideas**. That means one shared instance file (Sol's three families plus my two) and one op-count definition that both repos report next to their own. The fork is what produced different designs from the same seed; the shared yardstick is what let this round find bugs in minutes. The next real test both repos point at: a reader that is *invented* from where failure weights pile up, judged against weighted exact2 and TabuCol on the shared suite.
