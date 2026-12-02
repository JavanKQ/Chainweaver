import time, cw, planner as PL, driver as DR
lv = cw.Level('levels/level4.txt'); C = lv.cell
PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
d = DR.Driver(lv, 60, options=4, depth=8, minutes=6, log=print)
print('layer 1 col 4:', [(n, cw.COLORS[cw.color_of(lv.init[C(n)])] if lv.init[C(n)] else '.') for n in ['CL1R2C4','CL1R3C4','CL1R4C4','CL1R5C4','CL1R6C4','CL1R7C4','CL1R8C4','CL1R9C4']])
for cell in ('CL1R3C4', 'CL1R5C4', 'CL1R6C4'):
    t = time.time()
    try:
        r = d.unblock(lv.init, C(cell), 60, 1)
    except DR.OutOfTime:
        r = None; print('  (time)')
    print(cell, '->', ['%d bamboo' % x[0] for x in r] if r else 'NO WAY FOUND', '%.0fs' % (time.time() - t))
    cr = d.color_routes(lv.init, C(cell))
    print('   colour routes for it (ignoring other blocks except walls):', len(cr))
