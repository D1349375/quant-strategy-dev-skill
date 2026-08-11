"""
Nonlinear transaction cost / market impact model (square-root law).

WHY THIS FILE EXISTS: v1/v2 of this skill only asked the user for a flat
fee % and a slippage multiplier test (1.5x / 2x of that same flat %). That
is a linear-cost assumption, which understates real execution cost for
larger orders relative to available liquidity -- cost does not scale
linearly with order size in practice, it scales roughly with the square
root of participation rate. This file adds that nonlinear component as an
additional, separate cost estimate alongside the flat-fee assumption, it
does not replace Step 3's flat fee question.

Reference: the "square-root law" of market impact is a long-standing
empirical regularity in market microstructure research and widely used in
practitioner impact models (e.g. Almgren et al. 2005; Barra/ITG-style
impact models). Treat impact_coefficient as a placeholder that should be
calibrated against the user's own historical fills/broker data before the
output is trusted for capital allocation decisions -- say this explicitly
in any report that uses this model.
"""

import numpy as np


def square_root_impact_cost(order_size, avg_daily_volume, daily_volatility,
                             impact_coefficient=1.0, half_spread=0.0):
    """
    Estimated one-way execution cost, as a fraction of trade notional,
    combining:
      - a fixed cost: half the bid-ask spread
      - a variable cost: nonlinear market impact ~ volatility * sqrt(participation_rate)

    order_size:         size of the order (shares/contracts/notional --
                         must be the SAME unit as avg_daily_volume)
    avg_daily_volume:   average daily traded volume of the instrument
                         (same unit as order_size)
    daily_volatility:   stdev of daily returns, in decimal (e.g. 0.02 = 2%)
    impact_coefficient: calibration constant. 1.0 is an untuned default
                         used only for order-of-magnitude sanity checks --
                         DO NOT treat the output as precise until this is
                         fit against the instrument's own historical
                         slippage data.
    half_spread:        half the bid-ask spread as a fraction of price

    Returns: estimated cost as a fraction of trade notional (e.g. 0.002 = 0.2%).
    """
    if avg_daily_volume <= 0:
        raise ValueError("avg_daily_volume must be positive.")
    participation_rate = order_size / avg_daily_volume
    variable_cost = impact_coefficient * daily_volatility * np.sqrt(participation_rate)
    return half_spread + variable_cost


def capacity_check(order_size, avg_daily_volume, warn_threshold=0.05):
    """
    Companion sanity check for Step 4/13 capacity discussion: flags orders
    that represent an uncomfortably large share of average daily volume.
    Threshold has no universal correct value -- 5% is a commonly cited
    rule-of-thumb ceiling before impact and fill-risk become material, not
    a hard rule. State that caveat when reporting this.
    """
    participation_rate = order_size / avg_daily_volume
    return {
        "participation_rate": participation_rate,
        "flag": participation_rate > warn_threshold,
    }


def calibrate_impact_coefficient(participation_rates, volatilities, realized_costs, half_spread=0.0):
    """
    Fit impact_coefficient from the user's own historical fills, replacing
    the untuned default of 1.0.

    WHY THIS FUNCTION EXISTS: v3 shipped square_root_impact_cost() with an
    explicit warning that impact_coefficient=1.0 is an untuned placeholder.
    This closes that gap for users who actually have historical execution
    data -- it does NOT remove the need for the warning when no such data
    exists; in that case, keep using the default and keep flagging it as
    unvalidated.

    Model: (realized_cost - half_spread) = coefficient * volatility * sqrt(participation_rate)
    Fit by ordinary least squares through the origin (no intercept), since
    the model is defined to have zero variable cost at zero participation.

    participation_rates: array-like, order_size / avg_daily_volume for each
                          historical fill
    volatilities:         array-like, daily_volatility at the time of each fill
    realized_costs:        array-like, actual realized execution cost as a
                          fraction of trade notional for each fill
    half_spread:          assumed fixed half-spread cost, subtracted before fitting

    Returns the fitted coefficient and basic fit diagnostics (R^2). A low
    R^2 means the square-root model itself may not fit this instrument's
    cost structure well -- report that, don't silently trust the
    coefficient if R^2 is poor (no universal cutoff; treat well below
    ~0.3 as a signal the model form itself may be wrong for this instrument).
    """
    x = np.asarray(volatilities, dtype=float) * np.sqrt(np.asarray(participation_rates, dtype=float))
    y = np.asarray(realized_costs, dtype=float) - half_spread

    if len(x) < 5:
        raise ValueError("Need at least 5 historical fills to fit a coefficient meaningfully.")
    if np.any(x <= 0):
        raise ValueError("volatility * sqrt(participation_rate) must be positive for all fills.")

    coefficient = float(np.sum(x * y) / np.sum(x ** 2))  # OLS through origin

    y_pred = coefficient * x
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2)
    r_squared = float(1 - ss_res / ss_tot) if ss_tot > 0 else float("nan")

    return {
        "fitted_impact_coefficient": coefficient,
        "r_squared": r_squared,
        "n_fills_used": len(x),
        "note": (
            "R^2 well below ~0.3 suggests the square-root model form may not "
            "fit this instrument well, not just that the coefficient is uncertain -- "
            "say so in the report rather than reporting the coefficient at face value."
        ),
    }



def calibrate_impact_coefficient_robust(participation_rates, volatilities, realized_costs,
                                         half_spread=0.0, outlier_mad_threshold=3.5):
    """
    Outlier-aware companion to calibrate_impact_coefficient().

    WHY THIS FUNCTION EXISTS: v4 shipped calibrate_impact_coefficient() but
    only validated it on clean synthetic data. Real historical fills
    routinely contain a handful of extreme slippage events (e.g. a fill
    during a liquidity gap or news shock) that are not representative of
    normal execution conditions -- plain OLS is highly sensitive to these
    and can be pulled far from the "typical" coefficient by a small number
    of extreme points. This function does NOT replace the OLS version; it
    runs three estimates side by side so the caller can see how sensitive
    the result is to outliers, which is itself diagnostic information.

    Method: OLS coefficient is compared against a robust ratio-based
    estimator (median of y_i/x_i, a Hodges-Lehmann-style estimator that is
    far less sensitive to a handful of extreme points than a sum-of-squares
    fit), and against OLS refit after removing points whose ratio is a
    statistical outlier (modified z-score via MAD > outlier_mad_threshold,
    a standard robust outlier rule -- 3.5 is a commonly used default, not
    validated specifically for this use case).

    Returns all three estimates plus which points were flagged as outliers.
    If the three estimates diverge substantially, that divergence itself is
    the signal to report -- it means the "true" coefficient is sensitive to
    a small number of unusual fills, not a stable property of the instrument.
    """
    x = np.asarray(volatilities, dtype=float) * np.sqrt(np.asarray(participation_rates, dtype=float))
    y = np.asarray(realized_costs, dtype=float) - half_spread

    if len(x) < 5:
        raise ValueError("Need at least 5 historical fills to fit a coefficient meaningfully.")
    if np.any(x <= 0):
        raise ValueError("volatility * sqrt(participation_rate) must be positive for all fills.")

    ols_coef = float(np.sum(x * y) / np.sum(x ** 2))

    ratios = y / x
    median_ratio = float(np.median(ratios))
    mad = np.median(np.abs(ratios - median_ratio))
    if mad == 0:
        outlier_mask = np.zeros(len(ratios), dtype=bool)
    else:
        modified_z = 0.6745 * (ratios - median_ratio) / mad
        outlier_mask = np.abs(modified_z) > outlier_mad_threshold

    n_outliers = int(outlier_mask.sum())
    if n_outliers > 0 and n_outliers < len(x):
        x_trim, y_trim = x[~outlier_mask], y[~outlier_mask]
        trimmed_ols_coef = float(np.sum(x_trim * y_trim) / np.sum(x_trim ** 2))
    else:
        trimmed_ols_coef = ols_coef

    spread = max(ols_coef, median_ratio, trimmed_ols_coef) - min(ols_coef, median_ratio, trimmed_ols_coef)
    relative_spread = spread / abs(median_ratio) if median_ratio != 0 else float("inf")

    return {
        "ols_coefficient": ols_coef,
        "robust_median_ratio_coefficient": median_ratio,
        "ols_coefficient_outliers_trimmed": trimmed_ols_coef,
        "n_outliers_flagged": n_outliers,
        "n_fills_total": len(x),
        "relative_spread_across_estimates": relative_spread,
        "note": (
            "Large relative_spread (e.g. > ~0.3) means the coefficient estimate "
            "is unstable and sensitive to a handful of fills -- report the range, "
            "not a single point estimate, and recommend against sizing decisions "
            "off this coefficient until more historical fills are collected."
        ),
    }



if __name__ == "__main__":
    print("=== Market impact smoke test: small order vs large order, same instrument ===")
    for size, label in [(5_000, "small order (0.25% of ADV)"),
                         (200_000, "large order (10% of ADV)")]:
        cost = square_root_impact_cost(
            order_size=size,
            avg_daily_volume=2_000_000,
            daily_volatility=0.02,
            impact_coefficient=1.0,
            half_spread=0.0005,
        )
        cap = capacity_check(size, avg_daily_volume=2_000_000)
        print(f"  {label}: est. cost = {cost*100:.3f}% of notional, "
              f"participation_rate = {cap['participation_rate']*100:.2f}%, "
              f"capacity_flag = {cap['flag']}")

    print("\n=== Calibration smoke test: recover a known coefficient from synthetic fills ===")
    rng = np.random.default_rng(3)
    true_coef = 1.4
    n_fills = 200
    participation = rng.uniform(0.001, 0.08, n_fills)
    vol = rng.uniform(0.01, 0.03, n_fills)
    noise = rng.normal(0, 0.0003, n_fills)
    realized = true_coef * vol * np.sqrt(participation) + 0.0005 + noise  # + half_spread + noise
    calib = calibrate_impact_coefficient(participation, vol, realized, half_spread=0.0005)
    print(f"  true_coefficient={true_coef}  fitted_coefficient={calib['fitted_impact_coefficient']:.3f}  "
          f"r_squared={calib['r_squared']:.3f}")

    print("\n=== Robust calibration smoke test: same data + 5 contaminated outlier fills ===")
    contaminated_realized = realized.copy()
    outlier_idx = rng.choice(n_fills, size=5, replace=False)
    contaminated_realized[outlier_idx] += rng.choice([-1, 1], size=5) * 0.02  # extreme slippage shocks
    ols_only = calibrate_impact_coefficient(participation, vol, contaminated_realized, half_spread=0.0005)
    robust = calibrate_impact_coefficient_robust(participation, vol, contaminated_realized, half_spread=0.0005)
    print(f"  true_coefficient={true_coef}")
    print(f"  plain OLS on contaminated data: {ols_only['fitted_impact_coefficient']:.3f} "
          f"(pulled away from truth by the 5 outliers)")
    print(f"  robust median-ratio estimate:   {robust['robust_median_ratio_coefficient']:.3f} "
          f"(should stay much closer to {true_coef})")
    print(f"  OLS with {robust['n_outliers_flagged']} outliers trimmed: "
          f"{robust['ols_coefficient_outliers_trimmed']:.3f}")
