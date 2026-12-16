"""The trainer: one page, one command, everything stays on this computer.

    .venv/bin/python -m plo.trainer            # Postflop Baseline v1, whole hands (data/trainer-postflop-v1-hands.npz); open http://127.0.0.1:8000
    .venv/bin/python -m plo.trainer --data data/trainer-postflop-v1.npz      # the same solution, one decision per drill
    .venv/bin/python -m plo.trainer --data data/trainer-baseline-v2.npz      # Preflop Baseline v2, preflop spots only
    .venv/bin/python -m plo.trainer --data FILE --db data/history.sqlite --port 8000

The page asks; this file deals the hands, judges the answers against the exported solution and keeps
the history in SQLite. Files from a solution of the full game (plo.export.build_full, tools/m7_export.py)
also hold flop, turn and river drills: real hands dealt in play, each judged by the solution's answer for
its hand group on its kind of board. Nothing here needs the local language model.
"""
import argparse
import json
import random
import sqlite3
import time
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from plo.cards import name
from plo.config import DEFAULT_PATH
from plo.spots import caution

PAGE = Path(__file__).with_name("trainer.html")
DEFAULT_DATA = "data/trainer-postflop-v1-hands.npz"
MIN_VISITS = 30          # fewer deals than this behind a hand and its EV is not shown
PLAYED_ENOUGH = 0.10     # an action the solution plays at least this often is never marked wrong
POSTFLOP_SHARE = 0.5     # "All spots": how often a postflop drill is dealt, when the file has them
PRE_GROUPS = ("open", "vs_open", "vs_3bet", "vs_limp")
STREETS = ("flop", "turn", "river")
GROUPS = ("all", "preflop", *PRE_GROUPS, "postflop", *STREETS)
BOARD_CARDS = {"flop": 3, "turn": 4, "river": 5}
GROUPED = ("The solution answers for hands like yours on boards like this (its hand group and board class), "
           "not for these exact cards")
SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, stack_bb REAL NOT NULL, spot TEXT NOT NULL,
    hand TEXT NOT NULL, cls INTEGER NOT NULL, choice TEXT NOT NULL,
    ev_lost REAL, correct INTEGER NOT NULL, allowance REAL NOT NULL)
"""


def nice(label):
    if label.startswith("raise"):
        return "Raise to " + label.split()[1]
    if label.startswith("all-in"):
        return "All-in (" + label.split()[1] + ")"
    return label.capitalize()


def default_allowance():
    with open(DEFAULT_PATH, "rb") as f:
        return tomllib.load(f)["trainer"]["mistake_allowance_bb"]


def verdict(f, q, n, texts, choice, allowance, tag, ev_se, caution_text):
    """Judge action number `choice` given how often the solution plays each action (f), what each is worth
    (q, bb) and the deals behind those values (n)."""
    priced = n >= MIN_VISITS
    lost = max(0.0, float(q.max() - q[choice])) if priced else None
    correct = bool(f[choice] >= PLAYED_ENOUGH or (lost is not None and lost <= allowance))
    mix = ", ".join(f"{t.lower()} {100 * x:.0f}%" for t, x in zip(texts, f) if x >= 0.01)
    lead = f"{tag}. " if tag else ""
    if priced:
        best = texts[int(q.argmax())]
        why = (f"{lead}The solution plays: {mix}. Best value: {best.lower()} ({q.max():+.2f} bb); "
               f"{texts[choice].lower()} gives up {lost:.2f} bb.")
    else:
        why = f"{lead}The solution plays: {mix}. Too few samples to price this hand in bb."
    return dict(correct=correct, lost=lost, why=why, tag=tag, n=n,
                actions=[dict(label=t, freq=float(x), ev=float(v) if priced else None) for t, x, v in zip(texts, f, q)],
                best=int(q.argmax()) if priced else int(f.argmax()), ev_se=ev_se, caution=caution_text)


class Solution:
    """The exported spots: for every hand class, how often each action is played and what it is worth; and,
    for files from the full game, the postflop drills."""

    def __init__(self, path):
        z = np.load(path)
        self.meta = json.loads(str(z["meta"]))
        self.weights = z["weights"]
        self.reps = z["reps"]
        self.spots = self.meta["spots"]
        for sp in self.spots:                                # files exported before the flag existed
            sp.setdefault("caution", caution(sp["group"], sp["hero"], len(self.meta["seats"])))
        self.index = {s["id"]: i for i, s in enumerate(self.spots)}
        self.freq = [z[f"freq{i}"] for i in range(len(self.spots))]
        self.ev = [z[f"ev{i}"] for i in range(len(self.spots))]
        self.n = [z[f"n{i}"] for i in range(len(self.spots))]
        self.reach = {i: z[f"reach{i}"] for i in range(len(self.spots)) if f"reach{i}" in z.files}
        self.post = self.meta.get("post_spots", [])
        self.post_index = {s["id"]: i for i, s in enumerate(self.post)}
        self.hands = "hand_cards" in z.files                # whole hands (format 3): play on street by street
        if self.post:
            self.post_spot, self.post_slot = z["post_spot"], z["post_slot"]
            self.post_freq, self.post_ev, self.post_n = z["post_freq"], z["post_ev"], z["post_n"]
            street = np.array([STREETS.index(s["street"]) for s in self.post])
            if self.hands:
                self.hand_cards, self.post_hand = z["hand_cards"], z["post_hand"]
                self.post_kind, self.post_main = z["post_kind"], z["post_main"]
                self.post_result, self.post_winners = z["post_result"], z["post_winners"]
                self.ends = self.meta["post_ends"]
                parent, via = z["post_parent"].astype(np.int64), z["post_via"].astype(np.int64)
                has = np.flatnonzero(parent >= 0)
                keys = parent[has] * 64 + via[has]
                order = np.argsort(keys)
                self.child_keys, self.child_rec = keys[order], has[order]
                dec = self.post_kind == 0
                st = np.where(dec, street[np.where(dec, self.post_spot, 0)], -1)
                # a street's drills: decisions on the hand as the solution plays it, as they come up in play
                self.items = {name_: np.flatnonzero(dec & self.post_main & (st == k)) for k, name_ in enumerate(STREETS)}
                self.items["postflop"] = np.flatnonzero(parent < 0)       # all streets: a hand from its start
            else:
                self.post_cards = z["post_cards"]
                street = street[self.post_spot]
                self.items = {st: np.flatnonzero(street == k) for k, st in enumerate(STREETS)}
                self.items["postflop"] = np.arange(len(self.post_spot))

    def note(self):
        """Where the figures come from and what kind of figures they are (the owner's four labels)."""
        src = self.meta.get("solution", {})
        head = f"{src.get('name', 'Solution')}, {self.meta['solution_deals']:,} solved deals."
        if src.get("postflop"):
            return (f"{head} How often the solution plays each action: approximated game theory; after the "
                    f"flop, for hands like yours on boards like this. Values in bb: estimated EV, from "
                    f"{self.meta['deals_per_seat']:,} deals per seat, with flop, turn and river played out in "
                    f"the solved pots; the few pots outside them are scored by the flop formula v0.1.")
        return (f"{head} How often the solution plays each action: approximated game theory. Values in bb: "
                f"estimated EV; pots that see a flop are scored by a fixed formula (flop value "
                f"{src.get('flop_value', 'v0')}), not by solved postflop play.")

    def hand_weights(self, i):
        w = self.weights * self.reach.get(i, 1.0)
        return w / w.sum()

    def judge(self, i, cls, choice, allowance):
        """Verdict for answering action number `choice` with hand class `cls` in preflop spot `i`."""
        sp = self.spots[i]
        return verdict(self.freq[i][:, cls], self.ev[i][:, cls].astype(float), int(self.n[i][cls]),
                       [nice(l) for l in sp["actions"]], choice, allowance, self.meta["tags"][cls], sp["ev_se"],
                       sp["caution"])

    def child(self, item, choice):
        """The record the hand goes on to when action `choice` is taken at decision `item` (None if it was
        not kept: a fold, or a hand that ran out of room)."""
        key = int(item) * 64 + int(choice)
        i = int(np.searchsorted(self.child_keys, key))
        return int(self.child_rec[i]) if i < len(self.child_keys) and self.child_keys[i] == key else None

    def judge_post(self, item, choice, allowance):
        """Verdict for answering action number `choice` on postflop drill `item`."""
        sp = self.post[int(self.post_spot[item])]
        k, row = len(sp["actions"]), int(self.post_slot[item])
        return verdict(self.post_freq[row, :k], self.post_ev[row, :k].astype(float), int(self.post_n[row]),
                       sp["texts"], choice, allowance, "", sp["ev_se"], sp["caution"])


class History:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(SCHEMA)
        if "solution" not in [r[1] for r in self.db.execute("PRAGMA table_info(answers)")]:
            self.db.execute("ALTER TABLE answers ADD COLUMN solution TEXT")     # older histories: left empty
        self.db.commit()

    def add(self, stack_bb, spot, hand, cls, choice, ev_lost, correct, allowance, solution=None):
        self.db.execute("INSERT INTO answers (at, stack_bb, spot, hand, cls, choice, ev_lost, correct, allowance, "
                        "solution) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (time.strftime("%Y-%m-%d %H:%M:%S"), stack_bb, spot, hand, cls, choice, ev_lost,
                         int(correct), allowance, solution))
        self.db.commit()

    def totals(self, stack_bb):
        n, right, lost = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(correct),0), COALESCE(SUM(ev_lost),0) FROM answers WHERE stack_bb=?",
            (stack_bb,)).fetchone()
        return dict(hands=n, correct=right, ev_lost=lost)

    def by_spot(self, stack_bb, days=None):
        where = "stack_bb=?" + (" AND at >= datetime('now','localtime',?)" if days else "")
        args = (stack_bb, f"-{days} days") if days else (stack_bb,)
        rows = self.db.execute(
            f"SELECT spot, COUNT(*), SUM(1-correct), COALESCE(SUM(ev_lost),0) FROM answers WHERE {where} "
            "GROUP BY spot ORDER BY SUM(ev_lost) DESC", args).fetchall()
        return [dict(spot=s, hands=n, missed=m, ev_lost=e) for s, n, m, e in rows]

    def misses(self, stack_bb, spot):
        return [r[0] for r in self.db.execute(
            "SELECT DISTINCT cls FROM answers WHERE stack_bb=? AND spot=? AND correct=0", (stack_bb, spot))]


def by_family(rows, family):
    """Postflop spots are too many to rank one by one: add up their rows by family (pot, street, facing a bet
    or not). Preflop rows stay as they are. Sorted by bb given up."""
    out = {}
    for r in rows:
        key = family.get(r["spot"], r["spot"])
        o = out.setdefault(key, dict(spot=key, hands=0, missed=0, ev_lost=0.0))
        for f in ("hands", "missed", "ev_lost"):
            o[f] += r[f]
    return sorted(out.values(), key=lambda r: -r["ev_lost"])


def leak_lines(by_spot, titles, top=3):
    """Plain-words weekly leak report from the SQL totals (no model involved)."""
    lines = []
    for row in by_spot[:top]:
        if row["ev_lost"] <= 0:
            break
        lines.append(f"{titles.get(row['spot'], row['spot'])}: {row['hands']} hands, {row['missed']} missed, "
                     f"{row['ev_lost']:.2f} bb given up ({row['ev_lost'] / row['hands']:.2f} per hand)")
    return lines


class Trainer:
    def __init__(self, data_path, db_path):
        self.sol = Solution(data_path)
        self.history = History(db_path)
        self.stack = self.sol.meta["stack_bb"]
        self.titles = {s["id"]: s["title"] for s in self.sol.spots}
        self.family = {s["id"]: "Postflop: " + s["family"] for s in self.sol.post}
        self.rng = random.Random()

    def lost_by_spot(self):
        return {r["spot"]: r["ev_lost"] for r in self.history.by_spot(self.stack)}

    def pick_spot(self, group, focus):
        ids = [i for i, s in enumerate(self.sol.spots) if group in ("all", "preflop", s["group"])]
        if not focus:
            return self.rng.choice(ids)
        lost = self.lost_by_spot()
        top = max(lost.values(), default=0) or 1.0
        weights = [1.0 + 4.0 * lost.get(self.sol.spots[i]["id"], 0.0) / top for i in ids]
        return self.rng.choices(ids, weights)[0]

    def deal(self, group="all", focus=False):
        post = self.sol.post and (group in ("postflop", *STREETS) or
                                  (group == "all" and self.rng.random() < POSTFLOP_SHARE))
        if post:
            return self.deal_post("postflop" if group == "all" else group, focus)
        if group in ("postflop", *STREETS):
            group = "all"                                    # a file with preflop spots only
        i = self.pick_spot(group, focus)
        sp = self.sol.spots[i]
        missed = self.history.misses(self.stack, sp["id"]) if focus else []
        if missed and self.rng.random() < 0.3:
            cls = self.rng.choice(missed)
        else:
            cls = int(np.random.default_rng(self.rng.getrandbits(63)).choice(len(self.sol.weights),
                                                                              p=self.sol.hand_weights(i)))
        suits = self.rng.sample(range(4), 4)                 # same hand class, shown with other suit letters
        cards = sorted((int(c) >> 2) * 4 + suits[int(c) & 3] for c in self.sol.reps[cls])[::-1]
        return dict(spot=sp["id"], title=sp["title"], history=sp["history"], pot=sp["pot"],
                    to_call=sp["to_call"], stack=self.stack, group=sp["group"], cls=cls, caution=sp["caution"],
                    cards=[name(c) for c in cards], board=[], behind=None, street="preflop",
                    hero=sp["hero"], table=sp.get("table"),
                    choices=[dict(index=j, text=nice(l)) for j, l in enumerate(sp["actions"])])

    def pick_item(self, group, focus):
        """A drill as it comes up in play; with `focus`, spots where more bb were given up come up more."""
        items = self.sol.items[group]
        if not focus:
            return int(items[self.rng.randrange(len(items))])
        lost = self.lost_by_spot()
        top = max(lost.values(), default=0) or 1.0
        spot_lost = np.array([lost.get(s["id"], 0.0) for s in self.sol.post])
        w = 1.0 + 4.0 * spot_lost[self.sol.post_spot[items]] / top
        return int(self.rng.choices(items.tolist(), w.tolist())[0])

    def deal_post(self, group, focus=False):
        item = self.pick_item(group, focus)
        sp = self.sol.post[int(self.sol.post_spot[item])]
        if focus and self.rng.random() < 0.3:                # a drill answered wrong before, at the same spot
            here = self.sol.post_index[sp["id"]]           # drill numbers from another export may not match
            missed = [m for m in self.history.misses(self.stack, sp["id"])
                      if 0 <= m < len(self.sol.post_spot) and self.sol.post_spot[m] == here
                      and (not self.sol.hands or self.sol.post_kind[m] == 0)]
            if missed:
                item = self.rng.choice(missed)
        return self.post_view(item, self.rng.sample(range(4), 4))

    def post_view(self, item, suits):
        """Postflop decision `item` as the page shows it; `suits`: the new suit letters for the hand and
        board (kept for the whole hand)."""
        sol = self.sol
        sp = sol.post[int(sol.post_spot[item])]
        swap = lambda c: (int(c) >> 2) * 4 + suits[int(c) & 3]          # noqa: E731
        if sol.hands:
            dealt, hero = sol.hand_cards[sol.post_hand[item]], sp["hero"]
            raw = np.concatenate([dealt[4 * hero:4 * hero + 4], dealt[-5:]])
        else:
            raw = sol.post_cards[item]
        hand = sorted((swap(c) for c in raw[:4]), reverse=True)
        board = [swap(c) for c in raw[4:4 + BOARD_CARDS[sp["street"]]]]
        board = sorted(board[:3], reverse=True) + board[3:]
        return dict(kind="decision", spot=sp["id"], title=sp["title"], history=sp["history"], pot=sp["pot"],
                    to_call=sp["to_call"], stack=self.stack, behind=sp["behind"], group=sp["street"], cls=int(item),
                    caution=sp["caution"], cards=[name(c) for c in hand], board=[name(c) for c in board],
                    note=GROUPED, street=sp["street"], hero=sp["hero"], table=sp.get("table"),
                    preflop=sp.get("preflop"), lines=sp.get("lines"), suits=list(suits), hands=sol.hands,
                    choices=[dict(index=j, text=t) for j, t in enumerate(sp["texts"])])

    def play_on(self, item, choice, suits):
        """What happens after answer `choice` at decision `item`: the hero's next decision, or how the hand
        ends. The others play as the solution plays their own cards, as dealt when the file was made."""
        sol = self.sol
        sp = sol.post[int(sol.post_spot[item])]
        hero, seats = sp["hero"], self.sol.meta["seats"]
        if sp["actions"][choice] == "fold":
            put = round(self.stack - sp["behind"], 2)
            return dict(kind="fold", text=f"You fold and lose the {put:g} bb you put in.", result=-put)
        nxt = sol.child(item, choice)
        if nxt is None:
            return dict(kind="missing", text="This hand was not saved past here.")
        if sol.post_kind[nxt] == 0:
            return self.post_view(nxt, suits)
        end = sol.ends[int(sol.post_spot[nxt])]
        dealt = sol.hand_cards[sol.post_hand[nxt]]
        swap = lambda c: (int(c) >> 2) * 4 + suits[int(c) & 3]          # noqa: E731
        hand = sorted((swap(c) for c in dealt[4 * hero:4 * hero + 4]), reverse=True)
        board = [swap(c) for c in dealt[-5:][:5 if end["showdown"] else BOARD_CARDS[end["street"]]]]
        board = sorted(board[:3], reverse=True) + board[3:]
        won = [p for p in range(len(seats)) if int(sol.post_winners[nxt]) >> p & 1]
        result = float(sol.post_result[nxt])
        shown = {p: [name(c) for c in sorted((swap(c) for c in dealt[4 * p:4 * p + 4]), reverse=True)]
                 for p in range(len(seats)) if end["showdown"] and end["live"][p] and p != hero}
        pot = end["pot"]
        if hero in won and len(won) == 1:
            text = f"You win the {pot:g} bb pot" + ("" if end["showdown"] else ": everyone else folds")
        elif hero in won:
            text = f"You split the {pot:g} bb pot with {' and '.join(seats[p] for p in won if p != hero)}"
        else:
            text = f"{' and '.join(seats[p] for p in won)} {'wins' if len(won) == 1 else 'split'} the {pot:g} bb pot"
        text += (f". You are up {result:.2f} bb on the hand." if result > 0.005 else
                 f". You lose {-result:.2f} bb on the hand." if result < -0.005 else ". You get back what you put in.")
        if end["showdown"] and end["street"] != "river":
            text = "All-in: the rest of the board is dealt. " + text
        return dict(kind="end", title="Showdown" if end["showdown"] else "The hand is over", history=end["history"],
                    preflop=end["preflop"], lines=end["lines"], table=end["table"], pot=pot, to_call=0,
                    stack=self.stack, street="river" if end["showdown"] else end["street"], hero=hero,
                    cards=[name(c) for c in hand], board=[name(c) for c in board], shown=shown,
                    winners=won, result=result, text=text)

    def answer(self, spot, cls, choice, cards, allowance, board=(), suits=None):
        name_ = self.sol.meta.get("solution", {}).get("name")
        if spot in self.sol.post_index:
            v = self.sol.judge_post(cls, choice, allowance)
            if self.sol.hands and suits is not None:
                v["next"] = self.play_on(cls, choice, suits)
            label = self.sol.post[self.sol.post_index[spot]]["actions"][choice]
            hand = " ".join(cards) + (" | " + " ".join(board) if board else "")
        else:
            i = self.sol.index[spot]
            v = self.sol.judge(i, cls, choice, allowance)
            label, hand = self.sol.spots[i]["actions"][choice], " ".join(cards)
        recorded = v["lost"] if v["lost"] is not None else (0.0 if v["correct"] else None)
        self.history.add(self.stack, spot, hand, cls, label, recorded, v["correct"], allowance, name_)
        return v

    def stats(self):
        t = self.history.totals(self.stack)
        titles = {**self.titles, **{f: f for f in self.family.values()}}
        return dict(totals=t, worst=[dict(r, title=titles.get(r["spot"], r["spot"]))
                                     for r in by_family(self.history.by_spot(self.stack), self.family)[:5]],
                    leaks=leak_lines(by_family(self.history.by_spot(self.stack, days=7), self.family), titles),
                    note=self.sol.note(), postflop=bool(self.sol.post))


def handler(trainer):
    class Handler(BaseHTTPRequestHandler):
        def send(self, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            args = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            if path == "/":
                self.send(PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path == "/deal":
                group = args.get("group", "all")
                self.send(trainer.deal(group if group in GROUPS else "all", args.get("focus") == "1"))
            elif path == "/stats":
                self.send(dict(trainer.stats(), allowance=default_allowance()))
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/answer":
                return self.send_error(404)
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send(trainer.answer(body["spot"], int(body["cls"]), int(body["choice"]),
                                     body["cards"], float(body["allowance"]), body.get("board", []),
                                     body.get("suits")))

        def log_message(self, *args):
            pass
    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DEFAULT_DATA, help="the solution file; data/trainer-baseline-v2.npz for Baseline v2")
    ap.add_argument("--db", default="data/history.sqlite")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    trainer = Trainer(args.data, args.db)
    print(f"{trainer.sol.meta.get('solution', {}).get('name', args.data)}: {len(trainer.sol.spots)} preflop spots, "
          f"{len(trainer.sol.post):,} postflop spots, {trainer.stack:g}bb. Open http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", args.port), handler(trainer)).serve_forever()


if __name__ == "__main__":
    main()
