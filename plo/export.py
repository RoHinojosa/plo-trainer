"""Price every action of every hand in the trainer's spots, and write the one file the trainer reads.

    .venv/bin/python -m plo.export data/trial-s1 data/trial-s2 --out data/trainer.npz --deals 300000000

Several solution folders are pooled (their strategy sums are added). For each seat, the hero tries every
action on random deals while everyone else plays the pooled average; the average of what each action
won, per hand and spot, is its EV in bb. The count of deals behind each number is saved with it.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from plo import config, kernel, solver
from plo.handtype import describe
from plo.hands import classes
from plo.spots import spots

CHUNKS = 96


def pooled_solver(cfg, folders):
    s = solver.preflop(cfg, seed=1)
    meta = s.load(folders[0])
    s.linear = False
    total = meta["iterations"]
    for folder in folders[1:]:
        other = solver.preflop(cfg, seed=1)
        total += other.load(folder)["iterations"]
        s.strat += other.strat
    s.iterations = total
    return s


def sample_values(s, avg, deals_per_seat, seed=0, log=print):
    flat = s.flat
    qsum = np.zeros(avg.shape, np.float64)
    qcnt = np.zeros((len(flat.node_nact), flat.n_columns), np.int32)
    pol, out = np.full(qcnt.shape, -1, np.int8), np.zeros((CHUNKS, 2))
    for seat in range(flat.n_players):
        t = time.time()
        kernel.run_dev(s.game, flat.n_players, flat.tree_arrays(), s.val, avg.reshape(-1), s.ctab, seat, CHUNKS,
                       deals_per_seat // CHUNKS, 9_000_000 + seed * 100_000_000 + seat * 1_000_000, 0,
                       qsum.reshape(-1), qcnt.reshape(-1), pol.reshape(-1), out)
        log(f"seat {seat}: {deals_per_seat:,} deals in {time.time() - t:.0f}s")
    return qsum, qcnt


MIN_EACH = 15            # visits needed in each half before a hand counts toward a spot's noise figure


def noise(qa, na, qb, nb, first, k, node):
    """Typical error (bb) of a hand's 'EV given up' at this spot: how far the two halves disagree, halved."""
    ok = (na[node] >= MIN_EACH) & (nb[node] >= MIN_EACH)
    if not ok.any():
        return None
    a = qa[first:first + k][:, ok] / na[node][ok]
    b = qb[first:first + k][:, ok] / nb[node][ok]
    diff = (a.max(0) - a) - (b.max(0) - b)
    w = classes()[1][ok].astype(np.float64)
    return float(np.sqrt((w * (diff ** 2).mean(0)).sum() / w.sum()) / 2)


def build(folders, out, deals_per_seat, seed=0, log=print):
    cfg = config.load()
    s = pooled_solver(cfg, folders)
    avg = s.average()
    half = deals_per_seat // 2          # two independent halves: their disagreement measures the noise
    qa, na = sample_values(s, avg, half, 2 * seed, log)
    qb, nb = sample_values(s, avg, half, 2 * seed + 1, log)
    qsum, qcnt = qa + qb, na + nb
    flat = s.flat
    listing = spots(flat, cfg.seats, cfg.small_blind, cfg.big_blind)
    arrays, spot_se = {}, []
    for i, sp in enumerate(listing):
        first, k = flat.node_first[sp.node], flat.node_nact[sp.node]
        count = qcnt[sp.node]
        arrays[f"freq{i}"] = avg[first:first + k].astype(np.float32)
        arrays[f"ev{i}"] = (qsum[first:first + k] / np.maximum(count, 1)).astype(np.float32)
        arrays[f"n{i}"] = count.astype(np.int32)
        spot_se.append(noise(qa, na, qb, nb, first, k, sp.node))
        if sp.group == "vs_3bet":        # how likely each hand got here: it raised first in
            open_node = flat.paths[sp.path[:sp.path.index(next(l for l in sp.path if l != "fold"))]]
            j = next(j for j in range(flat.node_nact[open_node])
                     if flat.labels[flat.node_first[open_node] + j].startswith("raise"))
            arrays[f"reach{i}"] = avg[flat.node_first[open_node] + j].astype(np.float32)
    reps, weights = classes()
    prov = json.loads((Path(folders[0]) / "meta.json").read_text()).get("provenance", {})
    meta = dict(
        version=solver.VERSION, stack_bb=cfg.stack_bb, seats=list(cfg.seats),
        solution=dict(name=prov.get("name") or ", ".join(folders), folders=list(folders),
                      flop_value=prov.get("flop_value", {}).get("version", "v0")),
        solution_deals=s.iterations, deals_per_seat=deals_per_seat, built=time.strftime("%Y-%m-%d %H:%M"),
        spots=[dict(id=sp.id, group=sp.group, hero=sp.hero, title=sp.title, history=sp.history,
                    pot=sp.pot, to_call=sp.to_call, actions=list(sp.actions), ev_se=se, caution=sp.caution)
               for sp, se in zip(listing, spot_se)],
        tags=[describe([int(c) for c in rep]) for rep in reps])
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta), weights=weights.astype(np.float64),
                        reps=reps.astype(np.int8), **arrays)
    log(f"wrote {out}: {len(listing)} spots")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--out", default="data/trainer.npz")
    ap.add_argument("--deals", type=int, default=300_000_000, help="deals per seat")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    build(args.folders, args.out, args.deals, args.seed)


if __name__ == "__main__":
    main()


# ---- a solution of the full game: preflop with the kept lines played to the river (M7) ----

POOL_CHUNKS = 32         # chunks of deals; each adds into its own rows, so this many copies of the value tables
DECISIONS_PER_DEAL = 24  # room per dealt hand for its postflop decisions (three-way, two raises a street)
HAND_ROOM = 256          # room per kept hand for its records: its decisions and ends, every answer followed


def _halves(s, avg, slot, qoff, n_q, n_slots, deals_per_seat, seed, log, parts=None):
    """Two independent value passes, each half the deals, every seat as hero. Per half: (qsum, wsum, wsq).
    `parts`: a folder where the running sums are saved after each seat's pass, so a run that is stopped
    (killed for memory, say) resumes from its last finished pass; every pass has its own seed, so the result
    is the same up to rounding. The folder is checked against this run's layout before it is used."""
    from plo import drills
    flat = s.flat
    out = []
    per = max(1, deals_per_seat // 2 // POOL_CHUNKS)
    key = np.array([n_q, n_slots, per, seed, flat.n_players, int(np.asarray(slot, np.int64).sum() % 1_000_000_007)],
                   np.int64)
    for h in range(2):
        base = (np.zeros(n_q), np.zeros(n_slots), np.zeros(n_slots))
        done = 0
        saved = Path(parts) / f"half{h}.npz" if parts is not None else None
        if saved is not None and saved.exists():
            with np.load(saved) as z:
                if np.array_equal(z["key"], key):
                    base, done = (z["q"], z["w"], z["w2"]), int(z["done"])
                    log(f"half {h + 1}: resuming after {done} of {flat.n_players} seats from {saved}")
        q = np.zeros((POOL_CHUNKS, n_q))
        w = np.zeros((POOL_CHUNKS, n_slots))
        w2 = np.zeros((POOL_CHUNKS, n_slots))
        for seat in range(done, flat.n_players):
            t = time.time()
            drills.action_values(s.game, flat.n_players, flat.tree_arrays(), s.val, avg, s.ctab, seat, POOL_CHUNKS,
                                 per, 9_000_000 + seed * 100_000_000 + h * 10_000_000 + seat * 100_000,
                                 slot, qoff, q, w, w2)
            log(f"half {h + 1}, seat {seat}: {per * POOL_CHUNKS:,} deals in {time.time() - t:.0f}s")
            if saved is not None:
                saved.parent.mkdir(parents=True, exist_ok=True)
                tmp = saved.with_name(saved.stem + ".tmp.npz")
                np.savez(tmp, key=key, done=seat + 1, q=base[0] + q.sum(0), w=base[1] + w.sum(0),
                         w2=base[2] + w2.sum(0))
                tmp.replace(saved)
        out.append((base[0] + q.sum(0), base[1] + w.sum(0), base[2] + w2.sum(0)))
    return out


def _spot_noise(rows, halves, qoff, nact, weight):
    """Typical error (bb) of a hand's 'EV given up' over a set of recorded columns: how far the two halves
    disagree, halved, weighted by `weight`; only columns with MIN_EACH effective deals in each half."""
    num = den = 0.0
    for s, wt in zip(rows, weight):
        given = []
        for q, w, w2 in halves:
            if w[s] <= 0 or w[s] ** 2 / w2[s] < MIN_EACH:
                break
            v = q[qoff[s]:qoff[s] + nact] / w[s]
            given.append(v.max() - v)
        if len(given) == 2:
            num += wt * ((given[0] - given[1]) ** 2).mean()
            den += wt
    return float(np.sqrt(num / den) / 2) if den else None


def build_full(s, avg, out, deals_per_seat, *, name, listing, seats, blinds, stack, pool_deals=2_000_000,
               hands=40_000, seed=0, post_caution=None, log=print, extra_meta=None):
    """Write the trainer's file for a solution of the full game. `s`: its solver (flat, game, settings, card
    data); `avg`: its average strategy, one-dimensional; `listing`: the preflop spots (plo.spots). The hands
    are dealt first and kept whole, flop to showdown, for every answer the hero could give; then one value
    pass records the preflop spots' columns and the columns of every hero decision in them.
    `post_caution(info) -> str` flags least-trusted postflop spots."""
    from plo import drills
    flat = s.flat
    n = flat.n_players
    rng = np.random.default_rng(seed)
    deal_seed = 77_000_000 + seed * 10_000_000
    # 1. hands dealt as they come up in play: every seat that reaches a postflop decision starts one
    per = max(1, pool_deals // POOL_CHUNKS)
    rec = np.zeros((POOL_CHUNKS, per * DECISIONS_PER_DEAL, drills.POOL_FIELDS), np.int32)
    count = np.zeros(POOL_CHUNKS, np.int64)
    t = time.time()
    drills.sample_pool(s.game, n, flat.tree_arrays(), s.val, avg, s.ctab, POOL_CHUNKS, per, deal_seed, rec, count)
    assert (count <= rec.shape[1]).all(), "postflop decisions overflowed their room"
    rec = np.concatenate([rec[c, :count[c]] for c in range(POOL_CHUNKS)])
    seen = np.bincount(rec[:, 0], minlength=len(flat.node_nact)) if len(rec) else np.zeros(len(flat.node_nact), int)
    who = rec[:, 11].astype(np.int64) * n + flat.node_player[rec[:, 0]]
    _, first = np.unique(who, return_index=True)          # each seat's first postflop decision of each deal
    starts = rec[first]
    keep, kept = drills.choose(starts[:, 0], hands, rng)
    starts = starts[keep]
    floor_only = sum(1 for nd, k in kept.items() if k > hands * np.mean(starts[:, 0] == nd) + 0.5)
    log(f"{per * POOL_CHUNKS:,} deals, {int(seen.sum()):,} postflop decisions at {int((seen > 0).sum()):,} spots, "
        f"{len(first):,} hands in {time.time() - t:.0f}s; kept {len(starts):,} hands from {len(kept):,} first spots")
    # 2. each kept hand played on for every answer
    t = time.time()
    is_fold = np.array([l == "fold" for l in flat.labels], np.bool_)
    H = len(starts)
    rec = np.zeros((H, HAND_ROOM, drills.HAND_FIELDS), np.int32)
    res = np.zeros((H, HAND_ROOM), np.float32)
    dealt = np.zeros((H, 4 * n + 5), np.int8)
    hcount, over = np.zeros(H, np.int64), np.zeros(H, np.int8)
    drills.expand_hands(s.game, n, flat.tree_arrays(), s.val, avg, s.ctab, starts[:, 11].astype(np.int64),
                        starts[:, 0].astype(np.int64), is_fold, deal_seed, 88_000_000 + seed * 10_000_000,
                        rec, res, dealt, hcount, over)
    hero = flat.node_player[starts[:, 0]]
    again = np.concatenate([dealt[np.arange(H)[:, None], 4 * hero[:, None] + np.arange(4)], dealt[:, -5:]], 1)
    assert (again == starts[:, 2:11]).all(), "a kept hand was not dealt again with the cards that reached its spot"
    offset = np.concatenate([[0], np.cumsum(hcount)[:-1]])
    r_hand = np.repeat(np.arange(H), hcount)
    local = np.arange(int(hcount.sum())) - offset[r_hand]
    rec, res = rec[r_hand, local], res[r_hand, local]
    parent = np.where(rec[:, 0] >= 0, offset[r_hand] + rec[:, 0], -1)
    main = np.zeros(len(rec), np.bool_)
    for r in range(len(rec)):                              # on the hand as the solution plays it
        p = parent[r]
        main[r] = p < 0 or (main[p] and rec[p, 5] == rec[r, 1])
    dec = rec[:, 4] == 0
    log(f"{len(rec):,} records in {time.time() - t:.0f}s: {int(dec.sum()):,} decisions ({int((dec & main).sum()):,} "
        f"as the solution plays), {int((~dec).sum()):,} ends; {int(over.sum())} hands ran out of room")
    # which columns to record
    slot = np.full(flat.n_node_cells, -1, np.int32)
    slot_node, slot_col = [], []
    for sp in listing:
        w = int(flat.node_width[sp.node])
        slot_node += [sp.node] * w
        slot_col += list(range(w))
    n_pre = len(slot_node)
    cells = flat.node_cbase[rec[dec, 2]] + rec[dec, 3]
    post_cells, item_slot = np.unique(cells, return_inverse=True)
    item_slot = item_slot.reshape(-1)
    node_of_cell = np.searchsorted(flat.node_cbase, post_cells, side="right") - 1
    slot_node = np.array(slot_node + node_of_cell.tolist(), np.int64)
    slot_col = np.array(slot_col + (post_cells - flat.node_cbase[node_of_cell]).tolist(), np.int64)
    slot[flat.node_cbase[slot_node] + slot_col] = np.arange(len(slot_node), dtype=np.int32)
    nact = flat.node_nact[slot_node].astype(np.int64)
    qoff = np.concatenate([[0], np.cumsum(nact)[:-1]]).astype(np.int64)
    log(f"recording {len(slot_node):,} columns ({n_pre:,} preflop), {int(nact.sum()):,} action values")
    # 3. values, two halves
    parts = Path(str(out) + ".parts")                  # the value pass's running sums, until the file is written
    halves = _halves(s, avg, slot, qoff, int(nact.sum()), len(slot_node), deals_per_seat, seed, log, parts)
    q = halves[0][0] + halves[1][0]
    w = halves[0][1] + halves[1][1]
    w2 = halves[0][2] + halves[1][2]
    n_eff = np.where(w2 > 0, w ** 2 / np.maximum(w2, 1e-300), 0.0)
    ev_of = lambda k: q[qoff[k]:qoff[k] + nact[k]] / max(w[k], 1e-300)    # noqa: E731
    # 4. the preflop spots
    arrays, spot_se = {}, []
    reps, weights = classes() if flat.node_width[0] == len(classes()[1]) else (None, None)
    at = 0
    for i, sp in enumerate(listing):
        k, width = int(flat.node_nact[sp.node]), int(flat.node_width[sp.node])
        rows = np.arange(at, at + width)
        at += width
        arrays[f"freq{i}"] = np.ascontiguousarray(flat.block(avg, sp.node)).astype(np.float32)
        arrays[f"ev{i}"] = np.stack([ev_of(r) for r in rows], axis=1).astype(np.float32)
        arrays[f"n{i}"] = np.round(n_eff[rows]).astype(np.int32)
        spot_se.append(_spot_noise(rows, halves, qoff, k, weights if weights is not None else np.ones(width)))
        if sp.group == "vs_3bet":
            open_node = flat.paths[sp.path[:sp.path.index(next(l for l in sp.path if l != "fold"))]]
            j = next(j for j in range(flat.node_nact[open_node])
                     if flat.labels[flat.node_first[open_node] + j].startswith("raise"))
            arrays[f"reach{i}"] = np.ascontiguousarray(flat.block(avg, open_node)[j]).astype(np.float32)
    # 5. the hands' decisions and ends
    paths = drills.node_paths(flat)
    post_nodes = np.unique(rec[dec, 2])
    spot_of_node = {int(nd): k for k, nd in enumerate(post_nodes)}
    ends, end_of = [], {}
    rec_spot = np.full(len(rec), -1, np.int32)
    rec_slot = np.full(len(rec), -1, np.int32)
    rec_slot[dec] = item_slot
    for r in range(len(rec)):
        if dec[r]:
            rec_spot[r] = spot_of_node[int(rec[r, 2])]
        else:
            key = (int(rec[r, 2]), int(rec[r, 3]))
            if key not in end_of:
                end_of[key] = len(ends)
                ends.append(drills.end_spot(flat, seats, blinds, stack, *key, paths))
            rec_spot[r] = end_of[key]
    width = int(nact[n_pre:].max(initial=1))
    P = len(slot_node) - n_pre
    pf = np.zeros((P, width), np.float32)
    pe = np.full((P, width), np.nan, np.float32)
    for k in range(P):
        r = n_pre + k
        pf[k, :nact[r]] = flat.block(avg, slot_node[r])[:, slot_col[r]]
        pe[k, :nact[r]] = ev_of(r)
    post_spots = []
    main_at = np.bincount(rec_spot[dec & main], minlength=len(post_nodes))
    slot_uses = np.bincount(item_slot, minlength=P).astype(np.float64)        # decisions on each column
    slot_spot = np.searchsorted(post_nodes, slot_node[n_pre:])
    by_spot = np.split(np.argsort(slot_spot, kind="stable"), np.cumsum(np.bincount(slot_spot, minlength=len(post_nodes)))[:-1])
    for k, nd in enumerate(post_nodes):
        info = drills.postflop_spot(flat, seats, blinds, stack, int(nd), paths)
        mine, uses = n_pre + by_spot[k], slot_uses[by_spot[k]]
        info.update(seen=int(seen[nd]), drills=int(main_at[k]),
                    ev_se=_spot_noise(mine, halves, qoff, int(flat.node_nact[nd]), uses))
        info["caution"] = post_caution(info) if post_caution else ""
        post_spots.append(info)
    meta = dict(
        version=solver.VERSION, format=3, stack_bb=stack, seats=list(seats),
        solution=dict(name=name, flop_value="v0.1 (pots outside the kept lines only)", postflop=True),
        solution_deals=s.iterations, deals_per_seat=deals_per_seat, pool_deals=per * POOL_CHUNKS,
        postflop_decisions=int(seen.sum()), hands=H, hands_out_of_room=int(over.sum()), built=time.strftime("%Y-%m-%d %H:%M"),
        spots=[dict(id=sp.id, group=sp.group, hero=sp.hero, title=sp.title, history=sp.history,
                    pot=sp.pot, to_call=sp.to_call, actions=list(sp.actions), ev_se=se, caution=sp.caution,
                    table=drills.table_at(flat, seats, blinds, stack, sp.path))
               for sp, se in zip(listing, spot_se)],
        post_spots=post_spots, post_ends=ends,
        tags=[describe([int(c) for c in rep]) for rep in reps] if reps is not None else [],
        **(extra_meta or {}))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta),
                        weights=(weights if weights is not None else np.ones(flat.node_width[0])).astype(np.float64),
                        reps=(reps if reps is not None else np.zeros((flat.node_width[0], 4))).astype(np.int8),
                        hand_cards=dealt, post_hand=r_hand.astype(np.int32), post_parent=parent.astype(np.int32),
                        post_via=rec[:, 1].astype(np.int8), post_kind=rec[:, 4].astype(np.int8), post_main=main,
                        post_spot=rec_spot, post_slot=rec_slot, post_col=np.where(dec, rec[:, 3], -1).astype(np.int32),
                        post_result=np.where(dec, np.nan, res).astype(np.float32), post_winners=rec[:, 7].astype(np.int16),
                        post_freq=pf, post_ev=pe, post_n=np.round(n_eff[n_pre:]).astype(np.int32), **arrays)
    for f in ("half0.npz", "half1.npz"):
        (parts / f).unlink(missing_ok=True)
    if parts.exists() and not any(parts.iterdir()):
        parts.rmdir()
    log(f"wrote {out}: {len(listing)} preflop spots, {len(post_spots):,} postflop spots, {len(ends):,} ends, "
        f"{H:,} hands, {int(dec.sum()):,} decisions")
    return meta
