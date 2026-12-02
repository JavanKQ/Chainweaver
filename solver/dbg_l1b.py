import cw, planner as PL
PL.DEBUG = {'R2C8', 'R2C9', 'R2C10', 'R3C11', 'R4C11'}
lv = cw.Level('levels/level1.txt')
PL.solve(lv, lv.init, 0, 26, n_routes=1, alts=6, minutes=6, beam=6)
