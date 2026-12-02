import numpy as np, cw, engine as E, planner as PL
lv = cw.Level('levels/level4.txt'); C = lv.cell
def test(label, moves):
    s = bytearray(lv.init)
    for a, b in moves:
        s[C(b)] = s[C(a)]; s[C(a)] = 0
    s = bytes(s)
    dead = PL.dead_blocks(lv, s, log=lambda *a: None)
    ro = PL.red_only(s); pen = np.zeros(lv.n, np.int32)
    for d in dead: pen[d] = 100_000
    status, res, n = E.run_search(lv, ro, range(lv.n), 60, 800, 3_000_000, kind=E.GOAL_WIN, allow_red=True, penalty=pen)
    print('%-60s walls: %-40s red route: %s' % (label, ','.join(lv.names[k] for k in sorted(dead)),
          ('YES (%d red bamboo)' % res[0][0]) if res else 'none'))
test('as entered now', [])
test('layer-5 orange one row nearer (row 5, col 8)', [('CL5R5C8', 'CL5R6C8')])
