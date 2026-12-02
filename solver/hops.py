"""Hop planner: moves blocks of one colour the way a player does.

A HOP: take the current carrier chain, slide it along its line as far as needed (0..n cells),
then join a same-colour block that sits right beside one of its ends (bamboo it if it is glass).
The two blocks form the new carrier, along the new direction.  Each hop is computed exactly on
the real board, and the result is a saved position; the next hop starts fresh from there.

A TRIP is a short sequence of hops with a strict goal (e.g. "a purple ends up in cell T").
Searching over hops instead of single clicks turns a 30-click relay into ~8 steps.
"""
import heapq
import itertools
import time

import cw

W_DIST = 1.0   # how strongly a trip is steered toward its target cell (search order only)


def carriers(lv, s, col):
    """Existing chains of colour `col`: list of (cells, axis_dir) where cells run from one end
    to the other along direction axis_dir (an even direction index: +x, +y or +z)."""
    out, seen = [], set()
    for x in range(lv.n):
        v = s[x]
        if not v or not v & 1 or cw.color_of(v) != col:
            continue
        for path, d in cw.chains_at(lv, s, x):
            key = frozenset(path)
            if key in seen:
                continue
            seen.add(key)
            axis = d & ~1
            cells = sorted(path, key=lambda c: lv.coord[c][axis // 2] * (1 if axis in (0, 2, 4) else -1))
            out.append((tuple(cells), axis))
    return out


def slide(lv, s, cells, axis, sign):
    """Slide a carrier repeatedly toward one end.  Yields (steps, state, cells, clicks) for every
    position reached (including the start), stopping when the next click is blocked."""
    d = axis if sign > 0 else axis | 1
    lead = cells[-1] if sign > 0 else cells[0]
    clicks = []
    cur, cells = s, list(cells)
    slide.touched = set()        # every cell that became occupied at any step (any chain)
    yield 0, cur, tuple(cells), []
    steps = 0
    while True:
        n = cw.click(lv, cur, lead)
        if n is None:
            return
        slide.touched |= {t for t in cw.click.written if not cur[t]}
        # the part of the carrier that actually moved (with R R R only the front two move)
        moved = [c for c in cw.click.written if n[c] != cur[c] and n[c] and cw.color_of(n[c]) == cw.color_of(cur[lead])]
        new_lead = lv.nb[lead][d]
        if new_lead < 0 or new_lead not in moved:
            return
        run = [new_lead]
        back = d ^ 1
        p = lv.nb[new_lead][back]
        while p >= 0 and n[p] and cw.color_of(n[p]) == cw.color_of(n[new_lead]) and (p in moved or p in cells):
            run.append(p)
            p = lv.nb[p][back]
        cells = sorted(run, key=lambda c: lv.coord[c][axis // 2])
        clicks = clicks + [('c', lead)]
        lead = new_lead
        cur = n
        steps += 1
        yield steps, cur, tuple(cells), clicks


def hops_from(lv, s, cells, axis, col):
    """All hops from a carrier: slide it (either way, any distance), then join a same-colour
    block beside an end, perpendicular to the carrier, or straight ahead of its lead end.
    Yields (bamboo_cost, actions, state, new_cells, new_axis)."""
    for sign in (1, -1):
        passed = set()
        for steps, st, cl, clicks in slide(lv, s, cells, axis, sign):
            passed |= set(cl) | slide.touched
            hops_from.passed = frozenset(passed)   # cells the slide went through, for pricing
            if sign < 0 and steps == 0:
                continue                    # the unmoved position was already offered
            ends = (cl[0], cl[-1])
            for q in ends:
                if not st[q] & 1:
                    continue
                for d in range(6):
                    r = lv.nb[q][d]
                    if r < 0 or r in cl or not st[r] or cw.color_of(st[r]) != col:
                        continue
                    if (d & ~1) == axis:
                        # straight ahead: only beyond the end it points at
                        if (q == cl[-1]) != (d == axis):
                            continue
                    acts = list(clicks)
                    cost = 0
                    n = st
                    if not n[r] & 1:
                        n = cw.bamboo(n, r)
                        acts.append(('b', r))
                        cost = 1
                    new_axis = d & ~1
                    if new_axis == axis:
                        new_cells = tuple(cl) + (r,) if d == axis else (r,) + tuple(cl)
                    else:
                        new_cells = tuple(sorted((q, r), key=lambda c: lv.coord[c][new_axis // 2]))
                    yield cost, acts, n, new_cells, new_axis


def starts(lv, s, col):
    """Ways to get a first carrier: existing chains (free) or two touching blocks of the colour
    made concrete (1-2 bamboo)."""
    for cells, axis in carriers(lv, s, col):
        yield 0, [], s, cells, axis
    for x in range(lv.n):
        v = s[x]
        if not v or cw.color_of(v) != col:
            continue
        for d in (0, 2, 4):
            y = lv.nb[x][d]
            if y < 0 or not s[y] or cw.color_of(s[y]) != col:
                continue
            if s[x] & 1 and s[y] & 1:
                continue                    # already an existing chain
            n, acts, cost = s, [], 0
            for c in (x, y):
                if not n[c] & 1:
                    n = cw.bamboo(n, c)
                    acts.append(('b', c))
                    cost += 1
            yield cost, acts, n, (x, y), d


def trip(lv, s, col, goal, max_cost=20, max_nodes=20_000, deadline=None, target=None):
    """Cheapest hop sequence (bamboo) from board s to a board where goal(board) holds.
    Each possible first carrier (an existing chain, or two touching blocks made concrete) is
    searched on its own - like a player picking a pair and following it - and the cheapest
    successful trip wins.  Returns (cost, actions, state) or None."""
    best = None
    for start in sorted(starts(lv, s, col), key=lambda st: st[0]):
        if best is not None and start[0] >= best[0]:
            continue
        r = trip_from(lv, start, col, goal, (best[0] - 1) if best else max_cost, max_nodes, deadline, target)
        if r and (best is None or r[0] < best[0]):
            best = r
        if deadline and time.time() > deadline:
            break
    return best


def trip_from(lv, start, col, goal, max_cost, max_nodes, deadline, target):
    cnt = itertools.count()
    tc = lv.coord[target] if target is not None else None

    def h(cells):
        if tc is None:
            return 0
        return min(abs(lv.coord[c][0] - tc[0]) + abs(lv.coord[c][1] - tc[1]) + abs(lv.coord[c][2] - tc[2])
                   for c in cells) * W_DIST

    cost, acts, st, cells, axis = start
    if cost > max_cost:
        return None
    pq = [(cost + h(cells), next(cnt), cost, st, cells, axis, acts)]
    best, nodes = {}, 0
    while pq:
        _, _, cost, st, cells, axis, acts = heapq.heappop(pq)
        key = (st, cells)
        if best.get(key, 1e9) <= cost:
            continue
        best[key] = cost
        nodes += 1
        if nodes > max_nodes or (deadline and nodes % 200 == 0 and time.time() > deadline):
            return None
        for sign in (1, -1):
            for steps, st2, cl2, clicks in slide(lv, st, cells, axis, sign):
                if goal(st2):
                    return cost, acts + clicks, st2
        for c2, a2, st2, cells2, axis2 in hops_from(lv, st, cells, axis, col):
            if cost + c2 <= max_cost:
                heapq.heappush(pq, (cost + c2 + h(cells2), next(cnt), cost + c2, st2, cells2, axis2, acts + a2))
    return None
