import numpy as np, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt')
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
ro = PL.red_only(lv.init)
for d in sorted(dead):
    pen = np.zeros(lv.n, np.int32)
    for e in dead - {d}: pen[e] = 100_000
    status, res, n = E.run_search(lv, ro, range(lv.n), 60, 800, 3_000_000, kind=E.GOAL_WIN, allow_red=True, penalty=pen)
    print('without %-9s (%s): %s' % (lv.names[d], cw.COLORS[cw.color_of(lv.init[d])], ('ROUTE EXISTS, %d red bamboo' % res[0][0]) if res else 'still no route'))
