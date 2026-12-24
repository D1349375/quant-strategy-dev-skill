"""
Deflated Sharpe Ratio (DSR) and Probabilistic Sharpe Ratio (PSR)

Reference: Bailey, D.H. and Lopez de Prado, M. (2014),
"The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest
Overfitting and Non-Normality", Journal of Portfolio Management, 40(5), 94-107.

WHY THIS FILE EXISTS: v1/v2 of this skill asked the agent to hand-derive
DSR from a text description each time, which is exactly the kind of
formula that's easy to get subtly wrong under time pressure (sign errors,
annualized-vs-unannualized mixups, excess-vs-non-excess kurtosis mixups).
v3 replaces hand-derivation with this tested reference implementation --
call it, don't re-derive it.

IMPORTANT: all Sharpe ratios (sr, sr_benchmark, sr_list) used internally
are UN-ANNUALIZED (computed directly from the per-period returns you feed
in, matching the frequency of `returns`). Annualize only for reporting,
after DSR/PSR have been computed on the native frequency.
"""

import numpy as np
from scipy.stats import norm, chi2, skew as _skew, kurtosis as _kurtosis

EULER_GAMMA = 0.5772156649015328606  # Euler-Mascheroni constant


def probabilistic_sharpe_ratio(sr, sr_benchmark, n_obs, skew_r, kurtosis_r):
    """
    PSR(SR*): probability that the TRUE Sharpe ratio exceeds sr_benchmark,
    given an estimated (non-annualized) sr, sample size n_obs, and the
    return distribution's skewness / kurtosis.

    kurtosis_r must be NON-EXCESS kurtosis (normal distribution = 3),
    matching scipy.stats.kurtosis(..., fisher=False).
    """
    variance_term = 1 - skew_r * sr + ((kurtosis_r - 1) / 4) * sr ** 2
    if variance_term <= 0:
        # IMPORTANT: this check must happen BEFORE taking the square root.
        # A previous version computed denominator = np.sqrt(variance_term)
        # first and then checked `denominator <= 0` -- but sqrt of a
        # negative number is NaN, and `NaN <= 0` is always False in Python,
        # so that check silently never fired and let NaN propagate into the
        # final result instead of raising. Caught by
        # tests/test_dsr.py::test_psr_raises_on_invalid_kurtosis_sign_convention.
        raise ValueError(
            "variance_term <= 0 -- check inputs. Common cause: kurtosis_r passed "
            "as EXCESS kurtosis (fisher=True) instead of non-excess (fisher=False)."
        )
    denominator = np.sqrt(variance_term)
    z = (sr - sr_benchmark) * np.sqrt(n_obs - 1) / denominator
    return norm.cdf(z)


def expected_max_sharpe_under_noise(sr_trials, n_trials=None):
    """
    SR0: the expected MAXIMUM Sharpe ratio achievable by pure luck across
    n_trials independent trials with zero true skill, given the observed
    variance of Sharpe ratios across those trials.

    sr_trials: array-like of (non-annualized) Sharpe ratios from ALL
               parameter combinations that were actually tested -- not
               just the top candidates. This is the direct link back to
               Step 2's "how many combinations did you test" question.
    n_trials:  defaults to len(sr_trials). If many trials are highly
               correlated (e.g. adjacent parameter values that are
               essentially the same strategy), consider passing an
               "effective independent trials" estimate instead of the
               raw count -- see references/overfitting-controls.md.
    """
    sr_arr = np.asarray(sr_trials, dtype=float)
    n_trials = n_trials or len(sr_arr)
    var_sr = np.var(sr_arr, ddof=1)
    if var_sr <= 0 or n_trials <= 1:
        return 0.0
    term1 = (1 - EULER_GAMMA) * norm.ppf(1 - 1.0 / n_trials)
    term2 = EULER_GAMMA * norm.ppf(1 - 1.0 / (n_trials * np.e))
    return float(np.sqrt(var_sr) * (term1 + term2))


def deflated_sharpe_ratio(returns, sr_trials, n_trials=None):
    """
    Full DSR pipeline for the SELECTED (best) strategy.

    returns:    1D array of per-period returns for the SELECTED strategy
                (same frequency as the returns used to compute sr_trials).
    sr_trials:  array-like of (non-annualized) Sharpe ratios from ALL
                parameter combinations tested in Step 2/5.
    n_trials:   see expected_max_sharpe_under_noise().

    Returns a dict with the raw (unannualized) Sharpe, the deflated
    benchmark SR0, the DSR itself (0-1, higher = more statistically
    credible), and the moments used.
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    n_obs = len(r)
    if n_obs < 20:
        raise ValueError(
            f"Only {n_obs} observations -- too few for a stable DSR estimate. "
            "This should already have been caught by the Step 5 minimum "
            "sample-size gate; do not compute DSR on a series this short."
        )

    std = r.std(ddof=1)

    # Boundary case found via v7 testing: a (near-)constant returns series
    # (e.g. every trade returning exactly the same amount) can produce a
    # floating-point std that is a tiny nonzero noise value instead of an
    # exact 0.0, due to catastrophic cancellation in the variance
    # calculation. `std > 0` alone does not catch this -- it silently
    # divides by a near-zero number and produces a nonsensical Sharpe
    # (observed: ~4.6e15) plus NaN skew/kurtosis that propagate into a NaN
    # DSR instead of a clear error. Use a tolerance relative to the mean's
    # magnitude (or an absolute floor) instead of a bare `> 0` check.
    std_floor = max(abs(r.mean()), 1e-8) * 1e-10
    if std <= std_floor:
        raise ValueError(
            f"Returns series is effectively constant (std={std:.3e}, at or below "
            f"numerical floor {std_floor:.3e}) -- a Sharpe ratio is not meaningful "
            "for a degenerate, non-varying returns series. This usually indicates "
            "an upstream data problem (e.g. a single repeated value instead of a "
            "real returns series), not a genuine strategy result."
        )
    sr = float(r.mean() / std)

    g3 = float(_skew(r))
    g4 = float(_kurtosis(r, fisher=False))  # non-excess, normal = 3

    sr0 = expected_max_sharpe_under_noise(sr_trials, n_trials)
    dsr = probabilistic_sharpe_ratio(sr, sr0, n_obs, g3, g4)

    return {
        "sr_raw_unannualized": sr,
        "sr0_deflated_benchmark": sr0,
        "dsr": dsr,
        "skew": g3,
        "kurtosis_non_excess": g4,
        "n_obs": n_obs,
        "n_trials_used": n_trials or len(sr_trials),
        # DSR is unchanged by leverage, so it can look fine on a series that
        # wipes out the account (v14). Survival is goal_ruin_sim's question.
        "has_total_loss_period": bool((r <= -1.0).any()),
    }


def _autocorrelations(r, max_lag):
    """Sample autocorrelations rho_1..rho_max_lag (biased estimator, the
    standard choice inside Ljung-Box and Lo's adjustment)."""
    r = np.asarray(r, dtype=float)
    r = r[~np.isnan(r)]
    n = len(r)
    if max_lag >= n:
        raise ValueError(f"max_lag={max_lag} must be < n={n}")
    centered = r - r.mean()
    denom = float(np.sum(centered ** 2))
    if denom <= 0:
        raise ValueError("zero-variance series -- autocorrelation undefined")
    return np.array([
        float(np.sum(centered[k:] * centered[:-k]) / denom)
        for k in range(1, max_lag + 1)
    ])


def ljung_box_test(returns, lags=10):
    """
    Ljung-Box portmanteau test for serial correlation in a returns series.

    WHY THIS EXISTS (v9): the PSR/DSR variance term (Bailey & Lopez de
    Prado 2014) assumes IID returns. Trend-following / breakout trade
    returns are structurally serially correlated (consecutive trades in
    the same trend are not independent). Positive autocorrelation makes
    the Sharpe standard error UNDERestimated, so DSR comes out
    systematically optimistic -- the dangerous direction. This test does
    not fix DSR; it tells you whether the IID assumption is visibly
    violated so the report can disclose "DSR may be optimistic due to
    serial correlation" instead of presenting it as exact.

    Returns dict with Q statistic, p_value (small p => significant
    autocorrelation => IID assumption violated), lags used, and the
    individual autocorrelations.
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    n = len(r)
    if n < 20:
        raise ValueError(f"Only {n} observations -- too few for Ljung-Box")
    lags = int(lags)
    if lags < 1:
        raise ValueError("lags must be >= 1")
    lags = min(lags, n - 2)
    rho = _autocorrelations(r, lags)
    k = np.arange(1, lags + 1)
    q_stat = float(n * (n + 2) * np.sum(rho ** 2 / (n - k)))
    p_value = float(chi2.sf(q_stat, df=lags))
    return {
        "q_stat": q_stat,
        "p_value": p_value,
        "lags": lags,
        "autocorrelations": rho,
        "iid_rejected_at_5pct": bool(p_value < 0.05),
    }


def lo_adjusted_annual_sharpe(returns, periods_per_year, max_lag=None):
    """
    Annualized Sharpe with Lo (2002) autocorrelation-adjusted scaling.

    Reference: Lo, A.W. (2002), "The Statistics of Sharpe Ratios",
    Financial Analysts Journal 58(4). The naive annualization multiplies
    the per-period Sharpe by sqrt(q) (q = periods_per_year), which is only
    valid under IID. With serial correlation the correct factor is
        eta(q) = q / sqrt(q + 2 * sum_{k=1}^{q-1} (q - k) * rho_k)
    Positive autocorrelation gives eta(q) < sqrt(q): the naive annualized
    Sharpe overstates the strategy. This is a COMPANION disclosure number
    to the (unannualized) DSR pipeline, not a replacement for it.

    max_lag caps how many autocorrelation lags are estimated (estimating
    q-1 lags from a short series is noisy); remaining lags are treated as
    zero. Default cap: min(q-1, n//4, 50).
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    n = len(r)
    if n < 20:
        raise ValueError(f"Only {n} observations -- too few for Lo adjustment")
    q = int(periods_per_year)
    if q < 2:
        raise ValueError("periods_per_year must be >= 2")
    std = r.std(ddof=1)
    # Same catastrophic-cancellation guard as deflated_sharpe_ratio(): a
    # constant series can yield a tiny nonzero float std instead of exact
    # 0.0, so a bare `std <= 0` check silently lets a nonsense Sharpe
    # through. Caught by tests/test_autocorrelation.py::
    # test_lo_adjustment_invalid_inputs during v9 development.
    std_floor = max(abs(r.mean()), 1e-8) * 1e-10
    if std <= std_floor:
        raise ValueError(
            f"Returns series is effectively constant (std={std:.3e}) -- "
            "Sharpe and its annualization are undefined for a degenerate "
            "series; this usually indicates an upstream data problem."
        )
    sr_per_period = float(r.mean() / std)

    if max_lag is None:
        max_lag = min(q - 1, n // 4, 50)
    max_lag = max(1, min(int(max_lag), q - 1, n - 2))
    rho = _autocorrelations(r, max_lag)
    k = np.arange(1, max_lag + 1)
    denom = q + 2.0 * float(np.sum((q - k) * rho))
    if denom <= 0:
        # Extreme negative autocorrelation can push the estimated variance
        # of the q-period sum to a non-positive value -- the estimator has
        # broken down, not the strategy. Report it as such.
        raise ValueError(
            f"Lo adjustment denominator {denom:.4f} <= 0: autocorrelation "
            "estimates are too extreme/noisy for a meaningful adjusted "
            "annualization. Report the per-period Sharpe and disclose that "
            "annualization is unreliable for this series."
        )
    eta = q / np.sqrt(denom)
    return {
        "sr_per_period": sr_per_period,
        "sr_annual_naive": sr_per_period * np.sqrt(q),
        "sr_annual_lo_adjusted": sr_per_period * float(eta),
        "eta": float(eta),
        "eta_naive": float(np.sqrt(q)),
        "max_lag_used": max_lag,
        "autocorrelations": rho,
    }


if __name__ == "__main__":
    # Smoke test with synthetic data -- run this file directly to sanity-check
    # the implementation before trusting it on real strategy returns.
    rng = np.random.default_rng(42)
    true_returns = rng.normal(0.0006, 0.01, 500)  # daily returns, slight edge
    noise_sr_trials = rng.normal(0, 0.05, 80)      # 80 tested combos, no real edge
    result = deflated_sharpe_ratio(true_returns, noise_sr_trials)
    print("=== DSR smoke test (strategy with a real small edge, 80 trials tested) ===")
    for k, v in result.items():
        print(f"  {k}: {v}")

    print("=== Ljung-Box / Lo adjustment smoke test (v9) ===")
    iid = rng.normal(0.0005, 0.01, 500)
    lb_iid = ljung_box_test(iid)
    print(f"  IID series: p={lb_iid['p_value']:.3f} "
          f"(expect large, IID not rejected)")
    # AR(1) with strong positive autocorrelation
    ar = np.zeros(500)
    eps = rng.normal(0, 0.01, 500)
    for i in range(1, 500):
        ar[i] = 0.5 * ar[i - 1] + eps[i]
    ar = ar + 0.0005
    lb_ar = ljung_box_test(ar)
    print(f"  AR(1) rho=0.5 series: p={lb_ar['p_value']:.2e} "
          f"(expect tiny, IID rejected)")
    lo = lo_adjusted_annual_sharpe(ar, 252)
    print(f"  Lo-adjusted annual SR {lo['sr_annual_lo_adjusted']:.3f} vs "
          f"naive {lo['sr_annual_naive']:.3f} "
          f"(expect adjusted < naive under positive autocorrelation)")
