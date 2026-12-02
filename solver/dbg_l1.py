import cw, planner as PL
lv = cw.Level('levels/level1.txt')
plan = PL.solve(lv, lv.init, 0, 26, n_routes=1, alts=10, minutes=15, beam=8, log=lambda *a: None)
best = PL.play_route.last_best[0]
print('best attempt before getting stuck: bamboo', best[1])
print(cw.friendly(lv, best[3]))
