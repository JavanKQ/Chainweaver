import numpy as np, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
X = C('CL1R3C4'); col = cw.color_of(lv.init[X])
board = bytes(v if v and cw.color_of(v) == col else 0 for v in lv.init)
print('purples:', ', '.join(lv.names[i] for i in range(lv.n) if board[i]))
for limit, cap in ((48, 60_000), (48, 600_000), (100, 2_000_000)):
    status, res, n = E.run_search(lv, board, range(lv.n), limit, 600, cap, kind=E.GOAL_EMPTY, need=[X])
    print('purple-only, no other blocks: limit %d cap %d -> %s, %d positions, %s' % (limit, cap, status, n,
          ('cost %d: ' % res[0][0] + cw.friendly(lv, res[0][1])) if res else 'none'))
    if res: break
