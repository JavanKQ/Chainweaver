"""Compiled (Numba) version of the macro planner's search (macro._plan).

Same moves, same pricing, same order as macro.py:
  pick up a chain (existing: free; new: 1-2 bamboo) / slide it any distance / join a same-colour
  block beside an end / corner-click a block where two chains meet / put the chain down.
Entering a cell held by another colour costs price[cell] (every cell any chain moves into during a
move is charged once per move).  Goal: all `need` cells empty (kind 0) or a block of the colour
touching `target` (kind 1).  Search order: cost + accumulated switch penalty + steering.

macro.plan() calls this through plan_nb(); macro.py keeps the pure-Python version as reference.
"""
import numpy as np
from numba import njit

import cw
from engine import click_into, hash_state, MAXLEN

K = 24            # longest carrier tracked
COMPASS = True    # steer by the relay-network cost maps (goal_maps); False = cost order only
CNT_W = 1.0       # estimate per further need cell still occupied (empty goals)
ENTRY = 3.0       # estimate for bringing a partner beside a lone block
TURN = 2.0        # compass charge for turning without a block to turn on (parking a pivot)


@njit(cache=True)
def _heap_push(hp, hi, n, prio, idx):
    i = n
    hp[i] = prio
    hi[i] = idx
    while i > 0:
        par = (i - 1) // 2
        if hp[par] <= hp[i]:
            break
        hp[par], hp[i] = hp[i], hp[par]
        hi[par], hi[i] = hi[i], hi[par]
        i = par
    return n + 1


@njit(cache=True)
def _heap_pop(hp, hi, n):
    idx = hi[0]
    n -= 1
    hp[0] = hp[n]
    hi[0] = hi[n]
    i = 0
    while True:
        l = 2 * i + 1
        r = l + 1
        m = i
        if l < n and hp[l] < hp[m]:
            m = l
        if r < n and hp[r] < hp[m]:
            m = r
        if m == i:
            break
        hp[m], hp[i] = hp[i], hp[m]
        hi[m], hi[i] = hi[i], hi[m]
        i = m
    return idx, n


@njit(cache=True)
def _key_hash(board, cl, cn):
    h = hash_state(board)
    for i in range(cn):
        h ^= np.uint64(cl[i] + 1) * np.uint64(0x9E3779B97F4A7C15)
        h *= np.uint64(1099511628211)
    h ^= np.uint64(cn + 7)
    return h


@njit(cache=True)
def _sort_axis(cells, n, coords, axis):
    # insertion sort by coordinate along axis (0, 1, 2)
    for i in range(1, n):
        v = cells[i]
        j = i - 1
        while j >= 0 and coords[cells[j], axis] > coords[v, axis]:
            cells[j + 1] = cells[j]
            j -= 1
        cells[j + 1] = v


@njit(cache=True)
def _dist(coords, cl, cn, target):
    if target < 0 or cn == 0:
        return 0.0
    best = 1e9
    for i in range(cn):
        c = cl[i]
        d = abs(coords[c, 0] - coords[target, 0]) + abs(coords[c, 1] - coords[target, 1]) + \
            abs(coords[c, 2] - coords[target, 2])
        if d < best:
            best = d
    return best


H_INF = 1e6
H_CAP = 200.0


@njit(cache=True)
def hop_dist(nb, b, g, c, price, D, step_eps, join_eps, turn, mode):
    """The compass.  D[x, a] = cheapest (bamboo + price) way for a carrier lying along axis a with a
    cell at x to reach the goal, using the real relay network of this colour: slides along the
    carrier's own axis (entering other-colour cells costs their price) and joins of a same-colour
    block beside it (glass costs 1), straight ahead or turning onto the joined block's axis.
    D comes in holding the goal values (H_INF elsewhere) and is relaxed until nothing changes."""
    N = b.shape[0]
    it = 0
    changed = True
    while changed and it < 100000:
        changed = False
        it += 1
        for t in range(N):
            x = t if (it & 1) == 1 else N - 1 - t
            vx = b[x]
            if vx != 0 and vx != g and vx != c:
                continue                     # wall / dead cell
            for a in range(3):
                best = D[x, a]
                for s in range(2):
                    y = nb[x, 2 * a + s]
                    if y < 0:
                        continue
                    vy = b[y]
                    if vy == g or vy == c:
                        jc = 1.0 if vy == g else 0.0
                        cand = jc + join_eps + D[y, a]
                    elif vy == 0:
                        cand = price[y] + step_eps + D[y, a]
                    else:
                        continue
                    if cand < best:
                        best = cand
                for d2 in range(6):
                    a2 = d2 // 2
                    if a2 == a:
                        continue
                    y = nb[x, d2]
                    if y < 0:
                        continue
                    vy = b[y]
                    if vy == g or vy == c:
                        m = D[x, a2] if (mode == 1 or D[x, a2] < D[y, a2]) else D[y, a2]
                        cand = (1.0 if vy == g else 0.0) + join_eps + m
                        if cand < best:
                            best = cand
                if turn > 0:
                    # park a pivot and turn here (relaxed: any axis change at a flat charge)
                    for a2 in range(3):
                        if a2 != a and turn + D[x, a2] < best:
                            best = turn + D[x, a2]
                if best < D[x, a] - 1e-9:
                    D[x, a] = best
                    changed = True
    return it


@njit(cache=True)
def _h(HM, HC, HMIN, NEEDA, EXMIN, NB6, board, cl, cn, ax, g, c, cnt_w):
    """Estimated bamboo still needed from this position (search order only):
    sum over blocks still sitting in need cells of their exit cost (EXMIN: the cheapest way for a
    block there to get out of the need cells, turning on blocks of its colour) + how far the
    carrier is from the nearest such block (or from the goal cell for touch/occupy goals)."""
    ex = 0.0
    for k in NEEDA:
        if board[k] != 0:
            # leaving along axis a needs a partner on that line first: free if a block of the
            # colour already sits beside it on a, else the cost of bringing one (ENTRY)
            e = H_INF
            for a in range(3):
                y1 = NB6[k, 2 * a]
                y2 = NB6[k, 2 * a + 1]
                part = ENTRY
                if (y1 >= 0 and (board[y1] == g or board[y1] == c)) or                         (y2 >= 0 and (board[y2] == g or board[y2] == c)):
                    part = 0.0
                if part + EXMIN[k, a] < e:
                    e = part + EXMIN[k, a]
            ex += e
    if ex > H_CAP:
        ex = H_CAP
    J = HC.shape[0]
    if J == 0:
        return ex
    best = H_INF
    a = ax // 2
    if cn == 0:
        for x in range(board.shape[0]):
            v = board[x]
            if v == g or v == c:
                for j in range(J):
                    k = HC[j]
                    if k >= 0 and board[k] == 0:
                        continue
                    if HMIN[j, x] < best:
                        best = HMIN[j, x]
    else:
        for j in range(J):
            k = HC[j]
            if k >= 0 and board[k] == 0:
                continue
            for i in range(cn):
                v = HM[j, cl[i], a]
                if v < best:
                    best = v
    if best >= H_INF:
        best = 0.0          # no active map: nothing left to reach
    if best > H_CAP:
        best = H_CAP
    return best + ex


def goal_maps(lv, b0, g, c, kind, need, target, price, step_eps=0.02, join_eps=0.05):
    """Compass maps for one search: (HM[J, N, 3], HC[J], HMIN[J, N]).
    touch goal: one map, zero on the target's neighbours.
    empty goal: one map per need cell holding a block of the colour; its goal is that block LEAVING:
    a carrier along axis a that contains the cell can push it out of the need cells at the price of
    the cells it slides through (H_INF if that line is walled in)."""
    N = len(b0)
    nb = lv.nb_np

    def wall(v):
        return v != 0 and v != g and v != c

    if kind == 1:
        HC = np.array([-1], np.int32)
        HM = np.full((1, N, 3), H_INF)
        for d in range(6):
            y = nb[target, d]
            if y >= 0 and not wall(b0[y]):
                HM[0, y, :] = 0.0
    elif kind == 2:
        HC = np.array([-1], np.int32)
        HM = np.full((1, N, 3), H_INF)
        HM[0, target, :] = 0.0
    else:
        # one touch map per need cell (a block pushed from one need cell into another must still
        # be reachable): zero on the cell and its neighbours
        occ = [int(k) for k in sorted(set(int(k) for k in need)) if not wall(b0[k])]
        HC = np.array(occ, np.int32)
        HM = np.full((len(occ), N, 3), H_INF)
        for j, k in enumerate(occ):
            HM[j, k, :] = 0.0
            for d in range(6):
                y = nb[k, d]
                if y >= 0 and not wall(b0[y]):
                    HM[j, y, :] = 0.0
    pr = np.asarray(price, np.float64)
    for j in range(HM.shape[0]):
        hop_dist(nb, b0, g, c, pr, HM[j], step_eps, join_eps, TURN, 0)
    HMIN = HM.min(axis=2) if HM.shape[0] else np.zeros((0, N))
    # exit map: a block at x moving along axis a is out once it rests on a non-need cell with room
    # for a 2-long carrier along a (a non-need, non-wall neighbour on that axis)
    need_set = set(int(k) for k in need)
    EX = np.full((N, 3), H_INF)
    if need_set:
        for x in range(N):
            if x in need_set or wall(b0[x]):
                continue
            for a in range(3):
                for s in range(2):
                    y = nb[x, 2 * a + s]
                    if y >= 0 and y not in need_set and not wall(b0[y]):
                        EX[x, a] = 0.0
        hop_dist(nb, b0, g, c, pr, EX, step_eps, join_eps, TURN, 1)
    EXMIN = np.ascontiguousarray(EX)
    return HM, HC, np.ascontiguousarray(HMIN), EXMIN


@njit(cache=True)
def _goal(board, kind, need, target, nb, g, c):
    if kind == 0 or kind == 2:
        for k in need:
            if board[k] != 0:
                return False
        if kind == 2:
            # occupy: a block of the colour sits IN the target cell (need cells still empty)
            return board[target] == g or board[target] == c
        return True
    for d in range(6):
        y = nb[target, d]
        if y >= 0 and (board[y] == g or board[y] == c):
            return True
    return False


@njit(cache=True)
def _gain(board, bonus, bw):
    s = 0.0
    for k in bonus:
        if board[k] == 0:
            s += bw
    return s


@njit(cache=True)
def search(nb, coords, b0, g, c, price, kind, need, target, bonus, bw, max_cost, max_nodes,
           switch_pen, w_dist, HM, HC, HMIN, EXMIN, cnt_w):
    """Returns (found_idx, found_cost, S..., parent, act arrays) - see plan_nb for decoding."""
    N = b0.shape[0]
    M = max_nodes + 64
    S = np.zeros((M, N), np.uint8)
    CL = np.zeros((M, K), np.int32)
    CN = np.zeros(M, np.int32)
    AXS = np.zeros(M, np.int32)
    COST = np.zeros(M, np.int32)
    PEN = np.zeros(M, np.float64)
    PAR = np.full(M, -1, np.int32)
    AS = np.zeros(M, np.int32)
    AL = np.zeros(M, np.int32)
    ACAP = M * 12
    AT = np.zeros(ACAP, np.int8)
    AC = np.zeros(ACAP, np.int32)
    na = 0
    hsize = 1
    while hsize < 2 * M:
        hsize *= 2
    htab = np.full(hsize, -1, np.int32)
    hkey = np.zeros(M, np.uint64)
    mask = np.int64(hsize - 1)
    HCAP = M * 40
    hp = np.zeros(HCAP, np.float64)
    hi = np.zeros(HCAP, np.int32)
    hn = 0
    # scratch
    pbuf = np.zeros((6, MAXLEN), np.int32)
    plen = np.zeros(6, np.int32)
    pdir = np.zeros(6, np.int32)
    wt = np.zeros(6 * MAXLEN, np.int32)
    wv = np.zeros(6 * MAXLEN, np.uint8)
    cur = np.zeros(N, np.uint8)
    nxt = np.zeros(N, np.uint8)
    tmp = np.zeros(N, np.uint8)
    stamp = np.zeros(N, np.int32)
    sid = 0
    cl = np.zeros(K, np.int32)
    cl2 = np.zeros(K, np.int32)
    ta_t = np.zeros(4 * N + 8, np.int8)
    ta_c = np.zeros(4 * N + 8, np.int32)
    bon_max = bw * bonus.shape[0]
    NEEDA = need
    NB6 = nb

    found_idx = -1
    found_score = 1e18
    found_cost = -1
    # node 0: start
    n = 0
    for i in range(N):
        S[0, i] = b0[i]
    CN[0] = 0
    hk = _key_hash(b0, CL[0], 0)
    hkey[0] = hk
    slot = np.int64(hk & np.uint64(mask))
    while htab[slot] >= 0:
        slot = (slot + 1) & mask
    htab[slot] = 0
    n = 1
    BEST = np.full(M, 1 << 30, np.int32)   # best cost a stored key was expanded at
    hn = _heap_push(hp, hi, hn, 0.0, 0)
    expanded = 0
    status = 0

    while hn > 0:
        u, hn = _heap_pop(hp, hi, hn)
        cost = COST[u]
        if found_idx >= 0 and cost - bon_max >= found_score:
            continue
        if BEST[u] <= cost:
            continue
        BEST[u] = cost
        expanded += 1
        if expanded > max_nodes:
            status = 2
            break
        ucn = CN[u]
        uax = AXS[u]
        pen_sw = PEN[u]
        if u > 0:
            pen_sw = PEN[u] + switch_pen
        pen_put = PEN[u] + switch_pen
        for i in range(ucn):
            cl[i] = CL[u, i]
        # list of successor generators, inlined:
        # each successor: board in nxt, carrier in cl2 (cn2, ax2), extra cost, pen add, actions ta
        if ucn == 0:
            # ---------------- pick-ups
            for x in range(N):
                v = S[u, x]
                if v == c:
                    # existing chains ending at x
                    for d in range(6):
                        k2 = 1
                        cl2[0] = x
                        p = nb[x, d]
                        while p >= 0 and S[u, p] == g and k2 < K - 1:
                            cl2[k2] = p
                            k2 += 1
                            p = nb[p, d]
                        if p >= 0 and S[u, p] == c and k2 < K:
                            cl2[k2] = p
                            k2 += 1
                            ax2 = (d // 2) * 2
                            _sort_axis(cl2, k2, coords, ax2 // 2)
                            for i in range(N):
                                nxt[i] = S[u, i]
                            r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey,
                                      mask, BEST, hp, hi, hn, HCAP, n, M, nxt, cl2, k2, ax2, cost,
                                      pen_sw, u, ta_t, ta_c, 0,
                                      HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, False)
                            n, na, hn = r
                elif v == g:
                    # bamboo x: chains it forms with existing concrete
                    for i in range(N):
                        tmp[i] = S[u, i]
                    tmp[x] = c
                    made = False
                    for d in range(6):
                        k2 = 1
                        cl2[0] = x
                        p = nb[x, d]
                        while p >= 0 and tmp[p] == g and k2 < K - 1:
                            cl2[k2] = p
                            k2 += 1
                            p = nb[p, d]
                        if p >= 0 and tmp[p] == c and k2 < K:
                            cl2[k2] = p
                            k2 += 1
                            made = True
                            ax2 = (d // 2) * 2
                            _sort_axis(cl2, k2, coords, ax2 // 2)
                            ta_t[0] = 0
                            ta_c[0] = x
                            if cost + 1 <= max_cost:
                                r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab,
                                          hkey, mask, BEST, hp, hi, hn, HCAP, n, M, tmp, cl2, k2, ax2,
                                          cost + 1, pen_sw, u, ta_t,
                                          ta_c, 1, HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, False)
                                n, na, hn = r
                    if not made:
                        # two glass ends on a line with only glass between
                        for d in range(0, 6, 2):
                            k2 = 1
                            cl2[0] = x
                            y = nb[x, d]
                            while y >= 0 and tmp[y] == g and k2 < K:
                                cl2[k2] = y
                                k2 += 1
                                if cost + 2 <= max_cost:
                                    for i in range(N):
                                        nxt[i] = tmp[i]
                                    nxt[y] = c
                                    ta_t[0] = 0
                                    ta_c[0] = x
                                    ta_t[1] = 0
                                    ta_c[1] = y
                                    r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP,
                                              htab, hkey, mask, BEST, hp, hi, hn, HCAP, n, M, nxt, cl2,
                                              k2, d, cost + 2,
                                              pen_sw, u, ta_t, ta_c, 2,
                                              HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, False)
                                    n, na, hn = r
                                y = nb[y, d]
        else:
            # ---------------- slides (+ joins at every position, incl. the start)
            for sign in range(2):
                d = uax if sign == 0 else (uax | 1)
                for i in range(N):
                    cur[i] = S[u, i]
                ccn = ucn
                ccl = cl.copy()
                lead = ccl[ucn - 1] if sign == 0 else ccl[0]
                sid += 1
                add = 0
                nacts = 0
                steps = 0
                while True:
                    # joins from this position
                    if not (sign == 1 and steps == 0):
                        for e in range(2):
                            q = ccl[0] if e == 0 else ccl[ccn - 1]
                            if (cur[q] & 1) == 0:
                                continue
                            for d2 in range(6):
                                rr = nb[q, d2]
                                if rr < 0 or not (cur[rr] == g or cur[rr] == c):
                                    continue
                                inside = False
                                for t in range(ccn):
                                    if ccl[t] == rr:
                                        inside = True
                                if inside:
                                    continue
                                ax2 = (d2 // 2) * 2
                                if ax2 == uax:
                                    # straight ahead only, beyond the end it points at
                                    if (q == ccl[ccn - 1]) != (d2 == uax):
                                        continue
                                jc = 0
                                for i in range(N):
                                    nxt[i] = cur[i]
                                for t in range(nacts):
                                    pass
                                if nxt[rr] == g:
                                    nxt[rr] = c
                                    jc = 1
                                if ax2 == uax:
                                    k2 = ccn + 1
                                    if k2 > K:
                                        continue
                                    if d2 == uax:
                                        for t in range(ccn):
                                            cl2[t] = ccl[t]
                                        cl2[ccn] = rr
                                    else:
                                        cl2[0] = rr
                                        for t in range(ccn):
                                            cl2[t + 1] = ccl[t]
                                else:
                                    k2 = 2
                                    cl2[0] = q
                                    cl2[1] = rr
                                    _sort_axis(cl2, 2, coords, ax2 // 2)
                                tot = cost + add + jc
                                if tot > max_cost:
                                    continue
                                # actions so far in this slide are in ta_*[0:nacts]; append the bamboo
                                ln = nacts
                                if jc == 1:
                                    ta_t[ln] = 0
                                    ta_c[ln] = rr
                                    ln += 1
                                if _goal(nxt, kind, need, target, nb, g, c):
                                    sc = tot - _gain(nxt, bonus, bw)
                                    if sc < found_score:
                                        r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP,
                                                  htab, hkey, mask, BEST, hp, hi, hn, HCAP, n, M, nxt, cl2,
                                                  k2, ax2, tot, PEN[u], u, ta_t, ta_c, ln, HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, True)
                                        n, na, hn = r
                                        found_idx = n - 1
                                        found_score = sc
                                        found_cost = tot
                                    continue
                                r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab,
                                          hkey, mask, BEST, hp, hi, hn, HCAP, n, M, nxt, cl2, k2, ax2,
                                          tot, PEN[u], u, ta_t, ta_c, ln, HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, False)
                                n, na, hn = r
                    # one more slide step
                    if not click_into(nb, cur, lead, nxt, pbuf, plen, pdir, wt, wv):
                        break
                    # cells written this click; charge newly occupied other-colour cells
                    nw = 0
                    for t in range(6 * MAXLEN):
                        pass
                    # recompute written set by diff of the moved chains' destinations
                    for i in range(N):
                        if cur[i] == 0 and nxt[i] != 0 and stamp[i] != sid:
                            stamp[i] = sid
                            add += price[i]
                    newlead = nb[lead, d]
                    if newlead < 0 or not (nxt[newlead] == g or nxt[newlead] == c):
                        break
                    # the carrier: from the new lead back to the next concrete block
                    k2 = 1
                    cl2[0] = newlead
                    p = nb[newlead, d ^ 1]
                    while p >= 0 and (nxt[p] == g or nxt[p] == c) and k2 < K:
                        cl2[k2] = p
                        k2 += 1
                        if nxt[p] == c:
                            break
                        p = nb[p, d ^ 1]
                    if k2 < 2:
                        break
                    _sort_axis(cl2, k2, coords, uax // 2)
                    ta_t[nacts] = 1
                    ta_c[nacts] = lead
                    nacts += 1
                    lead = newlead
                    steps += 1
                    for i in range(N):
                        cur[i] = nxt[i]
                    ccn = k2
                    for t in range(k2):
                        ccl[t] = cl2[t]
                    tot = cost + add
                    if tot > max_cost:
                        break
                    if _goal(cur, kind, need, target, nb, g, c):
                        sc = tot - _gain(cur, bonus, bw)
                        if sc < found_score:
                            r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey,
                                      mask, BEST, hp, hi, hn, HCAP, n, M, cur, ccl, ccn, uax, tot, PEN[u], u,
                                      ta_t, ta_c, nacts, HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, True)
                            n, na, hn = r
                            found_idx = n - 1
                            found_score = sc
                            found_cost = tot
                        continue
                    r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey, mask,
                              BEST, hp, hi, hn, HCAP, n, M, cur, ccl, ccn, uax, tot, PEN[u], u, ta_t, ta_c,
                              nacts, HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, False)
                    n, na, hn = r
                    if n >= M - 2 or na >= ACAP - 4 * N:
                        break
            # ---------------- corner clicks at the ends
            for e in range(2):
                q = cl[0] if e == 0 else cl[ucn - 1]
                if (S[u, q] & 1) == 0:
                    continue
                for i in range(N):
                    cur[i] = S[u, i]
                # count movable chains at q
                movable = 0
                for d in range(6):
                    p = nb[q, d]
                    while p >= 0 and cur[p] == g:
                        p = nb[p, d]
                    if p >= 0 and cur[p] == c:
                        dest = nb[q, d ^ 1]
                        if dest >= 0 and cur[dest] == 0:
                            movable += 1
                if movable < 2:
                    continue
                if not click_into(nb, cur, q, nxt, pbuf, plen, pdir, wt, wv):
                    continue
                sid += 1
                add = 0
                for i in range(N):
                    if cur[i] == 0 and nxt[i] != 0 and stamp[i] != sid:
                        stamp[i] = sid
                        add += price[i]
                tot = cost + add
                if tot > max_cost:
                    continue
                ta_t[0] = 1
                ta_c[0] = q
                if _goal(nxt, kind, need, target, nb, g, c):
                    sc = tot - _gain(nxt, bonus, bw)
                    if sc < found_score:
                        r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey, mask,
                                  BEST, hp, hi, hn, HCAP, n, M, nxt, cl2, 0, 0, tot, PEN[u], u, ta_t, ta_c, 1,
                                  HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, True)
                        n, na, hn = r
                        found_idx = n - 1
                        found_score = sc
                        found_cost = tot
                    continue
                r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey, mask, BEST,
                          hp, hi, hn, HCAP, n, M, nxt, cl2, 0, 0, tot, PEN[u], u, ta_t, ta_c, 1, HM, HC, HMIN, NEEDA, EXMIN, NB6,
                          w_dist, cnt_w, g, c, False)
                n, na, hn = r
            # ---------------- put the chain down (pick up another next)
            for i in range(N):
                nxt[i] = S[u, i]
            r = _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey, mask, BEST, hp,
                      hi, hn, HCAP, n, M, nxt, cl2, 0, 0, cost, pen_put, u, ta_t, ta_c, 0,
                      HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c, False)
            n, na, hn = r
        if n >= M - 2 or na >= ACAP - 4 * N or hn >= HCAP - 4 * N:
            status = 2
            break
    return found_idx, found_cost, status, PAR, AS, AL, AT, AC, n, S, CL, CN, AXS, COST


@njit(cache=True)
def _push(S, CL, CN, AXS, COST, PEN, PAR, AS, AL, AT, AC, na, ACAP, htab, hkey, mask, BEST, hp, hi, hn,
          HCAP, n, M, board, cl2, k2, ax2, cost, pen, u, ta_t, ta_c, nact, HM, HC, HMIN, NEEDA, EXMIN, NB6, w_dist, cnt_w, g, c,
          force):
    """Store (board, carrier) if new or cheaper; queue it unless it is a recorded goal."""
    if n >= M - 1 or na + nact >= ACAP or hn >= HCAP - 1:
        return n, na, hn
    hk = _key_hash(board, cl2, k2)
    slot = np.int64(hk & np.uint64(mask))
    idx = -1
    while True:
        j = htab[slot]
        if j < 0:
            break
        if hkey[j] == hk and CN[j] == k2:
            same = True
            for i in range(board.shape[0]):
                if S[j, i] != board[i]:
                    same = False
                    break
            if same:
                for t in range(k2):
                    if CL[j, t] != cl2[t]:
                        same = False
                        break
            if same:
                idx = j
                break
        slot = (slot + 1) & mask
    if idx >= 0:
        if COST[idx] <= cost and not force:
            return n, na, hn
    else:
        idx = n
        n += 1
        for i in range(board.shape[0]):
            S[idx, i] = board[i]
        for t in range(k2):
            CL[idx, t] = cl2[t]
        CN[idx] = k2
        hkey[idx] = hk
        htab[slot] = idx
    AXS[idx] = ax2
    COST[idx] = cost
    PEN[idx] = pen
    PAR[idx] = u
    AS[idx] = na
    AL[idx] = nact
    for t in range(nact):
        AT[na + t] = ta_t[t]
        AC[na + t] = ta_c[t]
    na += nact
    if not force:
        prio = cost + pen + w_dist * _h(HM, HC, HMIN, NEEDA, EXMIN, NB6, board, cl2, k2, ax2, g, c, cnt_w)
        hn = _heap_push(hp, hi, hn, prio, idx)
    return n, na, hn


def plan_nb(lv, s, col, goal_kind, need, target, dead, price_arr, max_cost, max_nodes, bonus, bw,
            switch_pen, w_dist, wall, frontier=0):
    """Python wrapper: returns (cost, actions) or None (status in plan_nb.status)."""
    if not hasattr(lv, 'nb_np'):
        lv.nb_np = np.array(lv.nb, np.int32)
    if not hasattr(lv, 'coords_np'):
        lv.coords_np = np.array(lv.coord, np.int32)
    b = bytearray(len(s))
    for i, v in enumerate(s):
        if v and cw.color_of(v) == col:
            b[i] = v
        elif i in dead:
            b[i] = wall
    b0 = np.frombuffer(bytes(b), np.uint8).copy()
    g = (col + 1) * 2
    price_np = np.asarray(price_arr, np.int32)
    tgt = -1 if target is None else int(target)
    if COMPASS:
        HM, HC, HMIN, EXMIN = goal_maps(lv, b0, g, g + 1, goal_kind, need, tgt, price_np)
    else:
        HM, HC, HMIN = np.zeros((0, len(s), 3)), np.zeros(0, np.int32), np.zeros((0, len(s)))
        EXMIN = np.zeros((len(s), 3))
    fi, fc, status, PAR, AS, AL, AT, AC, n, S, CL, CN, AXS, COST = search(
        lv.nb_np, lv.coords_np, b0, g, g + 1, price_np, goal_kind,
        np.array(sorted(need), np.int32), tgt,
        np.array(sorted(bonus), np.int32), float(bw), int(max_cost), int(max_nodes), float(switch_pen),
        float(w_dist), HM, HC, HMIN, EXMIN, float(CNT_W))
    plan_nb.status = {0: 'exhausted', 2: 'cap'}.get(int(status), str(status))
    plan_nb.nodes = int(n)

    def path(u):
        acts = []
        u = int(u)
        while PAR[u] >= 0:
            a = [('b' if AT[AS[u] + t] == 0 else 'c', int(AC[AS[u] + t])) for t in range(AL[u])]
            acts = a + acts
            u = int(PAR[u])
        return acts

    plan_nb.frontier = []
    if fi < 0 and frontier > 0 and n > 1:
        # the most advanced positions reached (bamboo + w * estimate), one per distinct board
        H = _h_all(S, CL, CN, AXS, n, HM, HC, HMIN, np.array(sorted(need), np.int32), EXMIN, lv.nb_np, g, g + 1)
        h0 = H[0]
        score = COST[:n] + w_dist * H
        seen = {S[0].tobytes()}
        for u in np.argsort(score, kind='stable'):
            if H[u] >= h0:
                continue
            key = S[u].tobytes()
            if key in seen:
                continue
            seen.add(key)
            plan_nb.frontier.append((float(score[u]), int(COST[u]), float(H[u]), path(u), S[u].copy()))
            if len(plan_nb.frontier) >= frontier:
                break
        plan_nb.h0 = float(h0)
    if fi < 0:
        return None
    return int(fc), path(fi)


@njit(cache=True)
def _h_all(S, CL, CN, AXS, n, HM, HC, HMIN, NEEDA, EXMIN, NB6, g, c):
    H = np.empty(n)
    for i in range(n):
        H[i] = _h(HM, HC, HMIN, NEEDA, EXMIN, NB6, S[i], CL[i], CN[i], AXS[i], g, c, 0.0)
    return H


def progressive(lv, s, col, goal_kind, need, target, dead, price_arr, budget, max_nodes, wall,
                beam=3, rounds=8, leg=12, w_dist=1.0, switch_pen=2.0, log=None):
    """Search in legs: when one search (cost limit `leg`, `max_nodes` positions) does not reach the
    goal, restart from the `beam` most advanced positions it reached - each a new board with its own
    freshly computed compass (pivots that were placed now count).  Returns (cost, actions) or None.
    Positions are kept as one-colour boards: other colours a leg moved into are treated as cleared
    (they are priced like in a single search)."""
    def full(b1, base):
        out = bytearray(base)
        for i in range(len(out)):
            if out[i] and cw.color_of(out[i]) == col:
                out[i] = 0
        for i, v in enumerate(b1):
            if v and v != wall:
                out[i] = v
        return bytes(out)

    frontier = [(0.0, 0, [], s)]
    best = None
    for rnd in range(rounds):
        cands = []
        for sc0, c0, a0, s0 in frontier:
            lim = min(leg, budget - c0)
            if best is not None:
                lim = min(lim, best[0] - c0 - 1)
            if lim < 0:
                continue
            r = plan_nb(lv, s0, col, goal_kind, need, target, dead, price_arr, lim, max_nodes, [], 0.0,
                        switch_pen, w_dist, wall, frontier=beam)
            if r:
                if best is None or c0 + r[0] < best[0]:
                    best = (c0 + r[0], a0 + r[1])
                continue
            for sc, c1, h1, a1, b1 in plan_nb.frontier:
                cands.append((c0 + c1 + w_dist * h1, c0 + c1, a0 + a1, full(b1, s0)))
        if log:
            log('  round %d: %d searches, best so far %s, %d candidates%s' % (
                rnd + 1, len(frontier), best and best[0], len(cands),
                (', top estimate %.1f (cost %d)' % (min(cands)[0], min(cands)[1])) if cands else ''))
        if best is not None:
            return best
        seen, frontier = set(), []
        for cand in sorted(cands, key=lambda t: (t[0], t[1])):
            if cand[3] in seen:
                continue
            seen.add(cand[3])
            frontier.append(cand)
            if len(frontier) >= beam:
                break
        if not frontier:
            break
    return best
