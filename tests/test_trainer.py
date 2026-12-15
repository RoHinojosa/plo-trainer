"""Spots, hand descriptions, judging and the history database (no solution files needed)."""
import json
import random
import sqlite3
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from plo import config
from plo.cards import parse
from plo.flat import flatten
from plo.handtype import describe
from plo.spots import spots
from plo.trainer import STREETS, History, Solution, Trainer, leak_lines
from test_drills import exported, game      # noqa: F401  (fixtures: a small full game and its export)
from plo.tree import build


@pytest.fixture(scope="module")
def listing():
    cfg = config.load()
    flat = flatten(build(cfg), len(cfg.seats), 16432)
    return flat, spots(flat, cfg.seats, cfg.small_blind, cfg.big_blind)


def test_six_handed_has_5_15_15_and_4_spots(listing):
    _, sp = listing
    assert Counter(s.group for s in sp) == {"open": 5, "vs_open": 15, "vs_3bet": 15, "vs_limp": 4}
    assert len({s.id for s in sp}) == 39


def test_limped_pot_spots(listing):
    flat, sp = listing
    by_id = {s.id: s for s in sp}
    bb = by_id["vs_limp:SB>BB"]
    assert (bb.hero, bb.history, bb.pot, bb.to_call) == (5, "SB limps", 2.0, 0.0)
    assert bb.actions == ("check", "raise 3") and bb.caution
    sb = by_id["vs_limp:BTN>SB"]
    assert (sb.hero, sb.history, sb.pot, sb.to_call) == (4, "BTN limps", 2.5, 0.5) and sb.actions[:2] == ("fold", "limp")


def test_every_spot_is_a_decision_for_its_hero_with_the_right_price(listing):
    flat, sp = listing
    by_id = {s.id: s for s in sp}
    for s in sp:
        assert flat.node_player[s.node] == s.hero
    utg_bb = by_id["vs_open:UTG>BB"]
    assert (utg_bb.pot, utg_bb.to_call) == (5.0, 2.5)           # 0.5 + 1 + 3.5, BB owes 2.5 more
    assert utg_bb.actions[0] == "fold" and utg_bb.history == "UTG raises to 3.5"
    got_3bet = by_id["vs_3bet:UTG>BB"]
    assert got_3bet.hero == 0 and got_3bet.to_call > 0 and "BB raises" in got_3bet.history


def test_hand_descriptions():
    assert describe(parse("As Ks Qd Jd")) == "double-suited, rundown, ace-suited"
    assert describe(parse("Ah As Kh Ks")) == "double-suited, two pair, Aces and Kings, ace-suited"
    assert describe(parse("Kc Kd 7h 2s")) == "rainbow, pair of Kings"
    assert describe(parse("Ac 9d 6h 2s")) == "rainbow, scattered"


def synthetic(tmp_path, freq, ev, n):
    """One spot with three actions and three hand classes."""
    meta = dict(version="v0", stack_bb=30, seats=["A", "B"], solution_deals=1, deals_per_seat=1, built="x",
                tags=["hand 0", "hand 1", "hand 2"],
                spots=[dict(id="open:UTG", group="open", hero=0, title="UTG: test", history="everyone folds",
                            pot=1.5, to_call=1.0, actions=["fold", "call", "raise 3.5"], ev_se=0.1)])
    path = tmp_path / "t.npz"
    np.savez_compressed(path, meta=json.dumps(meta), weights=np.array([1.0, 2.0, 3.0]),
                        reps=np.array([parse("As Ks Qd Jd"), parse("Kc Kd 7h 2s"), parse("Ac 9d 6h 2s")], np.int8),
                        freq0=np.array(freq, np.float32), ev0=np.array(ev, np.float32), n0=np.array(n, np.int32))
    return path


def test_judging(tmp_path):
    #        rows are actions (fold, call, raise), columns are hands 0, 1, 2
    freq = [[0.00, 0.30, 0.90], [0.00, 0.65, 0.06], [1.00, 0.05, 0.04]]
    ev = [[0.0, 0.30, 0.5], [-0.5, 0.29, 0.2], [1.0, -0.5, -1.0]]
    sol = Solution(synthetic(tmp_path, freq, ev, [500, 500, 10]))
    best = sol.judge(0, 0, 2, 0.05)                  # raising the solution's pure best
    assert best["correct"] and best["lost"] == pytest.approx(0.0)
    near = sol.judge(0, 1, 1, 0.05)                  # call is within 0.05 of the best (0.01) and also mixed
    assert near["correct"] and near["lost"] == pytest.approx(0.01, abs=1e-6)
    mistake = sol.judge(0, 0, 0, 0.05)               # folding a hand the solution plays 100% of the time
    assert not mistake["correct"] and mistake["lost"] == pytest.approx(1.0)
    assert sol.judge(0, 0, 0, 1.5)["correct"]        # a big enough allowance forgives it
    mixed = sol.judge(0, 1, 2, 0.0)                  # raise is 0.05 of the time and costs 0.8: wrong
    assert not mixed["correct"]
    thin = sol.judge(0, 2, 1, 0.05)                  # only 10 deals behind hand 2: no price; played just 6%
    assert thin["lost"] is None and not thin["correct"] and "Too few samples" in thin["why"]


def test_history_totals_match_sql(tmp_path):
    t = Trainer(synthetic(tmp_path, [[0.2] * 3, [0.3] * 3, [0.5] * 3], [[0.0] * 3, [0.1] * 3, [-0.2] * 3], [500] * 3),
                tmp_path / "h.sqlite")
    for k in range(7):
        t.answer("open:UTG", k % 3, k % 3, ["As", "Ks", "Qd", "Jd"], 0.05)
    totals = t.history.totals(30)
    db = sqlite3.connect(tmp_path / "h.sqlite")
    n, right, lost = db.execute("SELECT COUNT(*), SUM(correct), SUM(ev_lost) FROM answers").fetchone()
    assert (totals["hands"], totals["correct"]) == (n, right) == (7, right)
    assert totals["ev_lost"] == pytest.approx(lost)
    rows = t.history.by_spot(30)
    assert rows[0]["spot"] == "open:UTG" and rows[0]["hands"] == 7
    assert leak_lines(rows, {"open:UTG": "UTG: test"})[0].startswith("UTG: test: 7 hands")
    deal = t.deal("open", focus=True)
    assert deal["spot"] == "open:UTG" and len(deal["cards"]) == 4 and len(deal["choices"]) == 3


def test_big_blind_and_3bet_spots_are_flagged_least_trusted(listing):
    _, sp = listing
    flagged = {s.id for s in sp if s.caution}
    assert {s.id for s in sp if s.hero == 5 or s.group == "vs_3bet"} == flagged
    assert "open:UTG" not in flagged and "vs_open:BTN>BB" in flagged and "vs_3bet:UTG>HJ" in flagged


def test_the_page_names_its_figures_with_the_four_labels(tmp_path):
    t = Trainer(synthetic(tmp_path, [[0.2] * 3, [0.3] * 3, [0.5] * 3], [[0.0] * 3, [0.1] * 3, [-0.2] * 3], [500] * 3),
                tmp_path / "h.sqlite")
    note = t.stats()["note"]
    assert "approximated game theory" in note and "estimated EV" in note
    assert "GTO" not in note and "v0 estimate" not in note
    page = (Path(__file__).resolve().parent.parent / "plo" / "trainer.html").read_text()
    assert "statistical confidence" in page and "v0 estimate" not in page and "GTO" not in page


def synthetic_full(tmp_path):
    """A file from the full game: the one preflop spot of `synthetic`, two postflop spots and three drills."""
    base = np.load(synthetic(tmp_path, [[0.2] * 3, [0.3] * 3, [0.5] * 3], [[0.0] * 3, [0.1] * 3, [-0.2] * 3], [500] * 3))
    meta = json.loads(str(base["meta"]))
    common = dict(hero=1, line="x", preflop="A raises to 3.5, B calls", players=2, pot=7.5, behind=26.5, ev_se=0.05,
                  seen=10, drills=2)
    meta["solution"] = dict(name="Postflop Baseline v1", postflop=True)
    meta["post_spots"] = [
        dict(common, id="post:x/check", street="flop", title="You are B on the flop", history="Preflop: ...",
             family="A raises to 3.5, B calls · flop · no bet to you", to_call=0.0, caution="",
             actions=["check", "bet 3.75", "bet 7.5"], texts=["Check", "Bet 3.75 (half pot)", "Bet 7.5 (pot)"]),
        dict(common, id="post:x/check/check/bet 5", street="river", title="You are B on the river",
             history="Preflop: ...", family="A raises to 3.5, B calls · river · facing a bet", to_call=5.0,
             caution="your last decision in the hand, the least checked kind",
             actions=["fold", "call", "raise 20"], texts=["Fold", "Call 5", "Raise pot (puts in 20)"])]
    parse_ = lambda s: [int(c) for c in parse(s)]                     # noqa: E731
    cards = np.array([parse_("As Ks Qd Jd") + parse_("2c 7d 9h Tc 3s"),
                      parse_("Kc Kd 7h 2s") + parse_("2c 7d 9h Tc 3s"),
                      parse_("Ac 9d 6h 2s") + parse_("Jc 8c 4h 5d 5s")], np.int8)
    path = tmp_path / "full.npz"
    arrays = {k: base[k] for k in base.files if k != "meta"}
    np.savez_compressed(path, meta=json.dumps(meta), post_cards=cards, post_spot=np.array([0, 0, 1], np.int32),
                        post_slot=np.array([0, 1, 2], np.int32), post_col=np.zeros(3, np.int32),
                        post_freq=np.array([[0.6, 0.4, 0.0], [0.0, 0.05, 0.95], [0.5, 0.5, 0.0]], np.float32),
                        post_ev=np.array([[1.0, 1.1, 0.2], [0.0, 0.5, 2.0], [-2.0, -2.0, -9.0]], np.float32),
                        post_n=np.array([800, 900, 12], np.int32), **arrays)
    return path


def test_postflop_drills_are_dealt_with_their_board_and_judged(tmp_path):
    t = Trainer(synthetic_full(tmp_path), tmp_path / "h.sqlite")
    assert t.stats()["postflop"] and "hands like yours on boards like this" in t.sol.note()
    flop = t.deal("flop")
    assert flop["spot"] == "post:x/check" and len(flop["cards"]) == 4 and len(flop["board"]) == 3
    assert flop["behind"] == 26.5 and [c["text"] for c in flop["choices"]][1] == "Bet 3.75 (half pot)"
    river = t.deal("river")
    assert river["cls"] == 2 and len(river["board"]) == 5
    shown = river["cards"] + river["board"]                    # suits swapped together: still 9 different cards
    assert len(set(shown)) == 9 and [c[0] for c in river["board"]] == ["J", "8", "4", "5", "5"]
    assert sorted(c[1] for c in river["board"][:2]) == [river["board"][0][1]] * 2     # the two clubs stay one suit
    v = t.answer(flop["spot"], 1, 0, flop["cards"], 0.05, flop["board"])     # drill 1: check, best is pot (2.0)
    assert not v["correct"] and v["lost"] == pytest.approx(2.0) and "hands like yours" in flop["note"]
    v = t.answer(river["spot"], 2, 1, river["cards"], 0.05, river["board"])  # 12 deals: no price; call 50%: fine
    assert v["correct"] and v["lost"] is None and v["caution"]
    hand = sqlite3.connect(tmp_path / "h.sqlite").execute("SELECT hand, choice, solution FROM answers").fetchone()
    assert " | " in hand[0] and hand[1] == "check" and hand[2] == "Postflop Baseline v1"
    worst = t.stats()["worst"]
    assert worst[0]["title"] == "Postflop: A raises to 3.5, B calls · flop · no bet to you" and worst[0]["hands"] == 1
    assert {t.deal("all")["group"] for _ in range(60)} >= {"open", "flop", "river"}
    assert t.deal("river", focus=True)["spot"] == "post:x/check/check/bet 5"


def test_preflop_only_files_and_old_histories_still_work(tmp_path):
    db = tmp_path / "h.sqlite"
    sqlite3.connect(db).executescript(
        "CREATE TABLE answers (id INTEGER PRIMARY KEY, at TEXT NOT NULL, stack_bb REAL NOT NULL, spot TEXT NOT NULL,"
        " hand TEXT NOT NULL, cls INTEGER NOT NULL, choice TEXT NOT NULL, ev_lost REAL, correct INTEGER NOT NULL,"
        " allowance REAL NOT NULL); INSERT INTO answers VALUES (1, '2026-12-01', 30, 'open:UTG', 'x', 0, 'fold', 0.1, 0, 0.05);")
    t = Trainer(synthetic(tmp_path, [[0.2] * 3, [0.3] * 3, [0.5] * 3], [[0.0] * 3, [0.1] * 3, [-0.2] * 3], [500] * 3), db)
    assert not t.stats()["postflop"] and t.deal("flop")["spot"] == "open:UTG"       # no drills: preflop instead
    t.answer("open:UTG", 0, 2, ["As", "Ks", "Qd", "Jd"], 0.05)
    assert t.history.totals(30)["hands"] == 2


def test_a_hand_plays_on_street_by_street_to_its_end(exported, tmp_path):
    _, meta, path = exported
    t = Trainer(path, tmp_path / "h.sqlite")
    assert t.sol.hands
    rng = random.Random(5)
    seen = set()
    for _ in range(60):
        d = t.deal("postflop")
        assert d["kind"] == "decision" and d["street"] == "flop" and d["hands"]
        cards, steps = d["cards"], 0
        while d["kind"] == "decision":
            labels = t.sol.post[t.sol.post_index[d["spot"]]]["actions"]
            choice = rng.randrange(len(labels))
            v = t.answer(d["spot"], d["cls"], choice, d["cards"], 0.05, d["board"], d["suits"])
            nxt = v["next"]
            if labels[choice] == "fold":
                assert nxt["kind"] == "fold" and nxt["result"] < 0
            if nxt["kind"] == "decision":                   # same cards, the board only grows
                assert nxt["cards"] == cards and nxt["board"][:len(d["board"])] == d["board"]
                assert STREETS.index(nxt["street"]) >= STREETS.index(d["street"]) and nxt["suits"] == d["suits"]
            d, steps = nxt, steps + 1
        seen.add(d["kind"])
        if d["kind"] == "end":
            seen.add(("showdown", d["title"] == "Showdown"))
            assert d["cards"] == cards and ("You" in d["text"]) and d["text"].endswith(".")
            assert set(map(int, d["shown"])) == ({p for p in range(3) if d["table"][p]["out"] is False} - {d["hero"]}
                                                 if d["title"] == "Showdown" else set())
        if steps > 1:
            seen.add("played on")
    assert {"end", "fold", "played on", ("showdown", True), ("showdown", False)} <= seen
    assert t.history.totals(30)["hands"] > 60                   # every decision of a hand is judged and kept
    assert len(t.sol.items["turn"]) and all(t.sol.post_main[t.sol.items["river"]])
