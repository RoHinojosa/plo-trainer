"""M7: drills dealt from a solution of the full game, and action values weighted by the hero's own reach,
checked against exact values on a small full game (Kuhn cards on a preflop tree with postflop trees)."""
import itertools
import json

import numpy as np
import pytest

from plo import drills, export, joint, kernel, solver
from plo.spots import Spot
from test_joint import kuhn_kept, kuhn_root

SEATS = ("BTN", "SB", "BB")
CARDS = 5


@pytest.fixture(scope="module")
def game():
    """Street-sized tables (5, 6, 7, 8 columns) and a fixed random strategy with some actions never played."""
    flat = joint.flatten(kuhn_root(), 3, kuhn_kept(), 30.0, (5, 6, 7, 8))
    assert not flat.dense
    s = solver.small_game(flat, kernel.KUHN, seed=3)
    s.ctab = kernel.card_data(np.zeros(CARDS, np.int16))
    rng = np.random.default_rng(1)
    avg = np.empty(flat.n_cells)
    for node in range(len(flat.node_nact)):
        b = flat.block(avg, node)
        x = rng.random(b.shape) * (rng.random(b.shape) > 0.2)
        x[0, x.sum(0) == 0] = 1.0
        b[:] = x / x.sum(0)
    return s, avg


def exact(flat, avg, val, trav):
    """Per (node, column): sum of chance x others' reach x own reach r, and of that times each action's value.
    With trav = -1: only `reach`, the chance of each postflop (node, column) coming up in play."""
    tree = flat.tree_arrays()
    W, Q, reach = {}, {}, {}
    deals = list(itertools.permutations(range(CARDS), 3))
    eq = np.zeros(3)

    def walk(node, cards, pr, pi_o, r):
        if trav >= 0 and flat.node_out[node, trav]:
            return -flat.node_inv[node, trav]
        p, use2 = flat.node_player[node], flat.node_use2[node]
        c = cards[p]
        probs = flat.block(avg, node)[:, c]
        if use2 > 0:
            reach[(node, c)] = reach.get((node, c), 0.0) + pr * pi_o * r
        xs = []
        for j in range(flat.node_nact[node]):
            ch = flat.act_child[flat.node_first[node] + j]
            o, rr = (pi_o, r * probs[j]) if p == trav else (pi_o * probs[j], r)
            if ch >= 0:
                xs.append(walk(ch, cards, pr, o, rr))
            elif trav < 0:
                xs.append(0.0)
            else:
                cls = np.array(cards, np.int64)
                xs.append(kernel.terminal_value(-ch - 1, trav, cls, cls.reshape(1, 3), eq, *tree[5:9], val))
        if p == trav:
            W[(node, c)] = W.get((node, c), 0.0) + pr * pi_o * r
            q = Q.setdefault((node, c), np.zeros(len(xs)))
            q += pr * pi_o * r * np.array(xs)
        return float(probs @ np.array(xs))

    for d in deals:
        walk(0, d, 1 / len(deals), 1.0, 1.0)
    return W, Q, reach


def test_action_values_match_exact_reach_weighted_values(game):
    s, avg = game
    flat = s.flat
    slot = np.arange(flat.n_node_cells, dtype=np.int32)
    node_of = np.repeat(np.arange(len(flat.node_nact)), flat.node_width)
    nact = flat.node_nact[node_of].astype(np.int64)
    qoff = np.concatenate([[0], np.cumsum(nact)[:-1]]).astype(np.int64)
    checked = 0
    for trav in range(3):
        W, Q, _ = exact(flat, avg, s.val, trav)
        chunks, per = 8, 100_000
        q = np.zeros((chunks, int(nact.sum())))
        w, w2 = np.zeros((chunks, len(slot))), np.zeros((chunks, len(slot)))
        drills.action_values(s.game, 3, flat.tree_arrays(), s.val, avg, s.ctab, trav, chunks, per, 500 + trav,
                             slot, qoff, q, w, w2)
        q, w, w2 = q.sum(0), w.sum(0), w2.sum(0)
        deals = chunks * per
        for (node, c), wt in W.items():
            k = flat.node_cbase[node] + c
            assert w[k] / deals == pytest.approx(wt, rel=0.05, abs=2e-3)       # weight = chance of getting there
            if wt * deals > 20_000 and w[k] ** 2 / w2[k] > 5_000:
                got = q[qoff[k]:qoff[k] + nact[k]] / w[k]
                np.testing.assert_allclose(got, Q[(node, c)] / wt, atol=0.4)
                checked += 1
        for k in range(len(slot)):                          # columns never reached with r > 0 record nothing
            if (node_of[k], k - flat.node_cbase[node_of[k]]) not in W:
                assert w[k] == 0 and not q[qoff[k]:qoff[k] + nact[k]].any()
    assert checked > 20                                     # measured: 29


def test_drills_come_up_as_often_as_in_play(game):
    s, avg = game
    flat = s.flat
    _, _, reach = exact(flat, avg, s.val, -1)
    chunks, per = 8, 50_000
    rec = np.zeros((chunks, per * 24, drills.POOL_FIELDS), np.int32)
    count = np.zeros(chunks, np.int64)
    drills.sample_pool(s.game, 3, flat.tree_arrays(), s.val, avg, s.ctab, chunks, per, 9, rec, count)
    assert (count <= rec.shape[1]).all()
    rec = np.concatenate([rec[c, :count[c]] for c in range(chunks)])
    assert (flat.node_use2[rec[:, 0]] > 0).all()
    got = {}
    for node, c in rec[:, :2]:
        got[(node, c)] = got.get((node, c), 0) + 1
    assert set(got) <= set(reach)
    for key, p in reach.items():
        assert got.get(key, 0) / (chunks * per) == pytest.approx(p, abs=0.004)


def test_drills_are_kept_in_proportion_with_one_at_least_per_spot():
    nodes = np.array([0] * 1000 + [1] * 50 + [2] * 3)
    keep, kept = drills.choose(nodes, 200, np.random.default_rng(0))
    counts = np.bincount(nodes[keep])
    assert counts.tolist() == [190, 9, 1] and kept == {0: 190, 1: 9, 2: 1}
    keep, _ = drills.choose(nodes, 5_000, np.random.default_rng(0))
    assert len(keep) == len(nodes)


def test_the_full_export_writes_spots_and_drills_that_match_the_tables(game, tmp_path):
    s, avg = game
    flat = s.flat
    root = Spot("open:BTN", "open", 0, 0, (), "You are BTN", "everyone folds", 1.5, 1.0,
                tuple(flat.labels[:flat.node_nact[0]]))
    out = tmp_path / "t.npz"
    meta = export.build_full(s, avg, out, 400_000, name="test", listing=[root], seats=SEATS, blinds=[0.0, 0.5, 1.0],
                             stack=30.0, pool_deals=20_000, pool_target=2_000, log=lambda *a: None,
                             post_caution=lambda info: "river" if info["street"] == "river" else "")
    z = np.load(out)
    meta = json.loads(str(z["meta"]))
    assert meta["format"] == 2 and len(meta["spots"]) == 1 and meta["post_spots"]
    assert z["freq0"].shape == (2, 5) and np.allclose(z["freq0"], flat.block(avg, 0))
    cards, spot, sl = z["post_cards"], z["post_spot"], z["post_slot"]
    assert 1_900 <= len(cards) <= 2_000 + len(meta["post_spots"]) and cards.shape[1] == 9
    paths = drills.node_paths(flat)
    for i in range(0, len(spot), 97):
        info = meta["post_spots"][spot[i]]
        node = flat.paths[tuple(info["id"][5:].split("/"))]
        hero = flat.node_player[node]
        col = z["post_col"][i]
        if hero == 0:
            assert col == cards[i][0]                      # Kuhn: the column is the seat's card
        k = len(info["actions"])
        assert np.allclose(z["post_freq"][sl[i], :k], flat.block(avg, node)[:, col])
        assert info["hero"] == hero and info["id"] == "post:" + "/".join(paths[node])
        assert info["caution"] == ("river" if info["street"] == "river" else "")
        assert len(info["texts"]) == k
    assert (z["post_n"] > 0).all()
    # the seat table: the chips everyone has put in add up to the pot, and the hero is still in the hand
    for info in meta["post_spots"] + meta["spots"]:
        table = info["table"]
        assert [r["seat"] for r in table] == list(SEATS)
        assert sum(30.0 - r["left"] for r in table) == pytest.approx(info["pot"])
        assert not table[info["hero"]]["out"]
    assert [r["front"] for r in meta["spots"][0]["table"]] == [0.0, 0.5, 1.0]     # preflop: the blinds in front
