import cw, planner as PL, driver as DR
lv = cw.Level('levels/level1.txt')
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, lv.init, log=lambda *a: None))
d = DR.Driver(lv, 26, options=3, depth=6, minutes=3, log=print)
routes = d.red_routes(lv.init)
print('red routes:', len(routes))
acts = routes[0][1]
exp = PL.expected_reds(lv, lv.init, acts)
status, i, need, s2, done, spent = d.walk(lv.init, acts, exp, cw.is_red)
print('walk:', status, 'at', i, 'need', [lv.names[k] for k in need], 'spent', spent)
X = need[0]
cr = d.color_routes(s2, X)
print('colour plans for', lv.names[X], ':', len(cr))
u = d.unblock(s2, X, 26 - spent, 1)
print('unblock options:', [(c, len(a)) for c, a, _ in u])
acts2, exp2 = cr[0]
print('white plan:', [(a, lv.names[x]) for a, x in acts2])
col = cw.color_of(s2[X])
mine = lambda v: v and cw.color_of(v) == col
print('walk:', d.walk(s2, acts2, exp2, mine)[:3])
print('exp sizes', [len(e) for e in exp2], 'real white cells', [lv.names[i] for i in range(lv.n) if s2[i] and cw.color_of(s2[i]) == col])
