"""Compiled planner vs Python reference on the benchmark sub-problems."""
import time, cw, macro as M, planner as PL
cases = []
L1 = cw.Level('levels/level1.txt'); L4 = cw.Level('levels/level4.txt')
sol = [p for p in cw.load_plan(L1, 'levels/level1_solution.txt') if p[0] != '=']
st1 = cw.replay(L1, L1.init, sol[:sol.index(('b', L1.cell('R2C9')))])[0][-1]
dead4 = PL.dead_blocks(L4, L4.init, log=lambda *a: None)
X4 = L4.cell('CL1R3C4'); P4 = cw.color_of(L4.init[X4])
cases = [('L1 white R10C6', L1, L1.init, L1.cell('R10C6'), 'empty', frozenset()),
         ('L1 green column R2C9', L1, st1, L1.cell('R2C9'), 'empty', frozenset()),
         ('L4 purple touch (7)', L4, L4.init, X4, 'touch', dead4)]
for name, lv, st, X, kind, dead in cases:
    col = cw.color_of(st[X])
    goal = (lambda b, X=X: b[X] == 0) if kind == 'empty' else M.touching(lv, X, col)
    spec = ('empty', [X]) if kind == 'empty' else ('touch', X)
    out = []
    for use in (False, True):
        M.USE_COMPILED = use
        t = time.time()
        r = M.plan(lv, st, col, goal, target=X, dead=dead, max_cost=30, max_nodes=60_000, spec=spec)
        ok = None
        if r:
            S, u, e = cw.replay(lv, st, r[1]); ok = (e is None and goal(S[-1]))
        out.append('%s: %s %.2fs' % ('compiled' if use else 'python', ('cost %d valid %s' % (r[0], ok)) if r else 'none', time.time() - t))
    print('%-24s | %s' % (name, ' | '.join(out)))
