"""The preflop trainer: one page, one command, everything stays on this computer.

    .venv/bin/python -m plo.trainer            # then open http://127.0.0.1:8000
    .venv/bin/python -m plo.trainer --data data/trainer.npz --db data/history.sqlite --port 8000

The page asks; this file deals the hands, judges the answers against the exported solution and keeps
the history in SQLite. Nothing here needs the local language model.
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
MIN_VISITS = 30          # fewer deals than this behind a hand and its EV is not shown
PLAYED_ENOUGH = 0.10     # an action the solution plays at least this often is never marked wrong
GROUPS = {"all": None, "open": "open", "vs_open": "vs_open", "vs_3bet": "vs_3bet"}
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


class Solution:
    """The exported spots: for every hand class, how often each action is played and what it is worth."""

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

    def note(self):
        """Where the figures come from and what kind of figures they are (the owner's four labels)."""
        src = self.meta.get("solution", {})
        return (f"{src.get('name', 'Solution')}, {self.meta['solution_deals']:,} solved deals. How often the "
                f"solution plays each action: approximated game theory. Values in bb: estimated EV; pots that "
                f"see a flop are scored by a fixed formula (flop value {src.get('flop_value', 'v0')}), not by "
                f"solved postflop play.")

    def hand_weights(self, i):
        w = self.weights * self.reach.get(i, 1.0)
        return w / w.sum()

    def judge(self, i, cls, choice, allowance):
        """Verdict for answering action number `choice` with hand class `cls` in spot `i`."""
        f, q, n = self.freq[i][:, cls], self.ev[i][:, cls].astype(float), int(self.n[i][cls])
        priced = n >= MIN_VISITS
        lost = max(0.0, float(q.max() - q[choice])) if priced else None
        correct = bool(f[choice] >= PLAYED_ENOUGH or (lost is not None and lost <= allowance))
        tag = self.meta["tags"][cls]
        labels = self.spots[i]["actions"]
        mix = ", ".join(f"{nice(l).lower()} {100 * x:.0f}%" for l, x in zip(labels, f) if x >= 0.01)
        if priced:
            best = labels[int(q.argmax())]
            why = (f"{tag}. The solution plays: {mix}. Best value: {nice(best).lower()} ({q.max():+.2f} bb); "
                   f"{nice(labels[choice]).lower()} gives up {lost:.2f} bb.")
        else:
            why = f"{tag}. The solution plays: {mix}. Too few samples to price this hand in bb."
        return dict(correct=correct, lost=lost, why=why, tag=tag, n=n,
                    actions=[dict(label=nice(l), freq=float(x), ev=float(v) if priced else None)
                             for l, x, v in zip(labels, f, q)],
                    best=int(q.argmax()) if priced else int(f.argmax()), ev_se=self.spots[i]["ev_se"],
                    caution=self.spots[i]["caution"])


class History:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(SCHEMA)
        self.db.commit()

    def add(self, stack_bb, spot, hand, cls, choice, ev_lost, correct, allowance):
        self.db.execute("INSERT INTO answers (at, stack_bb, spot, hand, cls, choice, ev_lost, correct, allowance) "
                        "VALUES (?,?,?,?,?,?,?,?,?)",
                        (time.strftime("%Y-%m-%d %H:%M:%S"), stack_bb, spot, hand, cls, choice, ev_lost,
                         int(correct), allowance))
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
        self.rng = random.Random()

    def pick_spot(self, group, focus):
        ids = [i for i, s in enumerate(self.sol.spots) if GROUPS[group] in (None, s["group"])]
        if not focus:
            return self.rng.choice(ids)
        lost = {r["spot"]: r["ev_lost"] for r in self.history.by_spot(self.stack)}
        top = max(lost.values(), default=0) or 1.0
        weights = [1.0 + 4.0 * lost.get(self.sol.spots[i]["id"], 0.0) / top for i in ids]
        return self.rng.choices(ids, weights)[0]

    def deal(self, group="all", focus=False):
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
                    cards=[name(c) for c in cards],
                    choices=[dict(index=j, text=nice(l)) for j, l in enumerate(sp["actions"])])

    def answer(self, spot, cls, choice, cards, allowance):
        i = self.sol.index[spot]
        verdict = self.sol.judge(i, cls, choice, allowance)
        recorded = verdict["lost"] if verdict["lost"] is not None else (0.0 if verdict["correct"] else None)
        self.history.add(self.stack, spot, " ".join(cards), cls, self.sol.spots[i]["actions"][choice],
                         recorded, verdict["correct"], allowance)
        return verdict

    def stats(self):
        t = self.history.totals(self.stack)
        return dict(totals=t, worst=[dict(r, title=self.titles.get(r["spot"], r["spot"]))
                                     for r in self.history.by_spot(self.stack)[:5]],
                    leaks=leak_lines(self.history.by_spot(self.stack, days=7), self.titles),
                    note=self.sol.note())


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
                                     body["cards"], float(body["allowance"])))

        def log_message(self, *args):
            pass
    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/trainer.npz")
    ap.add_argument("--db", default="data/history.sqlite")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    trainer = Trainer(args.data, args.db)
    print(f"{len(trainer.sol.spots)} spots, {trainer.stack:g}bb. Open http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", args.port), handler(trainer)).serve_forever()


if __name__ == "__main__":
    main()
