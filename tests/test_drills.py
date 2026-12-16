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


@pytest.fixture(scope="module")
def exported(game, tmp_path_factory):
    s, avg = game
    flat = s.flat
    root = Spot("open:BTN", "open", 0, 0, (), "You are BTN", "everyone folds", 1.5, 1.0,
                tuple(flat.labels[:flat.node_nact[0]]))
    out = tmp_path_factory.mktemp("export") / "t.npz"
    export.build_full(s, avg, out, 400_000, name="test", listing=[root], seats=SEATS, blinds=[0.0, 0.5, 1.0],
                      stack=30.0, pool_deals=20_000, hands=300, log=lambda *a: None,
                      post_caution=lambda info: "river" if info["street"] == "river" else "")
    z = np.load(out)
    return z, json.loads(str(z["meta"])), out


def test_the_full_export_writes_spots_and_decisions_that_match_the_tables(game, exported):
    s, avg = game
    flat = s.flat
    z, meta, _ = exported
    assert meta["format"] == 3 and len(meta["spots"]) == 1 and meta["post_spots"] and meta["post_ends"]
    assert z["freq0"].shape == (2, 5) and np.allclose(z["freq0"], flat.block(avg, 0))
    kind, spot, sl, col, hand = z["post_kind"], z["post_spot"], z["post_slot"], z["post_col"], z["post_hand"]
    assert 250 <= meta["hands"] <= 300 + 20 and meta["hands_out_of_room"] == 0
    paths = drills.node_paths(flat)
    for i in np.flatnonzero(kind == 0)[::7]:
        info = meta["post_spots"][spot[i]]
        node = flat.paths[tuple(info["id"][5:].split("/"))]
        hero = flat.node_player[node]
        if hero == 0:
            assert col[i] == z["hand_cards"][hand[i], 0]   # Kuhn: the column is the seat's card
        k = len(info["actions"])
        assert np.allclose(z["post_freq"][sl[i], :k], flat.block(avg, node)[:, col[i]])
        assert info["hero"] == hero and info["id"] == "post:" + "/".join(paths[node])
        assert info["caution"] == ("river" if info["street"] == "river" else "")
        assert len(info["texts"]) == k
    on = (kind == 0) & z["post_main"]
    assert (z["post_n"][sl[on]] > 0).all()     # on the solution's own line every spot has a value; off it, some
                                               # come only after moves it never makes, and have none
    # the seat table: the chips everyone has put in add up to the pot, and the hero is still in the hand
    for info in meta["post_spots"] + meta["spots"]:
        table = info["table"]
        assert [r["seat"] for r in table] == list(SEATS)
        assert sum(30.0 - r["left"] for r in table) == pytest.approx(info["pot"])
        assert not table[info["hero"]]["out"]
    assert [r["front"] for r in meta["spots"][0]["table"]] == [0.0, 0.5, 1.0]     # preflop: the blinds in front
    for end in meta["post_ends"]:
        assert sum(30.0 - r["left"] for r in end["table"]) == pytest.approx(end["pot"])
        assert [not r["out"] for r in end["table"]] == end["live"]
        assert end["showdown"] == (sum(end["live"]) > 1)


def test_every_answer_is_followed_to_the_end_of_the_hand(game, exported):
    s, _ = game
    flat = s.flat
    z, meta, _ = exported
    kind, parent, via, hand = z["post_kind"], z["post_parent"], z["post_via"], z["post_hand"]
    spot, main, result, winners = z["post_spot"], z["post_main"], z["post_result"], z["post_winners"]
    children = {}
    for r in range(len(kind)):
        if parent[r] >= 0:
            assert hand[parent[r]] == hand[r] and kind[parent[r]] == 0
            assert (int(parent[r]), int(via[r])) not in children       # one way on per answer
            children[(int(parent[r]), int(via[r]))] = r
    roots = np.flatnonzero(parent < 0)
    assert len(roots) == meta["hands"] and (kind[roots] == 0).all() and main[roots].all()
    on_line = 0
    for r in np.flatnonzero(kind == 0):
        info = meta["post_spots"][spot[r]]
        hero = info["hero"]
        assert hero == meta["post_spots"][spot[roots[hand[r]]]]["hero"]   # the same seat all hand
        for j, label in enumerate(info["actions"]):
            assert ((int(r), j) in children) == (label != "fold")       # every answer but a fold goes on
        on_line += main[r]
    assert on_line > len(roots)                             # the solution's own line goes past the first decision
    for r in np.flatnonzero(kind == 1):
        end, hero = meta["post_ends"][spot[r]], meta["post_spots"][spot[roots[hand[r]]]]["hero"]
        mine = 30.0 - end["table"][hero]["left"]
        assert end["live"][hero]                            # the hero never folds: a fold is not followed
        won = [p for p in range(3) if winners[r] >> p & 1]
        assert won and all(end["live"][p] for p in won)
        share = end["pot"] / len(won) if hero in won else 0.0
        assert result[r] == pytest.approx(share - mine)
        if end["showdown"]:                                 # Kuhn: the higher card wins
            cards = z["hand_cards"][hand[r]]
            live = [p for p in range(3) if end["live"][p]]
            assert won == [max(live, key=lambda p: cards[p])]


@pytest.mark.parametrize("cards", ["kuhn", "omaha"])
def test_a_kept_hand_is_dealt_again_exactly_as_it_was_sampled(game, cards):
    """Also with the real four-card deal, which, unlike Kuhn's, shuffles the deck it is given in place:
    a replay from a fresh deck must still give the cards that reached the spot (bug found 2026-12-15)."""
    s, avg = game
    flat = s.flat
    g, ctab = (s.game, s.ctab) if cards == "kuhn" else (kernel.OMAHA, kernel.card_data(np.zeros(52 ** 4, np.int16)))
    chunks, per = 4, 500
    rec = np.zeros((chunks, per * 24, drills.POOL_FIELDS), np.int32)
    count = np.zeros(chunks, np.int64)
    drills.sample_pool(g, 3, flat.tree_arrays(), s.val, avg, ctab, chunks, per, 1234, rec, count)
    rec = np.concatenate([rec[c, :count[c]] for c in range(chunks)])[::5]
    H, room = len(rec), 256
    out = np.zeros((H, room, drills.HAND_FIELDS), np.int32)
    res, dealt = np.zeros((H, room), np.float32), np.zeros((H, 17), np.int8)
    cnt, over = np.zeros(H, np.int64), np.zeros(H, np.int8)
    fold = np.array([l == "fold" for l in flat.labels])
    drills.expand_hands(g, 3, flat.tree_arrays(), s.val, avg, ctab, rec[:, 11].astype(np.int64),
                        rec[:, 0].astype(np.int64), fold, 1234, 99, out, res, dealt, cnt, over)
    assert (cnt > 0).all() and not over.any()
    assert (out[:, 0, 2] == rec[:, 0]).all() and (out[:, 0, 3] == rec[:, 1]).all()     # same spot, same column
    seat = flat.node_player[rec[:, 0]]
    for k in range(H):
        assert (dealt[k, 4 * seat[k]:4 * seat[k] + 4] == rec[k, 2:6]).all()           # same cards
        assert (dealt[k, 12:17] == rec[k, 6:11]).all()                                  # same board


def test_a_stopped_export_resumes_from_its_last_finished_pass(game, exported, tmp_path, monkeypatch):
    """The 300M-deal value pass takes three hours; on 2026-12-15 it was killed for memory 2 h 40 min in.
    Its running sums are saved after each seat's pass, and a second run picks up from there."""
    s, avg = game
    flat = s.flat
    z_full, _, _ = exported
    root = Spot("open:BTN", "open", 0, 0, (), "You are BTN", "everyone folds", 1.5, 1.0,
                tuple(flat.labels[:flat.node_nact[0]]))
    args = dict(name="test", listing=[root], seats=SEATS, blinds=[0.0, 0.5, 1.0], stack=30.0, pool_deals=20_000,
                hands=300, post_caution=lambda info: "river" if info["street"] == "river" else "")
    out = tmp_path / "t.npz"
    real, calls, lines = drills.action_values, [], []

    def stopped(*a):
        calls.append(1)
        if len(calls) == 5:                             # half 2, second seat
            raise MemoryError("killed")
        real(*a)

    monkeypatch.setattr(drills, "action_values", stopped)
    with pytest.raises(MemoryError):
        export.build_full(s, avg, out, 400_000, log=lambda *a: None, **args)
    monkeypatch.setattr(drills, "action_values", real)
    assert not out.exists() and (tmp_path / "t.npz.parts" / "half1.npz").exists()
    export.build_full(s, avg, out, 400_000, log=lambda *a: lines.append(" ".join(map(str, a))), **args)
    assert sum("resuming" in l for l in lines) == 2
    assert sum("deals in" in l for l in lines) == 2     # only half 2's last two seats ran again
    assert not (tmp_path / "t.npz.parts").exists()
    z = np.load(out)
    for f in z_full.files:
        if f != "meta":
            assert np.allclose(z[f], z_full[f], equal_nan=True), f
