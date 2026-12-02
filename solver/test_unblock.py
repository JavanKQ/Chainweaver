import time, cw, planner as PL, driver as DR
lv = cw.Level('levels/level4.txt'); C = lv.cell
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
d = DR.Driver(lv, 60, options=3, depth=6, minutes=8)
for cell in ('CL1R3C4', 'CL5R5C4'):
    t = time.time()
    try:
        r = d.unblock(lv.init, C(cell), 60, 1)
    except DR.OutOfTime:
        r = None; print('  (time)')
    print('%s: %s  %.0fs' % (cell, ['%d bamboo' % x[0] for x in r] if r else 'none', time.time() - t))
    if r:
        S, used, err = cw.replay(lv, lv.init, r[0][1])
        print('   verified on real board: bamboo %d, cell empty: %s, error %s' % (used, not S[-1][C(cell)], err))
