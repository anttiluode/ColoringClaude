"""Instance families for ColoringClaude.

Two families, on purpose different in kind:

* planted(n, d, k)  - random graph with a hidden k-coloring, average degree d.
                      No geometry: the "random 3-SAT" side of the video.
* delaunay(n)        - Delaunay triangulation of random points in the unit square.
                      Its dual is a Voronoi map, i.e. a coloring book page.
                      Maximal planar, so 4 colors always suffice (four color theorem).

Graphs are returned as (n, edges) with edges a list of (u, v), u < v.
Everything is seeded so every number in RESULTS.md can be rerun byte for byte.
"""
import numpy as np


def planted(n, d, k, seed):
    rng = np.random.default_rng(seed)
    hidden = rng.permutation(np.arange(n) % k)
    m = int(round(d * n / 2))
    edges = set()
    while len(edges) < m:
        u, v = rng.integers(0, n, 2)
        if u == v or hidden[u] == hidden[v]:
            continue
        edges.add((min(u, v), max(u, v)))
    return n, sorted((int(a), int(b)) for a, b in edges)


def delaunay(n, seed, return_points=False):
    from scipy.spatial import Delaunay
    rng = np.random.default_rng(seed)
    pts = rng.random((n, 2))
    tri = Delaunay(pts)
    edges = set()
    for s in tri.simplices:
        for i in range(3):
            a, b = int(s[i]), int(s[(i + 1) % 3])
            edges.add((min(a, b), max(a, b)))
    edges = sorted(edges)
    if return_points:
        return n, edges, pts
    return n, edges
