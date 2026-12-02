import numpy as np, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt')
oranges = [lv.names[i] for i in range(lv.n) if lv.init[i] and cw.COLORS[cw.color_of(lv.init[i])] == 'o']
print('oranges:', ', '.join(oranges))
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
print('permanent walls now (%d):' % len(dead), ', '.join('%s(%s)' % (lv.names[k], cw.COLORS[cw.color_of(lv.init[k])]) for k in sorted(dead)))
ro = PL.red_only(lv.init); pen = np.zeros(lv.n, np.int32)
for d in dead: pen[d] = 100_000
status, res, n = E.run_search(lv, ro, range(lv.n), 60, 800, 3_000_000, kind=E.GOAL_WIN, allow_red=True, penalty=pen)
print('red route with walls in place:', status, n, ('EXISTS, %d red bamboo' % res[0][0]) if res else 'NONE')
