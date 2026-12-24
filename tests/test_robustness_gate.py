import numpy as np
import pytest

from robustness_gate import (geometric_mean_return, offset_summary,
                             robustness_gate)

GOOD = np.random.default_rng(0).normal(0.005, 0.02, 500)


def _all(**changes):
    kw = dict(universe={"full": GOOD}, offsets={0: GOOD, 1: GOOD * 0.9},
              delays={0: GOOD, 1: GOOD - 0.0005},
              costs={1: GOOD, 2: GOOD - 0.0005})
    kw.update(changes)
    return robustness_gate(**kw)


def test_pass_only_when_everything_is_supplied():
    assert _all()["verdict"] == "pass"
    for name in ("universe", "offsets", "delays", "costs"):
        res = _all(**{name: None})
        assert res["verdict"] == "incomplete"
        assert res["checks"][name]["status"] == "missing"


def test_survivor_only_universe_is_missing_not_passed():
    res = _all(universe={"survivors": GOOD})
    assert res["checks"]["universe"]["status"] == "missing"


def test_survivorship_bias_fails_the_gate():
    res = _all(universe={"survivors": GOOD, "full": GOOD - 0.01})
    assert res["verdict"] == "fail"
    assert res["checks"]["universe"]["detail"]["bias"] > 0


def test_one_lucky_offset_fails():
    res = _all(offsets={0: GOOD + 0.02, 1: GOOD - 0.01, 2: GOOD - 0.01})
    s = res["checks"]["offsets"]["detail"]
    assert s["mean"] > 0 and s["share_positive"] == pytest.approx(1 / 3)
    assert res["verdict"] == "fail"


def test_fast_decaying_edge_fails():
    assert _all(delays={0: GOOD, 1: GOOD - 0.004})["verdict"] == "fail"
    assert _all(costs={1: GOOD, 2: GOOD - 0.006})["verdict"] == "fail"
    assert _all(costs={1: GOOD, 3: GOOD})["checks"]["costs"]["status"] == "missing"


def test_losing_base_cannot_pass_by_ratio_of_negatives():
    assert _all(delays={0: GOOD - 0.02, 1: GOOD - 0.03})["verdict"] == "fail"


def test_waiver_needs_a_reason():
    res = _all(offsets=None, not_applicable={"offsets": "event driven"})
    assert res["verdict"] == "pass"
    with pytest.raises(ValueError):
        _all(offsets=None, not_applicable={"offsets": " "})
    with pytest.raises(ValueError):
        _all(not_applicable={"offsets": "has data anyway"})
    with pytest.raises(ValueError):
        _all(not_applicable={"typo": "x"})


def test_geometric_mean():
    assert geometric_mean_return([0.5, -0.5] * 5) == pytest.approx(0.75 ** 0.5 - 1)
    assert geometric_mean_return([0.1] * 9 + [-1.2]) == -1.0
    with pytest.raises(ValueError):
        geometric_mean_return([0.1] * 3)
    with pytest.raises(ValueError):
        offset_summary({0: GOOD})
