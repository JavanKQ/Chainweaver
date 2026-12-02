import time, cw, planner as PL
PL.HARD = 6
lv = cw.Level('levels/level4.txt'); C = lv.cell
PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
reds = frozenset(i for i in range(lv.n) if cw.is_red(lv.init[i]))
for prot_name, prot in (('no protection', set()), ('reds protected', reds)):
    r = PL.clear_recursive(lv, lv.init, [C('CL1R6C4'), C('CL5R6C4')], prot, 60, 4, time.time() + 60)
    print(prot_name, '->', ('%d bamboo' % r[0]) if r else 'none')
