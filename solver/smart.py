"""Smarter search layer on top of the compiled engine."""
import time
import cw
import engine as E


def improve_window(lv, acts, i, j, radius=2, mem_mb=1200, max_states=None):
    """Redo acts[i:j] with fewer bamboo, accepted only if acts[j:] still replays to a win."""
    states, used, err = cw.replay(lv, lv.init, acts)
    if err or not cw.won(lv, states[-1]):
        raise RuntimeError('plan does not replay to a win: %s' % err)
    win_cost = sum(1 for a, _ in acts[i:j] if a == 'b')
    if win_cost == 0:
        return 'empty', None
    touched = {x for _, x in acts[i:j]}
    for k in range(i, j):
        touched |= {c for c in range(lv.n) if states[k][c] != states[k + 1][c]}
    box = cw.near(lv, touched, radius)
    status, res, n = E.run_search(lv, states[i], box, win_cost - 1, mem_mb, max_states,
                                  kind=E.GOAL_REPLAY, allow_red=True, red_target=states[j], tail=acts[j:])
    if res:
        c, new, _ = res[0]
        return status, (acts[:i] + new + acts[j:], win_cost - c, n)
    return status, (None, 0, n)
