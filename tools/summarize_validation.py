"""Tables for the step 2 report from reports/validation/*.json (written by plo.validate).

    .venv/bin/python tools/summarize_validation.py [reports/validation]
    .venv/bin/python tools/summarize_validation.py solution reports/validation/baseline-v1-40m.json [...]

Prints markdown: regret matching+ (plain and linear average) vs signed regret per seat (mean and spread over seeds), coverage,
importance weights, coverage by later decisions, the planted leak and the production reference.
With `solution`, one block per file instead: every seat with interval, coverage, ESS and weights.
"""
import json
import sys
from pathlib import Path

import numpy as np

SEATS = ["UTG", "HJ", "CO", "BTN", "SB", "BB"]
RULES = {"plus": "RM+, plain average", "pluslin": "RM+, linear average (previous default)",
         "signed": "Signed regret, plain average"}


def load(folder):
    return {p.stem: json.loads(p.read_text()) for p in sorted(Path(folder).glob("*.json"))}


def by_seat(report):
    return {r["seat_name"]: r for r in report["results"]}


def ms(xs, fmt="{:.2f}"):
    xs = np.asarray(xs, float)
    return (fmt + " ± " + fmt).format(xs.mean(), xs.std(ddof=1)) if len(xs) > 1 else fmt.format(xs[0])


def solution(paths):
    for path in paths:
        d = json.loads(Path(path).read_text())
        res = by_seat(d)
        r0 = d["results"][0]
        print(f"### {path}: {d['solution_deals']:,} solution deals; validation {r0['train_deals']:,} training and "
              f"{r0['eval_deals']:,} held-out deals per seat, {r0['eps']:.0%} uniform, seed {r0['seed']}\n")
        print("| Seat | Held-out gain ± 95% | In-sample (biased up) | Priced share | Median ESS | Switched share "
              "| Rare-branch part | Largest weight | ESS per visit |")
        print("|---|---|---|---|---|---|---|---|---|")
        for seat in SEATS:
            r = res[seat]
            h, c, w, rb = r["held_out"], r["coverage"], r["weights"], r["rare_branch"]
            print(f"| {seat} | {h['gain']:.2f} ± {h['ci95']:.2f} | {r['in_sample']['gain']:.2f} | "
                  f"{100 * c['priced_decision_share']:.0f}% | {c['median_ess_by_decision']:.0f} | "
                  f"{100 * c['switched_decision_share']:.0f}% | {rb['gain']:+.3f} ± {rb['ci95']:.3f} | "
                  f"{w['max_weight']:.1f} | {w['ess_per_visit']:.2f} |")
        half = np.sqrt(sum(res[s]["held_out"]["ci95"] ** 2 for s in SEATS))
        print(f"| **Sum** | {sum(res[s]['held_out']['gain'] for s in SEATS):.2f} ± {half:.2f} | "
              f"{sum(res[s]['in_sample']['gain'] for s in SEATS):.2f} | | | | | | |\n")
        print("Priced share by later decisions (height 0 = the seat's last decision in the hand):\n")
        print("| Seat | " + " | ".join(f"height {lv['height']}: share / priced" for lv in res["UTG"]["levels"]) + " |")
        print("|---|" + "---|" * len(res["UTG"]["levels"]))
        for seat in SEATS:
            print(f"| {seat} | " + " | ".join(f"{100 * lv['decision_share']:.1f}% / {100 * lv['priced_share']:.0f}%"
                                             for lv in res[seat]["levels"]) + " |")
        print()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "solution":
        return solution(sys.argv[2:])
    data = load(sys.argv[1] if len(sys.argv) > 1 else "reports/validation")
    runs = {rule: [by_seat(v) for k, v in data.items() if k.startswith(f"cmp-{rule}-")] for rule in RULES}
    runs = {rule: v for rule, v in runs.items() if v}
    names = [RULES[rule] for rule in runs]

    print("### Held-out gain per seat, bb/100 (mean ± sd over seeds; primary result, a lower bound)\n")
    print("| Seat | " + " | ".join(names) + " | 95% half-width, one run |")
    print("|---|" + "---|" * len(runs) + "---|")
    totals = {rule: np.zeros(len(v)) for rule, v in runs.items()}
    for seat in SEATS:
        cells = []
        for rule in runs:
            xs = [r[seat]["held_out"]["gain"] for r in runs[rule]]
            totals[rule] += xs
            cells.append(ms(xs))
        hw = max(r[seat]["held_out"]["ci95"] for rule in runs for r in runs[rule])
        print(f"| {seat} | " + " | ".join(cells) + f" | ≤ {hw:.2f} |")
    print("| **Sum** | " + " | ".join(ms(totals[rule]) for rule in runs) + " | |\n")

    print("### In-sample gain per seat, bb/100 (biased upward: the same deals chose and scored the policy)\n")
    print("| Seat | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(runs))
    for seat in SEATS:
        print(f"| {seat} | " + " | ".join(ms([r[seat]["in_sample"]["gain"] for r in runs[rule]]) for rule in runs) + " |")

    print("\n### Coverage per seat (mean over seeds): priced share % / median ESS / switched share %\n")
    print("| Seat | " + " | ".join(names) + " | Rare-branch part, signed (bb/100) |")
    print("|---|" + "---|" * len(runs) + "---|")
    for seat in SEATS:
        row = [seat]
        for rule in runs:
            c = [r[seat]["coverage"] for r in runs[rule]]
            row.append(f"{100 * np.mean([x['priced_decision_share'] for x in c]):.0f} / "
                       f"{np.mean([x['median_ess_by_decision'] for x in c]):.0f} / "
                       f"{100 * np.mean([x['switched_decision_share'] for x in c]):.0f}")
        rb = [r[seat]["rare_branch"] for r in runs["signed"]]
        row.append(f"{np.mean([x['gain'] for x in rb]):+.3f} (± {max(x['ci95'] for x in rb):.3f}) on "
                   f"{100 * np.mean([x['deal_share'] for x in rb]):.3f}% of deals")
        print("| " + " | ".join(row) + " |")

    print("\n### Importance weights, signed regret (mean over seeds)\n")
    print("| Seat | Mean weight per visit | Largest weight | ESS per visit |")
    print("|---|---|---|---|")
    for seat in SEATS:
        w = [r[seat]["weights"] for r in runs["signed"]]
        print(f"| {seat} | {np.mean([x['mean_weight_per_visit'] for x in w]):.2f} | "
              f"{max(x['max_weight'] for x in w):.1f} | {np.mean([x['ess_per_visit'] for x in w]):.2f} |")

    print("\n### Coverage by later decisions, signed regret seed 11 (height 0 = no later decision of the seat)\n")
    print("| Seat | Height | Decision share | Priced share | Natural reach | Sampled reach |")
    print("|---|---|---|---|---|---|")
    first = runs["signed"][0]
    for seat in SEATS:
        for lv in first[seat]["levels"]:
            print(f"| {seat} | {lv['height']} | {100 * lv['decision_share']:.1f}% | {100 * lv['priced_share']:.0f}% | "
                  f"{lv['natural_reach']:.3f} | {lv['sampled_reach']:.3f} |")

    print("\n### Coverage by how often the seat itself reaches the spot, signed regret seed 11\n")
    print("| Seat | Own reach | Decision share | Priced share | Policy picks of rare actions |")
    print("|---|---|---|---|---|")
    for seat in SEATS:
        for b in first[seat]["own_reach_buckets"]:
            print(f"| {seat} | {b['own_reach']} | {100 * b['decision_share']:.1f}% | {100 * b['priced_share']:.0f}% | "
                  f"{b['rare_pick_cells']} |")

    if "plant-btn" in data:
        p = data["plant-btn"]
        r = p["results"][0]
        print(f"\n### Planted leak (blinds fold everything to a BTN open), production solution\n")
        print(f"- BTN held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f}, in-sample "
              f"{r['in_sample']['gain']:.2f}; rare-branch part {r['rare_branch']['gain']:.2f} "
              f"on {100 * r['rare_branch']['deal_share']:.2f}% of deals")
        print(f"- BTN raise first in: strategy {100 * p['btn_open_avg']:.1f}%, best response "
              f"{100 * p['btn_open_best_response']:.1f}%")
    if "trial-s1" in data:
        t = by_seat(data["trial-s1"])
        print(f"\n### Production solution (RM+, {data['trial-s1']['solution_deals']:,} deals)\n")
        print("| Seat | Held-out | In-sample (biased up) | Priced share |")
        print("|---|---|---|---|")
        for seat in SEATS:
            r = t[seat]
            print(f"| {seat} | {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} | {r['in_sample']['gain']:.2f} | "
                  f"{100 * r['coverage']['priced_decision_share']:.0f}% |")
        print(f"| **Sum** | {sum(t[s]['held_out']['gain'] for s in SEATS):.2f} | | |")


if __name__ == "__main__":
    main()
