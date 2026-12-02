"""Best-first search for redstone-lamp levels (found levels 7 and 8).

Usage: .venv/Scripts/python lamp_search.py LEVEL OUT [max_states] [seconds] [W]
  env CELLS=R2C7,R7C2,...  exact cells that must end red (else: every lamp-touching cell)
  env GW=0.3               weight on path length (0 = pure greedy; 0.3 gave 44 clicks on level 8)
Heuristic: unfilled target count * W + per parity class, the best matching distance of spare reds
(each click moves one red exactly 2 cells, so a red never changes its column/row/layer parity).
Writes OUT.best with the path to the best position so far; subgoals.py can continue from it.
"""
import sys, time, heapq, itertools
sys.path.insert(0, '.')
import cw
lv = cw.Level(sys.argv[1]); out = sys.argv[2]
cap = int(sys.argv[3]) if len(sys.argv) > 3 else 400000
secs = float(sys.argv[4]) if len(sys.argv) > 4 else 240
W = float(sys.argv[5]) if len(sys.argv) > 5 else 4
RC = cw.enc(cw.RED, True)
groups = lv.lamp_groups
co = lv.coord
IDX = lv.index
def at(c): return IDX.get(c, -1)
FEED = {}
for g in groups:
    for t in g:
        x, y, z = co[t]
        FEED[t] = [at((x, y, z + 1)), at((x, y, z + 2))]
import itertools as IT
import os
TG = sorted(lv.cell(c) for c in os.environ['CELLS'].split(',')) if os.environ.get('CELLS') else sorted(t for g in groups for t in g)
TS = set(TG)
PAR = [tuple(c % 2 for c in co[k]) for k in range(lv.n)]
def dist(a, b): return sum(abs(p - q) for p, q in zip(co[a], co[b])) // 2
def h(s):
    tot = 0; miss = 0
    byc = {}
    for t in TG:
        if s[t] != RC: byc.setdefault(PAR[t], ([], []))[1].append(t); miss += 1
    for k in range(lv.n):
        if s[k] == RC and k not in TS and PAR[k] in byc: byc[PAR[k]][0].append(k)
    for reds, holes in byc.values():
        if len(holes) <= 6 and len(reds) <= 7:
            tot += min((sum(dist(r, t) for r, t in zip(pr, holes)) for pr in IT.permutations(reds, len(holes))), default=99)
        else:
            tot += sum(min((dist(r, t) for r in reds), default=99) for t in holes)
    return W * miss + tot
s0 = lv.init
par = {s0: None}; tie = itertools.count()
DEP = {s0: 0}; GW = float(os.environ.get('GW', '0'))
pq = [(h(s0), next(tie), s0)]; t0 = time.time(); best = 1e9
while pq:
    f, _, s = heapq.heappop(pq)
    if f < best:
        best = f; print('best', f, len(par), flush=True)
        p = []; q = s
        while par[q]: a, x = par[q]; p.append(x); q = a
        open(out + '.best', 'w').write(''.join('c ' + lv.names[x] + chr(10) for x in reversed(p)))
    if all(s[t] == RC for t in TG) and cw.won(lv, s):
        p = []
        while par[s]: a, x = par[s]; p.append(x); s = a
        p.reverse(); open(out, 'w').write(''.join('c ' + lv.names[x] + chr(10) for x in p))
        print('WON', len(p), 'clicks', len(par), 'states'); break
    for x in range(lv.n):
        if s[x] & 1:
            m = cw.click(lv, s, x)
            if m is not None and m not in par:
                par[m] = (s, x); DEP[m] = DEP[s] + 1; heapq.heappush(pq, (h(m) + GW * DEP[m], next(tie), m))
    if len(par) > cap or time.time() - t0 > secs:
        print('CAP', len(par), 'best', best); break
