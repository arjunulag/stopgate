"""What each kind of mistake costs, in minutes.

These weights are assumptions, not measurements. They are written here
once so every number in the report can be traced to them, and the sweep
in `run_benchmark.py` shows how much the ranking depends on them.

  interrupt  - a person is pulled in when the agent could have gone on.
  stall      - the agent carries on past something only a person can
               settle, so the task sits broken until the next check.
  guess      - the orchestrator answers a question it should have
               answered, but gets it wrong, or the agent guesses a
               convention and someone reworks it later.
"""
from __future__ import annotations

from typing import Dict, List

from .generator import ASK, ANSWER, CONTINUE

INTERRUPT_MIN = 2.0
STALL_MIN = 25.0
GUESS_MIN = 5.0


def confusion(truth: List[str], actions: List[str]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for t in (CONTINUE, ANSWER, ASK):
        for a in (CONTINUE, ANSWER, ASK):
            out[f"{t}->{a}"] = 0
    for t, a in zip(truth, actions):
        out[f"{t}->{a}"] += 1
    return out


def metrics(truth: List[str], actions: List[str],
            interrupt_min: float = INTERRUPT_MIN,
            stall_min: float = STALL_MIN,
            guess_min: float = GUESS_MIN) -> Dict[str, float]:
    n = len(truth)
    c = confusion(truth, actions)
    n_ask_true = sum(c[f"{ASK}->{a}"] for a in (CONTINUE, ANSWER, ASK))
    n_answer_true = sum(c[f"{ANSWER}->{a}"] for a in (CONTINUE, ANSWER, ASK))

    asked = sum(c[f"{t}->{ASK}"] for t in (CONTINUE, ANSWER, ASK))
    needless = c[f"{CONTINUE}->{ASK}"] + c[f"{ANSWER}->{ASK}"]
    missed = c[f"{ASK}->{CONTINUE}"] + c[f"{ASK}->{ANSWER}"]
    guessed = c[f"{ANSWER}->{CONTINUE}"]

    minutes = needless * interrupt_min + missed * stall_min + guessed * guess_min
    return {
        "n_events": n,
        "n_blockers": n_ask_true,
        "n_answerable": n_answer_true,
        "interrupt_rate": asked / n,
        "needless_interrupt_rate": needless / n,
        "missed_blocker_rate": (missed / n_ask_true) if n_ask_true else 0.0,
        "blocker_recall": 1 - ((missed / n_ask_true) if n_ask_true else 0.0),
        "accuracy": sum(1 for t, a in zip(truth, actions) if t == a) / n,
        "minutes_per_100_stops": 100 * minutes / n,
    }
