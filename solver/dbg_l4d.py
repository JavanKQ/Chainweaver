import time, cw, engine as E, planner as PL
PL.HARD = 3
lv = cw.Level('levels/level4.txt'); C = lv.cell
st = cw.bamboo(cw.bamboo(lv.init, C('CL5R3C4')), C('CL5R4C4'))
for need in (['CL5R5C4'], ['CL5R2C4']):
    t = time.time()
    r = PL.clear_recursive(lv, st, [C(x) for x in need], set(), 20, 4, time.time() + 300)
    print(need, 'recursive clear:', ('cost %d, %d actions' % (r[0], len(r[1]))) if r else 'none', '%.1fs' % (time.time() - t))
    if r:
        print(cw.friendly(lv, r[1]))
