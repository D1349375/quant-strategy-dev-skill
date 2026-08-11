import numpy as np
import pytest
from market_impact_cost import (
    square_root_impact_cost,
    capacity_check,
    calibrate_impact_coefficient,
    calibrate_impact_coefficient_robust,
)


def test_impact_cost_grows_slower_than_linear_with_order_size():
    small = square_root_impact_cost(order_size=10_000, avg_daily_volume=2_000_000, daily_volatility=0.02)
    large = square_root_impact_cost(order_size=100_000, avg_daily_volume=2_000_000, daily_volatility=0.02)
    # order size increased 10x; sqrt-law cost should increase ~sqrt(10) ~= 3.16x, not 10x
    ratio = large / small
    assert 2.5 < ratio < 4.0, f"expected sub-linear scaling near sqrt(10)~3.16, got ratio={ratio}"


def test_impact_cost_rejects_zero_adv():
    with pytest.raises(ValueError):
        square_root_impact_cost(order_size=1000, avg_daily_volume=0, daily_volatility=0.02)


def test_capacity_check_flags_large_participation():
    result = capacity_check(order_size=200_000, avg_daily_volume=2_000_000, warn_threshold=0.05)
    assert result["flag"] is True
    small = capacity_check(order_size=5_000, avg_daily_volume=2_000_000, warn_threshold=0.05)
    assert small["flag"] is False


def test_calibrate_impact_coefficient_recovers_known_value():
    rng = np.random.default_rng(3)
    true_coef = 1.4
    n = 200
    participation = rng.uniform(0.001, 0.08, n)
    vol = rng.uniform(0.01, 0.03, n)
    noise = rng.normal(0, 0.0003, n)
    realized = true_coef * vol * np.sqrt(participation) + 0.0005 + noise
    result = calibrate_impact_coefficient(participation, vol, realized, half_spread=0.0005)
    assert result["fitted_impact_coefficient"] == pytest.approx(true_coef, abs=0.1)
    assert result["r_squared"] > 0.8


def test_calibrate_impact_coefficient_rejects_too_few_fills():
    with pytest.raises(ValueError):
        calibrate_impact_coefficient([0.01, 0.02], [0.02, 0.02], [0.001, 0.002])


def test_robust_calibration_more_stable_than_ols_under_contamination():
    rng = np.random.default_rng(3)
    true_coef = 1.4
    n = 200
    participation = rng.uniform(0.001, 0.08, n)
    vol = rng.uniform(0.01, 0.03, n)
    noise = rng.normal(0, 0.0003, n)
    realized = true_coef * vol * np.sqrt(participation) + 0.0005 + noise

    contaminated = realized.copy()
    outlier_idx = rng.choice(n, size=5, replace=False)
    contaminated[outlier_idx] += rng.choice([-1, 1], size=5) * 0.02

    ols_result = calibrate_impact_coefficient(participation, vol, contaminated, half_spread=0.0005)
    robust_result = calibrate_impact_coefficient_robust(participation, vol, contaminated, half_spread=0.0005)

    ols_error = abs(ols_result["fitted_impact_coefficient"] - true_coef)
    robust_error = abs(robust_result["robust_median_ratio_coefficient"] - true_coef)

    assert robust_error <= ols_error, (
        "robust median-ratio estimate should be at least as close to the true "
        "coefficient as plain OLS under outlier contamination"
    )
    assert robust_result["n_outliers_flagged"] > 0


def test_robust_calibration_stays_close_to_truth_under_heavy_contamination():
    """
    Stress test beyond v5/v6's mild 5-point contamination smoke test:
    robust median-ratio estimate should remain close to the true
    coefficient even at 15-30% contamination with large-magnitude shocks,
    while plain OLS is expected to swing substantially.
    """
    rng = np.random.default_rng(3)
    true_coef = 1.4
    n = 200
    participation = rng.uniform(0.001, 0.08, n)
    vol = rng.uniform(0.01, 0.03, n)
    noise = rng.normal(0, 0.0003, n)
    realized = true_coef * vol * np.sqrt(participation) + 0.0005 + noise

    for contamination_pct, shock_magnitude in [(0.15, 0.02), (0.15, 0.05), (0.30, 0.05)]:
        n_outliers = max(1, int(n * contamination_pct))
        contaminated = realized.copy()
        idx = rng.choice(n, size=n_outliers, replace=False)
        contaminated[idx] += rng.choice([-1, 1], size=n_outliers) * shock_magnitude

        robust = calibrate_impact_coefficient_robust(participation, vol, contaminated, half_spread=0.0005)
        error = abs(robust["robust_median_ratio_coefficient"] - true_coef)
        assert error < 0.05, (
            f"robust estimate drifted too far from truth at contamination="
            f"{contamination_pct:.0%}, shock={shock_magnitude}: "
            f"got {robust['robust_median_ratio_coefficient']:.3f}, expected close to {true_coef}"
        )
