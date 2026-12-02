"""Red-driven solver: keep moving the red; when blocked, unblock - recursively - and re-plan.

No protection rules and nothing off-limits.  After every unblock the board is treated as new:
the red route is re-planned from scratch.  The only hard limit is the bamboo budget.

  1. Find red relay routes from the current board (branch if there are several).
  2. Play the route's red moves until one is blocked.
  3. Unblock the first blocked cell: find routes for that block's own colour that empty the
     cell; walk one until it is blocked by another block; unblock that one the same way
     (any depth); re-plan the colour route on the new board; repeat until the cell is empty.
  4. Dead end anywhere -> back up and try the next colour route / red route.

Usage: .venv/Scripts/python driver.py LEVEL [--prefix PLAN] [--budget N] [--minutes M]
                                      [--routes 2] [--options 3] [--depth 6] [--out FILE]
"""
import argparse
import sys
import time

import numpy as np

import cw
import engine as E
import planner as PL

print = __import__('functools').partial(print, flush=True)


class OutOfTime(Exception):
    pass


AVOID = 40   # price for entering a cell another plan still needs (strongly discouraged, not forbidden)
SWITCH = 3   # search-order penalty for starting a new relay instead of continuing the current one


def relay_search(lv, board, goal, price, k, max_states, deadline, target=None):
    """Relay search on a one-colour board: only the chain that just moved, or a block lining up
    with it, may act next.  Entering a cell in `price` costs its price (None = never).  Returns up
    to k action lists reaching goal(state), cheapest first, distinct by the obstacles they pass."""
    import heapq
    import itertools
    nb = lv.nb
    start = (board, frozenset(i for i in range(lv.n) if board[i]))
    cnt = itertools.count()
    tc = lv.coord[target] if target is not None else None

    def dist(active):
        # how far the moving chain is from the target cell (guides the search toward it)
        if tc is None or not active:
            return 0
        return min(abs(lv.coord[a][0] - tc[0]) + abs(lv.coord[a][1] - tc[1]) + abs(lv.coord[a][2] - tc[2])
                   for a in active)

    pq = [(dist(start[1]), next(cnt), 0, start, frozenset())]
    parent = {start: (0, None, None)}
    out, seen_sets, expanded = [], set(), 0
    while pq:
        _, _, cost, key, cleared = heapq.heappop(pq)
        if parent[key][0] < cost:
            continue
        s, active = key
        if goal(s):
            if cleared not in seen_sets:
                seen_sets.add(cleared)
                acts, kk = [], key
                while parent[kk][1] is not None:
                    acts.append(parent[kk][2])
                    kk = parent[kk][1]
                out.append(acts[::-1])
                if len(out) >= k:
                    break
            continue
        expanded += 1
        if expanded > max_states or (expanded % 500 == 0 and time.time() > deadline):
            relay_search.last = ('cap', expanded)
            return out
        for x in range(lv.n):
            v = s[x]
            if not v:
                continue
            if v & 1:
                chains = [(p, d) for p, d in cw.chains_at(lv, s, x) if nb[x][d] >= 0 and s[nb[x][d]] == 0]
                if not chains:
                    continue
                # any chain may move; starting a new relay (a chain that did not just move) is
                # explored later than continuing the current one, but is never ruled out
                switch = 0 if any(active.intersection(p) for p, d in chains) else SWITCH
                n = cw.click(lv, s, x)
                if n is None:
                    continue
                entered = [i for i in range(lv.n) if s[i] == 0 and n[i] and i in price]
                if any(price[i] is None for i in entered):
                    continue
                add = sum(price[i] for i in entered if i not in cleared)
                moved = frozenset(i for i in range(lv.n) if n[i] and n[i] != s[i])
                succ = (cost + add, (n, moved), cleared | set(entered), ('c', x), switch)
            else:
                ok = x in active
                if not ok:
                    for d in range(6):
                        p = nb[x][d]
                        while p >= 0 and s[p]:
                            if p in active:
                                ok = True
                                break
                            if s[p] & 1:
                                break
                            p = nb[p][d]
                        if ok:
                            break
                switch = 0 if ok else SWITCH
                if not ok:
                    # a glass block that would start a NEW chain with a neighbour of its colour
                    ok = any(nb[x][d] >= 0 and s[nb[x][d]] for d in range(6))
                if not ok:
                    continue
                succ = (cost + 1, (cw.bamboo(s, x), active | {x}), cleared, ('b', x), switch)
            c2, k2, cl2, a, sw = succ
            old = parent.get(k2)
            if old is not None and old[0] <= c2:
                continue
            parent[k2] = (c2, key, a)
            heapq.heappush(pq, (c2 + dist(k2[1]) + sw, next(cnt), c2, k2, frozenset(cl2)))
    relay_search.last = ('exhausted', expanded)
    return out


class Driver:
    def __init__(self, lv, budget, routes=2, options=3, depth=6, minutes=30, mem=600, log=print):
        self.lv, self.budget = lv, budget
        self.k_routes, self.k_opts, self.max_depth = routes, options, depth
        self.deadline = time.time() + minutes * 60
        self.mem, self.log = mem, log
        self.seen = {}            # state -> least bamboo it was reached with (driver level)
        self.memo = {}            # (state, cell, budget) -> unblock options
        self.active = set()       # unblock calls on the stack (cycle guard)
        self.nodes = 0
        self.locked = None          # a fixed red route (list of actions), if given
        self.future = frozenset()
        self.best_depth = (0, 0)
        self.trail = []

    def tick(self):
        if time.time() > self.deadline:
            raise OutOfTime()

    # ------------------------------------------------------------------ red level
    def red_routes(self, s):
        costs = {k: 1 for k in range(self.lv.n) if s[k] and not cw.is_red(s[k])}
        routes, _ = PL.relay_routes(self.lv, s, costs, self.budget, k=self.k_routes,
                                    max_states=150_000, log=lambda *a: None, cap_price=1)
        return routes

    def walk(self, s, acts, exp, is_mine):
        """Plays acts on the real board until an action is blocked.  exp[i] = cells the moving
        colour should occupy after action i.  Returns (status, i, need, state, done_acts, spent)."""
        lv, spent, done = self.lv, 0, []
        for i, (a, x) in enumerate(acts):
            if a == 'b':
                v = s[x]
                if v and not v & 1:
                    s = cw.bamboo(s, x)
                    spent += 1
                    done.append(('b', x))
                continue
            need = [k for k in exp[i] if s[k] and not is_mine(s[k])]
            if need:
                return 'blocked', i, need, s, done, spent
            n = cw.click(lv, s, x)
            if n is None or frozenset(j for j in range(lv.n) if n[j] and is_mine(n[j])) != exp[i]:
                return 'off', i, [], s, done, spent       # board differs from the plan: re-plan
            s = n
            done.append(('c', x))
        return 'done', len(acts), [], s, done, spent

    def children(self, s, used, route):
        """Plays `route` (red actions) until blocked; returns the options to continue:
        [(bamboo_total, state, plan_added, route_left)] cheapest first, or 'won' plan."""
        lv = self.lv
        exp = PL.expected_reds(lv, s, route)
        if exp is None:
            return []
        status, i, need, s2, done, spent = self.walk(s, route, exp, cw.is_red)
        if used + spent > self.budget:
            return []
        if status == 'done' and cw.won(lv, s2):
            return [('won', done)]
        if status == 'off':
            return [(used + spent, s2, done, None)] if done else []
        if status != 'blocked':
            return []
        self.report(i, need, s2, done, used + spent)
        # cells the red still needs that are blocked: clearing plans that also empty them win ties
        self.future = frozenset(k for k in frozenset().union(*exp[i:]) if s2[k] and not cw.is_red(s2[k]))
        X = need[0]
        col = cw.color_of(s2[X])
        later = [k for k in self.future if k != X and s2[k] and cw.color_of(s2[k]) == col]
        groups = [X] + [(X, k) for k in later[:3]] + ([tuple([X] + later[:3])] if len(later) > 1 else [])
        if not hasattr(self, 'pricer'):
            import macro as M
            self.pricer = M.Pricer(lv, PL.DEAD)
        scored, seen = [], set()
        for g in groups:
            for c, a2, s3 in self.unblock(s2, g, self.budget - used - spent, 1):
                if s3 in seen:
                    continue
                seen.add(s3)
                # what this saves: later route blockers it already emptied, at their own price
                saved = sum(self.pricer.price(s2, k) for k in self.future if k != X and s2[k] and not s3[k])
                scored.append((c - saved, used + spent + c, s3, done + a2, route[i:]))
        scored.sort(key=lambda o: (o[0], o[1]))
        return [o[1:] for o in scored]

    def report(self, i, need, s2, done, used):
        lv = self.lv
        moves = sum(1 for a, _ in done if a == 'c')
        key = (len(self.trail), moves)
        if key > self.best_depth:
            self.best_depth = key
            self.log('  [stage %d] %d red moves, blocked by %s  (bamboo %d)' % (
                len(self.trail), moves,
                ', '.join('%s %s' % (cw.COLORS[cw.color_of(s2[k])], lv.names[k]) for k in need[:3]), used))

    def drive(self, s, used, plan, disc, route=None):
        """Limited-discrepancy search: the cheapest option at every step is free, any other option
        uses one of `disc` deviations.  Returns a full plan or None."""
        self.tick()
        lv = self.lv
        if cw.won(lv, s):
            return plan
        prev = self.seen.get(s)
        if prev is not None and prev[0] <= used and prev[1] >= disc:
            return None
        self.seen[s] = (used, disc)
        self.nodes += 1
        self.trail.append(s)
        try:
            # keep following the current route while it still fits the board; re-plan otherwise
            sources = []
            if route:
                sources.append(route)
            fresh = None
            rank = 0
            if self.locked and not sources:
                sources.append(self.locked_left(s))
            for src_i in range(1 + (0 if self.locked else self.k_routes)):
                if src_i < len(sources):
                    acts = sources[src_i]
                else:
                    if fresh is None:
                        fresh = [r[1] for r in self.red_routes(s)]
                    j = src_i - len(sources)
                    if j >= len(fresh):
                        break
                    acts = fresh[j]
                for opt in self.children(s, used, acts):
                    if opt[0] == 'won':
                        return plan + opt[1]
                    cost = 0 if rank == 0 else 1
                    rank += 1
                    if disc - cost < 0:
                        continue
                    total, s3, added, left = opt
                    r = self.drive(s3, total, plan + added, disc - cost, left)
                    if r:
                        return r
            return None
        finally:
            self.trail.pop()

    def locked_left(self, s):
        """The rest of the locked route from board s: the longest suffix of the route whose
        red moves still fit the board."""
        for k in range(len(self.locked)):
            if PL.expected_reds(self.lv, s, self.locked[k:]) is not None:
                return self.locked[k:]
        return []

    # ------------------------------------------------------------------ unblocking
    def color_routes(self, s, X, avoid=frozenset()):
        """Macro plans of X's own colour that empty cell X (see macro.py): direct, and the
        two-step version for a block with no same-colour neighbour.  Other colours are priced
        by what clearing them would take.  Returns [(actions, expected own-colour cells)]."""
        import macro as M
        lv = self.lv
        col = cw.color_of(s[X[0] if isinstance(X, tuple) else X])
        if not hasattr(self, 'pricer'):
            self.pricer = M.Pricer(lv, PL.DEAD)
        extra = {c: AVOID for c in avoid}
        # several genuinely different plans: after each one, the other-colour cells it went
        # through (and the first cells it used) are discouraged, and we plan again
        plans, seen = [], set()
        for _ in range(self.k_opts * 2):
            got = M.empty_plans(lv, s, X, PL.DEAD, self.pricer, max_cost=min(40, self.budget),
                                max_nodes=60_000, deadline=self.deadline, extra=dict(extra),
                                bonus=self.future)
            new_any = False
            for cost, acts, entered in got:
                key = (frozenset(entered), tuple(acts[:4]))
                if key in seen:
                    continue
                seen.add(key)
                plans.append((cost, acts, entered))
                new_any = True
                for c in entered:
                    extra[c] = extra.get(c, 0) + 3
                for a, x in acts[:2]:
                    extra[x] = extra.get(x, 0) + 3
            if not new_any or len(plans) >= self.k_opts:
                break
        out = []
        for cost, acts, entered in plans[:self.k_opts]:
            b = M.one_colour(lv, s, col, PL.DEAD)
            exp = []
            for a, x in acts:
                b = cw.bamboo(b, x) if a == 'b' else cw.click(lv, b, x)
                if b is None:
                    break
                exp.append(frozenset(i for i in range(lv.n) if b[i] and b[i] != M.WALL and cw.color_of(b[i]) == col))
            if b is not None:
                out.append((acts, exp))
        return out

    def unblock(self, s, X, budget, depth, avoid=frozenset()):
        """Ways to empty cell X - or every cell of a tuple X of same-colour cells - of anything,
        reds included: list of (bamboo, actions, state), cheapest first."""
        self.tick()
        lv = self.lv
        group = tuple(X) if isinstance(X, tuple) else (X,)
        group = tuple(c for c in group if s[c])
        if not group:
            return [(0, [], s)]
        X = group if len(group) > 1 else group[0]
        if any(c in PL.DEAD for c in group):
            return []
        if depth > self.max_depth or budget < 0:
            return []
        key = (s, X, avoid)
        if key in self.memo and self.memo[key][0] >= budget:
            return self.memo[key][1]
        if key in self.active:
            return []
        self.active.add(key)
        col = cw.color_of(s[group[0]])
        mine = lambda v: v and cw.color_of(v) == col
        done_ok = lambda b: all(not b[c] for c in group)
        results, seen_states = [], set()
        try:
            for acts, exp in self.color_routes(s, X, avoid):
                status, i, need, s2, done, spent = self.walk(s, acts, exp, mine)
                if spent > budget:
                    continue
                if done_ok(s2):
                    if s2 not in seen_states:
                        seen_states.add(s2)
                        results.append((spent, done, s2))
                    continue
                if status == 'off' and done:
                    # the board moved under the plan: re-plan this colour from the new board
                    for c, a2, s3 in self.unblock(s2, X, budget - spent, depth, avoid):
                        if s3 not in seen_states:
                            seen_states.add(s3)
                            results.append((spent + c, done + a2, s3))
                    continue
                if status != 'blocked':
                    continue
                # unblock the blocker, steering it away from the cell we are clearing and from
                # the rest of this plan's path (a player moves it "somewhere out of the way")
                child_avoid = frozenset(group) | frozenset().union(*exp[i:]) | avoid
                for c, a2, s3 in self.unblock(s2, need[0], budget - spent, depth + 1, child_avoid):
                    # blocker gone: treat the board as new and re-plan X from scratch
                    for c2, a3, s4 in self.unblock(s3, X, budget - spent - c, depth, avoid):
                        if s4 not in seen_states:
                            seen_states.add(s4)
                            results.append((spent + c + c2, done + a2 + a3, s4))
                    if len(results) >= self.k_opts:
                        break
                if len(results) >= self.k_opts:
                    break
        finally:
            self.active.discard(key)
        results.sort(key=lambda r: r[0])
        results = results[:self.k_opts]
        results = self.with_free_slides(results, group)
        self.memo[key] = (budget, results)
        return results

    def with_free_slides(self, results, X):
        """Each result plus the same chain slid 1-2 cells further (free clicks).  Costs nothing,
        but where a chain ends up can make later blockers much cheaper."""
        lv = self.lv
        out, seen = list(results), {r[2] for r in results}
        for cost, acts, s in results:
            if not acts or acts[-1][0] != 'c':
                continue
            cur, a2 = s, list(acts)
            for _ in range(2):
                last = a2[-1][1]
                prev_state = cur
                moved = None
                # the clicked block has moved one cell; find it next to the old position
                for d in range(6):
                    y = lv.nb[last][d]
                    if y >= 0 and cur[y] and cur[y] & 1:
                        n = cw.click(lv, cur, y)
                        if n is not None and all(not n[c] for c in X):
                            moved = (y, n)
                            break
                if not moved:
                    break
                y, cur = moved
                a2 = a2 + [('c', y)]
                if cur not in seen:
                    seen.add(cur)
                    out.append((cost, a2, cur))
        return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('level')
    ap.add_argument('--prefix')
    ap.add_argument('--budget', type=int)
    ap.add_argument('--minutes', type=float, default=30)
    ap.add_argument('--routes', type=int, default=2)
    ap.add_argument('--options', type=int, default=3)
    ap.add_argument('--depth', type=int, default=6)
    ap.add_argument('--mem', type=int, default=600)
    ap.add_argument('--max-disc', type=int, default=6)
    ap.add_argument('--route', help='plan file with a fixed red route (red actions only)')
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    lv = cw.Level(a.level)
    prefix = [p for p in cw.load_plan(lv, a.prefix) if p[0] != '=']
    S, used, err = cw.replay(lv, lv.init, prefix)
    if err:
        raise SystemExit('prefix fails: ' + err)
    st = S[-1]
    budget = a.budget or lv.bamboo
    print('finding blocks that can never move...')
    PL.DEAD.clear()
    PL.DEAD.update(PL.dead_blocks(lv, st, log=print))
    print('  %d permanent walls' % len(PL.DEAD))
    d = Driver(lv, budget, a.routes, a.options, a.depth, a.minutes, a.mem)
    if a.route:
        d.locked = [p for p in cw.load_plan(lv, a.route) if p[0] != '=']
        print('red route locked: %d red actions' % len(d.locked))
    t = time.time()
    plan = None
    try:
        for disc in range(0, a.max_disc + 1):
            d.seen = {}
            print('pass with %d deviation(s) from the cheapest choices...' % disc)
            plan = d.drive(st, used, [], disc)
            if plan:
                break
    except OutOfTime:
        print('out of time')
    print('explored %d red-level positions in %.0fs' % (d.nodes, time.time() - t))
    if not plan:
        print('NO PLAN FOUND')
        return 1
    full = prefix + plan
    S2, u, e = cw.replay(lv, lv.init, full)
    print('PLAN: %d actions, bamboo %d / %d, wins: %s, error: %s' % (len(full), u, budget, cw.won(lv, S2[-1]), e))
    if a.out and cw.won(lv, S2[-1]) and not e:
        open(a.out, 'w', encoding='utf-8').write(cw.format_plan(lv, full))
        print('written', a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
