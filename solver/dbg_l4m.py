import time, cw, engine as E, planner as PL
PL.HARD = 6
lv = cw.Level('levels/level4.txt'); C = lv.cell
print('brown column:', [ (n, cw.COLORS[cw.color_of(lv.init[C(n)])] if lv.init[C(n)] else '.') for n in ['CL1R6C4','CL2R6C4','CL3R6C4','CL4R6C4','CL5R6C4','CL6R6C4','CL7R6C4','CL8R6C4']])
PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
for need in (['CL5R6C4'], ['CL1R6C4'], ['CL5R6C4', 'CL1R6C4']):
    t = time.time()
    r = PL.clear_recursive(lv, lv.init, [C(n) for n in need], set(), 30, 4, time.time() + 120)
    print(need, '-> chain reaction:', ('%d bamboo' % r[0]) if r else 'none', '%.0fs' % (time.time() - t))
    if r: print('   ', cw.friendly(lv, r[1]).replace('\n', '\n    '))
