"""Route report: every blocker on a red route, in the order the red meets it, with what it would
cost to clear on its own (chain-reaction planner, other blocks priced).  Quick and read-only.

Usage: .venv/Scripts/python route_report.py LEVEL [--prefix PLAN] [--save-route FILE]
"""
import argparse, time
import cw, planner as PL, driver as DR, macro as M

ap = argparse.ArgumentParser()
ap.add_argument('level'); ap.add_argument('--prefix'); ap.add_argument('--save-route'); ap.add_argument('--route')
a = ap.parse_args()
lv = cw.Level(a.level)
acts = [p for p in cw.load_plan(lv, a.prefix) if p[0] != '='] if a.prefix else []
S, used, e = cw.replay(lv, lv.init, acts); st = S[-1]
PL.DEAD.clear(); PL.DEAD.update(PL.dead_blocks(lv, st, log=lambda *x: None))
d = DR.Driver(lv, 99, minutes=10, log=lambda *x: None)
route = ([p for p in cw.load_plan(lv, a.route) if p[0] != '='] if a.route else d.red_routes(st)[0][1])
if a.save_route:
    open(a.save_route, 'w').write('# red route (red actions only)\n' + cw.format_plan(lv, route))
exp = PL.expected_reds(lv, st, route)
order, seen = [], set()
for i, cells in enumerate(exp):
    for k in sorted(cells):
        if st[k] and not cw.is_red(st[k]) and k not in seen:
            seen.add(k); order.append((i, k))
pr = M.Pricer(lv, PL.DEAD, cap=20_000)
red_b = sum(1 for x, _ in route if x == 'b')
print('red route: %d actions, %d bamboo on reds; %d blockers on it (bamboo used so far %d):' % (len(route), red_b, len(order), used))
total = red_b
for i, k in order:
    t = time.time()
    p = pr.price(st, k)
    total += p
    print('  red action %2d  %-9s %-6s alone costs ~%-3s %s' % (i + 1, lv.names[k], cw.COLORS[cw.color_of(st[k])], p if p < pr.unknown else '?', '(could not price)' if p >= pr.unknown else ''))
print('rough total if every blocker were cleared separately: %d (budget %d)' % (total + used, lv.bamboo))
