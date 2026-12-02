import time, pickle, cw, hops as H, engine as E
lv = cw.Level('levels/level4.txt'); C = lv.cell
X, W, N = C('CL1R3C4'), C('CL1R2C4'), C('CL1R4C4'); P = cw.color_of(lv.init[X])
isP = lambda s, c: s[c] != 0 and cw.color_of(s[c]) == P
r = H.trip(lv, lv.init, P, lambda s: isP(s, W), 20, 20_000, time.time() + 100, W)
print('trip 1:', r[0], 'bamboo')
pickle.dump(r, open('trip1.pkl', 'wb'))
t = time.time()
r2 = H.trip(lv, r[2], P, lambda s: isP(s, W) and isP(s, N), 20, 120_000, time.time() + 420, N)
print('trip 2:', ('%d bamboo' % r2[0]) if r2 else 'none', '%.0fs' % (time.time() - t))
if r2:
    print(cw.friendly(lv, r2[1]))
    status, res, n = E.run_search(lv, r2[2], cw.near(lv, [X], 3), 8, 300, 300_000, kind=E.GOAL_EMPTY, need=[X], allow_red=True)
    print('final slide-out:', ('%d bamboo' % res[0][0]) if res else 'none', '| total', r[0] + r2[0] + (res[0][0] if res else 0))
