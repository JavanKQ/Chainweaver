import time, cw, planner as PL, driver as DR
lv = cw.Level('levels/level4.txt'); C = lv.cell
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
d = DR.Driver(lv, 30, options=3, depth=6, minutes=6, log=print)
t = time.time()
try:
    r = d.unblock(lv.init, (C('CL1R3C4'), C('CL1R5C4')), 30, 1)
except DR.OutOfTime:
    r = None; print('(out of time)')
print('both layer-1 purples:', ['%d bamboo' % x[0] for x in r] if r else 'none', '%.0fs' % (time.time() - t))
if r:
    S, u, e = cw.replay(lv, lv.init, r[0][1])
    print('verified on the real board: bamboo %d, both empty: %s, error %s' % (u, not S[-1][C('CL1R3C4')] and not S[-1][C('CL1R5C4')], e))
