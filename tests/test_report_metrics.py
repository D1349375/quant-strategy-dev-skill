import os

import numpy as np
import pytest

from report_metrics import standard_charts, standard_metrics


def test_known_values_hand_computed():
    r = np.array([0.10, -0.05, 0.20, -0.10, 0.05] * 4)  # n=20
    m = standard_metrics(r, periods_per_year=20)
    assert m["n_periods"] == 20
    assert m["win_rate"] == pytest.approx(12 / 20)
    # profit factor: wins 4*(0.10+0.20+0.05)=1.4 ; losses 4*0.15=0.6
    assert m["profit_factor"] == pytest.approx(1.4 / 0.6)
    assert m["avg_win"] == pytest.approx((0.10 + 0.20 + 0.05) / 3)
    assert m["avg_loss"] == pytest.approx(-(0.05 + 0.10) / 2)
    assert m["payoff_ratio"] == pytest.approx(
        ((0.10 + 0.20 + 0.05) / 3) / ((0.05 + 0.10) / 2))
    assert m["expectancy_per_period"] == pytest.approx(r.mean())
    eq = np.cumprod(1 + r)
    assert m["total_return"] == pytest.approx(eq[-1] - 1)
    # one year of data -> cagr == total_return
    assert m["cagr"] == pytest.approx(m["total_return"])


def test_max_consecutive_losses_and_underwater():
    r = np.array([0.05, -0.01, -0.01, -0.01, 0.10, -0.02, 0.30,
                  0.01, 0.01, 0.01])
    m = standard_metrics(r, periods_per_year=10)
    assert m["max_consecutive_losses"] == 3
    assert m["longest_underwater_periods"] >= 3
    assert m["max_drawdown"] < 0


def test_all_wins_gives_inf_profit_factor_zero_dd():
    r = np.full(20, 0.01)
    m = standard_metrics(r, periods_per_year=252)
    assert m["profit_factor"] == np.inf
    assert m["win_rate"] == 1.0
    assert m["max_drawdown"] == 0.0
    assert np.isnan(m["calmar"])  # no drawdown -> undefined


def test_invalid_inputs():
    with pytest.raises(ValueError):
        standard_metrics([0.01] * 5, 252)  # too few
    with pytest.raises(ValueError):
        standard_metrics([0.01] * 20, 0)  # bad ppy


def test_charts_created(tmp_path):
    rng = np.random.default_rng(1)
    r = rng.normal(0.002, 0.04, 300)
    out = str(tmp_path / "c.png")
    res = standard_charts(r, 104, out, title="test")
    assert os.path.exists(out) and os.path.getsize(out) > 20000
    assert 10 <= res["rolling_window"] <= 90


def test_charts_too_few_returns_raises(tmp_path):
    with pytest.raises(ValueError):
        standard_charts([0.01] * 5, 104, str(tmp_path / "c.png"))
