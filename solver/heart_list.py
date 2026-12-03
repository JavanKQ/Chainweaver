"""List every non-empty cell of The Heart by layer, in typed coordinates (row as typed, col 1-17).
Usage: py heart_list.py [PLAN] [layers e.g. 4-11]"""
import sys
import cw
lv = cw.Level('levels/level9.txt'); s = lv.init
if len(sys.argv) > 1 and sys.argv[1] != '-':
    for a, x in [p for p in cw.parse_plan(lv, open(sys.argv[1]).read()) if p[0] != '=']:
        s = cw.click(lv, s, x) if a == 'c' else cw.bamboo(s, x)
lo, hi = map(int, sys.argv[2].split('-')) if len(sys.argv) > 2 else (1, 16)
def what(v):
    if v == cw.WATER: return '~'
    if cw.is_powder(v): return '*' + cw.COLORS[(v - cw.POWDER)//2]
    c = cw.COLORS[cw.color_of(v)]; return c.upper() if v & 1 else c
by = {}
for k in range(lv.n):
    if s[k]:
        c, y, r = lv.coord[k]
        by.setdefault(-y, []).append('%s(%d,%d)' % (what(s[k]), r - 1, c))
for z in sorted(by):
    if lo <= z <= hi: print('L%-2d' % z, ' '.join(by[z]))
