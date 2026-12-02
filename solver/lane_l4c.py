"""Clear the last lane cell, letting the red pair step back and return (reds slide for free)."""
import time, pickle, cw, engine as E
lv = cw.Level('levels/level4.txt'); C = lv.cell
s, u, plan, left = pickle.load(open('lane_end.pkl', 'rb'))
X = C('CL1R3C4')
for layers, rows, cols in ((2, (2, 8), (2, 6)), (3, (2, 8), (2, 6)), (3, (2, 9), (1, 8))):
    box = [k for k, (x, y, z) in enumerate(lv.coord)
           if -y <= layers and rows[0] <= z + 0 and True]
    box = [k for k in range(lv.n) if -lv.coord[k][1] <= layers and cols[0] <= lv.coord[k][0] <= cols[1]
           and rows[0] <= lv.coord[k][2] <= rows[1]]
    t = time.time()
    st_, res, n = E.run_search(lv, s, box, 60 - u, mem_mb=800, max_states=1_400_000,
                               kind=E.GOAL_EMPTY_REDS_BACK, need=[X], allow_red=True, red_target=s)
    print('layers 1-%d, rows %s, cols %s (%d cells): %s (%s, %d positions, %.0fs)' % (
        layers, rows, cols, len(box), ('CLEARED for %d bamboo' % res[0][0]) if res else 'none', st_, n, time.time() - t))
    if res:
        c, acts, end = res[0]
        S, uu, e = cw.replay(lv, s, acts)
        print('verified: error %s, cell empty %s' % (e, (not e) and not S[-1][X]))
        print(cw.friendly(lv, acts))
        pickle.dump((end, u + c, plan + acts, left), open('lane_cleared.pkl', 'wb'))
        break
