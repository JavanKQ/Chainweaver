"""Goal-by-goal search for click-only (zero-bamboo) levels.

Each goal is found by an IW(2) novelty search, then a capped breadth-first search, starting where
the previous goal left off.  Searches are capped (states and seconds) so memory stays bounded.

Usage: .venv/Scripts/python subgoals.py LEVEL GOAL [GOAL ...] [--out PLAN]
  goal syntax: 'R4C9=.' (cell empty), 'R4C8=r' (red concrete there), joined with '&';
  add '|r1-r2,c1-c2' to allow clicks only inside that box (keeps the search focused), e.g.
  'R4C4=.&R4C5=.|1-7,1-7'.  Level 5 was solved with this (see README).
"""
import sys, time, collections
sys.path.insert(0, '.')
import cw, iw2

def parse(lv, g):
    conds = []
    for c in g.split('&'):
        cell, v = c.split('=')
        k = lv.cell(cell)
        conds.append((k, 0 if v == '.' else cw.enc(cw.COLORS.index(v), True)))
    return lambda s: all(s[k] == v for k, v in conds)

CLICK = None   # allowed click cells for the current subgoal (None = all)

def bfs(lv, s0, goal, cap=300_000, secs=150):
    par = {s0: None}; q = collections.deque([s0]); t = time.time()
    while q:
        s = q.popleft()
        if goal(s):
            p = []
            while par[s]: a, x = par[s]; p.append(x); s = a
            return p[::-1], len(par)
        for x in (CLICK or range(lv.n)):
            if s[x] & 1:
                m = cw.click(lv, s, x)
                if m is not None and m not in par:
                    par[m] = (s, x); q.append(m)
        if len(par) > cap or time.time() - t > secs:
            return None, len(par)
    return None, len(par)

out = None
if '--out' in sys.argv:
    i = sys.argv.index('--out'); out = sys.argv[i + 1]; del sys.argv[i:i + 2]
lv = cw.Level(sys.argv[1])
s = lv.init
plan = []
for g in sys.argv[2:]:
    CLICK = None
    if '|' in g:           # 'goal|r1-r2,c1-c2' restricts clicks to that box
        g, box = g.split('|')
        (r1, r2), (c1, c2) = [tuple(map(int, b.split('-'))) for b in box.split(',')]
        CLICK = [k for k in range(lv.n) if r1 <= -lv.coord[k][1] <= r2 and c1 <= lv.coord[k][0] <= c2]
    goal = parse(lv, g)
    r, n = (None, 0) if CLICK else iw2.iw2(lv, start=s, goal=goal, cap=200_000, secs=120)
    how = 'IW2'
    if not isinstance(r, list):
        r, n = bfs(lv, s, goal); how = 'BFS'
    if not isinstance(r, list):
        print('FAIL at', g, 'states', n); break
    for x in r: s = cw.click(lv, s, x)
    plan += r
    print('%-30s %s %3d clicks (%d states): %s' % (g, how, len(r), n, ' '.join(lv.names[x] for x in r)))
print('total', len(plan), 'won', cw.won(lv, s))
if out:
    open(out, 'w').write(''.join('c ' + lv.names[x] + chr(10) for x in plan))
    print('written', out)
print(lv.show(s))
