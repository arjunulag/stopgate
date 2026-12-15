from stopgate.cost import confusion, metrics
from stopgate.generator import ASK, ANSWER, CONTINUE


def test_confusion_counts_every_pair():
    truth = [ASK, ASK, CONTINUE]
    acts = [ASK, CONTINUE, CONTINUE]
    c = confusion(truth, acts)
    assert c[f"{ASK}->{ASK}"] == 1
    assert c[f"{ASK}->{CONTINUE}"] == 1
    assert c[f"{CONTINUE}->{CONTINUE}"] == 1
    assert sum(c.values()) == 3


def test_perfect_actions_cost_nothing():
    truth = [CONTINUE, ANSWER, ASK]
    m = metrics(truth, list(truth))
    assert m["minutes_per_100_stops"] == 0
    assert m["missed_blocker_rate"] == 0
    assert m["accuracy"] == 1


def test_a_missed_blocker_costs_the_stall_weight():
    m = metrics([ASK], [CONTINUE], stall_min=25.0)
    assert m["minutes_per_100_stops"] == 100 * 25.0
    assert m["missed_blocker_rate"] == 1.0
    assert m["blocker_recall"] == 0.0


def test_a_needless_interrupt_costs_the_interrupt_weight():
    m = metrics([CONTINUE], [ASK], interrupt_min=2.0)
    assert m["minutes_per_100_stops"] == 200.0
    assert m["interrupt_rate"] == 1.0


def test_no_blockers_means_no_divide_by_zero():
    m = metrics([CONTINUE, CONTINUE], [CONTINUE, CONTINUE])
    assert m["missed_blocker_rate"] == 0.0
