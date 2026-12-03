"""Novelty-pruned search (IW(1) / IW(2)) with bamboo, for big levels (The Heart).

Same rules, box and goal syntax as heart_nb.py (it reuses its compiled click and gravity).  A new
position is kept only if it puts some block somewhere it has never been (IW(1)), or some pair of
block placements together for the first time (IW(2)).  That cuts millions of positions down to
thousands while still finding plans that need several steps in a row.  Not optimal: shorten
the result afterwards.  A bamboo cap still applies.

Usage: .venv/Scripts/python heart_iw.py LEVEL PREFIX GOAL BOX [--width 1|2] [--bamboo N]
                                        [--colors r] [--click r] [--only CELLS] [--mem MB] [--out PLAN]
"""
import sys, time, re
import numpy as np
from numba import njit
import cw
from heart_nb import click_full, settle, hash_box, find, WATER, POWDER, MAXLEN

VIDX = np.zeros(256, np.int32)     # value -> small atom code (0 = empty, no atom)
_codes = sorted({v for v in range(2, 26)} | {cw.powder(c) for c in range(len(cw.COLORS))} | {WATER})
for i, v in enumerate(_codes):
    VIDX[v] = i + 1
NV = len(_codes) + 1


@njit(cache=True)
def search(nb, base, box, inbox, below, powder_cells, start, gcell, geq, gval, ggrp, ngrp, max_b,
           bam_ok, click_ok, max_states, ncell, width, vidx, nv):
    m = box.shape[0]
    S = np.zeros((max_states, m), np.uint8)
    parent = np.full(max_states, -1, np.int32)
    act = np.full(max_states, -1, np.int32)
    bcost = np.zeros(max_states, np.int16)
    hkey = np.zeros(max_states, np.uint64)
    hsize = 1
    while hsize < 2 * max_states:
        hsize *= 2
    htab = np.full(hsize, -1, np.int32)
    mask = np.int64(hsize - 1)
    na = m * nv
    seen1 = np.zeros(na, np.bool_)
    if width >= 2:
        seen2 = np.zeros((na, na), np.bool_)
    else:
        seen2 = np.zeros((1, 1), np.bool_)

    full = base.copy()
    out = np.zeros(ncell, np.uint8)
    pbuf = np.zeros((6, MAXLEN), np.int32)
    plen = np.zeros(6, np.int32)
    pdir = np.zeros(6, np.int32)
    wt = np.zeros(6 * MAXLEN, np.int32)
    wv = np.zeros(6 * MAXLEN, np.uint8)
    ns = np.zeros(m, np.uint8)
    atoms = np.zeros(m, np.int32)

    for i in range(m):
        S[0, i] = start[i]
    h = hash_box(start)
    hkey[0] = h
    _, slot = find(S, hkey, htab, start, h, mask)
    htab[slot] = 0
    # mark the start's atoms
    k = 0
    for i in range(m):
        if start[i] != 0:
            atoms[k] = i * nv + vidx[start[i]]
            k += 1
    for a in range(k):
        seen1[atoms[a]] = True
        if width >= 2:
            for b in range(k):
                seen2[atoms[a], atoms[b]] = True
    n = 1
    u = 0
    while u < n:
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
        b = bcost[u]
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
            # novelty
            k = 0
            for j in range(m):
                if ns[j] != 0:
                    atoms[k] = j * nv + vidx[ns[j]]
                    k += 1
            novel = False
            for p in range(k):
                if not seen1[atoms[p]]:
                    novel = True
                    break
            if not novel and width >= 2:
                for p in range(k):
                    for q in range(p + 1, k):
                        if not seen2[atoms[p], atoms[q]]:
                            novel = True
                            break
                    if novel:
                        break
            if not novel:
                continue
            h = hash_box(ns)
            idx, slot = find(S, hkey, htab, ns, h, mask)
            if idx >= 0:
                continue
            if n >= max_states:
                return 2, -1, S, parent, act, n
            for p in range(k):
                seen1[atoms[p]] = True
                if width >= 2:
                    for q in range(k):
                        seen2[atoms[p], atoms[q]] = True
            for j in range(m):
                S[n, j] = ns[j]
            hkey[n] = h
            htab[slot] = n
            parent[n] = u
            act[n] = a
            bcost[n] = nb_
            n += 1
        u += 1
    return 0, -1, S, parent, act, n


def main():
    args = sys.argv[1:]
    def opt(name, default):
        if name in args:
            i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
        return default
    width = int(opt('--width', 2))
    max_b = int(opt('--bamboo', 6))
    colors = opt('--colors', 'r').split(',')
    click_colors = opt('--click', None)
    mem = float(opt('--mem', 1000))
    out_path = opt('--out', None)
    only = opt('--only', None)
    setv = opt('--set', None)     # experiments only: CELL=VAL,... changes the start position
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
    for alt in goal_s.split('|'):
        possible, conds = True, []
        for c in alt.split('&'):
            mm = re.fullmatch(r'(\w+)([=!])(.+)', c)
            k = lv.cell(mm.group(1))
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
    m = len(box)
    # atom codes only for values that can actually occur in the box (keeps the IW(2) table small)
    vals = {s0[k] for k in box if s0[k] != 0}
    vals |= {v | 1 for v in vals if v < cw.POWDER}
    vals |= {cw.enc((v - cw.POWDER) // 2, True) for v in vals if cw.is_powder(v)}
    vidx = np.zeros(256, np.int32)
    for i, v in enumerate(sorted(vals)):
        vidx[v] = i + 1
    nv = len(vals) + 1
    novelty_mb = (m * nv) ** 2 / 1e6 if width >= 2 else 0
    if novelty_mb > mem * 0.6:
        print('box too big for IW(2): novelty table would need %.0f MB' % novelty_mb); sys.exit(1)
    cap = int((mem - novelty_mb) * 1e6 / (m + 4 + 4 + 2 + 8 + 8))
    print('box cells %d, bamboo used before %d, IW(%d), state cap %d, novelty table %.0f MB (%d values)'
          % (m, used, width, cap, novelty_mb, nv - 1), flush=True)
    t0 = time.time()
    status, u, S, parent, act, n = search(nb, np.frombuffer(s0, np.uint8).copy(), np.array(box, np.int32),
                                          inbox, below, powder_cells, np.array([s0[k] for k in box], np.uint8),
                                          np.array(gc, np.int32), np.array(ge, np.bool_), np.array(gv, np.uint8),
                                          np.array(gg, np.int32), ngrp, max_b, bam_ok, click_ok, cap, lv.n,
                                          width, vidx, nv)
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
