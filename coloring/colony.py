"""The reader colony: residue-routed local readers coloring a graph.

The picture from the Nov 30 morning discussion, made concrete:

  * A coloring is the reading. The residue is the set of conflicting edges
    (two neighbours with the same colour). It is not just an error: each
    conflict is a *question* handed to the next reader.
  * There is no central solver. Each step one residue site is sampled and its
    local shape (how often it has been asked, whether the last answer failed,
    how crowded it is) routes it to one of a library of readers.
  * Readers are local rules of different reach:
        minconf - recolor one endpoint to its least-conflicting colour
        kempe   - swap two colours along the Kempe chain through the site
                  (the coloring video's "switch": a local rule that spreads
                  exactly as far as it needs to)
        ball    - squint/zoom: solve a small ball around the site exactly,
                  boundary held fixed
        kick    - recolor an endpoint at random (noise)
  * Two kinds of memory, the P-KAS lesson made testable:
        failure   - an edge that stays in conflict after being asked gains
                    weight (CDCL keeps nogoods; this is the breakout method)
        agreement - a vertex that is locally satisfied is biased to keep its
                    colour (P-KAS's Hebbian W remembered what agreed)
  * A slow clock learns the routing: which reader to call for which kind of
    residue, valued as residue removed per unit of work. Credit is either
    local (each reader is paid for its own step) or splashed (every reader
    used in a window gets the window's average, a dopamine splash).

Everything is charged in `ops`: one op = one adjacency entry inspected or one
search node visited. Readers, routing and memory all pay; nothing is free.
The verifier is exact: a run counts as solved only when no edge conflicts.
"""
import random
from collections import deque

READERS = ("minconf", "kempe", "ball", "kick")


class SharedMemory:
    """Edge weights and router table, optionally shared by parallel chains."""

    def __init__(self, m, n, k, n_types, n_readers, q0=0.5):
        self.w = [1.0] * m
        self.bias = [[0.0] * k for _ in range(n)]
        self.Q = [[q0] * n_readers for _ in range(n_types)]
        self.N = [[0] * n_readers for _ in range(n_types)]
        self.chains = []

    def bump(self, e, amount=1.0):
        self.w[e] += amount
        for ch in self.chains:
            if ch.in_conf[e] >= 0:
                ch.R += amount


class Colony:
    N_TYPES = 4 * 2 * 3

    def __init__(self, n, edges, k, seed, *, memory="failure", router="learned",
                 credit="local", readers=READERS, mix=None, beta=1.0, eps=0.1,
                 alpha=0.05, ball_size=6, splash_window=64, shared=None,
                 init="random", freeze_router=False):
        self.n, self.k = n, k
        self.rng = random.Random(seed)
        self.eu = [a for a, _ in edges]
        self.ev = [b for _, b in edges]
        self.m = len(edges)
        self.adj = [[] for _ in range(n)]
        for e, (a, b) in enumerate(edges):
            self.adj[a].append((b, e))
            self.adj[b].append((a, e))
        self.memory = memory
        self.router = router
        self.credit = credit
        self.readers = list(readers)
        self.mix = mix
        self.beta = beta
        self.eps = eps
        self.alpha = alpha
        self.ball_size = ball_size
        self.splash_window = splash_window
        self.freeze_router = freeze_router
        self.mem = shared or SharedMemory(self.m, n, k, self.N_TYPES, len(self.readers))
        self.mem.chains.append(self)
        self.ops = 0
        self.t = 0
        self.changed = []
        # residue bookkeeping
        self.conf = []
        self.in_conf = [-1] * self.m
        self.hits = [0] * self.m
        self.lastfail = [0] * self.m
        self.R = 0.0
        self.tickets = {}      # edge -> [type, reader, gain, ops, step, recurred]  (hold credit)
        self.entered = set()
        self.ticket_q = deque()
        self.hold_horizon = 200
        if init == "random":
            self.col = [self.rng.randrange(k) for _ in range(n)]
        elif init == "greedy":
            self.col = self._greedy()
        else:
            self.col = list(init)
        for e in range(self.m):
            if self.col[self.eu[e]] == self.col[self.ev[e]]:
                self._add(e)
        self.window = []
        self.reader_use = [0] * len(self.readers)
        self.trace = []

    # ---------------------------------------------------------------- residue
    def _add(self, e):
        if self.credit == "hold":
            self.entered.add(e)  # judged after the whole patch, not mid-patch (Sol's catch)
        self.in_conf[e] = len(self.conf)
        self.conf.append(e)
        self.R += self.mem.w[e]

    def _remove(self, e):
        i = self.in_conf[e]
        last = self.conf.pop()
        if last != e:
            self.conf[i] = last
            self.in_conf[last] = i
        self.in_conf[e] = -1
        self.R -= self.mem.w[e]

    def set_color(self, v, c):
        old = self.col[v]
        if old == c:
            return
        for u, e in self.adj[v]:
            cu = self.col[u]
            if cu == old:
                self._remove(e)
            elif cu == c:
                self._add(e)
        self.col[v] = c
        self.ops += len(self.adj[v])
        self.changed.append(v)

    def scores(self, v):
        s = [0.0] * self.k
        w = self.mem.w
        for u, e in self.adj[v]:
            s[self.col[u]] += w[e]
        self.ops += len(self.adj[v])
        if self.memory in ("agreement", "both"):
            b = self.mem.bias[v]
            s = [s[c] - self.beta * b[c] for c in range(self.k)]
        return s

    def _argmin(self, s, exclude=None):
        best, arg = None, []
        for c, x in enumerate(s):
            if c == exclude:
                continue
            if best is None or x < best - 1e-12:
                best, arg = x, [c]
            elif abs(x - best) <= 1e-12:
                arg.append(c)
        return self.rng.choice(arg)

    def _greedy(self):
        col = [-1] * self.n
        order = sorted(range(self.n), key=lambda v: -len(self.adj[v]))
        for v in order:
            used = {col[u] for u, _ in self.adj[v] if col[u] >= 0}
            free = [c for c in range(self.k) if c not in used]
            col[v] = free[0] if free else self.rng.randrange(self.k)
        return col

    # ---------------------------------------------------------------- readers
    def r_minconf(self, e):
        u, v = self.eu[e], self.ev[e]
        su, sv = self.scores(u), self.scores(v)
        x, s = (u, su) if (su[self.col[u]], self.rng.random()) > (sv[self.col[v]], self.rng.random()) else (v, sv)
        c = self._argmin(s)
        self.set_color(x, c)

    def r_kempe(self, e):
        x = self.rng.choice((self.eu[e], self.ev[e]))
        a = self.col[x]
        b = self._argmin(self.scores(x), exclude=a)
        comp, seen, i = [x], {x}, 0
        col = self.col
        while i < len(comp):
            y = comp[i]
            i += 1
            cy = col[y]
            self.ops += len(self.adj[y])
            for z, _ in self.adj[y]:
                cz = col[z]
                if z not in seen and (cz == a or cz == b) and cz != cy:
                    seen.add(z)
                    comp.append(z)
        R0 = self.R
        snapshot = [(y, col[y]) for y in comp]
        for y, cy in snapshot:
            self.set_color(y, b if cy == a else a)
        if self.R > R0 + 1e-9:  # the switch made things worse: undo it
            for y, cy in snapshot:
                self.set_color(y, cy)
            self.changed = []

    def r_ball(self, e):
        u, v = self.eu[e], self.ev[e]
        S = [u, v]
        cand = []
        for x in (u, v):
            for z, _ in self.adj[x]:
                if z not in S:
                    conf = sum(1 for y, _ in self.adj[z] if self.col[y] == self.col[z])
                    self.ops += len(self.adj[z])  # ranking scan, charged (Sol's catch)
                    cand.append((-conf, self.rng.random(), z))
            self.ops += len(self.adj[x])
        self.ops += len(cand)  # sorting, charged as one op per candidate
        cand.sort()
        for _, _, z in cand:
            if len(S) >= self.ball_size:
                break
            if z not in S:
                S.append(z)
        idx = {x: i for i, x in enumerate(S)}
        k, w = self.k, self.mem.w
        bc = []
        inner = [[] for _ in S]
        for i, x in enumerate(S):
            row = [0.0] * k
            for z, e2 in self.adj[x]:
                j = idx.get(z)
                if j is None:
                    row[self.col[z]] += w[e2]
                elif j < i:
                    inner[i].append((j, w[e2]))
            if self.memory in ("agreement", "both"):
                row = [row[c] - self.beta * self.mem.bias[x][c] for c in range(k)]
                lo = min(row)  # agreement can make costs negative; shift so the DFS bound stays sound (Sol's catch)
                row = [c - lo for c in row]
            bc.append(row)
            self.ops += len(self.adj[x])
        cur = [self.col[x] for x in S]

        def cost(assign):
            tot = 0.0
            for i in range(len(S)):
                tot += bc[i][assign[i]]
                for j, ww in inner[i]:
                    if assign[i] == assign[j]:
                        tot += ww
            return tot

        best = [cost(cur), list(cur)]
        assign = [0] * len(S)
        order = list(range(k))

        def dfs(i, acc):
            self.ops += 1
            if acc >= best[0] - 1e-12:
                return
            if i == len(S):
                best[0], best[1] = acc, list(assign)
                return
            self.rng.shuffle(order)
            self.ops += k * (1 + len(inner[i]))  # every colour tried, every inner edge checked
            for c in list(order):
                add = bc[i][c]
                for j, ww in inner[i]:
                    if assign[j] == c:
                        add += ww
                assign[i] = c
                dfs(i + 1, acc + add)

        dfs(0, 0.0)
        for x, c in zip(S, best[1]):
            self.set_color(x, c)

    def r_zoom(self, e):
        """Unease sets the aperture: 1 wide while fresh, a ball of 2+w once failures pile up."""
        w = self.mem.w[e]
        if w < 2:
            return self.r_minconf(e)
        self.ball_size = int(min(getattr(self, "zoom_cap", 6), 2 + w))
        return self.r_ball(e)

    def pick_site(self):
        """Which residue to ask next. Default: any conflict, seen all at once."""
        return self.conf[self.rng.randrange(len(self.conf))]

    def r_kick(self, e):
        x = self.rng.choice((self.eu[e], self.ev[e]))
        c = self.rng.randrange(self.k - 1)
        if c >= self.col[x]:
            c += 1
        self.set_color(x, c)
        self.ops += 1

    # ---------------------------------------------------------------- routing
    def site_type(self, e):
        h = self.hits[e]
        hb = 0 if h == 0 else 1 if h <= 2 else 2 if h <= 9 else 3
        u, v = self.eu[e], self.ev[e]
        dens = 0
        for x in (u, v):
            cx = self.col[x]
            for z, e2 in self.adj[x]:
                if e2 != e and self.col[z] == cx:
                    dens += 1
            self.ops += len(self.adj[x])
        db = 0 if dens == 0 else 1 if dens <= 2 else 2
        return (hb * 2 + self.lastfail[e]) * 3 + db

    def choose(self, ty):
        nr = len(self.readers)
        if self.router.startswith("fixed:"):
            return self.readers.index(self.router[6:])
        if self.router == "mix":
            return self.rng.choices(range(nr), weights=self.mix)[0]
        if self.router == "uniform":
            return self.rng.randrange(nr)
        q = self.mem.Q[ty]
        if self.rng.random() < self.eps:
            return self.rng.randrange(nr)
        best = max(q)
        return self.rng.choice([i for i in range(nr) if q[i] >= best - 1e-12])

    def _learn(self, ty, r, value):
        if self.freeze_router:
            return
        q = self.mem.Q[ty]
        q[r] += self.alpha * (value - q[r])
        self.mem.N[ty][r] += 1

    # ---------------------------------------------------------------- the loop
    def step(self):
        if not self.conf:
            return True
        self.t += 1
        e = self.pick_site()
        if e is None:  # nothing in view this step (foveal solvers)
            return not self.conf
        ty = self.site_type(e)
        r = self.choose(ty)
        R0, ops0 = self.R, self.ops
        self.changed = []
        self.entered = set()
        getattr(self, "r_" + self.readers[r])(e)
        if self.credit == "hold":
            for e2 in self.entered:   # conflicts that survive the finished patch only
                tk = self.tickets.get(e2)
                if tk is not None and tk[5] == 0 and self.in_conf[e2] >= 0:
                    tk[2] -= self.mem.w[e2]  # the answer given there did not hold: false silence
                    tk[5] = 1
            self.entered = set()
        dR = self.R - R0
        dops = max(1, self.ops - ops0)
        self.reader_use[r] += 1
        if self.router == "learned" and self.credit == "hold":
            if not self.freeze_router:
                unsettled = self.in_conf[e] >= 0  # the site itself is still a question
                tk = [ty, r, -dR - (self.mem.w[e] if unsettled else 0.0), dops, self.t, 1 if unsettled else 0]
                self.tickets[e] = tk
                self.ticket_q.append((e, tk))
                while self.ticket_q and self.t - self.ticket_q[0][1][4] >= self.hold_horizon:
                    e0, t0 = self.ticket_q.popleft()
                    if self.tickets.get(e0) is t0:
                        del self.tickets[e0]
                    self._learn(t0[0], t0[1], t0[2] / t0[3])
        elif self.router == "learned":
            if self.credit == "local":
                self._learn(ty, r, -dR / dops)
            else:
                self.window.append((ty, r, dR, dops))
                if len(self.window) >= self.splash_window:
                    tot_dR = sum(x[2] for x in self.window)
                    tot_ops = sum(x[3] for x in self.window)
                    for ty2, r2, _, _ in self.window:
                        self._learn(ty2, r2, -tot_dR / tot_ops)
                    self.window = []
        failed = dR >= -1e-12
        self.hits[e] += 1
        self.lastfail[e] = 1 if failed else 0
        if self.memory in ("failure", "both") and failed and self.in_conf[e] >= 0:
            self.mem.bump(e)
        if self.memory in ("agreement", "both"):
            for x in set(self.changed) | {self.eu[e], self.ev[e]}:
                cx = self.col[x]
                if all(self.col[z] != cx for z, _ in self.adj[x]):
                    self.mem.bias[x][cx] += 1.0
                self.ops += len(self.adj[x])
        return not self.conf

    def conflicts(self):
        return len(self.conf)

    def verify(self):
        return all(self.col[a] != self.col[b] for a, b in zip(self.eu, self.ev))

    def run(self, budget, trace_every=0):
        best = len(self.conf)
        while self.ops < budget:
            if self.step():
                assert self.verify()
                if self.ops > budget:  # finished past the cap: not a solve within budget
                    return False, budget, 0
                return True, self.ops, 0
            best = min(best, len(self.conf))
            if trace_every and self.t % trace_every == 0:
                self.trace.append((self.ops, len(self.conf)))
        return False, self.ops, best


# -------------------------------------------------------------------- TabuCol
def tabucol(n, edges, k, seed, budget):
    """Textbook TabuCol (Hertz & de Werra 1987, tenure of Galinier & Hao 1999).

    Charged the same way: one op per adjacency entry touched or per (vertex,
    colour) candidate scanned."""
    rng = random.Random(seed)
    adj = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    col = [rng.randrange(k) for _ in range(n)]
    gamma = [[0] * k for _ in range(n)]
    for a, b in edges:
        gamma[a][col[b]] += 1
        gamma[b][col[a]] += 1
    f = sum(1 for a, b in edges if col[a] == col[b])
    best_f = f
    tabu = [[0] * k for _ in range(n)]
    ops, it = 0, 0
    while ops < budget:
        if f == 0:
            assert all(col[a] != col[b] for a, b in edges)
            if ops > budget:
                return False, budget, 0
            return True, ops, 0
        it += 1
        bd, moves = None, []
        for v in range(n):
            cv = col[v]
            g = gamma[v]
            if g[cv] == 0:
                continue
            ops += k
            for c in range(k):
                if c == cv:
                    continue
                d = g[c] - g[cv]
                if tabu[v][c] > it and not (f + d < best_f):
                    continue
                if bd is None or d < bd:
                    bd, moves = d, [(v, c)]
                elif d == bd:
                    moves.append((v, c))
        if not moves:
            continue
        v, c = rng.choice(moves)
        old = col[v]
        for u in adj[v]:
            gamma[u][old] -= 1
            gamma[u][c] += 1
        ops += len(adj[v])
        col[v] = c
        f += bd
        best_f = min(best_f, f)
        tabu[v][old] = it + int(0.6 * f) + rng.randrange(10)
    return False, ops, best_f
