import time, sys, cw, smart
lv = cw.Level('levels/level3.txt')
acts = [p for p in cw.load_plan(lv, 'levels/level3_plan50.txt') if p[0] != '=']
R = int(sys.argv[1])
for w in sys.argv[2:]:
    i, j = map(int, w.split(':'))
    t = time.time(); status, r = smart.improve_window(lv, acts, i, j, radius=R, max_states=int(3e6))
    print(w, status, 'states', r[2] if r else '-', 'saved', r[1] if r else '-', '%.1fs' % (time.time() - t), flush=True)
