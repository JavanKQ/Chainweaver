import sys, cw
lv = cw.Level('levels/level9.txt')
plan = sys.argv[1]; L1, L2 = map(int, sys.argv[2].split('-'))
st = lv.init
if plan != '-':
    S, u, err = cw.replay(lv, lv.init, [p for p in cw.parse_plan(lv, open(plan).read()) if p[0] != '='])
    assert not err, err; st = S[-1]; print('bamboo used', u)
def sym(v):
    if v == 0: return ' .'
    if v == cw.WATER: return ' ~'
    if cw.is_powder(v): return '*' + {5:'r',8:'y',2:'b'}[(v-64)//2]
    c = cw.color_of(v); ch = {5:'r',8:'y',2:'b'}[c]
    return ' ' + (ch.upper() if v & 1 else ch)
for L in range(L1, L2 + 1):
    cells = {(lv.coord[k][2] - 1, lv.coord[k][0]): k for k in range(lv.n) if -lv.coord[k][1] == L}
    rows = sorted({r for r, c in cells}); cols = sorted({c for r, c in cells})
    print('layer %d     ' % L + ''.join('%2d' % (c % 100) for c in range(1, 18)))
    for r in rows:
        print('  row %2d    ' % r + ''.join(sym(st[cells[(r, c)]]) if (r, c) in cells else '  ' for c in range(1, 18)))
