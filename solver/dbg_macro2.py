import time, cw, macro as M, planner as PL, engine as E
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
X = C('CL1R3C4'); P = cw.color_of(lv.init[X])
r = M.plan(lv, lv.init, P, lambda b: b[X] == 0, target=X, dead=dead, max_cost=24, max_nodes=40_000)
print('purple plan cost', r[0], 'enters:', [(lv.names[c], cw.COLORS[cw.color_of(lv.init[c])]) for c in r[2]])
print(cw.friendly(lv, r[1]))
for c in r[2]:
    t = time.time()
    r2 = M.plan(lv, lv.init, cw.color_of(lv.init[c]), lambda b: b[c] == 0, target=c, dead=dead, max_cost=24, max_nodes=40_000, deadline=time.time()+60)
    print('blocker', lv.names[c], '->', ('cost %d, enters %s' % (r2[0], [lv.names[x] for x in r2[2]])) if r2 else 'none', '%.0fs' % (time.time()-t))
