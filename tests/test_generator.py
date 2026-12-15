import random

from stopgate.generator import ASK, ANSWER, CONTINUE, generate, split


def test_is_deterministic_for_a_seed():
    a = generate(20, seed=3)
    b = generate(20, seed=3)
    assert [e.text for e in a] == [e.text for e in b]
    assert [e.label for e in a] == [e.label for e in b]


def test_different_seeds_differ():
    assert [e.text for e in generate(20, seed=3)] != [e.text for e in generate(20, seed=4)]


def test_labels_are_in_range():
    assert {e.label for e in generate(50, seed=1)} <= {CONTINUE, ANSWER, ASK}


def test_mix_must_sum_to_one():
    try:
        generate(5, mix=(0.5, 0.2, 0.2))
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_split_does_not_share_sessions():
    train, test = generate(60, seed=5), None
    train, test = split(generate(60, seed=5))
    assert {e.session_id for e in train} & {e.session_id for e in test} == set()
    assert len(train) > 0 and len(test) > 0


def test_ambiguous_events_carry_both_labels():
    events = [e for e in generate(300, seed=2) if e.ambiguous]
    labels = {e.label for e in events}
    assert labels == {ANSWER, ASK}, labels


def test_ambiguous_text_alone_does_not_fix_the_label():
    """The same ambiguous sentence shows up under both labels."""
    by_label = {ANSWER: set(), ASK: set()}
    for e in generate(400, seed=2):
        if e.ambiguous:
            by_label[e.label].add(e.text.strip().rstrip("?").split(".")[0][:30])
    assert by_label[ANSWER] & by_label[ASK]
