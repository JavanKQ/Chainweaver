"""Route-first planner.

1. Price every non-red block: bamboo needed to clear it on its own (compiled search, capped).
2. Red-only search for the cheapest red routes, where entering a blocked cell costs that
   block's clearing price (unclearable blocks act as walls).
3. Play a route stage by stage on the real board.  Before each red move, clear exactly the
   cells it needs without pushing anything into cells the red still needs later.  Every clear
   keeps a few alternatives; if a later stage fails or runs over budget, back up and try them.

Usage:
  .venv/Scripts/python planner.py LEVEL [--prefix PLAN] [--routes 6] [--alts 3]
                                  [--minutes 10] [--mem 900] [--out FILE]
"""
import argparse
import sys
import time

import numpy as np

import cw
import engine as E

print = __import__('functools').partial(print, flush=True)


class OutOfTime(Exception):
    pass


def red_only(st):
    return bytes(v if cw.is_red(v) else 0 for v in st)


def blocker_costs(lv, st, max_b=8, radius=2, mem=500, cap=150_000, deep=True, log=print):
    """Clearing price of every non-red block on its own.  Local search first; if that fails,
    the colour-by-colour chain-reaction clearer (realistic prices for lone blocks).
    99 = not clearable within the caps."""
    costs = {}
    for k in range(lv.n):
        v = st[k]
        if v and not cw.is_red(v):
            box = cw.near(lv, [k], radius)
            _, res, _ = E.run_search(lv, st, box, max_b, mem, cap, kind=E.GOAL_CLEAR, need=[k])
            costs[k] = res[0][0] if res else 99
    if deep:
        hard = [k for k, c in costs.items() if c >= 99 and k not in DEAD]
        for k in hard:
            r = clear_recursive(lv, st, [k], set(), 24, 3, time.time() + 20)
            if r:
                costs[k] = r[0]
        log('  chain-reaction prices: %d of %d hard blocks now priced' % (
            sum(1 for k in hard if costs[k] < 99), len(hard)))
    return costs


DEBUG = set()
FIND_CAP = 4  # route-finding price cap per blocker
HARD = 12   # price used for blocks that cannot be cleared on their own (they may still be, after other moves)


def red_routes(lv, st, costs, budget, k=6, mem=900, cap=3_000_000, log=print):
    """Several genuinely different red routes.  Each search prices blockers by `costs`;
    after a route is found its blockers get an extra penalty so the next search must find
    another way.  Routes are returned sorted by their price under the ORIGINAL costs."""
    base = np.zeros(lv.n, np.int32)      # realistic prices, used to rank the routes
    find = np.zeros(lv.n, np.int32)      # capped prices, used to find routes (keeps the search small)
    for c, v in costs.items():
        base[c] = 100_000 if c in DEAD else (v if v < 99 else HARD)
        find[c] = 100_000 if c in DEAD else min(int(base[c]), FIND_CAP)
    ro = red_only(st)
    extra = np.zeros(lv.n, np.int32)
    out, seen, n_tot, status = [], set(), 0, 'exhausted'
    for attempt in range(k * 2):
        status, res, n = E.run_search(lv, ro, range(lv.n), int(budget * 1.5), mem, cap, kind=E.GOAL_WIN,
                                      allow_red=True, kbest=1, penalty=find + extra)
        n_tot += n
        if not res:
            break
        _, acts, _ = res[0]
        s, cells = ro, set()
        for a, x in acts:
            s2 = cw.bamboo(s, x) if a == 'b' else cw.click(lv, s, x)
            cells |= {i for i in range(lv.n) if s[i] == 0 and s2[i] != 0 and i in costs}
            s = s2
        key = frozenset(cells)
        for c in cells:
            extra[c] += 4
        if key in seen:
            continue
        seen.add(key)
        price = sum(1 for a, _ in acts if a == 'b') + sum(int(base[c]) for c in cells)
        out.append((price, acts, key))
        log('  route found: price %d, %d blockers' % (price, len(cells)))
        if len(out) >= k:
            break
    out.sort(key=lambda r: r[0])
    return status, out, n_tot


def relay_routes(lv, st, costs, budget, k=6, max_states=400_000, log=print, cap_price=FIND_CAP):
    """Red routes found as relays: only the chain that just moved (or a red joining it) may act
    next, so unrelated red chains never wander.  Entering a blocked cell costs that blocker's
    price, capped at `cap_price` while searching (permanent walls cannot be entered); routes are
    then ranked by their full price.  Returns up to k routes with different blocker sets,
    cheapest first: [(price, actions, blocked_cells)]."""
    import heapq
    import itertools
    full = {c: (None if c in DEAD else (v if v < 99 else HARD)) for c, v in costs.items()}
    capped = {c: (None if p is None else min(p, cap_price)) for c, p in full.items()}
    ro = red_only(st)
    nb = lv.nb
    start = (ro, frozenset(i for i in range(lv.n) if ro[i]))
    cnt = itertools.count()
    pq = [(0, next(cnt), start, frozenset())]
    parent = {start: (0, None, None)}
    out, seen_sets, expanded = [], set(), 0

    def path(key):
        acts = []
        while parent[key][1] is not None:
            _, pk, a = parent[key]
            acts.append(a)
            key = pk
        return acts[::-1]

    while pq:
        cost, _, key, cleared = heapq.heappop(pq)
        if parent[key][0] < cost:
            continue
        s, active = key
        if cw.won(lv, s):
            if cleared not in seen_sets:
                seen_sets.add(cleared)
                acts = path(key)
                price = sum(1 for a, _ in acts if a == 'b') + sum(full[c] for c in cleared)
                out.append((price, acts, cleared))
                if len(out) >= k:
                    break
            continue
        expanded += 1
        if expanded > max_states:
            log('  relay search: state cap %d reached' % max_states)
            break
        succ = []
        for x in range(lv.n):
            v = s[x]
            if not v:
                continue
            if v & 1:
                chains = [(p, d) for p, d in cw.chains_at(lv, s, x) if nb[x][d] >= 0 and s[nb[x][d]] == 0]
                if not chains or not any(active.intersection(p) for p, d in chains):
                    continue
                n = cw.click(lv, s, x)
                if n is None:
                    continue
                entered = [i for i in range(lv.n) if s[i] == 0 and n[i] and i in full]
                if any(full[i] is None for i in entered):
                    continue
                add = sum(capped[i] for i in entered if i not in cleared)
                moved = frozenset(i for i in range(lv.n) if n[i] and n[i] != s[i])
                succ.append((cost + add, (n, moved), cleared | set(entered), ('c', x)))
            else:
                ok = x in active
                if not ok:
                    for d in range(6):
                        p = nb[x][d]
                        while p >= 0 and s[p] and cw.is_red(s[p]):
                            if p in active:
                                ok = True
                                break
                            if s[p] & 1:
                                break
                            p = nb[p][d]
                        if ok:
                            break
                if ok:
                    succ.append((cost + 1, (cw.bamboo(s, x), active | {x}), cleared, ('b', x)))
        for c2, k2, cl2, a in succ:
            old = parent.get(k2)
            if old is not None and old[0] <= c2:
                continue
            parent[k2] = (c2, key, a)
            heapq.heappush(pq, (c2, next(cnt), k2, frozenset(cl2)))
    out.sort(key=lambda r: r[0])
    return out, expanded


def expected_reds(lv, st, route):
    """Red cell sets after each route action, on the red-only board."""
    s, exp = red_only(st), []
    for a, x in route:
        s = cw.bamboo(s, x) if a == 'b' else cw.click(lv, s, x)
        if s is None:
            return None              # the route no longer fits this board: caller re-plans
        exp.append(frozenset(i for i in range(lv.n) if s[i]))
    return exp


def clear_options(lv, st, need, protect, max_b, alts, mem, deadline):
    """Cheapest distinct ways to empty `need`.  Two kinds are gathered: ones that keep the red's
    future cells free, and ones that may park a block there temporarily (the look-ahead score
    then charges whatever it costs to move it out again).  The search area widens until found."""
    out, seen = [], set()
    for prot in (protect, ()):
        for radius in (2, 3, 4):
            if time.time() > deadline:
                raise OutOfTime()
            box = cw.near(lv, need, radius)
            status, res, n = E.run_search(lv, st, box, max_b, mem, 600_000, kind=E.GOAL_CLEAR,
                                          need=need, protect=prot, kbest=alts)
            if res:
                for r in res:
                    if r[2] not in seen:
                        seen.add(r[2])
                        out.append(r)
                break
            if status == 'exhausted' and len(box) >= lv.n:
                break
    if not out:
        # local search failed: reason colour by colour (chain reactions), recursively
        r = clear_group(lv, st, need, protect, max_b, DEPTH, deadline)
        if r:
            out.append(r)
    return out


DEPTH = 4   # how many colours deep a chain reaction may go
DEAD = set()  # cells holding blocks that can never move (permanent walls)


def dead_blocks(lv, s, cap=300_000, log=print):
    """Blocks that can never leave their cell.  A block only moves inside chains of its own
    colour, and other colours can only get in the way, so if its own colour cannot move it
    even on an otherwise empty board it is a permanent wall.  Repeats with known walls in
    place until nothing changes."""
    dead = set()
    while True:
        new = set()
        for k in range(lv.n):
            v = s[k]
            if not v or cw.is_red(v) or k in dead:
                continue
            col = cw.color_of(v)
            board = bytes(w if w and cw.color_of(w) == col else 0 for w in s)
            pen = np.zeros(lv.n, np.int32)
            for d in dead:
                pen[d] = 100_000
            status, res, n = E.run_search(lv, board, range(lv.n), 60, 400, cap, kind=E.GOAL_CLEAR,
                                          need=[k], penalty=pen)
            if not res and status == 'exhausted':
                new.add(k)
        if not new:
            return dead
        dead |= new
        log('  dead-block pass: %d more permanent walls (%d total)' % (len(new), len(dead)))


def color_route(lv, s, target, protect, max_cost, mem=600):
    """Moves of the target's own colour that empty `target`, on a board with only that colour.
    Other blocks are obstacles priced at HARD (reds and protected cells much higher).
    Returns (actions, expected own-colour cells after each action) or None."""
    col = cw.color_of(s[target])
    board = bytes(v if v and cw.color_of(v) == col else 0 for v in s)
    pen = np.zeros(lv.n, np.int32)
    for k in range(lv.n):
        v = s[k]
        if v and cw.color_of(v) != col:
            pen[k] = 1000 if cw.is_red(v) else (100_000 if k in DEAD else HARD)
    for k in protect:
        pen[k] = max(pen[k], 1000)
    # small cost limits first: cheap routes are found before the search widens (and fills up)
    res = None
    for limit in (8, 16, 32, 64):
        lim = min(limit, max_cost + HARD * 4)
        status, res, n = E.run_search(lv, board, range(lv.n), lim, mem, 1_500_000,
                                      kind=E.GOAL_CLEAR, need=[target], allow_red=cw.is_red(s[target]),
                                      penalty=pen)
        if res or status != 'exhausted' or lim >= max_cost + HARD * 4:
            break
    if not res:
        return None
    acts = res[0][1]
    t, exp = board, []
    for a, x in acts:
        t = cw.bamboo(t, x) if a == 'b' else cw.click(lv, t, x)
        exp.append(frozenset(i for i in range(lv.n) if t[i]))
    return acts, exp


def clear_group(lv, s, need, protect, max_b, depth, deadline):
    """clear_recursive, trying every order of the cells (up to 3; else as given and reversed).
    The order matters: clearing one blocker can make the next one cheap or impossible."""
    import itertools
    orders = list(itertools.permutations(need)) if len(need) <= 3 else [list(need), list(need)[::-1]]
    best = None
    for o in orders:
        if time.time() > deadline:
            break
        r = clear_recursive(lv, s, list(o), protect, max_b if best is None else min(max_b, best[0] - 1),
                            depth, deadline)
        if r and (best is None or r[0] < best[0]):
            best = r
    return best


def clear_recursive(lv, s, need, protect, max_b, depth, deadline):
    """Empty `need` by chain reaction: for each blocker, find a route for its own colour, and
    clear whatever is in that route's way the same way (depth-limited).  Returns
    (bamboo, actions, state) or None.  Never ends with more blocks in `protect` than before."""
    if depth <= 0 or time.time() > deadline:
        return None
    base_bad = sum(1 for k in protect if s[k] and not cw.is_red(s[k]))
    total, plan, cur = 0, [], s
    for X in need:
        if not cur[X] or cw.is_red(cur[X]):
            continue
        col = cw.color_of(cur[X])
        cr = color_route(lv, cur, X, protect, max_b - total)
        if cr is None:
            return None
        acts, exp = cr
        fut = [frozenset().union(*exp[i:]) for i in range(len(exp))] + [frozenset()]
        for i, (a, x) in enumerate(acts):
            if a == 'b':
                n = cw.bamboo(cur, x)
                if n is None:
                    return None
                total += 1
                plan.append(('b', x))
                cur = n
                continue
            # cells this colour's chain is about to enter that hold other blocks
            blockers = [k for k in exp[i] if cur[k] and cw.color_of(cur[k]) != col]
            if blockers:
                sub = None
                for radius in (2, 3):
                    box = cw.near(lv, blockers, radius)
                    _, res, _ = E.run_search(lv, cur, box, max_b - total, 400, 300_000, kind=E.GOAL_CLEAR,
                                             need=blockers, protect=set(protect) | fut[i + 1])
                    if res:
                        sub = res[0]
                        break
                if sub is None:
                    sub = clear_recursive(lv, cur, blockers, set(protect) | fut[i + 1],
                                          max_b - total, depth - 1, deadline)
                if sub is None:
                    return None
                total += sub[0]
                plan += sub[1]
                cur = sub[2]
            n = cw.click(lv, cur, x)
            if n is None:
                return None
            own = frozenset(j for j in range(lv.n) if cur[j] and cw.color_of(n[j]) == col and n[j])
            plan.append(('c', x))
            cur = n
            if total > max_b:
                return None
    if any(cur[k] and not cw.is_red(cur[k]) for k in need):
        return None
    if sum(1 for k in protect if cur[k] and not cw.is_red(cur[k])) > base_bad:
        return None
    return total, plan, cur


def remaining_estimate(lv, s, cells, cache):
    """Sum of isolated clearing prices of the blockers still sitting in `cells`."""
    total = 0
    for k in cells:
        v = s[k]
        if v and not cw.is_red(v):
            key = (k, s)
            if key not in cache:
                box = cw.near(lv, [k], 2)
                _, res, _ = E.run_search(lv, s, box, 8, 300, 100_000, kind=E.GOAL_CLEAR, need=[k])
                cache[key] = res[0][0] if res else HARD
            total += cache[key]
    return total


def play_route(lv, st, used, route, budget, alts, mem, deadline, log, beam=6, horizon=3):
    """Beam search over the route's red moves.  Each beam entry is (score, used, state, plan);
    score = bamboo used + estimated cost of the blockers still on the route."""
    exp = expected_reds(lv, st, route)
    fut = [frozenset().union(*exp[i:]) for i in range(len(exp))] + [frozenset()]
    cache = {}
    entries = [(used + remaining_estimate(lv, st, fut[0], cache), used, st, [])]
    # preparation: blockers of the same colour on this route are often cheaper to clear together
    # (one long chain can free several cells), so offer joint up-front clears as extra starts
    route_blockers = sorted(k for k in fut[0] if st[k] and not cw.is_red(st[k]))
    groups = {}
    for k in route_blockers:
        groups.setdefault(cw.color_of(st[k]), []).append(k)
    reds_now = frozenset(i for i in range(lv.n) if cw.is_red(st[i]))
    for col, cells in groups.items():
        if len(cells) < 2 or time.time() > deadline:
            continue
        r = clear_group(lv, st, cells, reds_now, budget - used, DEPTH, min(deadline, time.time() + 60))
        if r and used + r[0] <= budget:
            sc = used + r[0] + remaining_estimate(lv, r[2], fut[0], cache)
            entries.append((sc, used + r[0], r[2], list(r[1])))
            log('    prep: clear the %d %s blockers together for %d bamboo (score %d)' % (
                len(cells), cw.COLORS[col], r[0], sc))
    # and one start that applies every group clear in turn (when each still fits the budget)
    cur_s, cur_u, cur_p, applied = st, used, [], 0
    for col, cells in groups.items():
        if len(cells) < 2 or time.time() > deadline:
            continue
        r = clear_group(lv, cur_s, [c for c in cells if cur_s[c]], reds_now, budget - cur_u, DEPTH,
                            min(deadline, time.time() + 60))
        if r and cur_u + r[0] <= budget:
            cur_s, cur_u, cur_p, applied = r[2], cur_u + r[0], cur_p + list(r[1]), applied + 1
    if applied > 1:
        sc = cur_u + remaining_estimate(lv, cur_s, fut[0], cache)
        entries.append((sc, cur_u, cur_s, cur_p))
        log('    prep: all %d group clears together for %d bamboo (score %d)' % (applied, cur_u - used, sc))
    entries.sort(key=lambda e: (e[0], e[1]))
    prev = entries
    for i, (a, x) in enumerate(route):
        if time.time() > deadline:
            raise OutOfTime()
        nxt, seen = [], set()
        for score, u, s, plan in entries:
            if a == 'b':
                n = cw.bamboo(s, x)
                if n is not None and u + 1 <= budget:
                    nxt.append((u + 1, n, plan + [('b', x)]))
                continue
            need = [k for k in exp[i] if s[k] and not cw.is_red(s[k])]
            if need:
                opts = []
                # clear this move's cells alone, or together with the next 1-2 blocked spots on the route
                groups = [need]
                for j in range(i + 1, len(route)):
                    g = [k for k in exp[j] if s[k] and not cw.is_red(s[k]) and k not in groups[-1]]
                    if g:
                        groups.append(sorted(set(groups[-1]) | set(g)))
                        if len(groups) > horizon:
                            break
                seen_o = set()
                for g in groups[:horizon]:
                    for o in clear_options(lv, s, g, fut[i + 1] - set(g), budget - u, alts, mem, deadline):
                        if o[2] not in seen_o:
                            seen_o.add(o[2])
                            opts.append(o)
            else:
                opts = [(0, [], s)]
            for cost, acts, s2 in opts:
                n = cw.click(lv, s2, x)
                if n is None or frozenset(j for j in range(lv.n) if cw.is_red(n[j])) != exp[i]:
                    continue
                nxt.append((u + cost, n, plan + acts + [('c', x)]))
        scored = []
        for u, n, plan in nxt:
            # near-duplicates (same bamboo spent, same reds, same concrete blocks) keep only one
            sig = (u, frozenset(j for j in range(lv.n) if n[j] & 1))
            if sig in seen:
                continue
            seen.add(sig)
            scored.append((u + remaining_estimate(lv, n, fut[i + 1], cache), u, n, plan))
        scored.sort(key=lambda e: (e[0], e[1]))
        if DEBUG and a == 'c' and lv.names[x] in DEBUG:
            log('  DEBUG at %s: %d candidates' % (lv.names[x], len(scored)))
            for sc, u2, n2, pl in scored[:12]:
                log('     score %d  bamboo %d  last clear: %s' % (sc, u2, ' '.join(('b:' if t == 'b' else '') + lv.names[c] for t, c in pl[-8:])))
        entries = [e for e in scored if e[1] <= budget][:beam]
        if not entries:
            log('    stuck at red move %d/%d (%s): no way to clear it within budget' % (i + 1, len(route), lv.names[x]))
            play_route.last_best = prev
            return None
        prev = entries
        if a == 'c' and (i % 4 == 0 or i == len(route) - 1):
            log('    red move %d/%d  best: bamboo %d, estimated total %d' % (
                i + 1, len(route), entries[0][1], entries[0][0]))
    for score, u, s, plan in entries:
        if cw.won(lv, s):
            return plan
    return None


def solve(lv, st, used, budget, n_routes=6, alts=3, minutes=10, mem=900, log=print, beam=6):
    deadline = time.time() + minutes * 60
    log('finding blocks that can never move...')
    t = time.time()
    DEAD.clear()
    DEAD.update(dead_blocks(lv, st, log=log))
    log('  %d permanent walls (%.0fs): %s' % (len(DEAD), time.time() - t,
                                              ', '.join(sorted(lv.names[k] for k in DEAD))))
    log('pricing blockers...')
    t = time.time()
    costs = blocker_costs(lv, st, log=log)
    hard = sorted(lv.names[k] for k, v in costs.items() if v >= 99 and k not in DEAD)
    log('  %d blockers priced in %.0fs; %d still unpriced: %s' % (
        len(costs), time.time() - t, len(hard), ', '.join(hard[:12]) + (' ...' if len(hard) > 12 else '')))
    log('searching red routes...')
    routes, n = relay_routes(lv, st, costs, budget - used, n_routes, log=log)
    log('  %d relay route(s) found (%d positions)' % (len(routes), n))
    for k, (c, acts, cells) in enumerate(routes, 1):
        log('  route %d: est. %d bamboo, %d red moves, passes %d blocked cells: %s' % (
            k, c, len(acts), len(cells), ', '.join(sorted(lv.names[x] for x in cells))))
    for k, (c, acts, cells) in enumerate(routes, 1):
        log('playing route %d...' % k)
        try:
            plan = play_route(lv, st, used, acts, budget, alts, mem, deadline, log, beam)
        except OutOfTime:
            log('  out of time')
            return None
        if plan:
            return plan
        log('  route %d cannot be cleared within budget' % k)
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('level')
    ap.add_argument('--prefix')
    ap.add_argument('--budget', type=int)
    ap.add_argument('--routes', type=int, default=6)
    ap.add_argument('--alts', type=int, default=3)
    ap.add_argument('--beam', type=int, default=6)
    ap.add_argument('--minutes', type=float, default=10)
    ap.add_argument('--mem', type=int, default=900)
    ap.add_argument('--hard', type=int, default=12, help='price for blockers not clearable on their own')
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    lv = cw.Level(a.level)
    global HARD
    HARD = a.hard
    prefix = cw.load_plan(lv, a.prefix)
    S, used, err = cw.replay(lv, lv.init, [p for p in prefix if p[0] != '='])
    if err:
        raise SystemExit('prefix fails: ' + err)
    budget = a.budget or lv.bamboo
    plan = solve(lv, S[-1], used, budget, a.routes, a.alts, a.minutes, a.mem, beam=a.beam)
    if not plan:
        print('NO PLAN FOUND')
        return 1
    full = [p for p in prefix if p[0] != '='] + plan
    S2, u, e = cw.replay(lv, lv.init, full)
    print('PLAN: %d actions, bamboo %d / %d, wins: %s' % (len(full), u, budget, cw.won(lv, S2[-1])))
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(cw.format_plan(lv, full))
        print('written', a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
