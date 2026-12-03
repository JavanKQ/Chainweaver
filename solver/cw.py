#!/usr/bin/env python3
"""Chainweaver solver toolkit (stdlib only).

Rules implemented: see ../Instructions.md.  Every search here is bounded by
Limits (states / seconds / memory) and stops cleanly instead of exhausting RAM.

State = bytes, one byte per cell:  0 = empty, else (color+1)*2 + concrete.
"""
import argparse
import functools
import heapq
import itertools
import re
import sys
import time

print = functools.partial(print, flush=True)  # progress shows up live in logs

DIRS = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]  # opposite = d ^ 1
COLORS = ['bk', 'bn', 'bl', 'pk', 'l', 'r', 'p', 'o', 'y', 'g', 'w', 'a']   # a = aqua (append new colours at the end)
CIDX = {c: i for i, c in enumerate(COLORS)}
RED = CIDX['r']
TOKEN = re.compile(r'LAMP|SEA|WATER|\*(?:[Bb][KkNnLl]|[Pp][Kk]|[LlRrPpOoYyGgWwAa])|[Bb][KkNnLl]|[Pp][Kk]|[LlRrPpOoYyGgWwAa]|\.|#')
REDTAB = bytes(v if v in ((RED + 1) * 2, (RED + 1) * 2 + 1) else 0 for v in range(256))


def enc(color, conc):
    return (color + 1) * 2 + (1 if conc else 0)


WATER = 100          # water cell: blocks chains; powder that falls into it becomes concrete there
POWDER = 64          # concrete powder of colour c = POWDER + 2*c: an obstacle that falls (gravity)


def powder(color):
    return POWDER + 2 * color


def is_powder(v):
    return POWDER <= v < WATER


def color_of(v):
    return v // 2 - 1


def is_red(v):
    return v != 0 and color_of(v) == RED


# --------------------------------------------------------------------------- limits
class LimitHit(Exception):
    pass


def _mem_mb():
    try:
        import ctypes
        from ctypes import wintypes  # noqa: F401

        class PMC(ctypes.Structure):
            _fields_ = [('cb', ctypes.c_ulong), ('PageFaultCount', ctypes.c_ulong),
                        ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t),
                        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                        ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t)]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),
                                                 ctypes.byref(pmc), pmc.cb)
        return pmc.PagefileUsage / 1e6
    except Exception:
        try:
            import resource
            return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3
        except Exception:
            return 0.0


class Limits:
    """Per-search caps. tick() raises LimitHit when any cap is exceeded."""

    def __init__(self, max_states=300_000, max_seconds=120, max_mem_mb=1500):
        self.max_states, self.max_seconds, self.max_mem_mb = max_states, max_seconds, max_mem_mb
        self.t0 = time.time()
        self.n = 0

    def child(self, max_states=None, max_seconds=None):
        left = max(1, self.max_seconds - (time.time() - self.t0))
        return Limits(max_states or self.max_states, min(max_seconds or left, left), self.max_mem_mb)

    def tick(self, states):
        self.n += 1
        if states > self.max_states:
            raise LimitHit('state cap %d reached' % self.max_states)
        if self.n % 2000 == 0:
            if time.time() - self.t0 > self.max_seconds:
                raise LimitHit('time cap %ds reached' % self.max_seconds)
            if _mem_mb() > self.max_mem_mb:
                raise LimitHit('memory cap %dMB reached' % self.max_mem_mb)


# --------------------------------------------------------------------------- level
class Level:
    """Parses a level file.  Format:

        bamboo 49
        grid A flat shared=6        # flat plane of a bi-plane; row 6 is the intersection
        <rows>
        grid B vertical shared=7    # vertical plane; its row 7 line is just '*'
        <rows>
        grid R                      # a plain single 2D grid
        <rows>
        grid C cube                 # a full 3D puzzle, written as horizontal layers, top first
        layer                       # each layer seen from above: first row = far side
        <rows>
        layer
        <rows>

    Rows use the in-game notation (lowercase glass, Uppercase concrete, . empty,
    # wall, SEA sea lantern).  A row may start with 'N|' to give the column of its
    first cell (e.g. '-1|SEA.bk...').  Text after '//' is a comment.
    """

    def __init__(self, path):
        self.path = path
        self.bamboo = None
        self.grids = []
        cur = None
        for raw in open(path, encoding='utf-8'):
            s = raw.split('//')[0].strip()
            if not s:
                continue
            low = s.lower()
            if low.startswith('bamboo'):
                self.bamboo = int(s.split()[1])
                continue
            if low.startswith('grid'):
                parts = s.split()
                g = {'name': parts[1], 'kind': 'plain', 'shared': None, 'rows': []}
                for p in parts[2:]:
                    if p in ('flat', 'vertical', 'plain', 'cube'):
                        g['kind'] = p
                    elif p.startswith('shared='):
                        g['shared'] = int(p[7:])
                self.grids.append(g)
                cur = g
                continue
            if cur is None:
                raise ValueError('row before any "grid" line: %r' % s)
            if low == 'layer' or re.fullmatch(r'layer\s+-?\d+', low):
                if low == 'layer':
                    cur['layer'] = cur.get('layer', 0) + 1
                    cur['rows'].append(None)      # marks a new layer
                else:                             # 'layer 0': explicit number (e.g. a ceiling above layer 1)
                    cur['layer'] = int(low.split()[1])
                    cur['rows'].append(cur['layer'])
                continue
            cur['rows'].append(s)
        self._build()

    def _coord(self, g, r, c, layer=0):
        if g['kind'] == 'cube':
            return (c, -layer, r)                 # x = left->right, y = up, z = far->near
        if g['kind'] == 'flat':
            return (c, 0, r - g['shared'])
        if g['kind'] == 'vertical':
            return (c, g['shared'] - r, 0)
        return (c, -r, 0)

    def _build(self):
        self.coord, self.names, self.index, self.alias = [], [], {}, {}
        init, self.seas, self.warnings = [], [], []
        self.lamps = []
        order = sorted(self.grids, key=lambda g: g['kind'] != 'flat')  # flat first: owns shared names
        self.layout = {}   # grid name -> list of rows -> list of (col, coord or None, token)
        for g in order:
            rows = []
            widths = {}
            layer, r = 0, 0
            for line in g['rows']:
                if line is None or isinstance(line, int):   # 'layer' marker (cube grids)
                    layer = layer + 1 if line is None else line
                    r = 0
                    rows.append(('layer', layer))
                    continue
                r += 1
                start = 1
                if '|' in line:
                    a, line = line.split('|', 1)
                    start = int(a)
                if g['kind'] == 'vertical' and r == g['shared']:
                    rows.append(None)
                    continue
                toks = TOKEN.findall(line)
                if ''.join(toks) != line.replace(' ', ''):
                    raise ValueError('grid %s row %d has unknown symbols: %r' % (g['name'], r, line))
                if start == 1:
                    widths.setdefault(len(toks), []).append('L%dR%d' % (layer, r) if layer else r)
                row = []
                for k, t in enumerate(toks):
                    c = start + k
                    p = self._coord(g, r, c, layer)
                    if t == '#':
                        row.append((c, None, '#'))
                        continue
                    if t == 'SEA':
                        self.seas.append(p)
                        row.append((c, None, 'SEA'))
                        continue
                    if t == 'LAMP':
                        self.lamps.append(p)
                        row.append((c, None, 'LAMP'))
                        continue
                    nm = ('%sL%dR%dC%d' % (g['name'], layer, r, c)) if g['kind'] == 'cube'                         else '%s%dC%d' % (g['name'], r, c)
                    if g['kind'] == 'flat' and r == g['shared']:
                        nm += '*'
                    if p not in self.index:
                        self.index[p] = len(self.coord)
                        self.coord.append(p)
                        self.names.append(nm)
                        init.append(0 if t == '.' else WATER if t == 'WATER' else
                                    powder(CIDX[t[1:].lower()]) if t[0] == '*' else
                                    enc(CIDX[t.lower()], t[0].isupper()))
                    self.alias[nm.rstrip('*').upper()] = self.index[p]
                    row.append((c, p, t))
                rows.append(row)
            if len(widths) > 1:
                self.warnings.append('grid %s rows have different widths: %s' % (
                    g['name'], {w: rs for w, rs in widths.items()}))
            self.layout[g['name']] = (g, rows)
        # alias vertical shared-row names, e.g. B7C5 -> A6C5*
        for g in self.grids:
            if g['kind'] == 'vertical':
                for i, p in enumerate(self.coord):
                    if p[1] == 0 and p[2] == 0:
                        self.alias['%s%dC%d' % (g['name'], g['shared'], p[0])] = i
        n = len(self.coord)
        self.nb = [tuple(self.index.get((p[0] + d[0], p[1] + d[1], p[2] + d[2]), -1) for d in DIRS)
                   for p in self.coord]
        self.init = bytes(init)
        self.targets = sorted({self.index[(s[0] + d[0], s[1] + d[1], s[2] + d[2])]
                               for s in self.seas for d in DIRS
                               if (s[0] + d[0], s[1] + d[1], s[2] + d[2]) in self.index})
        # redstone lamps: every lamp needs red concrete beside it at the same time
        self.lamp_groups = [sorted(self.index[(s[0] + d[0], s[1] + d[1], s[2] + d[2])] for d in DIRS
                                   if (s[0] + d[0], s[1] + d[1], s[2] + d[2]) in self.index) for s in self.lamps]
        self.targets = sorted(set(self.targets).union(*self.lamp_groups)) if self.lamps else self.targets
        self.n = n
        self.has_powder = any(is_powder(v) for v in self.init)

    def cell(self, name):
        k = name.strip().rstrip('*').upper()
        if k not in self.alias:
            raise KeyError('unknown cell %r' % name)
        return self.alias[k]

    def show(self, st, mark=()):
        out = []
        for gname, (g, rows) in self.layout.items():
            out.append('Grid %s (%s)' % (gname, g['kind']))
            r = 0
            for row in rows:
                if isinstance(row, tuple) and row[0] == 'layer':
                    out.append('-- layer %d (top = 1), seen from above, far side first' % row[1])
                    r = 0
                    continue
                r += 1
                if row is None:
                    out.append('%s%-3d (shared row, see flat grid)' % (gname, r))
                    continue
                cells = []
                for c, p, t in row:
                    if p is None:
                        cells.append({'SEA': 'SEA', 'LAMP': 'LMP'}.get(t, ' # '))
                        continue
                    v = st[self.index[p]]
                    if v == 0:
                        s = ' . '
                    elif v == WATER:
                        s = ' ~ '
                    elif is_powder(v):
                        s = ('*' + COLORS[(v - POWDER) // 2]).center(3)
                    else:
                        cn = COLORS[color_of(v)]
                        s = (cn[0].upper() + cn[1:] if v & 1 else cn).center(3)
                    if self.index[p] in mark:
                        s = '[' + s.strip().ljust(2)[:2]
                    cells.append(s)
                out.append('%s%-3d' % (gname, r) + ''.join(cells))
        return '\n'.join(out)


# --------------------------------------------------------------------------- rules
def chains_at(lv, st, x):
    """Chains that end at concrete x: list of (cells from x outward, move direction toward x)."""
    v = st[x]
    glass, conc = v & ~1, v | 1
    out = []
    nb = lv.nb
    for d in range(6):
        path = [x]
        p = nb[x][d]
        while p >= 0 and st[p] == glass:
            path.append(p)
            p = nb[p][d]
        if p >= 0 and st[p] == conc:
            path.append(p)
            out.append((path, d ^ 1))
    return out


def click(lv, st, x):
    """New state after clicking x, or None if nothing moves / chains would collide."""
    v = st[x]
    if v == 0 or not v & 1:
        return None
    nb = lv.nb
    mv = [(p, d) for p, d in chains_at(lv, st, x) if nb[x][d] >= 0 and st[nb[x][d]] == 0]
    if not mv:
        return None
    new = bytearray(st)
    for p, d in mv:
        for q in p:
            new[q] = 0
    w = {}
    for p, d in mv:
        for q in p:
            t = nb[q][d]
            if w.get(t, st[q]) != st[q]:
                return None  # two chains push different blocks into one cell: avoid
            w[t] = st[q]
    for t, val in w.items():
        new[t] = val
    click.written = w.keys()       # cells written by this click (for cheap 'what moved where')
    if lv.has_powder:
        settle(lv, new)
    return bytes(new)


def settle(lv, new):
    """Gravity for concrete powder, in place: every unsupported powder falls straight down
    (lowest first, so a stack falls together) until something is under it.  Landing in
    water: it takes the water's cell and becomes concrete.  Returns the cells that fell."""
    nb = lv.nb
    pw = sorted((k for k in range(lv.n) if POWDER <= new[k] < WATER), key=lambda k: lv.coord[k][1])
    fell = []
    for k in pw:
        b = nb[k][3]
        if b < 0 or (new[b] != 0 and new[b] != WATER):
            continue
        v = new[k]; new[k] = 0; p = k
        while True:
            b = nb[p][3]
            if b >= 0 and new[b] == 0:
                p = b; continue
            if b >= 0 and new[b] == WATER:
                p = b; v = enc((v - POWDER) // 2, True)
            break
        new[p] = v
        fell.append((k, p))
    return fell


def bamboo(st, x):
    v = st[x]
    if v == 0 or v & 1 or v >= POWDER:
        return None
    b = bytearray(st)
    b[x] = v | 1
    return bytes(b)


def won(lv, st):
    if lv.lamp_groups:      # redstone lamps: red concrete touching every lamp at once
        rc = enc(RED, True)
        return all(any(st[t] == rc for t in g) for g in lv.lamp_groups)
    return any(st[t] == enc(RED, True) for t in lv.targets)


# --------------------------------------------------------------------------- plans
def parse_plan(lv, text):
    """Plan text: one action per line, 'b CELL' (bamboo) or 'c CELL' (click).
    Several actions may share a line separated by ';'.  '#' starts a comment,
    a line starting with '==' is a checkpoint label."""
    plan = []
    for raw in text.splitlines():
        line = raw.split('#')[0].strip()
        if not line:
            continue
        if line.startswith('=='):
            plan.append(('=', line[2:].strip()))
            continue
        for part in line.split(';'):
            part = part.strip()
            if not part:
                continue
            a, c = part.split(None, 1)
            a = a.lower()
            a = {'bamboo': 'b', 'click': 'c'}.get(a, a)
            if a not in ('b', 'c'):
                raise ValueError('bad action %r' % part)
            plan.append((a, lv.cell(c)))
    return plan


def format_plan(lv, plan):
    lines = []
    for a, x in plan:
        lines.append('== %s' % x if a == '=' else '%s %s' % (a, lv.names[x]))
    return '\n'.join(lines) + '\n'


def replay(lv, st, plan):
    """Returns (states, bamboo_used, error).  states[k] is the state after k real actions."""
    states, used = [st], 0
    for k, (a, x) in enumerate(plan):
        if a == '=':
            continue
        if a == 'b':
            n = bamboo(st, x)
            if n is None:
                return states, used, 'action %d: bamboo on %s, which is not glass' % (k + 1, lv.names[x])
            used += 1
        else:
            n = click(lv, st, x)
            if n is None:
                return states, used, 'action %d: click %s moves nothing (or collides)' % (k + 1, lv.names[x])
        st = n
        states.append(st)
    return states, used, None


def friendly(lv, plan):
    """Groups a plan into the 'Bamboo X, Y -> click Z' lines used with the player."""
    out, buf, label = [], [], None

    def flush():
        if buf:
            parts, cur = [], None
            for a, x in buf:
                if a != cur:
                    parts.append(['bamboo' if a == 'b' else 'click', []])
                    cur = a
                parts[-1][1].append(lv.names[x])
            out.append(' -> '.join('%s %s' % (w, ', '.join(xs)) for w, xs in parts))
            buf.clear()

    for a, x in plan:
        if a == '=':
            flush()
            out.append('-- %s' % x)
        else:
            buf.append((a, x))
            if a == 'c' and len(buf) >= 12:
                flush()
    flush()
    return '\n'.join(out)


# --------------------------------------------------------------------------- search core
def _path(best, st):
    acts = []
    while best[st][1] is not None:
        _, parent, a = best[st]
        acts.extend(reversed(a))
        st = parent
    return list(reversed(acts))


def dijkstra(start, goal, moves, max_cost, limits):
    """Cheapest (in bamboo) path to a goal state.  moves(st) -> iterable of (cost, actions, state)."""
    best = {start: (0, None, None)}
    cnt = itertools.count()
    pq = [(0, next(cnt), start)]
    while pq:
        b, _, st = heapq.heappop(pq)
        if best[st][0] < b:
            continue
        if goal(st):
            return b, _path(best, st), st
        limits.tick(len(best))
        for cost, acts, n in moves(st):
            nb_ = b + cost
            if nb_ > max_cost:
                continue
            old = best.get(n)
            if old is not None and old[0] <= nb_:
                continue
            best[n] = (nb_, st, acts)
            heapq.heappush(pq, (nb_, next(cnt), n))
    return None


def bamboo_options(lv, st, box, allow_red=False):
    """Bamboo uses that immediately create a chain end: single glass next to matching concrete
    (through glass), or a pair of glass cells on one line with only matching glass between."""
    seen, out = set(), []
    nb = lv.nb
    for x in box:
        v = st[x]
        if v == 0 or v & 1 or (not allow_red and color_of(v) == RED):
            continue
        g, c = v, v | 1
        for d in range(6):
            p = nb[x][d]
            while p >= 0 and st[p] == g:
                if d % 2 == 0 and p in box:
                    key = (x, p)
                    if key not in seen:
                        seen.add(key)
                        out.append(key)
                p = nb[p][d]
            if p >= 0 and st[p] == c and (x,) not in seen:
                seen.add((x,))
                out.append((x,))
    return out


def near(lv, cells, radius):
    out = set(cells)
    frontier = set(cells)
    for _ in range(radius):
        frontier = {q for p in frontier for q in lv.nb[p] if q >= 0} - out
        out |= frontier
    return out


def clear_cells(lv, st, need, protect=(), radius=3, max_bamboo=10, limits=None, box=None):
    """Cheapest way (bamboo) to empty every cell in `need` of non-red blocks without moving reds
    and without putting more non-red blocks into `protect` cells than there are now."""
    limits = limits or Limits()
    box = set(box) if box is not None else near(lv, need, radius)
    protect = [p for p in protect if p not in need]
    base_bad = sum(1 for p in protect if st[p] and not is_red(st[p]))
    red0 = st.translate(REDTAB)

    def goal(s):
        return all(s[k] == 0 or is_red(s[k]) for k in need) and \
            sum(1 for p in protect if s[p] and not is_red(s[p])) <= base_bad

    def moves(s):
        for y in box:
            v = s[y]
            if v & 1 and not is_red(v):
                n = click(lv, s, y)
                if n is not None and n.translate(REDTAB) == red0:
                    yield 0, (('c', y),), n
        for cs in bamboo_options(lv, s, box):
            n = bytearray(s)
            for y in cs:
                n[y] |= 1
            yield len(cs), tuple(('b', y) for y in cs), bytes(n)

    return dijkstra(st, goal, moves, max_bamboo, limits)


# --------------------------------------------------------------------------- red route
def red_route(lv, st, limits=None, clear_limit=15000, leave_ok=True):
    """Red-only search to a win.  Non-red blocks are obstacles: each one a red move needs costs
    its estimated clearing cost; a chain may instead be left blocked (leave_ok).
    Returns (estimated_cost, route, cleared_cells) where route items are
    ('b', x) or ('c', x, choice-tuple) - choice says which movable chains actually move."""
    limits = limits or Limits()
    obs = {i for i in range(lv.n) if st[i] and not is_red(st[i])}
    cache = {}

    def ccost(k):
        if k not in cache:
            try:
                r = clear_cells(lv, st, [k], radius=3, max_bamboo=20,
                                limits=Limits(clear_limit, 20, limits.max_mem_mb))
            except LimitHit:
                r = None
            cache[k] = r[0] if r else 60
        return cache[k]

    base = bytes(v if is_red(v) else 0 for v in st)
    cnt = itertools.count()
    pq = [(0, next(cnt), base, frozenset(), ())]
    seen = set()
    while pq:
        c, _, s, cl, h = heapq.heappop(pq)
        if won(lv, s):
            return c, list(h), cl
        if (s, cl) in seen:
            continue
        seen.add((s, cl))
        limits.tick(len(seen))
        nb_used = sum(1 for t in h if t[0] == 'b')
        for x in range(lv.n):
            v = s[x]
            if v == 0:
                continue
            if not v & 1:
                n = bytearray(s)
                n[x] |= 1
                heapq.heappush(pq, (c + 1, next(cnt), bytes(n), cl, h + (('b', x),)))
                continue
            chains = []
            for p, d in chains_at(lv, s, x):
                dest = lv.nb[x][d]
                if dest < 0 or s[dest] != 0:
                    continue
                o = [lv.nb[q][d] for q in p if lv.nb[q][d] in obs and lv.nb[q][d] not in cl]
                chains.append((p, d, o))
            if not chains:
                continue
            for choice in itertools.product(*[[True] if not o or not leave_ok else [True, False]
                                              for _, _, o in chains]):
                mv = [(p, d) for (p, d, o), ch in zip(chains, choice) if ch]
                if not mv:
                    continue
                ncl = set(cl)
                for (p, d, o), ch in zip(chains, choice):
                    if ch:
                        ncl |= set(o)
                n = bytearray(s)
                for p, d in mv:
                    for q in p:
                        n[q] = 0
                w, bad = {}, False
                for p, d in mv:
                    for q in p:
                        t = lv.nb[q][d]
                        if w.get(t, s[q]) != s[q]:
                            bad = True
                        w[t] = s[q]
                if bad:
                    continue
                for t, val in w.items():
                    n[t] = val
                cost = sum(ccost(q) for q in ncl) + nb_used
                heapq.heappush(pq, (cost, next(cnt), bytes(n), frozenset(ncl), h + (('c', x, choice),)))
    return None


def execute_route(lv, st, route, limits, max_bamboo, radius=3, log=print):
    """Plays a red route on the real board, clearing obstacles as needed (cheapest local clears,
    never pushing blocks into cells the red still needs).  Returns (plan, state, bamboo) or raises."""
    # expected red positions per step, with 'left blocked' chains kept blocked
    obs = {i for i in range(lv.n) if st[i] and not is_red(st[i])}
    t = bytes(v if is_red(v) else 0 for v in st)
    exp = []
    for step in route:
        if step[0] == 'b':
            n = bytearray(t)
            n[step[1]] |= 1
            t = bytes(n)
        else:
            x, choice = step[1], step[2]
            ch = [(p, d) for p, d in chains_at(lv, t, x) if lv.nb[x][d] >= 0 and t[lv.nb[x][d]] == 0]
            mv = [c for c, keep in zip(ch, choice) if keep]
            n = bytearray(t)
            for p, d in mv:
                for q in p:
                    n[q] = 0
            for p, d in mv:
                for q in p:
                    n[lv.nb[q][d]] = t[q]
            t = bytes(n)
        exp.append(t)
    redcells = [frozenset(i for i in range(lv.n) if e[i]) for e in exp]
    fut = [frozenset().union(*redcells[i:]) for i in range(len(redcells))] + [frozenset()]
    plan, used = [], 0
    for i, step in enumerate(route):
        if step[0] == 'b':
            st = bamboo(st, step[1]) or st
            plan.append(('b', step[1]))
            used += 1
            continue
        x = step[1]
        need = [k for k in redcells[i] if st[k] and not is_red(st[k])]
        if need:
            r = clear_cells(lv, st, need, protect=fut[i + 1], radius=radius,
                            max_bamboo=max_bamboo - used, limits=limits.child())
            if r is None:
                raise RuntimeError('cannot clear %s before red click %s' % (
                    [lv.names[k] for k in need], lv.names[x]))
            b, acts, st = r
            used += b
            plan.extend(acts)
            log('  cleared %s for %d bamboo (total %d)' % ([lv.names[k] for k in need], b, used))
        n = click(lv, st, x)
        if n is None or frozenset(j for j in range(lv.n) if is_red(n[j])) != redcells[i]:
            raise RuntimeError('red click %s did not move as planned' % lv.names[x])
        st = n
        plan.append(('c', x))
    return plan, st, used


# --------------------------------------------------------------------------- improve
def improve_window(lv, plan, i, j, limits, radius=2, log=print):
    """Try to redo actions plan[i:j] (real actions only, '=' labels removed) with fewer bamboo.
    A candidate counts only if the rest of the original plan still replays to a win from it."""
    acts = [p for p in plan if p[0] != '=']
    states, used, err = replay(lv, lv.init, acts)
    if err:
        raise RuntimeError('plan does not replay: ' + err)
    if not won(lv, states[-1]):
        raise RuntimeError('plan does not win')
    win_cost = sum(1 for a, _ in acts[i:j] if a == 'b')
    if win_cost == 0:
        return None
    s_i, s_j = states[i], states[j]
    tail = acts[j:]
    touched = {x for _, x in acts[i:j]}
    for k in range(i, j):
        touched |= {c for c in range(lv.n) if states[k][c] != states[k + 1][c]}
    box = near(lv, touched, radius)
    red_j = s_j.translate(REDTAB)

    def goal(s):
        if s.translate(REDTAB) != red_j:
            return False
        fin, _, e = replay(lv, s, tail)
        return e is None and won(lv, fin[-1])

    def moves(s):
        for y in box:
            if s[y] & 1:
                n = click(lv, s, y)
                if n is not None:
                    yield 0, (('c', y),), n
        for cs in bamboo_options(lv, s, box, allow_red=True):
            n = bytearray(s)
            for y in cs:
                n[y] |= 1
            yield len(cs), tuple(('b', y) for y in cs), bytes(n)

    r = dijkstra(s_i, goal, moves, win_cost - 1, limits)
    if r is None:
        return None
    b, new, _ = r
    return acts[:i] + new + tail, win_cost - b


def windows_by_bamboo(plan, sizes=(2, 3, 4, 5, 6)):
    """Candidate windows: spans of consecutive real actions containing k bamboo uses."""
    acts = [p for p in plan if p[0] != '=']
    bidx = [k for k, (a, _) in enumerate(acts) if a == 'b']
    out = []
    for k in sizes:
        for s in range(0, len(bidx) - k + 1):
            i = bidx[s]
            j = bidx[s + k - 1] + 1
            # extend to the next bamboo so the window includes the clicks that use it
            nxt = bidx[s + k] if s + k < len(bidx) else len(acts)
            out.append((i, nxt))
    return out


# --------------------------------------------------------------------------- CLI
def load_plan(lv, path):
    return parse_plan(lv, open(path, encoding='utf-8').read()) if path else []


def cmd_show(a, lv):
    for w in lv.warnings:
        print('WARNING:', w)
    print(lv.show(lv.init))
    print('cells %d, targets %s, bamboo %s' % (lv.n, [lv.names[t] for t in lv.targets], lv.bamboo))


def cmd_verify(a, lv):
    plan = load_plan(lv, a.plan)
    states, used, err = replay(lv, lv.init, [p for p in plan if p[0] != '='])
    print(lv.show(states[-1]))
    print('actions %d, bamboo %d / %s, won: %s' % (len(states) - 1, used, lv.bamboo, won(lv, states[-1])))
    if err:
        print('ERROR:', err)
        return 1
    return 0 if won(lv, states[-1]) or a.partial else 1


def cmd_steps(a, lv):
    print(friendly(lv, load_plan(lv, a.plan)))


def _start(lv, a):
    plan = load_plan(lv, a.prefix)
    states, used, err = replay(lv, lv.init, [p for p in plan if p[0] != '='])
    if err:
        raise SystemExit('prefix plan fails: ' + err)
    return plan, states[-1], used


def cmd_route(a, lv):
    _, st, used = _start(lv, a)
    lim = Limits(a.max_states, a.max_seconds, a.max_mem)
    try:
        r = red_route(lv, st, lim, leave_ok=not a.no_leave)
    except LimitHit as e:
        print('stopped:', e)
        return 1
    if not r:
        print('no red route')
        return 1
    c, route, cl = r
    print('estimated extra bamboo %d (+%d used so far)' % (c, used))
    print('blocks to clear:', ', '.join(sorted(lv.names[k] for k in cl)))
    print('route:', ' '.join(('b ' if t[0] == 'b' else '') + lv.names[t[1]] +
                             ('' if t[0] == 'b' or all(t[2]) else '(partial)') for t in route))


def cmd_clear(a, lv):
    _, st, used = _start(lv, a)
    need = [lv.cell(c) for c in a.need.split(',')]
    prot = [lv.cell(c) for c in a.protect.split(',')] if a.protect else []
    try:
        r = clear_cells(lv, st, need, prot, a.radius, a.max_bamboo,
                        Limits(a.max_states, a.max_seconds, a.max_mem))
    except LimitHit as e:
        print('stopped:', e)
        return 1
    if not r:
        print('impossible within %d bamboo and radius %d' % (a.max_bamboo, a.radius))
        return 1
    b, acts, s2 = r
    print('bamboo %d' % b)
    print(format_plan(lv, acts), end='')
    print(lv.show(s2, mark=need))


def cmd_solve(a, lv):
    prefix, st, used = _start(lv, a)
    lim = Limits(a.max_states, a.max_seconds, a.max_mem)
    budget = lv.bamboo if a.budget is None else a.budget
    try:
        r = red_route(lv, st, lim.child())
        if not r:
            print('no red route')
            return 1
        _, route, _ = r
        plan, st2, b = execute_route(lv, st, route, lim, budget - used, a.radius)
    except (LimitHit, RuntimeError) as e:
        print('stopped:', e)
        return 1
    full = prefix + plan
    print('total bamboo %d / %s, won: %s' % (used + b, lv.bamboo, won(lv, st2)))
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(format_plan(lv, full))
        print('plan written to', a.out)


def cmd_improve(a, lv):
    plan = load_plan(lv, a.plan)
    acts = [p for p in plan if p[0] != '=']
    total = sum(1 for x, _ in acts if x == 'b')
    print('plan uses %d bamboo' % total)
    if a.window:
        wins = [tuple(int(v) for v in a.window.split(':'))]
    else:
        wins = windows_by_bamboo(acts, tuple(int(v) for v in a.sizes.split(',')))
    print('%d windows to try' % len(wins))
    for i, j in wins:
        lim = Limits(a.max_states, a.max_seconds, a.max_mem)
        try:
            r = improve_window(lv, acts, i, j, lim, a.radius)
        except LimitHit as e:
            print('  window %d:%d  stopped (%s)' % (i, j, e))
            continue
        if r:
            new, saved = r
            print('  window %d:%d  SAVED %d bamboo' % (i, j, saved))
            if a.out:
                open(a.out, 'w', encoding='utf-8').write(format_plan(lv, new))
                print('  improved plan written to', a.out)
            return 0
        print('  window %d:%d  no cheaper version' % (i, j))
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description='Chainweaver solver toolkit')
    ap.add_argument('level')
    sub = ap.add_subparsers(dest='cmd', required=True)

    def lim(p, states=300000, seconds=120):
        p.add_argument('--max-states', type=int, default=states)
        p.add_argument('--max-seconds', type=int, default=seconds)
        p.add_argument('--max-mem', type=int, default=1500, help='MB')

    sub.add_parser('show')
    p = sub.add_parser('verify')
    p.add_argument('plan')
    p.add_argument('--partial', action='store_true', help='do not require a win')
    p = sub.add_parser('steps')
    p.add_argument('plan')
    p = sub.add_parser('route')
    p.add_argument('--prefix')
    p.add_argument('--no-leave', action='store_true')
    lim(p, 600000, 300)
    p = sub.add_parser('clear')
    p.add_argument('--prefix')
    p.add_argument('--need', required=True)
    p.add_argument('--protect')
    p.add_argument('--radius', type=int, default=3)
    p.add_argument('--max-bamboo', type=int, default=10)
    lim(p)
    p = sub.add_parser('solve')
    p.add_argument('--prefix')
    p.add_argument('--budget', type=int)
    p.add_argument('--radius', type=int, default=3)
    p.add_argument('--out')
    lim(p, 600000, 600)
    p = sub.add_parser('improve')
    p.add_argument('plan')
    p.add_argument('--window', help='i:j action indices')
    p.add_argument('--sizes', default='1,2,3')
    p.add_argument('--radius', type=int, default=2)
    p.add_argument('--out')
    lim(p, 200000, 60)
    a = ap.parse_args(argv)
    lv = Level(a.level)
    return {'show': cmd_show, 'verify': cmd_verify, 'steps': cmd_steps, 'route': cmd_route,
            'clear': cmd_clear, 'solve': cmd_solve, 'improve': cmd_improve}[a.cmd](a, lv) or 0


if __name__ == '__main__':
    sys.exit(main())
