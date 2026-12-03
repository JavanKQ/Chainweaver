"""Compact map of The Heart (or any cube level): one character per cell.
R/r red concrete/glass, Y/y yellow, B/b blue, 1/2/3 = red/yellow/blue powder, ~ water, . empty,
L lamp, blank = solid.  Usage: py heart_map.py [LEVEL] [PLAN] [layers e.g. 6-10]"""
import sys
import cw
lv = cw.Level(sys.argv[1] if len(sys.argv) > 1 else 'levels/level9.txt')
s = lv.init
if len(sys.argv) > 2 and sys.argv[2] != '-':
    for a, x in cw.parse_plan(lv, open(sys.argv[2]).read()):
        if a == 'c': s = cw.click(lv, s, x)
        elif a == 'b': s = cw.bamboo(s, x)
lay = range(1, 18)
if len(sys.argv) > 3:
    a, b = map(int, sys.argv[3].split('-')); lay = range(a, b + 1)
SYM = {'r': 'r', 'y': 'y', 'bl': 'b'}
PW = {'r': '1', 'y': '2', 'bl': '3'}
def ch(v):
    if v == 0: return '.'
    if v == cw.WATER: return '~'
    if cw.is_powder(v): return PW[cw.COLORS[(v - cw.POWDER) // 2]]
    c = SYM[cw.COLORS[cw.color_of(v)]]
    return c.upper() if v & 1 else c
lamps = {(p[0], -p[1], p[2]) for p in lv.lamps}
for z in lay:
    print('layer %d' % z + ('   cols: 1...5...9...13..17' if z == lay[0] else ''))
    for r in range(1, 20):
        line = ''
        for c in range(0, 19):
            p = (c, -z, r)
            if (c, z, r) in lamps: line += 'L'
            elif p in lv.index: line += ch(s[lv.index[p]])
            else: line += ' '
        if line.strip(): print('  %2d %s' % (r - 1, line.rstrip()))
