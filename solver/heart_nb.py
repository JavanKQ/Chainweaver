"""Compiled local search for big levels with powder and water (The Heart).

Only cells inside a box may change.  Everything outside stays frozen at its starting value: a click
whose moving chains would touch an outside cell, or that would make powder outside the box fall,
is rejected - so every plan it finds is exact.  States store only the box cells, and the state
store is allocated once (--mem MB), so memory can never grow past it.

Order: fewest bamboo first, then fewest clicks (bucketed breadth-first search).

Usage: .venv/Scripts/python heart_nb.py LEVEL PREFIX GOAL BOX [--bamboo N] [--colors r,bl]
                                        [--mem MB] [--out PLAN] [--only CELL,CELL,...]
  PREFIX  plan to start from ('-' = start of the level); GOAL and BOX as in heart_sub.py, and
          GOAL may list alternatives with '|' (any one of them is enough).
  --only  bamboo may be used only on these cells (keeps the search small).
  --click r,bl   only concrete of these colours may be clicked (default: any).
"""
import sys, time, re
import numpy as np
from numba import njit
import cw

WATER = cw.WATER
POWDER = cw.POWDER
MAXLEN = 64


@njit(cache=True)
def click_full(nb, st, x, out, pbuf, plen, pdir, wt, wv, inbox, below, ncell):
    """Click x on full state st -> out.  Returns 1 ok, 0 nothing moves / collision, -1 touches outside."""
    v = st[x]
    if v == 0 or (v & 1) == 0 or v >= POWDER:
        return 0
    glass = v & 0xFE
    conc = v | 1
    nch = 0
    for d in range(6):
        k = 1
        pbuf[nch, 0] = x
        p = nb[x, d]
        while p >= 0 and st[p] == glass and k < MAXLEN - 1:
            pbuf[nch, k] = p
            k += 1
            p = nb[p, d]
        if p >= 0 and st[p] == conc:
            md = d ^ 1
            dest = nb[x, md]
            if dest >= 0 and st[dest] == 0:
                pbuf[nch, k] = p
                k += 1
                plen[nch] = k
                pdir[nch] = md
                nch += 1
    if nch == 0:
        return 0
    for i in range(ncell):
        out[i] = st[i]
    for c in range(nch):
        for i in range(plen[c]):
            q = pbuf[c, i]
            if not inbox[q]:
                return -1
            out[q] = 0
    nw = 0
    for c in range(nch):
        md = pdir[c]
        for i in range(plen[c]):
            q = pbuf[c, i]
            t = nb[q, md]
            if not inbox[t]:
                return -1
            val = st[q]
            for j in range(nw):
                if wt[j] == t and wv[j] != val:
                    return 0
            wt[nw] = t
            wv[nw] = val
            nw += 1
    for j in range(nw):
        out[wt[j]] = wv[j]
    return 1


@njit(cache=True)
def settle(out, powder_cells, below, inbox, height):
    """Gravity on powder (lowest first).  powder_cells: every cell that may hold powder, sorted
    lowest first.  Returns False if powder outside the box would move or leave the box."""
    for i in range(powder_cells.shape[0]):
        k = powder_cells[i]
        v = out[k]
        if v < POWDER or v >= WATER:
            continue
        b = below[k]
        if b < 0:
            continue
        w = out[b]
        if w != 0 and w != WATER:
            continue
        if not inbox[k]:
            return False
        out[k] = 0
        p = k
        while True:
            b = below[p]
            if b >= 0 and out[b] == 0:
                if not inbox[b]:
                    return False
                p = b
                continue
            if b >= 0 and out[b] == WATER:
                if not inbox[b]:
                    return False
                p = b
                v = (((v - POWDER) // 2) + 1) * 2 + 1     # becomes concrete of its colour
            break
        out[p] = v
    return True


@njit(cache=True)
def hash_box(s):
    h = np.uint64(1469598103934665603)
    for i in range(s.shape[0]):
        h ^= np.uint64(s[i])
        h *= np.uint64(1099511628211)
    return h


@njit(cache=True)
def find(S, hkey, htab, s, h, mask):
    slot = np.int64(h & np.uint64(mask))
    while True:
        idx = htab[slot]
        if idx < 0:
            return -1, slot
        if hkey[idx] == h:
            same = True
            for i in range(s.shape[0]):
                if S[idx, i] != s[i]:
                    same = False
                    break
            if same:
                return idx, slot
        slot = (slot + 1) & mask


@njit(cache=True)
def search(nb, base, box, inbox, below, powder_cells, start, gcell, geq, gval, ggrp, ngrp, max_b,
           bam_ok, click_ok, max_states, ncell):
    m = box.shape[0]
    S = np.zeros((max_states, m), np.uint8)
    parent = np.full(max_states, -1, np.int32)
    act = np.full(max_states, -1, np.int32)        # >=0 click box index, <0: -(bamboo box index)-1
    bcost = np.zeros(max_states, np.int16)
    hkey = np.zeros(max_states, np.uint64)
    hsize = 1
    while hsize < 2 * max_states:
        hsize *= 2
    htab = np.full(hsize, -1, np.int32)
    mask = np.int64(hsize - 1)
    # buckets by bamboo: linked FIFO lists
    nxtq = np.full(max_states, -1, np.int32)
    head = np.full(max_b + 2, -1, np.int32)
    tail = np.full(max_b + 2, -1, np.int32)

    full = base.copy()
    out = np.zeros(ncell, np.uint8)
    pbuf = np.zeros((6, MAXLEN), np.int32)
    plen = np.zeros(6, np.int32)
    pdir = np.zeros(6, np.int32)
    wt = np.zeros(6 * MAXLEN, np.int32)
    wv = np.zeros(6 * MAXLEN, np.uint8)
    ns = np.zeros(m, np.uint8)
    pos = np.full(ncell, -1, np.int32)
    for i in range(m):
        pos[box[i]] = i

    for i in range(m):
        S[0, i] = start[i]
    h = hash_box(start)
    hkey[0] = h
    _, slot = find(S, hkey, htab, start, h, mask)
    htab[slot] = 0
    n = 1
    head[0] = 0
    tail[0] = 0
    for b in range(max_b + 1):
        u = head[b]
        while u >= 0:
            # goal?
            ok = False
            for grp in range(ngrp):
                good = True
                for g in range(gcell.shape[0]):
                    if ggrp[g] == grp:
                        same = S[u, gcell[g]] == gval[g]
                        if same != geq[g]:
                            good = False
                            break
                if good:
                    ok = True
                    break
            if ok:
                return 1, u, S, parent, act, n
            for i in range(m):
                full[box[i]] = S[u, i]
            for i in range(m):
                x = box[i]
                v = full[x]
                if v == 0 or v == WATER or v >= POWDER:
                    continue
                nb_ = b
                a = i
                if (v & 1) == 1:
                    if not click_ok[v]:
                        continue
                    r = click_full(nb, full, x, out, pbuf, plen, pdir, wt, wv, inbox, below, ncell)
                    if r != 1:
                        continue
                    if not settle(out, powder_cells, below, inbox, 0):
                        continue
                else:
                    if b >= max_b or not bam_ok[i]:
                        continue
                    for j in range(ncell):
                        out[j] = full[j]
                    out[x] = v | 1
                    nb_ = b + 1
                    a = -i - 1
                for j in range(m):
                    ns[j] = out[box[j]]
                h = hash_box(ns)
                idx, slot = find(S, hkey, htab, ns, h, mask)
                if idx >= 0:
                    continue
                if n >= max_states:
                    return 2, -1, S, parent, act, n
                for j in range(m):
                    S[n, j] = ns[j]
                hkey[n] = h
                htab[slot] = n
                parent[n] = u
                act[n] = a
                bcost[n] = nb_
                if head[nb_] < 0:
                    head[nb_] = n
                else:
                    nxtq[tail[nb_]] = n
                tail[nb_] = n
                n += 1
            u = nxtq[u]
    return 0, -1, S, parent, act, n


def main():
    args = sys.argv[1:]
    def opt(name, default):
        if name in args:
            i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
        return default
    max_b = int(opt('--bamboo', 4))
    colors = opt('--colors', 'r').split(',')
    mem = float(opt('--mem', 1200))
    out_path = opt('--out', None)
    only = opt('--only', None)
    setv = opt('--set', None)     # experiments only: CELL=VAL,... changes the start position
    click_colors = opt('--click', None)
    level, prefix, goal_s, box_s = args

    lv = cw.Level(level)
    plan = [] if prefix == '-' else [p for p in cw.parse_plan(lv, open(prefix).read()) if p[0] != '=']
    s0 = lv.init
    for a, x in plan:
        s0 = cw.click(lv, s0, x) if a == 'c' else cw.bamboo(s0, x)
        assert s0 is not None, ('prefix fails at', a, lv.names[x])
    used = sum(a == 'b' for a, _ in plan)

    (z1, z2), (r1, r2), (c1, c2) = [tuple(map(int, p[1:].split('-'))) for p in box_s.split(',')]
    box = [k for k in range(lv.n) if z1 <= -lv.coord[k][1] <= z2 and r1 <= lv.coord[k][2] <= r2
           and c1 <= lv.coord[k][0] <= c2]
    pos = {k: i for i, k in enumerate(box)}

    def val(t):
        if t == '.': return 0
        if t == '~': return WATER
        if t[0] == '*': return cw.powder(cw.CIDX[t[1:].lower()])
        return cw.enc(cw.CIDX[t.lower()], t[0].isupper())
    if setv:
        s0 = bytearray(s0)
        for c in setv.split(','):
            nm, t = c.split('=')
            s0[lv.cell(nm)] = val(t)
        s0 = bytes(s0)
        print('start position changed by --set (experiment, not a real plan)')
    gc, ge, gv, gg = [], [], [], []
    ngrp = 0
    for alt in goal_s.split('|'):            # alternatives: any one of them is enough
        possible = True
        conds = []
        for c in alt.split('&'):
            mm = re.fullmatch(r'(\w+)([=!])(.+)', c)
            k = lv.cell(mm.group(1))
            if k not in pos:
                # a goal cell outside the box can never change: check it now
                if (s0[k] == val(mm.group(3))) != (mm.group(2) == '='):
                    possible = False
                continue
            conds.append((pos[k], mm.group(2) == '=', val(mm.group(3))))
        if not possible:
            continue
        for p, e, v in conds:
            gc.append(p); ge.append(e); gv.append(v); gg.append(ngrp)
        if not conds:
            print('goal already met'); sys.exit(0)
        ngrp += 1
    if ngrp == 0:
        print('no goal alternative can be met (cells outside the box)'); sys.exit(1)

    ok_glass = {cw.enc(cw.CIDX[c], False) for c in colors}
    only_set = {lv.cell(c) for c in only.split(',')} if only else None
    bam_ok = np.array([(only_set is None or k in only_set) for k in box], np.bool_)

    nb = np.array(lv.nb, np.int32)
    below = nb[:, 3].copy()
    inbox = np.zeros(lv.n, np.bool_); inbox[box] = True
    # bamboo only on allowed colours: mask the rest by marking them not ok
    for i, k in enumerate(box):
        if s0[k] and not s0[k] & 1 and s0[k] < POWDER and s0[k] not in ok_glass:
            bam_ok[i] = False
    pw = sorted((k for k in range(lv.n) if cw.is_powder(s0[k])), key=lambda k: lv.coord[k][1])
    # powder can also land in cells below its start: settle() scans every cell that may hold powder
    cand = set(pw)
    for k in pw:
        p = below[k]
        while p >= 0:
            cand.add(int(p)); p = below[p]
    powder_cells = np.array(sorted(cand, key=lambda k: lv.coord[k][1]), np.int32)

    click_ok = np.ones(256, np.bool_)
    if click_colors:
        click_ok[:] = False
        for c in click_colors.split(','):
            click_ok[cw.enc(cw.CIDX[c], True)] = True
    m = len(box)
    per = m + 4 + 4 + 2 + 8 + 4 + 8      # S row + parent + act + bcost + hkey + queue + hash slots
    cap = int(mem * 1e6 / per)
    base = np.frombuffer(s0, np.uint8).copy()
    start = np.array([s0[k] for k in box], np.uint8)
    print('box cells %d, bamboo used before %d, state cap %d (%.0f MB)' % (m, used, cap, mem), flush=True)
    t0 = time.time()
    status, u, S, parent, act, n = search(nb, base, np.array(box, np.int32), inbox, below, powder_cells,
                                          start, np.array(gc, np.int32), np.array(ge, np.bool_),
                                          np.array(gv, np.uint8), np.array(gg, np.int32), ngrp, max_b, bam_ok, click_ok, cap, lv.n)
    dt = time.time() - t0
    if status != 1:
        print('%s: %d states, %.1fs' % ('EXHAUSTED (no solution)' if status == 0 else 'STATE CAP', n, dt))
        sys.exit(1)
    acts = []
    while parent[u] >= 0:
        a = int(act[u])
        acts.append(('c', box[a]) if a >= 0 else ('b', box[-a - 1]))
        u = parent[u]
    acts.reverse()
    print('FOUND: %d actions, %d bamboo, %d states, %.1fs' % (len(acts), sum(a == 'b' for a, _ in acts), n, dt))
    print('  ' + ' '.join(('B:' if a == 'b' else '') + lv.names[x] for a, x in acts))
    # verify with the reference rules
    s = s0
    for a, x in acts:
        s = cw.click(lv, s, x) if a == 'c' else cw.bamboo(s, x)
        assert s is not None
    if out_path:
        old = open(prefix).read() if prefix != '-' else ''
        open(out_path, 'w').write(old + '== ' + goal_s + '\n' + ''.join('%s %s\n' % (a, lv.names[x]) for a, x in acts))
        print('written', out_path)


if __name__ == '__main__':
    main()
