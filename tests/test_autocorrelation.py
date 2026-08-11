"""Tests for the v9 IID-assumption disclosure helpers in dsr.py
(ljung_box_test, lo_adjusted_annual_sharpe)."""

import numpy as np
import pytest

from dsr import ljung_box_test, lo_adjusted_annual_sharpe


def _ar1(n, rho, seed=0, mu=0.0005, sigma=0.01):
    rng = np.random.default_rng(seed)
    eps = rng.normal(0, sigma, n)
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + eps[i]
    return x + mu


def test_ljung_box_does_not_reject_iid_series():
    rng = np.random.default_rng(7)
    r = rng.normal(0.0005, 0.01, 1000)
    res = ljung_box_test(r, lags=10)
    assert res["p_value"] > 0.05
    assert res["iid_rejected_at_5pct"] is False


def test_ljung_box_rejects_ar1_series():
    r = _ar1(1000, rho=0.5, seed=1)
    res = ljung_box_test(r, lags=10)
    assert res["p_value"] < 0.001
    assert res["iid_rejected_at_5pct"] is True
    # first autocorrelation should be near 0.5
    assert res["autocorrelations"][0] == pytest.approx(0.5, abs=0.1)


def test_ljung_box_too_short_series_raises():
    with pytest.raises(ValueError):
        ljung_box_test(np.ones(10) + np.random.default_rng(0).normal(0, 1, 10))


def test_ljung_box_lags_capped_below_sample_size():
    rng = np.random.default_rng(2)
    r = rng.normal(0, 0.01, 25)
    res = ljung_box_test(r, lags=100)
    assert res["lags"] <= 23


def test_lo_adjustment_near_naive_for_iid_series():
    rng = np.random.default_rng(3)
    r = rng.normal(0.0005, 0.01, 2000)
    res = lo_adjusted_annual_sharpe(r, 252)
    # for IID data eta should be close to sqrt(252)
    assert res["eta"] == pytest.approx(res["eta_naive"], rel=0.15)


def test_lo_adjustment_shrinks_annual_sharpe_under_positive_autocorr():
    r = _ar1(2000, rho=0.4, seed=4)
    res = lo_adjusted_annual_sharpe(r, 252)
    assert res["eta"] < res["eta_naive"]
    assert abs(res["sr_annual_lo_adjusted"]) < abs(res["sr_annual_naive"])


def test_lo_adjustment_inflates_annual_sharpe_under_negative_autocorr():
    # mean-reverting (negative rho) series: q-period variance shrinks, so
    # the correctly annualized Sharpe is HIGHER than naive sqrt(q) scaling
    r = _ar1(2000, rho=-0.4, seed=5)
    res = lo_adjusted_annual_sharpe(r, 252)
    assert res["eta"] > res["eta_naive"]


def test_lo_adjustment_respects_max_lag_cap():
    r = _ar1(300, rho=0.3, seed=6)
    res = lo_adjusted_annual_sharpe(r, 252, max_lag=5)
    assert res["max_lag_used"] == 5
    assert len(res["autocorrelations"]) == 5


def test_lo_adjustment_invalid_inputs():
    rng = np.random.default_rng(8)
    with pytest.raises(ValueError):
        lo_adjusted_annual_sharpe(rng.normal(0, 1, 10), 252)  # too short
    with pytest.raises(ValueError):
        lo_adjusted_annual_sharpe(rng.normal(0, 1, 100), 1)  # q < 2
    with pytest.raises(ValueError):
        lo_adjusted_annual_sharpe(np.full(100, 0.001), 252)  # zero variance
