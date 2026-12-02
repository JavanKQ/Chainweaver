"""Macro planner: plans one colour's moves in player-sized steps, with every kind of move.

From a position, the next step can be:
  1. SLIDE the current chain any distance along its line;
  2. JOIN a same-colour block beside one of its ends (bamboo it if glass) -> new chain;
  3. CORNER CLICK: click a block where two chains meet, moving both at once;
  4. PICK UP another chain: an existing concrete one (free - reuses earlier work), or a new one
     made by bamboo-ing a block next to a matching block (this includes the blocker itself).
Goals are plain conditions on the board (e.g. "cell X is empty") - no assumed shapes.

Planning happens on a one-colour board: other colours are left out, and each cell of theirs
that the plan moves into is charged `price` (they will have to be unblocked when the plan is
played for real).  Permanent walls stay as walls.
"""
import heapq
import itertools
import time

import cw
import hops as H

WALL = cw.enc(len(cw.COLORS) + 1, True)   # filler for cells that can never be entered (not a real colour)
SWITCH = 2                              # search-order penalty for picking up a different chain
RED_PRICE = 15                          # entering a red's cell: reds only move by relay, so expensive
W_DIST = 1.0                            # how strongly the search is steered toward the target


def one_colour(lv, s, col, dead):
    b = bytearray(len(s))
    for i, v in enumerate(s):
        if v and cw.color_of(v) == col:
            b[i] = v
        elif i in dead:
            b[i] = WALL
    return bytes(b)


def pickups(lv, b, col):
    """Chains that could be the next carrier: (bamboo cost, actions, board, cells, axis)."""
    for cells, axis in H.carriers(lv, b, col):
        yield 0, [], b, cells, axis
    for x in range(lv.n):
        v = b[x]
        if not v or v == WALL or cw.color_of(v) != col or v & 1:
            continue
        # x is glass: make it concrete if that creates a chain (with concrete through glass,
        # or as a pair with a touching glass block)
        nb2 = cw.bamboo(b, x)
        made = False
        for path, d in cw.chains_at(lv, nb2, x):
            made = True
            cells = tuple(sorted(path, key=lambda c: lv.coord[c][(d & ~1) // 2]))
            yield 1, [('b', x)], nb2, cells, d & ~1
        if not made:
            # two glass ends on one line, with only same-colour glass between (or touching)
            for d in (0, 2, 4):
                y = lv.nb[x][d]
                mids = []
                while y >= 0 and b[y] and b[y] != WALL and cw.color_of(b[y]) == col and not b[y] & 1:
                    cells = tuple([x] + mids + [y])
                    yield 2, [('b', x), ('b', y)], cw.bamboo(nb2, y), cells, d
                    mids.append(y)
                    y = lv.nb[y][d]


BONUS = 0.6   # how much emptying a cell the red still needs is worth (in bamboo) when choosing
AFTER_FOUND = 4_000   # once a plan is found, look this many positions further for a cheaper one


USE_COMPILED = True   # macro_nb (Numba) for the standard goals; the Python _plan stays as reference


def plan(lv, s, col, goal, target=None, dead=frozenset(), price=1, extra=None, max_cost=24,
         max_nodes=40_000, deadline=None, price_of=None, bonus=frozenset(), spec=None):
    """Raises the cost limit in steps (6, 12, 24, ...): with a low limit the expensive branches
    are cut off at once, so cheap plans are found fast; higher limits are only tried if needed.
    spec = ('empty', cells) or ('touch', X) lets the compiled search handle the goal."""
    prices = None
    if USE_COMPILED and spec is not None:
        import numpy as np
        extra_ = extra or {}
        prices = np.zeros(lv.n, np.int32)
        for i, v in enumerate(s):
            if v and cw.color_of(v) != col and i not in dead:
                p_ = RED_PRICE if cw.is_red(v) else (price_of(i) if price_of else price)
                prices[i] = int(round(p_ + extra_.get(i, 0)))
            elif i in extra_ and not v:
                # an EMPTY cell someone else still needs (e.g. the red's path): entering it is charged too
                prices[i] = int(round(extra_[i]))
    limit = 6
    while True:
        lim = min(limit, max_cost)
        if prices is not None:
            import macro_nb
            kind = 0 if spec[0] == 'empty' else 1
            need = spec[1] if kind == 0 else []
            tgt = target if kind == 0 else spec[1]
            bon = [c for c in bonus if s[c] and cw.color_of(s[c]) == col]
            res = macro_nb.plan_nb(lv, s, col, kind, need, tgt, dead, prices, lim, max_nodes, bon, BONUS,
                                   SWITCH, W_DIST, WALL)
            r = None
            if res:
                cost, acts = res
                r = (cost, acts, _entered_cells(lv, s, col, dead, acts))
        else:
            r = _plan(lv, s, col, goal, target, dead, price, extra, lim, max_nodes, deadline, price_of, bonus)
        if r or lim >= max_cost or (deadline and time.time() > deadline):
            return r
        limit *= 2


def _entered_cells(lv, s, col, dead, acts):
    """Other-colour cells a plan moves into (replayed on the one-colour board)."""
    b = one_colour(lv, s, col, dead)
    out = set()
    for a, x in acts:
        n = cw.bamboo(b, x) if a == 'b' else cw.click(lv, b, x)
        if n is None:
            break
        out |= {i for i in range(lv.n) if n[i] and not b[i] and s[i] and cw.color_of(s[i]) != col}
        b = n
    return frozenset(out)


def _plan(lv, s, col, goal, target, dead, price, extra, max_cost, max_nodes, deadline, price_of, bonus):
    """Cheapest macro plan (bamboo + price per other-colour cell entered).
    Returns (cost, actions, entered_cells) or None.  `extra` adds per-cell penalties."""
    extra = extra or {}
    others = {i for i, v in enumerate(s) if v and cw.color_of(v) != col and i not in dead}
    b0 = one_colour(lv, s, col, dead)
    tc = lv.coord[target] if target is not None else None
    cnt = itertools.count()

    def h(cells):
        if tc is None or not cells:
            return 0
        return W_DIST * min(abs(lv.coord[c][0] - tc[0]) + abs(lv.coord[c][1] - tc[1]) +
                            abs(lv.coord[c][2] - tc[2]) for c in cells)

    def entered(before, after, cleared, passed=None, written=None):
        # only cells a move wrote to can have become occupied: no full-board scans
        cells_now = set(passed) if passed is not None else set()
        if written is not None:
            cells_now |= {i for i in written if after[i] and not before[i]}
        elif passed is None:
            cells_now = {i for i in range(lv.n) if after[i] and not before[i]}
        new = [i for i in cells_now if not before[i] and i in others and i not in cleared]
        return new, sum((RED_PRICE if cw.is_red(s[i]) else (price_of(i) if price_of else price))
                        + extra.get(i, 0) for i in new)

    bonus = frozenset(c for c in bonus if s[c] and cw.color_of(s[c]) == col)

    def gain(b):
        return BONUS * sum(1 for c in bonus if not b[c])

    if goal(b0):
        return 0, [], frozenset()
    # ordered by cost first (so the first plan found at a cost is the cheapest), then by
    # search-order hints (switch penalties, distance to target) to break ties
    pq = [(0, next(cnt), 0, 0, b0, None, 0, (), frozenset())]
    best, nodes = {}, 0
    found = None                       # cheapest plan seen so far: keep looking for cheaper
    found_at = 0
    while pq:
        _, _, cost, pen, b, cells, axis, acts, cleared = heapq.heappop(pq)
        if found and cost - BONUS * len(bonus) >= found[3]:
            continue
        key = (b, cells)
        if best.get(key, 1e9) <= cost:
            continue
        best[key] = cost
        nodes += 1
        if nodes > max_nodes or (deadline and nodes % 200 == 0 and time.time() > deadline):
            return found[:3] if found else None
        succ = []
        if cells is None:
            for c, a, b2, cl2, ax2 in pickups(lv, b, col):
                succ.append((c, SWITCH if acts else 0, a, b2, cl2, ax2, frozenset()))
        else:
            # 1. slides (every cell passed through counts, not just where the chain stops)
            for sign in (1, -1):
                passed = set()
                for steps, b2, cl2, clicks in H.slide(lv, b, cells, axis, sign):
                    passed |= set(cl2) | H.slide.touched
                    if steps:
                        succ.append((0, 0, clicks, b2, cl2, axis, frozenset(passed)))
            # 2. joins
            for c, a, b2, cl2, ax2 in H.hops_from(lv, b, cells, axis, col):
                succ.append((c, 0, a, b2, cl2, ax2, H.hops_from.passed | set(cl2)))
            # 3. corner clicks at the carrier's ends
            for q in (cells[0], cells[-1]):
                if not b[q] & 1:
                    continue
                ch = [(p, d) for p, d in cw.chains_at(lv, b, q) if lv.nb[q][d] >= 0 and b[lv.nb[q][d]] == 0]
                if len(ch) > 1:
                    b2 = cw.click(lv, b, q)
                    if b2 is not None:
                        succ.append((0, 0, [('c', q)], b2, None, 0, frozenset(cw.click.written)))
            # 4. put this chain down and pick up another
            succ.append((0, SWITCH, [], b, None, 0, frozenset()))
        for item in succ:
            c, p2, a, b2, cl2, ax2 = item[:6]
            new, add = entered(b, b2, cleared, item[6] if len(item) > 6 else None)
            total = cost + c + add
            if total > max_cost:
                continue
            nacts = acts + tuple(a)
            ncl = cleared | set(new)
            if goal(b2):
                score = total - gain(b2)
                if found is None or score < found[3]:
                    if found is None:
                        found_at = nodes
                    found = (total, list(nacts), ncl, score)
                continue
            if found and total - BONUS * len(bonus) >= found[3]:
                continue
            heapq.heappush(pq, (total + pen + p2 + h(cl2 if cl2 else ()), next(cnt), total, pen + p2,
                                b2, cl2, ax2, nacts, ncl))
    return found[:3] if found else None


def touching(lv, X, col):
    """Goal: a block of colour `col` sits right next to cell X (needed before X can ever move)."""
    def g(b):
        for d in range(6):
            y = lv.nb[X][d]
            if y >= 0 and b[y] and b[y] != WALL and cw.color_of(b[y]) == col:
                return True
        return False
    return g


class Pricer:
    """What it would take to clear each other-colour block (its own colour's macro plan, no
    recursion), computed once per board and cached.  Used as the price of entering its cell."""

    def __init__(self, lv, dead, cap=8_000, unknown=20):
        self.lv, self.dead, self.cap, self.unknown = lv, dead, cap, unknown
        self.cache = {}

    def price(self, s, i):
        key = (s, i)
        if key not in self.cache:
            col = cw.color_of(s[i])
            r = plan(self.lv, s, col, lambda b: b[i] == 0, target=i, dead=self.dead, price=3,
                     max_cost=20, max_nodes=self.cap, spec=('empty', [i]))
            self.cache[key] = max(1, r[0]) if r else self.unknown
        return self.cache[key]


def empty_plans(lv, s, X, dead, pricer, max_cost=30, max_nodes=40_000, deadline=None, extra=None,
                bonus=frozenset()):
    """X may be one cell or a tuple of same-colour cells that must all end up empty."""
    cells = tuple(X) if isinstance(X, (tuple, list)) else (X,)
    X = cells[0]
    all_empty = lambda b: all(b[c] == 0 for c in cells)
    """Plans that empty cell X: direct, and (for a block with no same-colour neighbour) the
    two-step version - first get a matching block beside it, then move it out.
    Returns [(cost, actions, entered_cells)] cheapest first."""
    col = cw.color_of(s[X])
    pf = lambda i: pricer.price(s, i)
    out = []
    r = plan(lv, s, col, all_empty, target=X, dead=dead, extra=extra, max_cost=max_cost,
             max_nodes=max_nodes, deadline=deadline, price_of=pf, bonus=bonus, spec=('empty', list(cells)))
    if r:
        out.append(r)
    if not touching(lv, X, col)(s):
        a = plan(lv, s, col, touching(lv, X, col), target=X, dead=dead, extra=extra, max_cost=max_cost,
                 max_nodes=max_nodes, deadline=deadline, price_of=pf, spec=('touch', X))
        if a:
            # step B is planned on the board step A leaves (ignoring blocks A still needs moved)
            b_board = s
            for act, x in a[1]:
                nxt = cw.bamboo(b_board, x) if act == 'b' else cw.click(lv, b_board, x)
                if nxt is None:
                    b_board = None
                    break
                b_board = nxt
            if b_board is not None:
                b = plan(lv, b_board, col, all_empty, target=X, dead=dead, extra=extra,
                         max_cost=max_cost - a[0], max_nodes=max_nodes, deadline=deadline,
                         price_of=lambda i: pricer.price(b_board, i), bonus=bonus, spec=('empty', list(cells)))
                if b:
                    out.append((a[0] + b[0], a[1] + b[1], a[2] | b[2]))
    out.sort(key=lambda r: r[0])
    return out
