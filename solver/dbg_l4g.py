import cw, planner as PL
PL.HARD = 3
lv = cw.Level('levels/level4.txt')
PL.DEAD.update(PL.dead_blocks(lv, lv.init))
print(len(PL.DEAD), 'dead:', ', '.join('%s(%s)' % (lv.names[k], cw.COLORS[cw.color_of(lv.init[k])]) for k in sorted(PL.DEAD)))
costs = PL.blocker_costs(lv, lv.init)
status, routes, n = PL.red_routes(lv, lv.init, costs, 60, k=6, mem=800)
print(status, n)
for c, acts, cells in routes:
    print('est %d | red bamboo %d | %d moves | blockers %d: %s' % (c, sum(1 for a, _ in acts if a == 'b'), len(acts), len(cells),
          ', '.join('%s(%s)' % (lv.names[k], cw.COLORS[cw.color_of(lv.init[k])]) for k in sorted(cells))))
import numpy as np, engine as E
ro = PL.red_only(lv.init)
pen = np.zeros(lv.n, np.int32)
for d in PL.DEAD: pen[d] = 100_000
for budget in (60, 200):
    status, res, n = E.run_search(lv, ro, range(lv.n), budget, 800, 3_000_000, kind=E.GOAL_WIN, allow_red=True, penalty=pen)
    print('red-only, dead blocks as walls, others ignored, cap %d:' % budget, status, n, 'positions', ('cost %d' % res[0][0]) if res else 'NO ROUTE')
    if res: print(cw.friendly(lv, res[0][1]))
