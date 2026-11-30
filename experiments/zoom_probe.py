"""Probe (not part of run_all): let unease set the aperture. No learned router.
A residue site is read 1 vertex wide while fresh, and wider (ball of 2+w vertices, capped)
the more failure weight has piled up on it. Same graphs and run seeds as E2.
    python experiments/zoom_probe.py
"""
import sys, statistics; import os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from coloring.graphs import planted, delaunay
from coloring.colony import Colony
# "unease sets the aperture": no learned router. A residue site looks 1 vertex wide while it is fresh,
# and the wider the more failure weight has piled up on it (ball of size 2+w, capped).
class Zoom(Colony):
    def r_zoom(self, e):
        w = self.mem.w[e]
        if w < 2:
            return self.r_minconf(e)
        self.ball_size = int(min(self.cap, 2 + w))
        return self.r_ball(e)
fams={"map":(lambda s: delaunay(600,1000+s),4,600000),"planted":(lambda s: planted(300,4.2,3,2000+s),3,1500000)}
for fam,(g,k,B) in fams.items():
  for name,cls,kw in [("routed (local credit)",Colony,dict(router="learned")),
                      ("minconf+kick",Colony,dict(router="mix",mix=[.9,0,0,.1])),
                      ("zoom by unease, cap 6",Zoom,dict(router="fixed:zoom",readers=("zoom",),cap=6)),
                      ("zoom by unease, cap 8",Zoom,dict(router="fixed:zoom",readers=("zoom",),cap=8))]:
    out=[]
    for s in range(40):
      n,E=g(s); cap=kw.pop("cap",None) if "cap" in kw else None
      c=cls(n,E,k,7*s+1,memory="failure",**{a:b for a,b in kw.items()})
      if cap: c.cap=cap
      if cap: kw["cap"]=cap
      out.append(c.run(B))
    ops=sorted(o if ok else float('inf') for ok,o,_ in out)
    print(f"{fam:8s} {name:24s} {sum(o[0] for o in out):2d}/40  median {ops[20]:,.0f}" if ops[20]<1e18 else f"{fam:8s} {name:24s} {sum(o[0] for o in out):2d}/40  median —", flush=True)
