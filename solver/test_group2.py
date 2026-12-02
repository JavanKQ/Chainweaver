import time, cw, planner as PL, macro as M
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
pr = M.Pricer(lv, dead)
G = (C('CL1R3C4'), C('CL1R5C4'))
t = time.time()
ps = M.empty_plans(lv, lv.init, G, dead, pr, max_cost=30, max_nodes=100_000, deadline=time.time() + 280)
print('planner alone: %d plan(s) in %.0fs' % (len(ps), time.time() - t))
for c, a, ent in ps:
    S, u, e = cw.replay(lv, lv.init, a)
    print('  cost %d, enters %s | real board: bamboo %d, error %s, both empty %s' % (c, [lv.names[x] for x in ent], u, e,
          (not e) and not S[-1][G[0]] and not S[-1][G[1]]))
