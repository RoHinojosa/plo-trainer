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
    """The hero's own sampling tables, for the hero's nodes only (same strides per node as the tree)."""
    def __init__(self, flat, seat, chunks):
        self.flat = flat
        nn = len(flat.node_nact)
        mine = flat.node_player == seat
        size = np.where(mine, flat.node_nact.astype(np.int64) * flat.node_width, 0)
        width = np.where(mine, flat.node_width, 0)
        self.base = np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int64)
        self.cbase = np.concatenate([[0], np.cumsum(width)[:-1]]).astype(np.int64)
        self.base[~mine] = -1
        self.cbase[~mine] = -1
        cells, node_cells = int(size.sum()), int(width.sum())
        self.qsum = np.zeros(cells)
        self.d2sum = np.zeros(cells)
        self.wsum, self.w2sum, self.msum = (np.zeros(node_cells) for _ in range(3))
        self.vcnt = np.zeros(node_cells, np.int32)
        self.wmax = np.zeros(node_cells, np.float32)
        self.out = np.zeros((chunks, 2))
        assert nn == len(self.base)

    def clear(self):
        for a in (self.qsum, self.d2sum, self.wsum, self.w2sum, self.msum, self.vcnt, self.wmax, self.out):
            a.fill(0)

    def block(self, table, node):
        f, b = self.flat, self.base[node]
        k, w = f.node_nact[node], f.node_width[node]
        return table[b:b + k * w].reshape(k, w) if f.dense else table[b:b + k * w].reshape(w, k).T

    def cells(self, table, node):
        b = self.cbase[node]
        return table[b:b + self.flat.node_width[node]]


def _ci(total, total_sq, n):
    mean = total / n
    return mean, 1.96 * max(total_sq / n - mean * mean, 0.0) ** 0.5 / n ** 0.5


def best_response(s, seat, train_deals, eval_deals, eps=0.1, min_ess=MIN_ESS, z=Z, z_rare=Z_RARE, seed=0, avg=None,
                  chunks=96):
    """Returns the policy (node, class) -> action (-1 = keep avg) and a report dict. Values per 100 hands.
    The policy is (nodes, columns) for dense trees, else one value per node cell (plo/flat.py)."""
    flat = s.flat
    avg = s.average() if avg is None else avg
    avg = avg.reshape(-1)
    tree = flat.tree_arrays()
    h = heights(flat, seat)
    pol = np.full(flat.n_node_cells, -1, np.int8)
    t = _Tables(flat, seat, chunks)
    lay = (t.base, t.cbase)
    per = max(1, train_deals // chunks)
    n_train = per * chunks
    if h.max() < 10:
        base = 20_000_000 + 1_000_000 * seed + 10_000 * seat
    else:                                         # deeper trees (M5): this seat's seeds span 100,000
        base = 20_000_000 + 1_000_000 * seed + 100_000 * seat
    assert chunks <= 1000 and h.max() < 100       # height offsets stay inside this seat's seeds

    def train(policy, level):
        t.clear()
        kernel.run_brq(s.game, flat.n_players, tree, s.val, avg, policy, eps, s.ctab, seat, chunks, per,
                       base + 1000 * level,
                       t.qsum, t.d2sum, t.wsum, t.w2sum, t.msum, t.vcnt, t.wmax, t.out, lay)
        return t.out[:, 0].sum() / n_train

    avg_value_in_sample = None
    for level in range(h.max() + 1):
        v = train(pol, level)
        if level == 0:
            avg_value_in_sample = v          # pol is still all avg here
        for node in np.flatnonzero(h == level):
            ws = t.cells(t.wsum, node)
            w = np.maximum(ws, 1e-300)
            ess = ws ** 2 / np.maximum(t.cells(t.w2sum, node), 1e-300)
            q = t.block(t.qsum, node) / w
            a = flat.block(avg, node)
            gain = q - (a * q).sum(axis=0)                        # each action's paired gain over the avg mix
            se = np.sqrt(np.maximum(t.block(t.d2sum, node) / w - gain ** 2, 0.0) / np.maximum(ess, 1e-300))
            bar = np.where(a < RARE, z_rare, z)
            supported = np.where((gain > bar * se) & (ess >= min_ess), gain, -np.inf)
            best = supported.argmax(axis=0)
            ok = np.isfinite(supported.max(axis=0))
            flat.cells(pol, node)[ok] = best[ok]
    br_value_in_sample = train(pol, 0)                # same deals as avg_value_in_sample

    # held-out: fresh deals, natural sampling
    per_e = max(1, eval_deals // chunks)
    n_eval = per_e * chunks
    out = np.zeros((chunks, 5))
    kernel.run_eval(s.game, flat.n_players, tree, s.val, avg, pol, s.ctab, seat, chunks, per_e,
                    900_000_000 + 1_000_000 * seed + 10_000 * seat, RARE, max_decisions(flat), out, flat.node_cbase)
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
    if flat.dense:
        pol = pol.reshape(len(flat.node_nact), flat.n_columns)
    return pol, report


def part_gain(s, avg, pol, keep_nodes, seat, eval_deals, seed=0, chunks=96):
    """Held-out gain (per 100 hands, 95% interval) of a best-response policy with the seat's changes kept only at
    keep_nodes and the average everywhere else, on the same fresh deals and draws as best_response's own
    held-out check: keeping every node gives exactly its result, keeping none gives 0."""
    flat = s.flat
    pol = pol.reshape(-1)
    part = np.full_like(pol, -1)
    for node in keep_nodes:
        a = flat.node_cbase[node]
        w = flat.node_width[node] if flat.node_width is not None else flat.n_columns
        part[a:a + w] = pol[a:a + w]
    per = max(1, eval_deals // chunks)
    out = np.zeros((chunks, 5))
    kernel.run_eval(s.game, flat.n_players, flat.tree_arrays(), s.val, avg.reshape(-1), part, s.ctab, seat, chunks,
                    per, 900_000_000 + 1_000_000 * seed + 10_000 * seat, RARE, max_decisions(flat), out,
                    flat.node_cbase)
    gain, ci = _ci(out[:, 0].sum(), out[:, 1].sum(), per * chunks)
    return dict(gain=100 * gain, ci95=100 * ci, changed_info_sets=int((part >= 0).sum()))


def _coverage(flat, avg, pol, h, t, n, min_ess):
    """Coverage of the hero's information sets, flattened over (node, column) cells."""
    if not flat.dense:
        return _coverage_lean(flat, avg, pol, h, t, n, min_ess)
    nodes = np.flatnonzero(h >= 0)
    cat = lambda table: np.concatenate([t.cells(table, node) for node in nodes])    # noqa: E731
    wsum, w2sum, msum, vcnt = cat(t.wsum), cat(t.w2sum), cat(t.msum), cat(t.vcnt)
    cell_level = np.concatenate([np.full(flat.node_width[node], h[node]) for node in nodes])
    mass = msum / n                               # natural chance of facing this decision (all players' reach)
    reach = wsum / n                              # natural reach from cards and the others' play (own play excluded)
    sampled = vcnt / n                            # how often the proposal actually got there
    ess = wsum ** 2 / np.maximum(w2sum, 1e-300)
    priced = ess >= min_ess
    own = np.where(wsum > 0, msum / np.maximum(wsum, 1e-300), 0.0)
    parts, switched = [], []
    for node in nodes:
        p = flat.cells(pol, node)
        chosen = flat.block(avg, node)[np.maximum(p, 0), np.arange(len(p))]
        parts.append((p >= 0) & (chosen < RARE))
        switched.append(p >= 0)
    rare_pick, switched = np.concatenate(parts), np.concatenate(switched)
    total = mass.sum()
    order = np.argsort(ess)
    cum = np.cumsum(mass[order])
    median_ess = float(ess[order][np.searchsorted(cum, total / 2)]) if total > 0 else 0.0
    levels = []
    for level in range(h.max() + 1):
        sel = cell_level == level
        m = mass[sel]
        levels.append(dict(height=level, nodes=int((h == level).sum()), decision_share=float(m.sum() / total),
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
    visits = vcnt.sum()
    return dict(
        coverage=dict(priced_decision_share=float(mass[priced].sum() / total), median_ess_by_decision=median_ess,
                      switched_decision_share=float(mass[switched].sum() / total),
                      decisions_per_deal=float(total),
                      label="share of the seat's naturally occurring decision probability whose information set "
                            f"has effective sample size >= {min_ess}"),
        weights=dict(mean_weight_per_visit=float(wsum.sum() / max(visits, 1)),
                     max_weight=float(cat(t.wmax).max()), ess_per_visit=float(ess.sum() / max(visits, 1))),
        levels=levels, own_reach_buckets=buckets)


ESS_BINS = np.concatenate([[0.0], np.logspace(-3, 9, 241)])


def _coverage_lean(flat, avg, pol, h, t, n, min_ess):
    """Same report as _coverage, node by node, for trees with street-sized nodes (M5), where full-size
    temporaries would not fit beside the tables. The median effective sample size is read from a
    histogram (240 log-spaced bins from 0.001 to 10^9), so it is exact only to within a bin (12%)."""
    levels = {level: np.zeros(5) for level in range(h.max() + 1)}     # nodes, mass, priced mass, reach, sampled
    lo_hi = list(zip(OWN_REACH_BUCKETS[:-1], OWN_REACH_BUCKETS[1:]))
    buckets = np.zeros((len(lo_hi), 4))                               # cells, mass, priced mass, rare picks
    hist = np.zeros(len(ESS_BINS))
    total = priced_mass = switched_mass = wsum_all = ess_all = 0.0
    visits, wmax = 0, 0.0
    for node in np.flatnonzero(h >= 0):
        ws, w2 = t.cells(t.wsum, node), t.cells(t.w2sum, node)
        mass = t.cells(t.msum, node) / n
        ess = ws ** 2 / np.maximum(w2, 1e-300)
        priced = ess >= min_ess
        own = np.where(ws > 0, t.cells(t.msum, node) / np.maximum(ws, 1e-300), 0.0)
        p = flat.cells(pol, node)
        chosen = flat.block(avg, node)[np.maximum(p, 0), np.arange(len(p))]
        rare_pick = (p >= 0) & (chosen < RARE)
        row = levels[h[node]]
        row += (1, mass.sum(), mass[priced].sum(), ws.sum() / n, t.cells(t.vcnt, node).sum() / n)
        for i, (a, b) in enumerate(lo_hi):
            sel = (own >= a) & (own < b) & (ws > 0)
            buckets[i] += (sel.sum(), mass[sel].sum(), mass[sel & priced].sum(), rare_pick[sel].sum())
        np.add.at(hist, np.searchsorted(ESS_BINS, ess, side="right") - 1, mass)
        total += mass.sum()
        priced_mass += mass[priced].sum()
        switched_mass += mass[p >= 0].sum()
        wsum_all += ws.sum()
        ess_all += ess.sum()
        visits += int(t.cells(t.vcnt, node).sum())
        wmax = max(wmax, float(t.cells(t.wmax, node).max()))
    cum = np.cumsum(hist)
    median_ess = float(ESS_BINS[np.searchsorted(cum, total / 2)]) if total > 0 else 0.0
    return dict(
        coverage=dict(priced_decision_share=float(priced_mass / total) if total else 0.0,
                      median_ess_by_decision=median_ess,
                      switched_decision_share=float(switched_mass / total) if total else 0.0,
                      decisions_per_deal=float(total),
                      label="share of the seat's naturally occurring decision probability whose information set "
                            f"has effective sample size >= {min_ess}"),
        weights=dict(mean_weight_per_visit=float(wsum_all / max(visits, 1)), max_weight=wmax,
                     ess_per_visit=float(ess_all / max(visits, 1))),
        levels=[dict(height=level, nodes=int(r[0]), decision_share=float(r[1] / total) if total else 0.0,
                     priced_share=float(r[2] / max(r[1], 1e-300)), natural_reach=float(r[3]),
                     sampled_reach=float(r[4])) for level, r in levels.items()],
        own_reach_buckets=[dict(own_reach=f"{a:.0%}-{min(b, 1):.0%}", cells=int(r[0]),
                                decision_share=float(r[1] / total) if total else 0.0,
                                priced_share=float(r[2] / max(r[1], 1e-300)), rare_pick_cells=int(r[3]))
                           for (a, b), r in zip(lo_hi, buckets)])
