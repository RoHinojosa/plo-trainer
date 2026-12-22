"""M6: the checkpoint comparison of tools/m6_stability.py on a small joint tree."""
import sys
from pathlib import Path

import numpy as np

from plo import config, joint
from plo.tree import build

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import m6_stability as m6                          # noqa: E402


def small():
    cfg = config.load()
    endings = joint.flop_endings(build(cfg))
    t = next(t for t, p, _ in endings if p[:3] == ("fold",) * 3 and p[4:] == ("fold", "call"))
    return joint.flatten(build(cfg), 6, {t: 0}, cfg.stack_bb, (64, 32, 16, 8))


def run(flat, A, B):
    return m6.compare(flat.node_base, flat.node_sj, flat.node_sc, flat.node_nact.astype(np.int64),
                      flat.node_width, A, B)


def test_a_checkpoint_that_kept_playing_its_average_has_not_moved():
    flat = small()
    A = np.random.default_rng(1).random(flat.n_cells) + 0.01
    out = run(flat, A, 3 * A)
    assert out[:, 0].sum() > 0
    assert abs(out[:, 1]).max() < 1e-9 and out[:, 2].sum() == 0 and abs(out[:, 4]).max() < 1e-9
    np.testing.assert_allclose(out[:, 3].sum(), 2 * A.sum())


def test_moves_are_measured_per_column_and_weighted_by_the_later_visits():
    flat = small()
    node = 0                                            # UTG's first decision: fold or not
    k, w = flat.node_nact[node], flat.node_width[node]
    A = np.zeros(flat.n_cells)
    B = np.zeros(flat.n_cells)
    blk_a, blk_b = flat.block(A, node), flat.block(B, node)
    blk_a[:, 0] = 0
    blk_a[0, 0] = 10                                    # column 0: always the first action
    blk_b[0, 0], blk_b[1, 0] = 10, 10                   # then 10 visits of the second: average 50/50
    blk_a[0, 1] = 5
    blk_b[0, 1] = 15                                    # column 1: unchanged
    blk_b[1, 2] = 4                                     # column 2: new
    out = run(flat, A, B)
    assert k >= 2 and w >= 3
    assert out[node, 0] == 35 and out[node, 5] == 4
    np.testing.assert_allclose(out[node, 1], 20 * 0.5)  # weight 20 moved half
    assert out[node, 2] == 20
    np.testing.assert_allclose(out[node, 3], 20)        # 10 + 10 visits in between
    np.testing.assert_allclose(out[node, 4], 10 * 0.5)  # column 0's recent play is 0/100 against 50/50
    assert out[1:].sum() == 0
    g = m6.summarize(out, {"x": np.array([node])})["x"]
    np.testing.assert_allclose([g["moved"], g["moved_over_10_points"], g["recent_play"], g["new_weight"]],
                               [10 / 35, 20 / 35, 5 / 20, 4 / 39])
