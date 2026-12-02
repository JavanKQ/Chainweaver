import numpy as np, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
st = cw.bamboo(cw.bamboo(lv.init, C('CL5R3C4')), C('CL5R4C4'))
st2 = cw.bamboo(cw.bamboo(st, C('CL5R5C3')), C('CL5R5C4'))
X = C('CL5R5C2'); col = cw.color_of(st2[X])
board = bytes(v if v and cw.color_of(v) == col else 0 for v in st2)
print('blues:', [lv.names[i] for i in range(lv.n) if board[i]])
for hard in (0, 3):
    pen = np.zeros(lv.n, np.int32)
    for k in range(lv.n):
        v = st2[k]
        if v and cw.color_of(v) != col: pen[k] = 1000 if cw.is_red(v) else hard
    status, res, n = E.run_search(lv, board, range(lv.n), 40, 600, 1_500_000, kind=E.GOAL_CLEAR, need=[X], penalty=pen)
    print('obstacle price', hard, ':', status, n, 'positions', ('cost %d: ' % res[0][0] + cw.friendly(lv, res[0][1])) if res else 'none')
