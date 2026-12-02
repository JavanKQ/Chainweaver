import numpy as np, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt')
costs = PL.blocker_costs(lv, lv.init)
PL.HARD = 3
status, routes, n = PL.red_routes(lv, lv.init, costs, 60, k=6, mem=800)
print(status, n)
for c, acts, cells in routes:
    nb = sum(1 for a, _ in acts if a == 'b')
    print('est %d | red bamboo %d | %d moves | blockers %d: %s' % (c, nb, len(acts), len(cells),
          ', '.join('%s(%s:%s)' % (lv.names[k], cw.COLORS[cw.color_of(lv.init[k])], costs[k] if costs[k] < 99 else '?') for k in sorted(cells))))
