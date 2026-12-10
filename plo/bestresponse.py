"""Best response for one seat against everyone else's fixed average strategy.

How it works:
1. Backward induction over the seat's information sets (tree node + own hand class). The seat's nodes are
   grouped by height (0 = no later decision of the seat below). For height 0, 1, 2, ... a training pass
   estimates every action's value at every information set of that height, with later decisions already
   fixed to their best responses, and picks the best action per information set. Choices are made once
   per information set from pooled samples, never per deal, so they cannot depend on hidden cards.
2. Rare spots: everyone else's actions are drawn from avg mixed with uniform (share `eps`), and each
   sample carries the importance weight natural / proposal probability. An information set is "priced"
   only if its effective sample size (sum w)^2 / sum w^2 reaches `min_ess`; unpriced ones keep avg.
   Even when priced, the seat switches away from avg only to an action whose paired gain over the avg mix
   (all actions are scored on the same deals) exceeds `z` standard errors, or `z_rare` for an action avg
   plays less than RARE of the time. Without this, PLO's large pots make per-hand estimates so noisy that
   "best" is often noise and the policy loses on fresh deals. Rare actions get the stricter bar because
   thousands of them are tested and, at two standard errors, some passed by luck and lost on fresh deals.
   Each height uses its own training deals, so a choice is never scored on the deals that chose the
   later decisions below it. With more samples the rule converges to the plain best response.
3. Held-out check (the primary result): the chosen policy is played against avg on fresh deals with
   natural sampling, paired with avg itself on the same cards and the same random draws. That is an unbiased estimate of what the
   policy gains, hence a lower bound on the best-response gain, with a 95% interval.
4. In-sample gain (reported separately): the gain measured on the training deals that chose the
   policy. Biased upward; never the headline.
"""
import numpy as np

from plo import kernel

MIN_ESS = 30          # effective samples an information set needs before its best action is trusted
Z = 2.0               # standard errors a switch away from avg must clear
Z_RARE = 3.0          # ... when the action is one avg plays less than RARE of the time
RARE = 0.05           # a policy action that avg plays less often than this counts as a "rare branch"
OWN_REACH_BUCKETS = (0.0, 0.01, 0.1, 0.5, 1.01)


def max_decisions(flat):
    """Most decisions on any path from the root to a terminal."""
    def visit(node):
        first = flat.node_first[node]
        below = 0
        for j in range(flat.node_nact[node]):
            ch = flat.act_child[first + j]
            if ch >= 0:
                below = max(below, visit(ch))
        return below + 1
    return visit(0)


def heights(flat, seat):
    """Height of each of the seat's nodes (-1 for other players' nodes)."""
    h = np.full(len(flat.node_nact), -1, np.int64)

    def visit(node):
        below = -1
        first = flat.node_first[node]
        for j in range(flat.node_nact[node]):
            ch = flat.act_child[first + j]
            if ch >= 0:
                below = max(below, visit(ch))
        if flat.node_player[node] == seat:
            h[node] = below + 1
            return h[node]
        return below
    visit(0)
    return h


class _Tables:
    def __init__(self, flat, chunks):
        nn, cols = len(flat.node_nact), flat.n_columns
        self.qsum = np.zeros((flat.n_actions, cols))
        self.d2sum = np.zeros((flat.n_actions, cols))
        self.wsum, self.w2sum, self.msum = (np.zeros((nn, cols)) for _ in range(3))
        self.vcnt = np.zeros((nn, cols), np.int32)
        self.wmax = np.zeros((nn, cols), np.float32)
        self.out = np.zeros((chunks, 2))

    def clear(self):
        for a in (self.qsum, self.d2sum, self.wsum, self.w2sum, self.msum, self.vcnt, self.wmax, self.out):
            a.fill(0)


def _ci(total, total_sq, n):
    mean = total / n
    return mean, 1.96 * max(total_sq / n - mean * mean, 0.0) ** 0.5 / n ** 0.5


def best_response(s, seat, train_deals, eval_deals, eps=0.1, min_ess=MIN_ESS, z=Z, z_rare=Z_RARE, seed=0, avg=None,
                  chunks=96):
    """Returns the policy (node, class) -> action (-1 = keep avg) and a report dict. Values per 100 hands."""
    flat = s.flat
    avg = s.average() if avg is None else avg
    tree = flat.tree_arrays()
    h = heights(flat, seat)
    pol = np.full((len(flat.node_nact), flat.n_columns), -1, np.int8)
    t = _Tables(flat, chunks)
    per = max(1, train_deals // chunks)
    n_train = per * chunks
    base = 20_000_000 + 1_000_000 * seed + 10_000 * seat
    assert chunks <= 1000 and h.max() < 10        # height offsets stay inside this seat's 10,000 seeds

    def train(policy, level):
        t.clear()
        kernel.run_brq(s.game, flat.n_players, tree, s.val, avg, policy, eps, s.ctab, seat, chunks, per,
                       base + 1000 * level,
                       t.qsum, t.d2sum, t.wsum, t.w2sum, t.msum, t.vcnt, t.wmax, t.out)
        return t.out[:, 0].sum() / n_train

    avg_value_in_sample = None
    for level in range(h.max() + 1):
        v = train(pol, level)
        if level == 0:
            avg_value_in_sample = v          # pol is still all avg here
        for node in np.flatnonzero(h == level):
            f, k = flat.node_first[node], flat.node_nact[node]
            w = np.maximum(t.wsum[node], 1e-300)
            ess = t.wsum[node] ** 2 / np.maximum(t.w2sum[node], 1e-300)
            q = t.qsum[f:f + k] / w
            gain = q - (avg[f:f + k] * q).sum(axis=0)            # each action's paired gain over the avg mix
            se = np.sqrt(np.maximum(t.d2sum[f:f + k] / w - gain ** 2, 0.0) / np.maximum(ess, 1e-300))
            bar = np.where(avg[f:f + k] < RARE, z_rare, z)
            supported = np.where((gain > bar * se) & (ess >= min_ess), gain, -np.inf)
            best = supported.argmax(axis=0)
            ok = np.isfinite(supported.max(axis=0))
            pol[node, ok] = best[ok]
    br_value_in_sample = train(pol, 0)                # same deals as avg_value_in_sample

    # held-out: fresh deals, natural sampling
    per_e = max(1, eval_deals // chunks)
    n_eval = per_e * chunks
    out = np.zeros((chunks, 5))
    kernel.run_eval(s.game, flat.n_players, tree, s.val, avg, pol, s.ctab, seat, chunks, per_e,
                    900_000_000 + 1_000_000 * seed + 10_000 * seat, RARE, max_decisions(flat), out)
    gain, ci = _ci(out[:, 0].sum(), out[:, 1].sum(), n_eval)
    rare_gain, rare_ci = _ci(out[:, 2].sum(), out[:, 4].sum(), n_eval)

    report = dict(
        seat=int(seat), train_deals=n_train, eval_deals=n_eval, eps=eps, min_ess=min_ess, z=z, z_rare=z_rare,
        seed=seed, method="v2: own training deals per height, common random numbers in the held-out check",
        held_out=dict(gain=100 * gain, ci95=100 * ci,
                      label="held-out: unbiased for the policy found, so a lower bound on the best-response gain"),
        in_sample=dict(gain=100 * (br_value_in_sample - avg_value_in_sample),
                       label="in-sample: biased upward (the same deals chose and scored the policy)"),
        rare_branch=dict(deal_share=out[:, 3].sum() / n_eval, gain=100 * rare_gain, ci95=100 * rare_ci,
                         label=f"part of the held-out gain from deals where the policy took an action avg plays "
                               f"less than {RARE:.0%} of the time"),
        **_coverage(flat, avg, pol, h, t, n_train, min_ess))
    return pol, report


def _coverage(flat, avg, pol, h, t, n, min_ess):
    nodes = np.flatnonzero(h >= 0)
    mass = t.msum[nodes] / n                      # natural chance of facing this decision (all players' reach)
    reach = t.wsum[nodes] / n                     # natural reach from cards and the others' play (own play excluded)
    sampled = t.vcnt[nodes] / n                   # how often the proposal actually got there
    ess = t.wsum[nodes] ** 2 / np.maximum(t.w2sum[nodes], 1e-300)
    priced = ess >= min_ess
    own = np.where(t.wsum[nodes] > 0, t.msum[nodes] / np.maximum(t.wsum[nodes], 1e-300), 0.0)
    rare_pick = np.zeros_like(priced)
    switched = pol[nodes] >= 0
    for i, node in enumerate(nodes):
        f = flat.node_first[node]
        p = pol[node]
        chosen = avg[f + np.maximum(p, 0), np.arange(flat.n_columns)]
        rare_pick[i] = (p >= 0) & (chosen < RARE)
    total = mass.sum()
    order = np.argsort(ess, axis=None)
    cum = np.cumsum(mass.ravel()[order])
    median_ess = float(ess.ravel()[order][np.searchsorted(cum, total / 2)]) if total > 0 else 0.0
    levels = []
    for level in range(h.max() + 1):
        sel = h[nodes] == level
        m = mass[sel]
        levels.append(dict(height=level, nodes=int(sel.sum()), decision_share=float(m.sum() / total),
                           priced_share=float(m[priced[sel]].sum() / max(m.sum(), 1e-300)),
                           natural_reach=float(reach[sel].sum()), sampled_reach=float(sampled[sel].sum())))
    buckets = []
    lo_hi = list(zip(OWN_REACH_BUCKETS[:-1], OWN_REACH_BUCKETS[1:]))
    for lo, hi in lo_hi:
        sel = (own >= lo) & (own < hi) & (reach > 0)
        m = mass[sel]
        buckets.append(dict(own_reach=f"{lo:.0%}-{min(hi, 1):.0%}", cells=int(sel.sum()),
                            decision_share=float(m.sum() / total),
                            priced_share=float(m[priced[sel]].sum() / max(m.sum(), 1e-300)),
                            rare_pick_cells=int(rare_pick[sel].sum())))
    visits = t.vcnt[nodes].sum()
    return dict(
        coverage=dict(priced_decision_share=float(mass[priced].sum() / total), median_ess_by_decision=median_ess,
                      switched_decision_share=float(mass[switched].sum() / total),
                      decisions_per_deal=float(total),
                      label="share of the seat's naturally occurring decision probability whose information set "
                            f"has effective sample size >= {min_ess}"),
        weights=dict(mean_weight_per_visit=float(t.wsum[nodes].sum() / max(visits, 1)),
                     max_weight=float(t.wmax[nodes].max()), ess_per_visit=float(ess.sum() / max(visits, 1))),
        levels=levels, own_reach_buckets=buckets)
