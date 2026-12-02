import time, cw, macro as M, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
X = C('CL1R3C4'); P = cw.color_of(lv.init[X])
for cap in (40_000, 200_000):
    t = time.time()
    r = M.plan(lv, lv.init, P, lambda b: b[X] == 0, target=X, dead=dead, max_cost=30, max_nodes=cap, deadline=time.time() + 250)
    print('cap %d: %s %.0fs' % (cap, ('cost %d, enters %s' % (r[0], [lv.names[c] for c in r[2]])) if r else 'none', time.time() - t))
    if r:
        S, used, err = cw.replay(lv, lv.init, r[1]); print('   real board: bamboo', used, 'error', err, 'empty', not S[-1][X]); break
