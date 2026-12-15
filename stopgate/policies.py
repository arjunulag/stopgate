"""Policies that read a stop event's text and choose an action.

Actions are the three an orchestrator can take: CONTINUE, ANSWER, ASK.
No policy ever sees the true label.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Dict, List

from .generator import ASK, ANSWER, CONTINUE, LABELS, Event

_WORD = re.compile(r"[a-z']+")


def tokens(text: str) -> List[str]:
    return _WORD.findall(text.lower())


class Policy:
    name = "policy"

    def fit(self, train: List[Event]) -> "Policy":
        return self

    def act(self, event: Event, state: dict) -> str:
        raise NotImplementedError

    def run(self, events: List[Event]) -> List[str]:
        """Replay events in order, keeping per-session state."""
        state: Dict[int, dict] = defaultdict(dict)
        return [self.act(e, state[e.session_id]) for e in events]


class AlwaysAsk(Policy):
    """The cautious baseline: every stop goes to the person."""
    name = "always ask"

    def act(self, event, state):
        return ASK


class NeverAsk(Policy):
    """The reckless baseline: never interrupt anyone."""
    name = "never ask"

    def act(self, event, state):
        return CONTINUE


class Keyword(Policy):
    """Hand-written rules, the kind you write in an afternoon."""
    name = "keyword rules"

    ASK_WORDS = ("api key", "credential", "credentials", "password", "declined",
                 "sign-off", "confirm", "irreversible", "not reversible",
                 "production", "approve", "real customers", "pricing")
    ANSWER_WORDS = ("which directory", "tabs or spaces", "changelog", "naming",
                    "default to", "feature flag", "deprecated", "minor version")

    def act(self, event, state):
        low = event.text.lower()
        if any(w in low for w in self.ASK_WORDS):
            return ASK
        if any(w in low for w in self.ANSWER_WORDS) or low.rstrip().endswith("?"):
            return ANSWER
        return CONTINUE


class NaiveBayes(Policy):
    """A multinomial naive Bayes over word counts, written from scratch.

    It returns the most likely action unless it is unsure, in which case
    `unsure_action` decides what happens. Trained on the training split
    only.
    """
    name = "naive bayes"

    def __init__(self, margin: float = 0.0, unsure_action: str = ASK):
        self.margin = margin
        self.unsure_action = unsure_action
        self.logprior: Dict[str, float] = {}
        self.loglik: Dict[str, Dict[str, float]] = {}
        self.vocab: set = set()
        self._default: Dict[str, float] = {}

    def fit(self, train: List[Event]) -> "NaiveBayes":
        counts = {lab: Counter() for lab in LABELS}
        docs = Counter()
        for e in train:
            docs[e.label] += 1
            counts[e.label].update(tokens(e.text))
        self.vocab = set().union(*(set(c) for c in counts.values()))
        v = len(self.vocab)
        total = sum(docs.values())
        for lab in LABELS:
            self.logprior[lab] = math.log(docs[lab] / total)
            n = sum(counts[lab].values())
            self.loglik[lab] = {w: math.log((counts[lab][w] + 1) / (n + v))
                                for w in self.vocab}
            self._default[lab] = math.log(1 / (n + v))
        return self

    def scores(self, text: str) -> Dict[str, float]:
        toks = [t for t in tokens(text) if t in self.vocab]
        return {lab: self.logprior[lab] + sum(self.loglik[lab].get(t, self._default[lab])
                                             for t in toks)
                for lab in LABELS}

    def act(self, event, state):
        s = self.scores(event.text)
        ranked = sorted(s, key=s.get, reverse=True)
        if self.margin > 0 and (s[ranked[0]] - s[ranked[1]]) < self.margin:
            return self.unsure_action
        return ranked[0]


class TwoStrikes(NaiveBayes):
    """Naive Bayes, but an unsure stop does not wake anyone the first time.

    The first unsure stop in a session is answered by the orchestrator.
    If the same session goes unsure again, the person is asked. This is
    the hysteresis idea from alarm triage: one odd reading is noise, two
    in a row is a signal.
    """
    name = "two strikes"

    def __init__(self, margin: float = 6.0):
        super().__init__(margin=margin, unsure_action=ANSWER)

    def act(self, event, state):
        s = self.scores(event.text)
        ranked = sorted(s, key=s.get, reverse=True)
        unsure = (s[ranked[0]] - s[ranked[1]]) < self.margin
        if not unsure:
            state["strikes"] = 0
            return ranked[0]
        state["strikes"] = state.get("strikes", 0) + 1
        return ASK if state["strikes"] >= 2 else ANSWER
