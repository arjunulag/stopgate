"""Run the benchmark and write everything the report needs to results/."""
from __future__ import annotations

import json
import os

from stopgate import cost
from stopgate.generator import ASK, generate, split
from stopgate.policies import (AlwaysAsk, Keyword, NaiveBayes, NeverAsk,
                               TwoStrikes)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")

N_SESSIONS = 400
SEED = 7
MIX = (0.70, 0.18, 0.12)
SEEDS = [7, 8, 9, 10, 11]


# (label, factory). A factory so every run gets a fresh, untrained policy.
POLICIES = [
    ("always ask", AlwaysAsk),
    ("never ask", NeverAsk),
    ("keyword rules", Keyword),
    ("naive bayes", lambda: NaiveBayes(margin=0.0)),
    ("naive bayes + ask if unsure", lambda: NaiveBayes(margin=6.0)),
    ("two strikes", lambda: TwoStrikes(margin=6.0)),
]


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    events = generate(N_SESSIONS, seed=SEED, mix=MIX)
    train, test = split(events)
    truth = [e.label for e in test]

    rows = []
    for name, make in POLICIES:
        p = make().fit(train)
        actions = p.run(test)
        m = cost.metrics(truth, actions)
        m["policy"] = name
        m["confusion"] = cost.confusion(truth, actions)
        rows.append(m)

    # How stable is the ranking across generator seeds?
    stability = {}
    for name, make in POLICIES:
        vals = []
        for s in SEEDS:
            ev = generate(N_SESSIONS, seed=s, mix=MIX)
            tr, te = split(ev)
            p = make().fit(tr)
            vals.append(cost.metrics([e.label for e in te],
                                     p.run(te))["minutes_per_100_stops"])
        stability[name] = {"seeds": SEEDS, "minutes_per_100_stops": vals,
                           "min": min(vals), "max": max(vals),
                           "mean": sum(vals) / len(vals)}

    # Does the winner survive a different view of what a mistake costs?
    sweep = []
    for ratio in [1, 2, 5, 10, 12.5, 20, 50, 100]:
        stall = cost.INTERRUPT_MIN * ratio
        entry = {"stall_over_interrupt": ratio, "per_policy": {}}
        for name, make in POLICIES:
            p = make().fit(train)
            m = cost.metrics(truth, p.run(test), stall_min=stall)
            entry["per_policy"][name] = m["minutes_per_100_stops"]
        entry["best"] = min(entry["per_policy"], key=entry["per_policy"].get)
        sweep.append(entry)

    summary = {
        "generated_at_utc_date": "2026-12-14",
        "data": "simulated stop events, not real sessions",
        "n_sessions": N_SESSIONS,
        "seed": SEED,
        "mix_continue_answer_ask": list(MIX),
        "n_train_events": len(train),
        "n_test_events": len(test),
        "cost_weights_minutes": {"interrupt": cost.INTERRUPT_MIN,
                                 "stall": cost.STALL_MIN,
                                 "guess": cost.GUESS_MIN},
        "policies": rows,
        "seed_stability": stability,
        "cost_ratio_sweep": sweep,
    }
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    cols = ["policy", "interrupt_rate", "needless_interrupt_rate",
            "missed_blocker_rate", "blocker_recall", "accuracy",
            "minutes_per_100_stops"]
    with open(os.path.join(OUT, "policies.csv"), "w", encoding="utf-8") as fh:
        fh.write(",".join(cols) + "\n")
        for r in rows:
            fh.write(",".join(
                r[c] if c == "policy" else f"{r[c]:.4f}" for c in cols) + "\n")

    for r in sorted(rows, key=lambda r: r["minutes_per_100_stops"]):
        print(f"{r['policy']:>44}  interrupt {r['interrupt_rate']:.3f}  "
              f"missed {r['missed_blocker_rate']:.3f}  "
              f"min/100 {r['minutes_per_100_stops']:.1f}")


if __name__ == "__main__":
    main()
