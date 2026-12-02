import time, cw, engine as E
lv = cw.Level('levels/level4.txt'); C = lv.cell
st = cw.bamboo(cw.bamboo(lv.init, C('CL5R3C4')), C('CL5R4C4'))
for need in (['CL5R5C4'], ['CL5R2C4']):
    for r in (2, 3, 4, 5, 6, 8):
        box = cw.near(lv, [C(n) for n in need], r)
        t = time.time()
        status, res, n = E.run_search(lv, st, box, 12, 800, 3_000_000, kind=E.GOAL_CLEAR, need=[C(x) for x in need])
        print(need, 'radius', r, 'box', len(box), status, n, 'positions', 'cost %d' % res[0][0] if res else '-', '%.1fs' % (time.time() - t))
        if res or status == 'state cap': break
