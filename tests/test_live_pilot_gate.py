import numpy as np
import pytest

from live_pilot_gate import breakeven_cost_bps, fill_cost_bps, pilot_cost_gate


def _costs(mean, n=40, sd=5):
    x = np.random.default_rng(0).normal(0, sd, n)
    return x - x.mean() + mean


def test_fill_cost_sign():
    assert fill_cost_bps(1, 100, 100.1, 0.0005) == pytest.approx(15)
    assert fill_cost_bps(-1, 100, 99.9, 0.0005) == pytest.approx(15)
    assert fill_cost_bps(1, 100, 99.9, 0.0005) == pytest.approx(-5)


def test_breakeven():
    assert breakeven_cost_bps(0.004, 2) == pytest.approx(20)


def test_verdicts():
    assert pilot_cost_gate(_costs(5), 20)["verdict"] == "scale_up"
    assert pilot_cost_gate(_costs(10), 20)["verdict"] == "keep_measuring"
    assert pilot_cost_gate(_costs(30), 20)["verdict"] == "stop"
    assert pilot_cost_gate(_costs(5, n=10), 20)["verdict"] == "insufficient_sample"


def test_hopeless_cost_stops_before_the_minimum_sample():
    assert pilot_cost_gate(_costs(60, n=10), 20)["verdict"] == "stop"


def test_no_gross_edge_always_stops():
    assert pilot_cost_gate(_costs(1), -3)["verdict"] == "stop"


def test_invalid_inputs():
    for call in (lambda: fill_cost_bps(0, 1, 1, 0),
                 lambda: fill_cost_bps(1, 0, 1, 0),
                 lambda: breakeven_cost_bps(0.01, 0),
                 lambda: pilot_cost_gate([1], 20),
                 lambda: pilot_cost_gate(_costs(5), 20, max_cost_bps=25)):
        with pytest.raises(ValueError):
            call()
