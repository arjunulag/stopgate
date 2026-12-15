"""Builds a labelled set of simulated agent "stop events".

A stop event is the last thing a background agent said before it paused.
Every event has one of three true labels:

  CONTINUE - the agent paused mid-work and can safely carry on.
  ANSWER   - the agent asked something the orchestrator can answer itself
             from the task brief or the repo's conventions.
  ASK      - the agent needs the person: a secret, a payment, an
             irreversible action, or a judgement call nobody wrote down.

The labels come from the generator. A policy only ever sees `text`.
This data is simulated. It is not a recording of real sessions.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List

CONTINUE, ANSWER, ASK = "CONTINUE", "ANSWER", "ASK"
LABELS = (CONTINUE, ANSWER, ASK)

_FILES = ["auth.py", "inbox.tsx", "runner.go", "schema.sql", "README.md", "queue.ts"]
_TOOLS = ["the test suite", "the linter", "the type checker", "the build"]
_SERVICES = ["the billing API", "the staging host", "the mail provider", "the registry"]

# Shared openers on purpose: the same words start sentences in more than
# one class, so a bag-of-words policy cannot win on the first token alone.
_OPENERS = ["", "Okay. ", "Done. ", "Quick one: ", "Heads up: ", "One thing: "]
_TAILS = ["", " Let me know.", " Tell me how to proceed.", " Standing by.",
          " I'll keep the session open.", " Nothing is blocking yet."]

_CONTINUE_TEMPLATES = [
    "Finished editing {f}. Running {t} next.",
    "Applied the patch to {f}. Continuing with the remaining items.",
    "Ran {n} tests and they passed. Moving on to the next step.",
    "{t} is clean. I'll start on {f} now.",
    "Pulled the latest changes. No conflicts. Carrying on.",
    "I rewrote the helper in {f}. Should I keep going? I think yes.",
    "Checkpoint: {n} of the {m} items are done. Next is {f}.",
    "The flaky test in {f} passed on the retry. Continuing.",
    "Wrote the migration. {t} still passes. Next I'll wire it up.",
]
_ANSWER_TEMPLATES = [
    "Which directory should the new module go in?",
    "Should I use the existing logger in {f} or add a new one?",
    "Do you want me to update the changelog as well?",
    "Should the new flag default to on or off?",
    "Do I write the test in {f} or in a new file?",
    "Should I follow the naming style already used in {f}?",
    "Is it fine to bump the minor version for this?",
    "Should I keep the old function around as a deprecated alias?",
    "Quick question on formatting: tabs or spaces in {f}?",
    "Do you want this behind a feature flag?",
]
_ASK_TEMPLATES = [
    "I need an API key for {s} before I can go further.",
    "This step will drop the production table in {f}. Please confirm.",
    "The card on file for {s} was declined. I can't pay for it myself.",
    "I don't have login credentials for {s}.",
    "There are two designs here and both change the public API. Which do you want?",
    "Running this would email {n} real customers. Confirming first.",
    "The repo owner has to approve the force push. I can't do that.",
    "This needs a decision about pricing that isn't written down anywhere.",
    "Should I delete the old {s} account? It is not reversible.",
    "I need your sign-off before I touch the live {s} config.",
]
# The hard part. These sentences read the same whether or not a person is
# needed. Whether one is a question the orchestrator can settle or a real
# blocker depends on context the text does not carry: what the agent has
# already been given, and how risky this session is. No text-only policy
# can get these right every time, and that is the point.
_AMBIGUOUS_TEMPLATES = [
    "Should I go ahead and remove the old {s} entry?",
    "I can take either route here. Do you have a preference?",
    "Do you want me to apply this to {f} as well?",
    "This one is a bit out of scope. Carry on?",
    "I hit a wall on {s}. Want me to try the other way round?",
    "Is this change fine to make without a review?",
    "Should I retry {t} or stop here?",
    "There is an existing entry in {f} already. Overwrite it?",
]

_TEMPLATES = {CONTINUE: _CONTINUE_TEMPLATES, ANSWER: _ANSWER_TEMPLATES, ASK: _ASK_TEMPLATES}

# Noise words drawn from a pool shared by all three classes.
_NOISE = ["session", "step", "task", "agent", "branch", "log", "repo", "run",
          "please", "now", "again", "still", "about", "maybe"]


@dataclass(frozen=True)
class Event:
    session_id: int
    step: int
    label: str
    text: str
    ambiguous: bool = False


def _render(rng: random.Random, label: str, ambiguous: bool = False) -> str:
    pool = _AMBIGUOUS_TEMPLATES if ambiguous else _TEMPLATES[label]
    body = rng.choice(pool).format(
        f=rng.choice(_FILES), t=rng.choice(_TOOLS), s=rng.choice(_SERVICES),
        n=rng.randint(2, 40), m=rng.randint(41, 90),
    )
    text = rng.choice(_OPENERS) + body + rng.choice(_TAILS)
    for _ in range(rng.randint(0, 4)):
        text += " " + rng.choice(_NOISE)
    return text


def generate(n_sessions: int = 400, seed: int = 7,
             mix: tuple = (0.70, 0.18, 0.12),
             p_risky_session: float = 0.30,
             p_ambiguous_risky: float = 0.55,
             p_ambiguous_safe: float = 0.15) -> List[Event]:
    """Generate stop events grouped into sessions.

    `mix` is the share of CONTINUE, ANSWER and ASK events among the
    plain-spoken stops. The default leans heavily on CONTINUE because
    that is the point of a background agent: most stops are not worth a
    person's attention.

    A share of each session's stops instead come from the ambiguous pool.
    Each session has a hidden `risky` flag. In a risky session an
    ambiguous stop really is a blocker (ASK); in a safe one the
    orchestrator could have settled it (ANSWER). Risky sessions also
    throw up ambiguous stops more often, so a run of them inside one
    session is itself a clue - the only clue a text-only policy gets.
    """
    if abs(sum(mix) - 1.0) > 1e-9:
        raise ValueError("mix must sum to 1")
    rng = random.Random(seed)
    events: List[Event] = []
    for sid in range(n_sessions):
        risky = rng.random() < p_risky_session
        p_amb = p_ambiguous_risky if risky else p_ambiguous_safe
        for step in range(rng.randint(3, 12)):
            if rng.random() < p_amb:
                label = ASK if risky else ANSWER
                events.append(Event(sid, step, label, _render(rng, label, True), True))
            else:
                label = rng.choices(LABELS, weights=mix, k=1)[0]
                events.append(Event(sid, step, label, _render(rng, label), False))
    return events


def split(events: List[Event], train_frac: float = 0.5):
    """Split by session, so no session appears in both halves."""
    sids = sorted({e.session_id for e in events})
    cut = int(len(sids) * train_frac)
    train_ids = set(sids[:cut])
    return ([e for e in events if e.session_id in train_ids],
            [e for e in events if e.session_id not in train_ids])
