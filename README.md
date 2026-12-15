# stopgate

A small benchmark for one decision: when a background AI agent stops, should
something carry on, answer it, or wake a person?

## Why I built this

I kept reading about agents that run on their own for hours. The part that
stuck with me was not the model. It was the interruption policy. An agent that
asks about everything is worse than no agent, and an agent that never asks will
sit broken for an hour because nobody told it which database to touch.

I had hit the same shape of problem before. In a flight-log project I built an
anomaly detector over 51 public PX4 flights, and the thing that decided whether
it was useful was not the detector. It was how often it cried wolf, about nine
times an hour. So I wanted to put numbers on the agent version of that
trade-off, and to check one habit I brought with me: in alarm work you damp
false alarms by waiting for a second odd reading before you shout.

## What it does

It builds a set of labelled "stop events" - the last thing an agent said before
it paused - and scores six policies on the same held-out stops. Each policy sees
only the text. It then prices the mistakes in minutes and asks which policy
wastes the least time.

The three actions are the ones an orchestrator has:

- **continue** - carry on, nobody is needed
- **answer** - settle it from the brief without bothering anyone
- **ask** - wake a person

## How it works

1. `stopgate/generator.py` makes simulated sessions. Each session has a hidden
   risk flag. Most stops are plainly one of the three kinds. The rest come from
   an ambiguous pool - sentences like "Should I go ahead and remove the old
   entry?" that are a real blocker in a risky session and a settleable question
   in a safe one. The text alone cannot tell you which.
2. Sessions are split in half, so no session appears in both training and test.
3. `stopgate/policies.py` runs six policies: always ask, never ask, hand-written
   keyword rules, a multinomial naive Bayes written from scratch, the same naive
   Bayes but escalating whenever it is unsure, and a two-strikes version that
   defers the first unsure stop in a session.
4. `stopgate/cost.py` prices each mistake in minutes and reports the rates.
5. `run_benchmark.py` writes `results/`. `make_report.py` turns `results/` into
   `site/index.html`, so no number on that page is typed by hand.

## Results

From the run in `results/summary.json`: 400 simulated sessions, seed 7, 1,466
training stops and 1,407 held-out stops, 377 of which are real blockers.

| policy | sent to a person | blockers missed | min / 100 stops |
|---|---|---|---|
| naive bayes + ask if unsure | 38.2% | 0.0% | **22.7** |
| naive bayes | 29.2% | 18.3% | 137.2 |
| always ask | 100.0% | 0.0% | 146.4 |
| two strikes | 20.3% | 31.3% | 213.5 |
| keyword rules | 8.0% | 70.3% | 534.1 |
| never ask | 0.0% | 100.0% | 780.0 |

Escalating only the stops the classifier is unsure about cut interruptions by
62% against waking someone at every stop, and still caught all 377 blockers. It
wastes 6.4x less time than always asking. That holds at every cost ratio from
2x upward and across five generator seeds.

The surprise was two strikes. Waiting for a second odd reading is the standard
way to damp false alarms, and I expected it to win. It came out 9.4x worse than
simply asking when unsure, because a deferred question costs the whole stall -
the agent is already stopped and waiting. Waiting to be sure only pays when
waiting is cheap.

One more thing worth saying out loud: "never ask" is the second most accurate
policy in the table at 51.2% and by far the most expensive. Accuracy is the
wrong number to report for this decision.

## Limitations

- The stop events are **simulated**. They are not recordings of real sessions.
  The absolute minute counts do not mean much. The ranking is the result.
- The labels come from my generator. If my idea of what needs a person is
  wrong, every policy here is scored against the wrong target.
- The cost weights (2, 25 and 5 minutes) are assumptions. That is why the sweep
  is in there.
- Zero missed blockers is a property of this data. On real sessions I would
  expect a small but non-zero miss rate, because real blockers are sometimes
  phrased confidently.
- No language model is called anywhere. The classifier is naive Bayes over word
  counts, about 60 lines.
- It ran on my laptop, Python 3.10, in about a second. Nothing ran on a cluster.

## How to run it

```
python -m pytest        # 18 tests
python run_benchmark.py # writes results/
python make_report.py   # writes site/index.html
```

No API key, no network, no downloads. Standard library only, plus pytest for
the tests.

## Data and privacy

There is no real data in this repo. Everything under `results/` comes from the
generator in `stopgate/generator.py` with the seed recorded in
`results/summary.json`. Nothing is sent anywhere and nothing is collected.
