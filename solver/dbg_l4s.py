import time, cw, driver as DR
lv = cw.Level('levels/level4.txt'); C = lv.cell
X, W, N = C('CL1R3C4'), C('CL1R2C4'), C('CL1R4C4')
P = cw.color_of(lv.init[X])
board = bytes(v if v and cw.color_of(v) == P else 0 for v in lv.init)
def run(b, goal, target, label, cap=200_000):
    t = time.time()
    r = DR.relay_search(lv, b, goal, {}, 1, cap, time.time() + 200, target=target)
    print('%-45s %s (%s %d) %.0fs' % (label, 'FOUND' if r else 'none', DR.relay_search.last[0], DR.relay_search.last[1], time.time() - t))
    if not r: return None
    s = b
    for a, x in r[0]: s = cw.bamboo(s, x) if a == 'b' else cw.click(lv, s, x)
    print('   ', cw.friendly(lv, r[0]).replace('\n', '\n    '))
    return s, r[0]
A = run(board, lambda s: s[W] != 0, W, 'step 1: a purple on the wall side')
if A:
    B = run(A[0], lambda s: s[W] != 0 and s[N] != 0, N, 'step 2: another purple on the other side')
    if B:
        run(B[0], lambda s: s[X] == 0, X, 'step 3: move the stuck purple out')
