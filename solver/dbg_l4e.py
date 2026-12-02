import cw, engine as E, planner as PL
PL.HARD = 3
lv = cw.Level('levels/level4.txt'); C = lv.cell
st = cw.bamboo(cw.bamboo(lv.init, C('CL5R3C4')), C('CL5R4C4'))
cr = PL.color_route(lv, st, C('CL5R5C4'), set(), 20)
print('green route:', None if cr is None else cw.friendly(lv, cr[0]))
if cr:
    acts, exp = cr; cur = st
    for i, (a, x) in enumerate(acts):
        if a == 'c':
            bl = [lv.names[k] + ':' + cw.COLORS[cw.color_of(cur[k])] for k in exp[i] if cur[k] and cw.color_of(cur[k]) != cw.color_of(st[C('CL5R5C4')])]
            if bl: print('  before click', lv.names[x], 'must clear', bl)
        cur = cw.bamboo(cur, x) if a == 'b' else (cw.click(lv, cur, x) or cur)
st2 = cw.bamboo(cw.bamboo(st, C('CL5R5C3')), C('CL5R5C4'))
X = C('CL5R5C2')
protect = set(exp[0]) if cr else set()
cb = PL.color_route(lv, st2, X, protect, 20)
print('blue route:', None if cb is None else cw.friendly(lv, cb[0]))
if cb:
    acts, exp2 = cb; cur = st2
    for i, (a, x) in enumerate(acts):
        if a == 'c':
            bl = [lv.names[k] + ':' + cw.COLORS[cw.color_of(cur[k])] for k in exp2[i] if cur[k] and cw.color_of(cur[k]) != cw.color_of(st2[X])]
            if bl: print('  before click', lv.names[x], 'must clear', bl)
        cur = cw.bamboo(cur, x) if a == 'b' else (cw.click(lv, cur, x) or cur)
r = PL.clear_recursive(lv, st2, [X], protect, 20, 4, __import__('time').time() + 120)
print('recursive blue clear:', 'cost %d' % r[0] if r else None)
