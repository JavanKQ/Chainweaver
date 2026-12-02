import time, sys, cw, planner as PL
for lf, budget in (('levels/level1.txt', 26), ('levels/level3.txt', 49), ('levels/level4.txt', 60)):
    lv = cw.Level(lf)
    PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
    costs = PL.blocker_costs(lv, lv.init, log=lambda *a: None)
    t = time.time()
    routes, n = PL.relay_routes(lv, lv.init, costs, budget, k=4, max_states=400_000, log=print)
    print('%s: %d routes, %d states expanded, %.0fs' % (lf, len(routes), n, time.time() - t))
    for price, acts, cells in routes:
        print('   price %3d | red bamboo %d | %d moves | blockers: %s' % (price, sum(1 for a, _ in acts if a == 'b'), len(acts),
              ', '.join(sorted(lv.names[c] for c in cells))))
