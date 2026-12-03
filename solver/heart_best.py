"""Compiled best-first search with bamboo for big levels (The Heart).

Same rules, box and goal syntax as heart_nb.py.  Positions are expanded in order of
    WB*bamboo + WC*clicks + WH*h
where h sums, over goal cells that want red concrete and lack it, the distance to the nearest
red concrete that can move (is part of a chain) and is not already on a goal cell.
Not optimal; shorten the result afterwards.

Usage: .venv/Scripts/python heart_best.py LEVEL PREFIX GOAL BOX [--bamboo N] [--colors r]
                                          [--click r] [--only CELLS] [--w WB,WC,WH] [--mem MB] [--out PLAN]
  (only the first '|' alternative of GOAL is used for h; every alternative counts as a goal)
"""
import sys, time, re
import numpy as np
from numba import njit
import cw
from heart_nb import click_full, settle, hash_box, find, WATER, POWDER, MAXLEN


@njit(cache=True)
def mobile(nb, st, x):
    v = st[x]
    glass = v & 0xFE
    for d in range(6):
        p = nb[x, d]
        while p >= 0 and st[p] == glass:
            p = nb[p, d]
        if p >= 0 and st[p] == v:
            return True
    return False


@njit(cache=True)
def heur(nb, full, box, want, wx, wy, wz, cx, cy, cz, red):
    tot = 0
    for g in range(want.shape[0]):
        t = want[g]
        if full[t] == red:
            continue
        best = 60
        for i in range(box.shape[0]):
            k = box[i]
            if full[k] != red:
                continue
            isw = False
            for g2 in range(want.shape[0]):
                if want[g2] == k:
                    isw = True
            if isw or not mobile(nb, full, k):
                continue
            dd = abs(cx[k] - wx[g]) + abs(cy[k] - wy[g]) + abs(cz[k] - wz[g])
            if dd < best:
                best = dd
        tot += best
    return tot


@njit(cache=True)
def hpush(hp, hk, n, key, val):
    i = n
    hp[i] = val
    hk[i] = key
    while i > 0:
        p = (i - 1) >> 1
        if hk[p] <= hk[i]:
            break
        hk[p], hk[i] = hk[i], hk[p]
        hp[p], hp[i] = hp[i], hp[p]
        i = p
    return n + 1


@njit(cache=True)
def hpop(hp, hk, n):
    top = hp[0]
    n -= 1
    hp[0] = hp[n]
    hk[0] = hk[n]
    i = 0
    while True:
        l = 2 * i + 1
        if l >= n:
            break
        r = l + 1
        c = l
        if r < n and hk[r] < hk[l]:
            c = r
        if hk[i] <= hk[c]:
            break
        hk[c], hk[i] = hk[i], hk[c]
        hp[c], hp[i] = hp[i], hp[c]
        i = c
    return top, n


@njit(cache=True)
def search(nb, base, box, inbox, below, powder_cells, start, gcell, geq, gval, ggrp, ngrp, max_b,
           bam_ok, click_ok, max_states, ncell, want, wx, wy, wz, cx, cy, cz, red, WB, WC, WH):
    m = box.shape[0]
    S = np.zeros((max_states, m), np.uint8)
    parent = np.full(max_states, -1, np.int32)
    act = np.full(max_states, -1, np.int32)
    bcost = np.zeros(max_states, np.int16)
    ccost = np.zeros(max_states, np.int32)
    hkey = np.zeros(max_states, np.uint64)
    hsize = 1
    while hsize < 2 * max_states:
        hsize *= 2
    htab = np.full(hsize, -1, np.int32)
    mask = np.int64(hsize - 1)
    hp = np.zeros(max_states, np.int32)
    hk = np.zeros(max_states, np.float64)
    nh = 0

    full = base.copy()
    out = np.zeros(ncell, np.uint8)
    pbuf = np.zeros((6, MAXLEN), np.int32)
    plen = np.zeros(6, np.int32)
    pdir = np.zeros(6, np.int32)
    wt = np.zeros(6 * MAXLEN, np.int32)
    wv = np.zeros(6 * MAXLEN, np.uint8)
    ns = np.zeros(m, np.uint8)

    for i in range(m):
        S[0, i] = start[i]
    h = hash_box(start)
    hkey[0] = h
    _, slot = find(S, hkey, htab, start, h, mask)
    htab[slot] = 0
    n = 1
    nh = hpush(hp, hk, nh, 0.0, 0)
    best_h = 1 << 30
    while nh > 0:
        u, nh = hpop(hp, hk, nh)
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
        b = bcost[u]
        cc = ccost[u]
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
            ccost[n] = cc + 1
            hv = heur(nb, out, box, want, wx, wy, wz, cx, cy, cz, red)
            nh = hpush(hp, hk, nh, WB * nb_ + WC * (cc + 1) + WH * hv, n)
            n += 1
    return 0, -1, S, parent, act, n


def main():
    args = sys.argv[1:]
    def opt(name, default):
        if name in args:
            i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
        return default
    max_b = int(opt('--bamboo', 6))
    colors = opt('--colors', 'r').split(',')
    click_colors = opt('--click', None)
    mem = float(opt('--mem', 1200))
    out_path = opt('--out', None)
    only = opt('--only', None)
    WB, WC, WH = map(float, opt('--w', '2,0.2,1').split(','))
    level, prefix, goal_s, box_s = args

    lv = cw.Level(level)
    plan = [] if prefix == '-' else [p for p in cw.parse_plan(lv, open(prefix).read()) if p[0] != '=']
    s0 = lv.init
    for a, x in plan:
        s0 = cw.click(lv, s0, x) if a == 'c' else cw.bamboo(s0, x)
        assert s0 is not None
    used = sum(a == 'b' for a, _ in plan)
    (z1, z2), (r1, r2), (c1, c2) = [tuple(map(int, p[1:].split('-'))) for p in box_s.split(',')]
    box = [k for k in range(lv.n) if z1 <= -lv.coord[k][1] <= z2 and r1 <= lv.coord[k][2] <= r2
           and c1 <= lv.coord[k][0] <= c2]
    pos = {k: i for i, k in enumerate(box)}
    RC = cw.enc(cw.RED, True)

    def val(t):
        if t == '.': return 0
        if t == '~': return WATER
        if t[0] == '*': return cw.powder(cw.CIDX[t[1:].lower()])
        return cw.enc(cw.CIDX[t.lower()], t[0].isupper())
    gc, ge, gv, gg = [], [], [], []
    want = []
    ngrp = 0
    for ai, alt in enumerate(goal_s.split('|')):
        possible, conds = True, []
        for c in alt.split('&'):
            mm = re.fullmatch(r'(\w+)([=!])(.+)', c)
            k = lv.cell(mm.group(1))
            if ai == 0 and mm.group(2) == '=' and val(mm.group(3)) == RC:
                want.append(k)
            if k not in pos:
                if (s0[k] == val(mm.group(3))) != (mm.group(2) == '='):
                    possible = False
                continue
            conds.append((pos[k], mm.group(2) == '=', val(mm.group(3))))
        if not possible:
            continue
        if not conds:
            print('goal already met'); sys.exit(0)
        for p, e, v in conds:
            gc.append(p); ge.append(e); gv.append(v); gg.append(ngrp)
        ngrp += 1
    if ngrp == 0:
        print('no goal alternative can be met'); sys.exit(1)
    ok_glass = {cw.enc(cw.CIDX[c], False) for c in colors}
    only_set = {lv.cell(c) for c in only.split(',')} if only else None
    bam_ok = np.array([(only_set is None or k in only_set) and (s0[k] in ok_glass or s0[k] == 0 or s0[k] & 1)
                       for k in box], np.bool_)
    click_ok = np.ones(256, np.bool_)
    if click_colors:
        click_ok[:] = False
        for c in click_colors.split(','):
            click_ok[cw.enc(cw.CIDX[c], True)] = True
    nb = np.array(lv.nb, np.int32)
    below = nb[:, 3].copy()
    inbox = np.zeros(lv.n, np.bool_); inbox[box] = True
    pw = sorted((k for k in range(lv.n) if cw.is_powder(s0[k])), key=lambda k: lv.coord[k][1])
    cand = set(pw)
    for k in pw:
        p = below[k]
        while p >= 0:
            cand.add(int(p)); p = below[p]
    powder_cells = np.array(sorted(cand, key=lambda k: lv.coord[k][1]), np.int32)
    co = np.array(lv.coord, np.int32)
    wa = np.array(want, np.int32)
    m = len(box)
    cap = int(mem * 1e6 / (m + 4 + 4 + 2 + 4 + 8 + 8 + 4 + 8))
    print('box cells %d, bamboo used before %d, state cap %d' % (m, used, cap), flush=True)
    t0 = time.time()
    status, u, S, parent, act, n = search(nb, np.frombuffer(s0, np.uint8).copy(), np.array(box, np.int32),
                                          inbox, below, powder_cells, np.array([s0[k] for k in box], np.uint8),
                                          np.array(gc, np.int32), np.array(ge, np.bool_), np.array(gv, np.uint8),
                                          np.array(gg, np.int32), ngrp, max_b, bam_ok, click_ok, cap, lv.n,
                                          wa, co[wa, 0] if len(want) else wa, co[wa, 1] if len(want) else wa,
                                          co[wa, 2] if len(want) else wa,
                                          co[:, 0].copy(), co[:, 1].copy(), co[:, 2].copy(), RC, WB, WC, WH)
    dt = time.time() - t0
    if status != 1:
        print('%s: %d states, %.1fs' % ('EXHAUSTED' if status == 0 else 'STATE CAP', n, dt)); sys.exit(1)
    acts = []
    while parent[u] >= 0:
        a = int(act[u])
        acts.append(('c', box[a]) if a >= 0 else ('b', box[-a - 1]))
        u = parent[u]
    acts.reverse()
    s = s0
    for a, x in acts:
        s = cw.click(lv, s, x) if a == 'c' else cw.bamboo(s, x)
        assert s is not None
    print('FOUND: %d actions, %d bamboo, %d states, %.1fs' % (len(acts), sum(a == 'b' for a, _ in acts), n, dt))
    print('  ' + ' '.join(('B:' if a == 'b' else '') + lv.names[x] for a, x in acts))
    if out_path:
        old = open(prefix).read() if prefix != '-' else ''
        open(out_path, 'w').write(old + '== ' + goal_s + '\n' + ''.join('%s %s\n' % (a, lv.names[x]) for a, x in acts))
        print('written', out_path)


if __name__ == '__main__':
    main()
