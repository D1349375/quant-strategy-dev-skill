import numpy as np
import pytest
from dsr import (
    probabilistic_sharpe_ratio,
    expected_max_sharpe_under_noise,
    deflated_sharpe_ratio,
)


def test_psr_higher_sr_gives_higher_probability():
    low = probabilistic_sharpe_ratio(sr=0.05, sr_benchmark=0.0, n_obs=500, skew_r=0.0, kurtosis_r=3.0)
    high = probabilistic_sharpe_ratio(sr=0.15, sr_benchmark=0.0, n_obs=500, skew_r=0.0, kurtosis_r=3.0)
    assert high > low


def test_psr_raises_on_invalid_kurtosis_sign_convention():
    # kurtosis_r must be non-excess (normal=3); denominator = sqrt(1 - skew*sr + (kurtosis-1)/4 * sr^2).
    # With skew_r=+3 (not -3), sr=5, kurtosis_r=0.1:
    # 1 - 3*5 + (0.1-1)/4*25 = 1 - 15 - 5.625 = -19.625 < 0 -> should raise.
    with pytest.raises(ValueError):
        probabilistic_sharpe_ratio(sr=5.0, sr_benchmark=0.0, n_obs=100, skew_r=3.0, kurtosis_r=0.1)


def test_expected_max_sharpe_increases_with_more_trials():
    rng = np.random.default_rng(0)
    sr_trials = rng.normal(0, 0.05, 200)
    sr0_few = expected_max_sharpe_under_noise(sr_trials[:10], n_trials=10)
    sr0_many = expected_max_sharpe_under_noise(sr_trials, n_trials=200)
    assert sr0_many > sr0_few, "testing more combinations should raise the noise benchmark"


def test_deflated_sharpe_ratio_raises_on_short_series():
    rng = np.random.default_rng(0)
    short_returns = rng.normal(0.0005, 0.01, 10)
    with pytest.raises(ValueError):
        deflated_sharpe_ratio(short_returns, sr_trials=rng.normal(0, 0.05, 50))


def test_dsr_output_has_expected_keys_and_bounds():
    rng = np.random.default_rng(1)
    returns = rng.normal(0.0006, 0.01, 500)
    sr_trials = rng.normal(0, 0.05, 60)
    result = deflated_sharpe_ratio(returns, sr_trials)
    for key in ("sr_raw_unannualized", "sr0_deflated_benchmark", "dsr", "skew",
                "kurtosis_non_excess", "n_obs", "n_trials_used"):
        assert key in result
    assert 0.0 <= result["dsr"] <= 1.0
    assert result["n_obs"] == 500
    assert result["n_trials_used"] == 60


def test_dsr_lower_with_more_trials_same_underlying_series():
    """
    Regression test for the core claim of the whole DSR mechanism: testing
    more parameter combinations should make it HARDER for the same
    strategy's raw Sharpe to look statistically significant, not easier.
    """
    rng = np.random.default_rng(2)
    returns = rng.normal(0.0005, 0.01, 500)  # fixed strategy
    few_trials = rng.normal(0, 0.05, 10)
    many_trials = rng.normal(0, 0.05, 300)

    dsr_few = deflated_sharpe_ratio(returns, few_trials, n_trials=10)["dsr"]
    dsr_many = deflated_sharpe_ratio(returns, many_trials, n_trials=300)["dsr"]

    assert dsr_many <= dsr_few, (
        "DSR should not increase when more trials were tested on the same data -- "
        "if this fails, the multiple-testing correction is broken."
    )


def test_dsr_raises_on_constant_returns_series():
    """
    Regression test for a v7 boundary-value bug: a perfectly constant
    returns series can produce a floating-point std that is a tiny nonzero
    noise value (due to catastrophic cancellation) instead of exact 0.0.
    The old `std > 0` check let this through, producing a nonsensical
    Sharpe (~4.6e15 observed) and NaN skew/kurtosis that propagated into a
    NaN DSR instead of a clear, honest error.
    """
    rng = np.random.default_rng(0)
    constant_returns = np.full(200, 0.001)
    with pytest.raises(ValueError):
        deflated_sharpe_ratio(constant_returns, rng.normal(0, 0.05, 50))


def test_dsr_never_returns_nan_on_normal_input():
    rng = np.random.default_rng(4)
    for seed_offset in range(5):
        r = np.random.default_rng(seed_offset).normal(0.0005, 0.01, 300)
        trials = np.random.default_rng(seed_offset + 100).normal(0, 0.05, 40)
        result = deflated_sharpe_ratio(r, trials)
        assert not np.isnan(result["dsr"]), f"DSR should never be NaN on well-formed input (seed={seed_offset})"


def test_dsr_is_blind_to_leverage_but_flags_total_loss():
    r = np.random.default_rng(0).normal(0.002, 0.03, 500)
    trials = np.random.default_rng(1).normal(0, 0.03, 50)
    base = deflated_sharpe_ratio(r, trials)
    geared = deflated_sharpe_ratio(r * 20, trials)
    assert geared["dsr"] == pytest.approx(base["dsr"])
    assert base["has_total_loss_period"] is False
    assert geared["has_total_loss_period"] is True
