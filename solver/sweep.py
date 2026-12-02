import time, sys, cw, smart
lv = cw.Level(sys.argv[1]); planf = sys.argv[2]; R = int(sys.argv[3]); sizes = [int(v) for v in sys.argv[4].split(',')]
acts = [p for p in cw.load_plan(lv, planf) if p[0] != '=']
t0 = time.time(); capped = []
for k in sizes:
    wins = cw.windows_by_bamboo(acts, (k,))
    done = 0
    for i, j in wins:
        status, r = smart.improve_window(lv, acts, i, j, radius=R, max_states=int(3e6))
        if r and r[0]:
            print('SAVED %d bamboo in window %d:%d (size %d)' % (r[1], i, j, k), flush=True)
            open('levels/level3_improved.txt', 'w').write(cw.format_plan(lv, r[0]))
            sys.exit(0)
        if status == 'state cap': capped.append((i, j))
        done += 1
    print('size %d: %d windows, none cheaper (%d hit cap)  %.0fs' % (k, done, len([c for c in capped]), time.time() - t0), flush=True)
print('capped:', capped)
