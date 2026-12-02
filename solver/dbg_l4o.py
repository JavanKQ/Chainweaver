import time, cw, planner as PL
PL.HARD = 6
lv = cw.Level('levels/level4.txt'); C = lv.cell
PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
for mb in (30, 60):
    for order in (['CL5R6C4', 'CL1R6C4'], ['CL1R6C4', 'CL5R6C4']):
        r = PL.clear_recursive(lv, lv.init, [C(x) for x in order], set(), mb, 4, time.time() + 60)
        cr = PL.color_route(lv, lv.init, C(order[0]), set(), mb)
        print('max_b', mb, order, '->', ('%d bamboo' % r[0]) if r else 'none', '| first colour route:', cw.friendly(lv, cr[0]) if cr else None)
