import cw, hops as H
lv = cw.Level('levels/level4.txt'); C = lv.cell
P = cw.color_of(lv.init[C('CL1R3C4')])
s = lv.init
# follow the expected relay, printing the available hops at each stage
path = [{'CL7R5C1', 'CL7R5C2'}, {'CL7R4C8', 'CL7R5C8'}, None]
cur = [x for x in H.starts(lv, s, P) if {lv.names[c] for c in x[3]} == {'CL7R5C1', 'CL7R5C2'}][0]
want = [{'CL7R4C8'}, {'CL6R2C8'}, {'CL4R2C7'}, {'CL5R2C4'}, {'CL2R2C4'}]
for w in want:
    cost, acts, st, cells, axis = cur
    hs = list(H.hops_from(lv, st, cells, axis, P))
    names = [(c, [lv.names[x] for x in nc]) for c, a, s2, nc, na in hs]
    pick = [h for h in hs if w & {lv.names[x] for x in h[3]}]
    print('from', [lv.names[c] for c in cells], '-> hops:', names)
    if not pick:
        print('   MISSING hop to', w); break
    cur = pick[0]
