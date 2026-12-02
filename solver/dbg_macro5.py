import time, cw, macro as M, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
dead = PL.dead_blocks(lv, lv.init, log=lambda *a: None)
X = C('CL1R3C4'); P = cw.color_of(lv.init[X])
touch = lambda b: any(lv.nb[X][d] >= 0 and b[lv.nb[X][d]] and b[lv.nb[X][d]] != M.WALL and cw.color_of(b[lv.nb[X][d]]) == P for d in range(6))
t = time.time()
A = M.plan(lv, lv.init, P, touch, target=X, dead=dead, max_cost=30, max_nodes=60_000, deadline=time.time() + 120)
print('step A (a purple touching it):', ('cost %d' % A[0]) if A else 'none', '%.0fs' % (time.time() - t))
if A:
    SA, uA, eA = cw.replay(lv, lv.init, A[1]); sA = SA[-1]
    print('   real board ok:', eA is None, 'bamboo', uA, 'touching:', [lv.names[lv.nb[X][d]] for d in range(6) if lv.nb[X][d] >= 0 and sA[lv.nb[X][d]] and cw.color_of(sA[lv.nb[X][d]]) == P])
    t = time.time()
    B = M.plan(lv, sA, P, lambda b: b[X] == 0, target=X, dead=dead, max_cost=30, max_nodes=150_000, deadline=time.time() + 300)
    print('step B (slide it out):', ('cost %d, enters %s' % (B[0], [lv.names[c] for c in B[2]])) if B else 'none', '%.0fs' % (time.time() - t))
    if B:
        SB, uB, eB = cw.replay(lv, sA, B[1])
        print('   step B on the real board: bamboo total', uA + uB, '| error', eB, '| purple gone:', not SB[-1][X] if not eB else '-')
        print(cw.friendly(lv, B[1]))
