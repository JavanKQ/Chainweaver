import time, cw, hops as H
lv = cw.Level('levels/level4.txt'); C = lv.cell
W = C('CL1R2C4'); P = cw.color_of(lv.init[C('CL1R3C4')])
start = [x for x in H.starts(lv, lv.init, P) if {lv.names[c] for c in x[3]} == {'CL7R5C1', 'CL7R5C2'}][0]
goal = lambda s: s[W] != 0 and cw.color_of(s[W]) == P
t = time.time()
r = H.trip_from(lv, start, P, goal, 20, 50_000, time.time() + 100, W)
print('from the middle pair:', ('%d bamboo, %d actions' % (r[0], len(r[1]))) if r else 'none', '%.1fs' % (time.time() - t))
# manual: follow the traced hops and check the goal after the last slide
cur = start
for w in [{'CL7R4C8'}, {'CL6R2C8'}, {'CL4R2C7'}, {'CL5R2C4'}, {'CL2R2C4'}]:
    cost, acts, st, cells, axis = cur
    cur = [h for h in H.hops_from(lv, st, cells, axis, P) if w & {lv.names[x] for x in h[3]}][0]
    cur = (cost + cur[0], acts + cur[1], cur[2], cur[3], cur[4])
cost, acts, st, cells, axis = cur
print('manual relay reaches carrier', [lv.names[c] for c in cells], 'cost', cost)
for sign in (1, -1):
    for k, s2, cl, cl_clicks in H.slide(lv, st, cells, axis, sign):
        print('   slide', sign, k, [lv.names[c] for c in cl], 'goal' if goal(s2) else '')
