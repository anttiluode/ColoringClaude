"""A solver that sees through a fovea.

From Antti's Nov 30 nap voice chat: human vision is sharp only in the centre, so we
move our eyes; a machine could take the whole map in at once and might be far faster.
Is the bottleneck the *input* (finding where the residue is) or the *constraints*
(resolving it)? And how much detail stays independently accessible (the matches /
subitizing question)?

Vision modes:
  full   - sees every conflict at once, free (the colony's default: each vertex knows
           its own conflicts; nothing pays to "look")
  scan   - sees every conflict, but pays to look: one op per edge, every step
  fovea  - sees only conflicts touching a window of W vertices (BFS ball around the
           fixation point). Looking at a new place costs the window's adjacency.
           It stays while the window has residue (at most `dwell` steps), then saccades.

Periphery, used only to choose where to look next:
  none   - saccade to a random vertex (no peripheral vision)
  coarse - the graph is pre-split into contiguous tiles of at most W vertices (the
           retina's layout: anatomy, not charged); a fixation reveals one tile. Peripheral vision reports only how many conflicts each block has,
           one op per block per saccade. Saccade to a block with probability
           proportional to its count.
  unease - same blocks, but each block reports the summed failure weight of its
           conflicts: look where it has felt wrong longest.

Every op is labelled: `acq` counts acquisition (looking), the rest is resolution.
"""
from collections import deque

from .colony import Colony


class Foveal(Colony):
    def __init__(self, n, edges, k, seed, *, vision="fovea", W=32, periphery="coarse",
                 dwell=64, free_look=False, **kw):
        super().__init__(n, edges, k, seed, **kw)
        self.vision, self.W, self.periphery, self.dwell = vision, W, periphery, dwell
        self.acq = 0
        self.free_look = free_look  # control: looking costs nothing (isolates the focus effect)
        self.saccades = 0
        self.wasted = 0
        self.inwin = [False] * n
        self.window = []
        self.since_fix = 0
        if vision == "fovea":
            self._blocks()
            self._fixate(self.rng.randrange(self.P))

    # anatomy: contiguous tiles of at most W vertices (not charged). A fixation reveals one tile.
    def _blocks(self):
        self.block = [-1] * self.n
        self.tiles = []
        order = list(range(self.n))
        self.rng.shuffle(order)
        for s0 in order:
            if self.block[s0] >= 0:
                continue
            b = len(self.tiles)
            tile, q = [], deque([s0])
            self.block[s0] = b
            while q and len(tile) < self.W:
                v = q.popleft()
                tile.append(v)
                for u, _ in self.adj[v]:
                    if self.block[u] < 0 and len(tile) + len(q) < self.W:
                        self.block[u] = b
                        q.append(u)
            for v in q:  # claimed but not taken: release
                self.block[v] = -1
            self.tiles.append(tile)
        self.P = len(self.tiles)

    def _look(self, cost):
        self.acq += cost  # always tallied
        if not self.free_look:
            self.ops += cost

    def _fixate(self, b):
        for x in self.window:
            self.inwin[x] = False
        win = self.tiles[b]
        self.window = win
        for x in win:
            self.inwin[x] = True
        self._look(sum(len(self.adj[x]) for x in win))  # reading the window costs its adjacency
        self.since_fix = 0
        self.saccades += 1

    def _saccade(self):
        if self.periphery == "none":
            self._fixate(self.rng.randrange(self.P))
            return
        score = [0.0] * self.P
        for e in self.conf:
            b = self.block[self.eu[e]]
            score[b] += 1.0 if self.periphery == "coarse" else self.mem.w[e]
        self._look(self.P)  # one op per peripheral block
        tot = sum(score)
        if tot <= 0:
            self._fixate(self.rng.randrange(self.P))
            return
        self._fixate(self.rng.choices(range(self.P), weights=score)[0])

    def pick_site(self):
        if self.vision == "full":
            return self.conf[self.rng.randrange(len(self.conf))]
        if self.vision == "scan":
            self._look(self.m)
            return self.conf[self.rng.randrange(len(self.conf))]
        inw = self.inwin
        vis = [e for e in self.conf if inw[self.eu[e]] or inw[self.ev[e]]]
        if not vis or self.since_fix >= self.dwell:
            self._saccade()
            vis = [e for e in self.conf if inw[self.eu[e]] or inw[self.ev[e]]]
            if not vis:
                self.wasted += 1
                return None
        self.since_fix += 1
        return vis[self.rng.randrange(len(vis))]
