import time, cw, driver as DR
lv = cw.Level('levels/level4.txt'); C = lv.cell
X = C('CL1R3C4'); col = cw.color_of(lv.init[X])
board = bytes(v if v and cw.color_of(v) == col else 0 for v in lv.init)
for cap in (300_000,):
    t = time.time()
    r = DR.relay_search(lv, board, lambda s: s[X] == 0, {}, 3, cap, time.time() + 280, target=X)
    print('purple-only relay, cap %d (%s %d): %s  %.0fs' % (cap, DR.relay_search.last[0], DR.relay_search.last[1], ('%d route(s), first: ' % len(r) + cw.friendly(lv, r[0])) if r else 'NONE', time.time() - t))
    if r: break
