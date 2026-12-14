"""M6: how much the M5 joint solve still moves between its kept checkpoints.

    .venv/bin/python tools/m6_stability.py [--folder data/m5-trial] [--out reports/m6_stability.json]

The kept copies in <folder>/checkpoints/ and the folder's own (latest) tables are compared in deal order:
each checkpoint with the next, and the first with the latest. For every decision and every column (hand
class and board group) the plain average strategy is formed at both checkpoints, and three measures are
added up, weighted by how often the column was visited by the later checkpoint:
  - moved: how far the average moved (half the sum of absolute differences, 0 to 1);
  - moved over 10 points: the share of that weight in columns that moved more than 0.10;
  - recent play: how far the strategy played between the two checkpoints (the later sums minus the
    earlier ones) is from the later average, weighted by the visits in between. Near zero means the
    recent play already looks like the average, so the average will not move much further.
Columns not visited by the earlier checkpoint are reported as new weight. Results are grouped by betting
round and seat, with postflop decisions also split into limped and raised pots, and saved to
--out (default reports/m6_stability.json). Every figure is a measure of the approximation's movement, not of its distance
from an equilibrium.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from numba import njit, prange

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import config, joint, texture             # noqa: E402
from plo.tree import build                         # noqa: E402
import m5                                          # noqa: E402

OUT = Path("reports/m6_stability.json")
ROUNDS = ("preflop", "flop", "turn", "river")
# per node: later weight, weight * moved, weight in columns moved > 0.10, weight in between,
# weight in between * recent-play distance, later weight in columns the earlier checkpoint never visited
FIELDS = 6


@njit(parallel=True, cache=True)
def compare(base, sj, sc, nact, width, A, B):
    nn = len(nact)
    out = np.zeros((nn, FIELDS))
    for node in prange(nn):
        b, k, w = base[node], nact[node], width[node]
        for c in range(w):
            ta, tb = 0.0, 0.0
            for j in range(k):
                ta += A[b + j * sj[node] + c * sc[node]]
                tb += B[b + j * sj[node] + c * sc[node]]
            if tb <= 0.0:
                continue
            if ta <= 0.0:
                out[node, 5] += tb
                continue
            moved, recent = 0.0, 0.0
            d = tb - ta
            for j in range(k):
                x = A[b + j * sj[node] + c * sc[node]]
                y = B[b + j * sj[node] + c * sc[node]]
                moved += abs(x / ta - y / tb)
                if d > 1e-9 * tb:
                    recent += abs((y - x) / d - y / tb)
            moved *= 0.5
            out[node, 0] += tb
            out[node, 1] += tb * moved
            if moved > 0.10:
                out[node, 2] += tb
            if d > 1e-9 * tb:
                out[node, 3] += d
                out[node, 4] += d * 0.5 * recent
    return out


def summarize(per_node, groups):
    """{group name: measures} from per-node sums and {group name: node indices}."""
    res = {}
    for name, nodes in groups.items():
        s = per_node[nodes].sum(axis=0)
        if s[0] <= 0:
            continue
        res[name] = dict(moved=s[1] / s[0], moved_over_10_points=s[2] / s[0],
                         recent_play=s[4] / s[3] if s[3] > 0 else None, new_weight=s[5] / (s[0] + s[5]),
                         weight_share=0.0)
    return res


def node_groups(flat, cfg, kept):
    owner = joint.line_of_node(flat)
    paths = {t: path for t, path, _ in joint.flop_endings(build(cfg))}
    limped = np.array([not any(a.startswith(("raise", "all")) for a in paths[k["term"]]) for k in kept])
    rnd, player = flat.node_use2, flat.node_player
    lim = (owner >= 0) & limped[np.maximum(owner, 0)]
    groups = {"all decisions": np.arange(len(rnd))}
    for r, rname in enumerate(ROUNDS):
        groups[rname] = np.flatnonzero(rnd == r)
    for p, seat in enumerate(cfg.seats):
        groups[f"preflop, {seat}"] = np.flatnonzero((rnd == 0) & (player == p))
    for r in (1, 2, 3):
        groups[f"{ROUNDS[r]}, limped pots"] = np.flatnonzero((rnd == r) & lim)
        groups[f"{ROUNDS[r]}, raised pots"] = np.flatnonzero((rnd == r) & (owner >= 0) & ~lim)
        for p, seat in enumerate(cfg.seats):
            groups[f"{ROUNDS[r]}, {seat}"] = np.flatnonzero((rnd == r) & (player == p))
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default="data/m5-trial")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--since", type=int, default=0, help="leave out checkpoints before this many deals")
    args = ap.parse_args()
    t0 = time.time()
    cfg = config.load()
    kept_terms, kept = m5.kept_lines()
    widths = (16432, texture.GROUPS * 128, texture.GROUPS * 16, texture.GROUPS * 16)
    flat = joint.flatten(build(cfg), len(cfg.seats), kept_terms, float(cfg.stack_bb), widths)
    groups = node_groups(flat, cfg, kept)
    folder = Path(args.folder)
    points = {}
    for f in sorted((folder / "checkpoints").iterdir()) + [folder]:
        it = json.loads((f / "meta.json").read_text())["iterations"]
        if it >= args.since:
            points.setdefault(it, f)                       # the latest kept copy and the folder may be the same
    order = sorted(points)
    pairs = list(zip(order, order[1:])) + ([(order[0], order[-1])] if len(order) > 2 else [])
    rows = []
    for a, b in pairs:
        t1 = time.time()
        A = np.asarray(np.load(points[a] / "strat.npy", mmap_mode="r"))
        B = np.asarray(np.load(points[b] / "strat.npy", mmap_mode="r"))
        assert len(A) == len(B) == flat.n_cells
        per_node = compare(flat.node_base, flat.node_sj, flat.node_sc, flat.node_nact.astype(np.int64),
                           flat.node_width, A, B)
        del A, B
        res = summarize(per_node, groups)
        total = per_node[:, 0].sum()
        for name, nodes in groups.items():
            if name in res:
                res[name]["weight_share"] = per_node[nodes, 0].sum() / total
        rows.append(dict(earlier=a, later=b, groups=res))
        print(f"{a / 1e6:,.0f}M -> {b / 1e6:,.0f}M deals ({time.time() - t1:.0f}s):", flush=True)
        for name in ["all decisions", *ROUNDS, "flop, limped pots", "flop, raised pots"]:
            g = res.get(name)
            if g:
                print(f"  {name:20s} moved {100 * g['moved']:5.2f} points, over 10 points on "
                      f"{100 * g['moved_over_10_points']:5.1f}% of the weight, recent play "
                      f"{100 * (g['recent_play'] or 0):5.2f} points from the average, new weight "
                      f"{100 * g['new_weight']:.2f}%", flush=True)
    Path(args.out).write_text(json.dumps(dict(folder=str(folder), checkpoints=order, pairs=rows), indent=1))
    print(f"done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
