import cw, hops as H
lv = cw.Level('levels/level4.txt'); C = lv.cell
P = cw.color_of(lv.init[C('CL1R3C4')])
s = lv.init
st = list(H.starts(lv, s, P))
print('starts:', len(st))
for cost, acts, s1, cells, axis in st:
    if set(cells) == {C('CL7R5C1'), C('CL7R5C2')}:
        print('start pair', [lv.names[c] for c in cells], 'axis', axis, 'cost', cost)
        for sign in (1, -1):
            pos = list(H.slide(lv, s1, cells, axis, sign))
            print('  slide', sign, '->', [ (k, [lv.names[c] for c in cl]) for k, _, cl, _ in pos])
        hs = list(H.hops_from(lv, s1, cells, axis, P))
        print('  hops:', [(c, [lv.names[x] for x in nc], na) for c, a, s2, nc, na in hs])
