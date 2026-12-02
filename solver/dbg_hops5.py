import time, cw, hops as H
lv = cw.Level('levels/level4.txt'); C = lv.cell
X, W, N = C('CL1R3C4'), C('CL1R2C4'), C('CL1R4C4'); P = cw.color_of(lv.init[X])
for wd in (0.5, 1.0, 2.0):
    H.W_DIST = wd
    t = time.time()
    r = H.trip(lv, lv.init, P, lambda s: s[W] != 0 and cw.color_of(s[W]) == P, max_cost=20, max_nodes=20_000,
               deadline=time.time() + 120, target=W)
    print('steer %.1f: step 1 -> %s  %.1fs' % (wd, ('%d bamboo' % r[0]) if r else 'none', time.time() - t))
    if r:
        r2 = H.trip(lv, r[2], P, lambda s: s[W] and s[N] and cw.color_of(s[N]) == P and cw.color_of(s[W]) == P,
                    max_cost=20, max_nodes=20_000, deadline=time.time() + 120, target=N)
        print('          step 2 (other side) ->', ('%d bamboo' % r2[0]) if r2 else 'none')
        if r2:
            # final: move the stuck purple out (small local search)
            import engine as E
            status, res, n = E.run_search(lv, r2[2], cw.near(lv, [X], 3), 8, 300, 300_000, kind=E.GOAL_EMPTY, need=[X], allow_red=True)
            print('          step 3 (slide it out) ->', ('%d bamboo' % res[0][0]) if res else 'none', '| total', r[0] + r2[0] + (res[0][0] if res else 0))
