import time, cw, hops as H
lv = cw.Level('levels/level4.txt'); C = lv.cell
X, W, N = C('CL1R3C4'), C('CL1R2C4'), C('CL1R4C4')
P = cw.color_of(lv.init[X])
board = bytes(v if v and cw.color_of(v) == P else 0 for v in lv.init)    # purple-only world first
for label, b in (('purple-only board', board), ('real board', lv.init)):
    t = time.time()
    r = H.trip(lv, b, P, lambda s: s[W] != 0 and cw.color_of(s[W]) == P, max_cost=20, max_nodes=30_000,
               deadline=time.time() + 120, target=W)
    print('%-18s step 1 (purple to the wall side): %s  %.1fs' % (label, ('%d bamboo, %d actions' % (r[0], len(r[1]))) if r else 'none', time.time() - t))
    if r: print('   ', cw.friendly(lv, r[1]).replace('\n', '\n    '))
