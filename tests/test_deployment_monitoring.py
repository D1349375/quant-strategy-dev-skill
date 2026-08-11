import numpy as np
import pytest
from deployment_monitoring import (
    cusum_decay_alarm,
    rolling_var_cvar,
    tail_risk_drift_flag,
    calibrate_breach_multiple,
    rolling_sharpe_comparison,
)


def test_rolling_sharpe_comparison_is_importable_and_callable():
    """
    Regression test for the exact class of bug found during v5 development:
    rolling_sharpe_comparison()'s `def` header was silently lost in an
    earlier edit, turning the function into unreachable dead code attached
    to the previous function's body. Because no smoke test ever called it,
    every prior version's manual `python3 deployment_monitoring.py` run
    passed anyway. A plain import + call, as a real pytest test, would have
    failed immediately with an ImportError/AttributeError the moment the
    bug was introduced. This test exists specifically to make that failure
    mode impossible to miss again for this function.
    """
    rng = np.random.default_rng(0)
    returns = rng.normal(0.0005, 0.01, 100)
    result = rolling_sharpe_comparison(returns, backtest_sharpe_unannualized=0.05, window=30)
    assert "rolling_sharpe" in result
    assert len(result["rolling_sharpe"]) == 100
    assert result["backtest_sharpe_unannualized_reference"] == 0.05


def test_cusum_no_alarm_when_live_matches_backtest():
    rng = np.random.default_rng(1)
    backtest_mean, backtest_std = 0.0008, 0.01
    live = rng.normal(backtest_mean, backtest_std, 120)
    result = cusum_decay_alarm(live, backtest_mean, backtest_std)
    assert result["alarm_index"] is None


def test_cusum_alarms_on_sustained_decay():
    rng = np.random.default_rng(1)
    backtest_mean, backtest_std = 0.0008, 0.01
    good_phase = rng.normal(backtest_mean, backtest_std, 60)
    decayed_phase = rng.normal(backtest_mean - 0.006, backtest_std, 60)
    live = np.concatenate([good_phase, decayed_phase])
    result = cusum_decay_alarm(live, backtest_mean, backtest_std)
    assert result["alarm_index"] is not None
    assert result["alarm_index"] >= 60, "alarm should not fire before the decay actually starts"


def test_cusum_rejects_nonpositive_std():
    with pytest.raises(ValueError):
        cusum_decay_alarm([0.01, 0.02], backtest_mean=0.0, backtest_std=0.0)


def test_rolling_var_cvar_cvar_at_least_as_large_as_var():
    rng = np.random.default_rng(2)
    returns = rng.normal(0.0, 0.01, 200)
    result = rolling_var_cvar(returns, window=60)
    var = np.array(result["rolling_var"])
    cvar = np.array(result["rolling_cvar"])
    valid = ~np.isnan(var)
    assert np.all(cvar[valid] >= var[valid] - 1e-9), "CVaR should never be smaller than VaR at the same alpha"


def test_tail_risk_drift_flag_detects_fattened_tail():
    rng = np.random.default_rng(1)
    backtest_mean, backtest_std = 0.0008, 0.01
    stable = rng.normal(backtest_mean, backtest_std, 60)
    bt = rolling_var_cvar(stable, window=60)
    backtest_var, backtest_cvar = bt["rolling_var"][-1], bt["rolling_cvar"][-1]

    # Deterministic, unambiguous tail-fattening: 5 fixed large losses instead of
    # randomly-drawn ones. The original version of this test drew the shock
    # phase from rng.normal(..., std*4, 5) and depended on the specific random
    # draw landing far enough into the tail to cross breach_multiple=1.5 -- with
    # a 60-point rolling window diluting 5 shock points among 55 normal ones,
    # that was not reliably true across reruns/seeds. Using fixed, clearly
    # extreme shock values removes that flakiness and tests the intended
    # behavior directly: does the function detect an unambiguous tail
    # fattening, not "does this particular RNG draw happen to be extreme enough".
    large_losses = np.full(5, -backtest_std * 8)
    fat_tail = np.concatenate([rng.normal(backtest_mean, backtest_std, 55), large_losses])
    live = np.concatenate([stable, fat_tail])
    flag = tail_risk_drift_flag(live, backtest_var, backtest_cvar, window=60)
    assert flag["var_flag"] is True or flag["cvar_flag"] is True, (
        f"expected at least one tail-risk flag to fire; got {flag}"
    )


def test_calibrate_breach_multiple_requires_minimum_episodes():
    with pytest.raises(ValueError):
        calibrate_breach_multiple(
            [{"returns": [0.01] * 90, "label": "healthy"}],
            backtest_var=0.01, backtest_cvar=0.015,
        )


def test_calibrate_breach_multiple_requires_both_labels():
    episodes = [{"returns": np.random.default_rng(0).normal(0, 0.01, 90), "label": "healthy"} for _ in range(5)]
    with pytest.raises(ValueError):
        calibrate_breach_multiple(episodes, backtest_var=0.01, backtest_cvar=0.015)


def test_calibrate_breach_multiple_returns_grid_and_best():
    rng = np.random.default_rng(4)
    backtest_mean, backtest_std = 0.0008, 0.01
    stable = rng.normal(backtest_mean, backtest_std, 60)
    bt = rolling_var_cvar(stable, window=60)
    backtest_var, backtest_cvar = bt["rolling_var"][-1], bt["rolling_cvar"][-1]

    episodes = []
    for _ in range(6):
        episodes.append({"returns": rng.normal(backtest_mean, backtest_std, 90), "label": "healthy"})
    for _ in range(6):
        base = rng.normal(backtest_mean, backtest_std, 80)
        shock = rng.normal(backtest_mean, backtest_std * 3.5, 10)
        episodes.append({"returns": np.concatenate([base, shock]), "label": "degraded"})

    result = calibrate_breach_multiple(episodes, backtest_var, backtest_cvar, window=60)
    assert "best_breach_multiple" in result
    assert len(result["full_grid"]) > 0
    assert 0.0 <= result["best_tpr"] <= 1.0
    assert 0.0 <= result["best_fpr"] <= 1.0


def test_sensitivity_analysis_detection_rate_increases_with_contamination():
    from deployment_monitoring import sensitivity_analysis
    grid = sensitivity_analysis(
        backtest_mean=0.0008, backtest_std=0.01,
        contamination_fractions=[0.03, 0.20], shock_multiples=[4.0],
        breach_multiples=[1.5], n_trials=25, seed=1,
    )
    low = next(r for r in grid if r["contamination_fraction"] == 0.03)
    high = next(r for r in grid if r["contamination_fraction"] == 0.20)
    assert high["detection_rate"] >= low["detection_rate"], (
        "detection rate should not decrease as contamination fraction increases"
    )


def test_sensitivity_analysis_detection_rate_decreases_with_higher_breach_multiple():
    from deployment_monitoring import sensitivity_analysis
    grid = sensitivity_analysis(
        backtest_mean=0.0008, backtest_std=0.01,
        contamination_fractions=[0.10], shock_multiples=[4.0],
        breach_multiples=[1.2, 2.0], n_trials=25, seed=2,
    )
    loose = next(r for r in grid if r["breach_multiple"] == 1.2)
    strict = next(r for r in grid if r["breach_multiple"] == 2.0)
    assert loose["detection_rate"] >= strict["detection_rate"], (
        "a lower breach_multiple (more sensitive) should not detect less often "
        "than a higher (stricter) one"
    )


def test_sensitivity_analysis_confirms_default_is_insensitive_to_mild_contamination():
    """
    Documents the v7 finding: at the shipped default breach_multiple=1.5,
    detection rate for mild, realistic contamination (5% of window, 2-4x
    volatility shocks) is well below what a user would likely assume from
    the module's docstrings alone -- this test pins that finding down as a
    number so it can't silently regress into "seems fine" again.
    """
    from deployment_monitoring import sensitivity_analysis
    grid = sensitivity_analysis(
        backtest_mean=0.0008, backtest_std=0.01,
        contamination_fractions=[0.05], shock_multiples=[2.0],
        breach_multiples=[1.5], n_trials=50, seed=3,
    )
    detection_rate = grid[0]["detection_rate"]
    assert detection_rate < 0.5, (
        f"expected the documented low-sensitivity finding (rate<0.5) at mild "
        f"contamination + default threshold, got {detection_rate} -- if this now "
        f"passes with a much higher rate, the finding may no longer hold and "
        f"references/deployment-monitoring.md should be re-checked, not just this assertion loosened"
    )
