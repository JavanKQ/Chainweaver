"""Compiled (Numba) core for the Chainweaver solver.

Everything here works on numpy arrays:
  nb      int32[N, 6]  neighbour cell per direction (-1 = none); opposite direction = d ^ 1
  state   uint8[N]     0 = empty, else (color+1)*2 + concrete

The search kernel is a bucketed Dijkstra over bamboo cost (clicks cost 0) with a
fixed-size state store, so its memory use is decided up front and can never grow.
"""
import numpy as np
from numba import njit

RED_COLOR = 5                      # index of 'r' in cw.COLORS
RED_GLASS = (RED_COLOR + 1) * 2
RED_CONC = RED_GLASS + 1
MAXLEN = 128                       # longest chain considered

GOAL_WIN, GOAL_CLEAR, GOAL_REPLAY, GOAL_EMPTY, GOAL_EMPTY_REDS_BACK = 0, 1, 2, 3, 4
# EMPTY: cells hold nothing; EMPTY_REDS_BACK: cells hold nothing AND every red is exactly where red_target has it


@njit(cache=True)
def is_red(v):
    return v == RED_GLASS or v == RED_CONC


@njit(cache=True)
def click_into(nb, st, x, out, pbuf, plen, pdir, wt, wv):
    """Writes the result of clicking x into `out`.  Returns False if nothing moves or two
    chains would push different blocks into the same cell."""
    v = st[x]
    if v == 0 or (v & 1) == 0:
        return False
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
        return False
    for i in range(st.shape[0]):
        out[i] = st[i]
    for c in range(nch):
        for i in range(plen[c]):
            out[pbuf[c, i]] = 0
    nw = 0
    for c in range(nch):
        md = pdir[c]
        for i in range(plen[c]):
            q = pbuf[c, i]
            t = nb[q, md]
            val = st[q]
            for j in range(nw):
                if wt[j] == t and wv[j] != val:
                    return False
            wt[nw] = t
            wv[nw] = val
            nw += 1
    for j in range(nw):
        out[wt[j]] = wv[j]
    return True


@njit(cache=True)
def hash_state(st):
    h = np.uint64(1469598103934665603)
    for i in range(st.shape[0]):
        h ^= np.uint64(st[i])
        h *= np.uint64(1099511628211)
    return h


@njit(cache=True)
def is_win(st, targets):
    for t in targets:
        if st[t] == RED_CONC:
            return True
    return False


@njit(cache=True)
def replay_wins(nb, st, tail_t, tail_c, targets, tmp, tmp2, pbuf, plen, pdir, wt, wv):
    """Replays a fixed action list from st; True if every action is legal and it ends in a win."""
    for i in range(st.shape[0]):
        tmp[i] = st[i]
    for k in range(tail_t.shape[0]):
        x = tail_c[k]
        if tail_t[k] == 0:          # bamboo
            v = tmp[x]
            if v == 0 or (v & 1) == 1:
                return False
            tmp[x] = v | 1
        else:
            if not click_into(nb, tmp, x, tmp2, pbuf, plen, pdir, wt, wv):
                return False
            for i in range(tmp.shape[0]):
                tmp[i] = tmp2[i]
    return is_win(tmp, targets)


@njit(cache=True)
def goal_ok(nb, st, kind, need, protect, base_bad, red_target, tail_t, tail_c, targets,
            tmp, tmp2, pbuf, plen, pdir, wt, wv):
    if kind == GOAL_WIN:
        return is_win(st, targets)
    if kind == GOAL_EMPTY:
        for k in need:
            if st[k] != 0:
                return False
        return True
    if kind == GOAL_EMPTY_REDS_BACK:
        for k in need:
            if st[k] != 0:
                return False
        for i in range(st.shape[0]):
            a = st[i]
            b = red_target[i]
            if (is_red(a) or is_red(b)) and a != b:
                return False
        return True
    if kind == GOAL_CLEAR:
        for k in need:
            v = st[k]
            if v != 0 and not is_red(v):
                return False
        bad = 0
        for k in protect:
            v = st[k]
            if v != 0 and not is_red(v):
                bad += 1
        return bad <= base_bad
    # GOAL_REPLAY: reds exactly as in red_target, then the fixed tail must still win
    for i in range(st.shape[0]):
        a = st[i]
        b = red_target[i]
        if (is_red(a) or is_red(b)) and a != b:
            return False
    return replay_wins(nb, st, tail_t, tail_c, targets, tmp, tmp2, pbuf, plen, pdir, wt, wv)


@njit(cache=True)
def _find(S, hkey, htab, st, h, mask):
    slot = np.int64(h & np.uint64(mask))
    while True:
        idx = htab[slot]
        if idx < 0:
            return -1, slot
        if hkey[idx] == h:
            same = True
            for i in range(st.shape[0]):
                if S[idx, i] != st[i]:
                    same = False
                    break
            if same:
                return idx, slot
        slot = (slot + 1) & mask


@njit(cache=True)
def search(nb, start, box, max_cost, max_states, kind, need, protect, base_bad, allow_red,
           red_target, tail_t, tail_c, targets, kbest, penalty):
    """Bucketed Dijkstra over bamboo cost.  Moves: clicks on concrete cells in `box`
    (red only if allow_red) and bamboo uses in `box` that immediately create a chain end.
    Returns (status, n_goals, goal_idx, goal_cost, S, parent, a1t, a1c, a2t, a2c, n_states).
    status: 0 = search space exhausted, 1 = found kbest goals, 2 = state cap reached."""
    N = start.shape[0]
    S = np.zeros((max_states, N), np.uint8)
    cost = np.zeros(max_states, np.int32)
    parent = np.full(max_states, -1, np.int32)
    a1t = np.full(max_states, -1, np.int8)
    a1c = np.full(max_states, -1, np.int32)
    a2t = np.full(max_states, -1, np.int8)
    a2c = np.full(max_states, -1, np.int32)
    hkey = np.zeros(max_states, np.uint64)
    hsize = 1
    while hsize < 2 * max_states:
        hsize *= 2
    htab = np.full(hsize, -1, np.int32)
    mask = np.int64(hsize - 1)
    qcap = 3 * max_states
    qidx = np.zeros(qcap, np.int32)
    qnext = np.full(qcap, -1, np.int32)
    head = np.full(max_cost + 3, -1, np.int32)
    tailp = np.full(max_cost + 3, -1, np.int32)
    nq = 0

    pbuf = np.zeros((6, MAXLEN), np.int32)
    plen = np.zeros(6, np.int32)
    pdir = np.zeros(6, np.int32)
    wt = np.zeros(6 * MAXLEN, np.int32)
    wv = np.zeros(6 * MAXLEN, np.uint8)
    tmp = np.zeros(N, np.uint8)
    tmp2 = np.zeros(N, np.uint8)
    nxt = np.zeros(N, np.uint8)
    boxm = np.zeros(N, np.bool_)
    for bi in range(box.shape[0]):
        boxm[box[bi]] = True
    goal_idx = np.full(kbest, -1, np.int32)
    goal_cost = np.full(kbest, -1, np.int32)
    ngoal = 0

    for i in range(N):
        S[0, i] = start[i]
    h = hash_state(start)
    hkey[0] = h
    _, slot = _find(S, hkey, htab, start, h, mask)
    htab[slot] = 0
    n = 1
    qidx[0] = 0
    head[0] = 0
    tailp[0] = 0
    nq = 1
    status = 0

    for c in range(max_cost + 1):
        e = head[c]
        while e >= 0:
            ce = e
            u = qidx[ce]
            expand = cost[u] == c
            if expand:
                cur = S[u]
                if goal_ok(nb, cur, kind, need, protect, base_bad, red_target, tail_t, tail_c, targets,
                           tmp, tmp2, pbuf, plen, pdir, wt, wv):
                    goal_idx[ngoal] = u
                    goal_cost[ngoal] = c
                    ngoal += 1
                    if ngoal >= kbest:
                        return 1, ngoal, goal_idx, goal_cost, S, parent, a1t, a1c, a2t, a2c, n
                    expand = False
            if expand:
                # ---- generate successors
                for bi in range(box.shape[0]):
                    x = box[bi]
                    v = cur[x]
                    if v == 0:
                        continue
                    vr = is_red(v)
                    if vr and not allow_red:
                        continue
                    for variant in range(3):
                        nc = c
                        t1 = -1
                        c1 = -1
                        t2 = -1
                        c2 = -1
                        ok = False
                        if variant == 0:
                            if (v & 1) == 1 and click_into(nb, cur, x, nxt, pbuf, plen, pdir, wt, wv):
                                ok = True
                                t1 = 1
                                c1 = x
                                # entering a penalised cell (e.g. a blocker in a red-only search) costs extra
                                for i in range(N):
                                    if cur[i] == 0 and nxt[i] != 0:
                                        nc += penalty[i]
                        elif (v & 1) == 0:
                            g = v
                            cc = v | 1
                            if variant == 1:
                                # single bamboo: x becomes a chain end with existing matching concrete
                                for d in range(6):
                                    p = nb[x, d]
                                    while p >= 0 and cur[p] == g:
                                        p = nb[p, d]
                                    if p >= 0 and cur[p] == cc:
                                        ok = True
                                        break
                                if ok:
                                    for i in range(N):
                                        nxt[i] = cur[i]
                                    nxt[x] = cc
                                    nc = c + 1
                                    t1 = 0
                                    c1 = x
                            else:
                                # pairs: x and p on one line (positive directions), only matching glass between
                                for d in range(0, 6, 2):
                                    p = nb[x, d]
                                    while p >= 0 and cur[p] == g:
                                        if boxm[p] and c + 2 <= max_cost:
                                            for i in range(N):
                                                nxt[i] = cur[i]
                                            nxt[x] = cc
                                            nxt[p] = cc
                                            st2 = _push(S, hkey, htab, mask, cost, parent, a1t, a1c, a2t, a2c,
                                                        qidx, qnext, head, tailp, nxt, c + 2, u, 0, x, 0, p, n, nq,
                                                        max_states, qcap)
                                            if st2[0] < 0:
                                                return 2, ngoal, goal_idx, goal_cost, S, parent, a1t, a1c, a2t, a2c, n
                                            n = st2[0]
                                            nq = st2[1]
                                        p = nb[p, d]
                                ok = False
                        if ok and nc <= max_cost:
                            st2 = _push(S, hkey, htab, mask, cost, parent, a1t, a1c, a2t, a2c,
                                        qidx, qnext, head, tailp, nxt, nc, u, t1, c1, t2, c2, n, nq,
                                        max_states, qcap)
                            if st2[0] < 0:
                                return 2, ngoal, goal_idx, goal_cost, S, parent, a1t, a1c, a2t, a2c, n
                            n = st2[0]
                            nq = st2[1]
            # read the next entry only now: entries appended while expanding must be seen
            e = qnext[ce]
    return 0, ngoal, goal_idx, goal_cost, S, parent, a1t, a1c, a2t, a2c, n


@njit(cache=True)
def _push(S, hkey, htab, mask, cost, parent, a1t, a1c, a2t, a2c, qidx, qnext, head, tailp,
          st, c, u, t1, c1, t2, c2, n, nq, max_states, qcap):
    h = hash_state(st)
    idx, slot = _find(S, hkey, htab, st, h, mask)
    if idx >= 0:
        if cost[idx] <= c:
            return np.array([n, nq], np.int64)
    else:
        if n >= max_states:
            return np.array([-1, nq], np.int64)
        idx = n
        n += 1
        for i in range(st.shape[0]):
            S[idx, i] = st[i]
        hkey[idx] = h
        htab[slot] = idx
    cost[idx] = c
    parent[idx] = u
    a1t[idx] = t1
    a1c[idx] = c1
    a2t[idx] = t2
    a2c[idx] = c2
    if nq >= qcap:
        return np.array([-1, nq], np.int64)
    qidx[nq] = idx
    qnext[nq] = -1
    if head[c] < 0:
        head[c] = nq
    else:
        qnext[tailp[c]] = nq
    tailp[c] = nq
    nq += 1
    return np.array([n, nq], np.int64)


# --------------------------------------------------------------------------- python wrapper
def run_search(lv, start, box, max_cost, mem_mb=1200, max_states=None, kind=GOAL_CLEAR,
               need=(), protect=(), allow_red=False, red_target=None, tail=(), kbest=1, penalty=None):
    """Returns (status, results) where results = [(cost, actions, end_state_bytes), ...]."""
    N = lv.n
    per_state = N + 40
    cap = int(mem_mb * 1e6 / per_state)          # hard memory ceiling
    cap = min(cap, max_states or 2_000_000)
    if not hasattr(lv, 'nb_np'):
        lv.nb_np = np.array(lv.nb, np.int32)
    nb = lv.nb_np
    st0 = np.frombuffer(bytes(start), np.uint8).copy()
    boxa = np.array(sorted(box), np.int32)
    needa = np.array(sorted(need), np.int32)
    prota = np.array(sorted(set(protect) - set(need)), np.int32)
    base_bad = int(sum(1 for k in prota if st0[k] and not is_red(st0[k])))
    rt = np.frombuffer(bytes(red_target), np.uint8).copy() if red_target is not None else st0.copy()
    tt = np.array([0 if a == 'b' else 1 for a, _ in tail], np.int8)
    tc = np.array([x for _, x in tail], np.int32)
    tg = np.array(lv.targets, np.int32)
    pen = np.zeros(N, np.int32) if penalty is None else np.asarray(penalty, np.int32)
    res = search(nb, st0, boxa, int(max_cost), cap, kind, needa, prota, base_bad, bool(allow_red),
                 rt, tt, tc, tg, int(kbest), pen)
    status, ngoal, gidx, gcost, S, parent, a1t, a1c, a2t, a2c, n = res
    out = []
    for g in range(ngoal):
        u = int(gidx[g])
        acts = []
        while parent[u] >= 0:
            step = []
            if a1t[u] >= 0:
                step.append(('b' if a1t[u] == 0 else 'c', int(a1c[u])))
            if a2t[u] >= 0:
                step.append(('b' if a2t[u] == 0 else 'c', int(a2c[u])))
            acts = step + acts
            u = int(parent[u])
        out.append((int(gcost[g]), acts, bytes(S[int(gidx[g])])))
    return {0: 'exhausted', 1: 'found', 2: 'state cap'}[int(status)], out, int(n)
