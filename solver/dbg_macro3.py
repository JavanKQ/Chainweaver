import time, cw, macro as M, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
X = C('CL1R3C4'); R = C('CL1R3C5'); P = cw.color_of(lv.init[X])
p = M.plan(lv, lv.init, P, lambda b: b[X] == 0, target=X, dead=dead, max_cost=24, max_nodes=40_000)
b = M.one_colour(lv, lv.init, P, dead); path = set()
for a, x in p[1]:
    b = cw.bamboo(b, x) if a == 'b' else cw.click(lv, b, x)
    path |= {i for i in range(lv.n) if b[i] and b[i] != M.WALL}
avoid = {X} | path
for mc in (30, 60, 100):
    t = time.time()
    r = M.plan(lv, lv.init, cw.color_of(lv.init[R]), lambda bb: bb[R] == 0, target=R, dead=dead,
               extra={c: 40 for c in avoid}, max_cost=mc, max_nodes=60_000, deadline=time.time() + 60)
    print('red escape with max_cost %d: %s %.0fs' % (mc, ('cost %d, enters %s' % (r[0], [(lv.names[c], cw.COLORS[cw.color_of(lv.init[c])]) for c in r[2]])) if r else 'none', time.time() - t))
    if r: print('  ', cw.friendly(lv, r[1]).replace('\n', '\n   ')); break
