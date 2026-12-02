"""Can the macro planner free the layer-1 purple between the red and the blue by itself?"""
import time, cw, macro as M, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
X = C('CL1R3C4'); P = cw.color_of(lv.init[X])
for cap in (40_000, 150_000):
    t = time.time()
    r = M.plan(lv, lv.init, P, lambda b: b[X] == 0, target=X, dead=dead, max_cost=24, max_nodes=cap, deadline=time.time() + 280)
    print('cap %d: %s  %.0fs' % (cap, ('%d (bamboo + blocked cells), %d actions, enters %d other-colour cells' % (r[0], len(r[1]), len(r[2]))) if r else 'none', time.time() - t))
    if r:
        S, used, err = cw.replay(lv, lv.init, r[1])
        print('   on the real board: bamboo %d, error %s' % (used, err))
        break
