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
| ball only, failure memory | 89/90 | **87/90** |
| routed, no memory | 85/90 | 78/90 |
| routed, failure memory | **90/90** | 85/90 |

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
