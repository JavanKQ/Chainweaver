import time, cw, planner as PL, driver as DR, stages as ST
lv = cw.Level('levels/level4.txt'); C = lv.cell
plan = [p for p in cw.load_plan(lv, 'levels/level4_stages.txt') if p[0] != '=']
S, used, e = cw.replay(lv, lv.init, plan); s = S[-1]
route = [p for p in cw.load_plan(lv, 'levels/level4_route.txt') if p[0] != '=']
stg = ST.checkpoints(route)
i0, i1 = stg[2]
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, s, log=lambda *a: None))
print('bamboo used', used, '| stage 3 red actions:', [(a, lv.names[x]) for a, x in route[i0:i1]])
print(lv.show(s).split('-- layer 2')[0])
d = DR.Driver(lv, 60 - used, options=3, depth=6, minutes=6, log=lambda *a: None)
seg = route[i0:i1]
exp = PL.expected_reds(lv, s, seg + route[i1:])
status, i, need, s2, done, spent = d.walk(s, seg, exp[:len(seg)], cw.is_red)
print('walk:', status, 'after', i, 'actions, blocked by', [(lv.names[k], cw.COLORS[cw.color_of(s2[k])]) for k in need], 'spent', spent)
d.future = frozenset(k for k in frozenset().union(*exp[i:]) if s2[k] and not cw.is_red(s2[k]))
t = time.time()
opts = d.unblock(s2, need[0], 60 - used - spent, 1)
print('options to clear it: %s (%.0fs)' % ([o[0] for o in opts], time.time() - t))
for c, a, s3 in opts[:3]:
    exp3 = PL.expected_reds(lv, s3, seg[i:] + route[i1:])
    st3, i3, need3, s4, d3, sp3 = d.walk(s3, seg[i:], exp3[:len(seg) - i], cw.is_red)
    print('  after a %d-bamboo clear: walk %s, next blocked by %s' % (c, st3, [(lv.names[k], cw.COLORS[cw.color_of(s4[k])]) for k in need3]))
