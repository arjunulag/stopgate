from stopgate.cost import metrics
from stopgate.generator import ASK, CONTINUE, generate, split
from stopgate.policies import (AlwaysAsk, Keyword, NaiveBayes, NeverAsk,
                               TwoStrikes, tokens)


def test_tokeniser_lowercases_and_drops_punctuation():
    assert tokens("Confirm? Yes -- now.") == ["confirm", "yes", "now"]


def test_baselines_do_what_they_say():
    events = generate(10, seed=1)
    assert set(AlwaysAsk().run(events)) == {ASK}
    assert set(NeverAsk().run(events)) == {CONTINUE}


def test_keyword_catches_an_obvious_blocker():
    events = generate(5, seed=1)
    e = events[0].__class__(0, 0, ASK, "I need an API key for the billing API.")
    assert Keyword().act(e, {}) == ASK


def test_naive_bayes_beats_chance_on_held_out_sessions():
    train, test = split(generate(300, seed=4))
    p = NaiveBayes().fit(train)
    acc = metrics([e.label for e in test], p.run(test))["accuracy"]
    assert acc > 0.6, acc


def test_asking_when_unsure_lowers_the_missed_blocker_rate():
    train, test = split(generate(300, seed=4))
    truth = [e.label for e in test]
    plain = metrics(truth, NaiveBayes(margin=0.0).fit(train).run(test))
    unsure = metrics(truth, NaiveBayes(margin=6.0).fit(train).run(test))
    assert unsure["missed_blocker_rate"] <= plain["missed_blocker_rate"]
    assert unsure["interrupt_rate"] >= plain["interrupt_rate"]


def test_two_strikes_keeps_per_session_state():
    train, _ = split(generate(100, seed=4))
    p = TwoStrikes().fit(train)
    state = {}
    e = next(iter(train))
    p.act(e, state)
    assert "strikes" in state
