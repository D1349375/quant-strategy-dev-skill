"""
Post-deployment monitoring: compare live/paper-trading realized returns
against the backtest-implied return distribution, and flag performance
decay using a one-sided CUSUM control chart.

WHY THIS FILE EXISTS: v2's review identified that this skill stopped at
report delivery, with no mechanism to check whether the backtest's
predictions actually held up once the strategy went live or into paper
trading. This is a lightweight, self-contained starting point for that
feedback loop -- it does NOT connect to any live data source itself; the
user/agent supplies a return series (e.g. daily paper-trading P&L) each
time they want to check for drift. See references/deployment-monitoring.md
for how to run this periodically and what to do when it fires.
"""

import numpy as np


def cusum_decay_alarm(live_returns, backtest_mean, backtest_std, k=0.5, h=4.0):
    """
    One-sided CUSUM monitoring for a downward shift in mean live return
    relative to the backtest-implied mean.

    live_returns:   sequence of realized per-period returns from live/paper
                     trading, in chronological order, SAME frequency as
                     backtest_mean/backtest_std were computed at.
    backtest_mean:  mean per-period return implied by the backtest (e.g.
                     from the OOS or walk-forward segment, not the
                     in-sample-optimized segment).
    backtest_std:   stdev of per-period returns from the same backtest segment.
    k:              allowance/slack, in units of backtest_std. 0.5 is a
                     common default -- larger k = less sensitive to small
                     drift, fewer false alarms, slower detection.
    h:              alarm threshold, in units of backtest_std. 4-5 is a
                     common default -- lower h = faster detection, more
                     false alarms.

    Returns the CUSUM path (for plotting) and the index of the first alarm,
    if any.
    """
    if backtest_std <= 0:
        raise ValueError("backtest_std must be positive.")
    z = (np.asarray(live_returns, dtype=float) - backtest_mean) / backtest_std
    cusum = 0.0
    path = []
    alarm_at = None
    for i, zi in enumerate(z):
        cusum = min(0.0, cusum + zi + k)  # negative-side CUSUM detects downward shift
        path.append(cusum)
        if alarm_at is None and cusum <= -h:
            alarm_at = i
    return {
        "cusum_path": path,
        "alarm_index": alarm_at,
        "status": (
            "ALARM: live performance has drifted materially below the "
            "backtest-implied mean -- treat this as a trigger to re-review "
            "the strategy, not to keep sizing it as originally planned."
            if alarm_at is not None else
            "no alarm triggered yet -- live performance is within the "
            "CUSUM tolerance band of the backtest expectation."
        ),
    }


def rolling_var_cvar(returns, window=60, alpha=0.05):
    """
    Rolling historical VaR/CVaR of a return series (no distributional
    assumption -- pure historical-simulation percentile method).

    WHY THIS FUNCTION EXISTS: cusum_decay_alarm() only detects a shift in
    the MEAN of live returns relative to backtest. It is blind to a
    strategy whose mean holds up but whose tail risk quietly worsens
    (fatter left tail, more frequent large losses) -- a real and common
    failure mode where a strategy still "looks fine" on average while
    becoming more dangerous to hold. This is a known, explicitly flagged
    gap from v3; this function is a first pass at closing it, not a
    complete solution (see the module-level caveats below).

    returns: 1D array of per-period returns, chronological order
    window:  rolling window length (periods)
    alpha:   tail probability, e.g. 0.05 for 95% VaR/CVaR

    Returns arrays of rolling VaR and CVaR (both expressed as positive
    loss magnitudes; NaN for the first `window-1` periods).
    """
    r = np.asarray(returns, dtype=float)
    var_series = []
    cvar_series = []
    for i in range(len(r)):
        if i + 1 < window:
            var_series.append(np.nan)
            cvar_series.append(np.nan)
            continue
        w = r[i + 1 - window: i + 1]
        var = -np.percentile(w, alpha * 100)
        tail_losses = w[w <= -var]
        cvar = -tail_losses.mean() if len(tail_losses) > 0 else var
        var_series.append(var)
        cvar_series.append(cvar)
    return {"rolling_var": var_series, "rolling_cvar": cvar_series}


def tail_risk_drift_flag(live_returns, backtest_var, backtest_cvar, window=60,
                          alpha=0.05, breach_multiple=1.5):
    """
    Companion flag to rolling_var_cvar(): compares the LATEST rolling
    VaR/CVaR of live returns against the backtest-implied VaR/CVaR, and
    flags if live tail risk has grown materially worse.

    backtest_var / backtest_cvar: VaR/CVaR computed on the backtest OOS
        segment (same alpha, same frequency), used as the reference.
    breach_multiple: how many times worse the live tail risk must be
        before flagging (1.5x is a starting heuristic, not a validated
        threshold -- treat it as a first pass and let the user adjust it,
        same as the CUSUM k/h parameters).

    This has NO formal statistical significance test behind it (unlike
    cusum_decay_alarm, which is a proper control-chart method) -- it is a
    simple ratio-based heuristic, and should be presented to the user as
    such, not as a validated statistical alarm.
    """
    result = rolling_var_cvar(live_returns, window=window, alpha=alpha)
    latest_var = result["rolling_var"][-1] if len(result["rolling_var"]) else np.nan
    latest_cvar = result["rolling_cvar"][-1] if len(result["rolling_cvar"]) else np.nan

    var_flag = (not np.isnan(latest_var)) and (latest_var > backtest_var * breach_multiple)
    cvar_flag = (not np.isnan(latest_cvar)) and (latest_cvar > backtest_cvar * breach_multiple)

    return {
        "latest_rolling_var": latest_var,
        "latest_rolling_cvar": latest_cvar,
        "backtest_var": backtest_var,
        "backtest_cvar": backtest_cvar,
        "var_flag": bool(var_flag),
        "cvar_flag": bool(cvar_flag),
        "note": (
            "This is a heuristic ratio check, not a formal statistical test -- "
            "unlike cusum_decay_alarm(). Use it to decide whether a human should "
            "look more closely, not as a standalone stop-trading trigger."
        ),
    }



def calibrate_breach_multiple(labeled_episodes, backtest_var, backtest_cvar,
                               window=60, alpha=0.05, candidate_multiples=None):
    """
    Data-driven calibration of tail_risk_drift_flag()'s breach_multiple,
    using the user's own labeled historical episodes.

    WHY THIS FUNCTION EXISTS: v4 shipped breach_multiple=1.5 as an
    unvalidated "feels reasonable" default, and explicitly flagged this as
    a gap. This function does NOT provide a universally correct number --
    no such number exists without knowing the strategy and instrument. What
    it provides is the CALIBRATION METHODOLOGY: given a set of historical
    live/paper-trading return episodes that the user has already labeled
    (in hindsight) as "healthy" or "degraded" (e.g. periods before/after a
    known regime change, or before/after a strategy was pulled for cause),
    grid-search over candidate breach_multiple values and pick the one that
    best separates the two labels.

    labeled_episodes: list of dicts, each: {"returns": array-like, "label": "healthy" | "degraded"}
                       Each episode's returns should be long enough to
                       compute at least one rolling VaR/CVaR window.
    backtest_var / backtest_cvar: reference values from the backtest OOS segment
    candidate_multiples: grid to search; defaults to np.arange(1.1, 3.05, 0.1)

    Returns the best multiple by Youden's J statistic (TPR - FPR), plus the
    full grid so the caller can show the tradeoff curve rather than just a
    single number.

    IMPORTANT CAVEAT: this requires the user to already have multiple
    labeled historical episodes, which most individual users will NOT have
    when a strategy is newly deployed. Without labeled episodes, there is
    no honest way to calibrate this threshold -- keep using the untuned
    default and keep flagging it as such. This function should not be
    invoked to manufacture a false sense of precision from only 1-2 episodes.
    """
    if len(labeled_episodes) < 4:
        raise ValueError(
            "calibrate_breach_multiple needs several labeled episodes (both "
            "healthy and degraded) to produce a meaningful threshold -- with "
            "fewer than 4, keep using the untuned default breach_multiple and "
            "say so explicitly rather than calling this function."
        )

    labels = [ep["label"] for ep in labeled_episodes]
    if "healthy" not in labels or "degraded" not in labels:
        raise ValueError("labeled_episodes must include at least one 'healthy' and one 'degraded' example.")

    if candidate_multiples is None:
        candidate_multiples = np.arange(1.1, 3.05, 0.1)

    grid = []
    for m in candidate_multiples:
        tp = fp = tn = fn = 0
        for ep in labeled_episodes:
            flag = tail_risk_drift_flag(
                ep["returns"], backtest_var, backtest_cvar,
                window=window, alpha=alpha, breach_multiple=float(m),
            )
            fired = flag["var_flag"] or flag["cvar_flag"]
            is_degraded = ep["label"] == "degraded"
            if fired and is_degraded:
                tp += 1
            elif fired and not is_degraded:
                fp += 1
            elif not fired and not is_degraded:
                tn += 1
            else:
                fn += 1
        tpr = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        youden_j = tpr - fpr
        grid.append({"breach_multiple": float(m), "tpr": tpr, "fpr": fpr, "youden_j": youden_j})

    best = max(grid, key=lambda g: g["youden_j"])

    return {
        "best_breach_multiple": best["breach_multiple"],
        "best_tpr": best["tpr"],
        "best_fpr": best["fpr"],
        "full_grid": grid,
        "note": (
            "This threshold is only as good as the labeled episodes it was "
            "calibrated on -- a small, idiosyncratic sample of past episodes "
            "will not generalize reliably to new failure modes. Re-run this "
            "calibration as more labeled episodes accumulate over time, and "
            "report both TPR and FPR alongside the chosen multiple, not just "
            "the multiple itself."
        ),
    }


def sensitivity_analysis(backtest_mean, backtest_std, contamination_fractions=None,
                          shock_multiples=None, breach_multiples=None, window=60,
                          n_trials=30, base_length=120, seed=0):
    """
    Systematic sensitivity analysis for tail_risk_drift_flag(), replacing
    the single-scenario impression from v4/v5/v6's smoke tests with an
    actual grid of (contamination fraction x shock size x breach_multiple)
    combinations, each repeated over multiple random seeds to report a
    DETECTION RATE rather than a single pass/fail anecdote.

    WHY THIS FUNCTION EXISTS: v6 found by accident that a single random
    draw of "5 shocked points out of 60" sometimes failed to trigger the
    flag, which raised the question of how sensitive the detector actually
    is -- this answers that question with data instead of one more anecdote.

    contamination_fractions: fraction of the rolling window that is
        replaced with shocked (fat-tail) values, e.g. 0.05 = 3 of 60 points
    shock_multiples: how many multiples of backtest_std the shocked points'
        magnitude is drawn from (e.g. 4.0 = shocks ~4x normal volatility)
    breach_multiples: candidate breach_multiple thresholds to test
    n_trials: how many random seeds to average over per grid cell

    Returns a list of dicts, one per grid cell, each with the detection
    rate (fraction of trials where var_flag or cvar_flag fired) -- meant to
    be read as a table/heatmap, not a single number.
    """
    contamination_fractions = contamination_fractions or [0.03, 0.05, 0.10, 0.20]
    shock_multiples = shock_multiples or [2.0, 4.0, 6.0]
    breach_multiples = breach_multiples or [1.2, 1.5, 2.0]

    results = []
    for frac in contamination_fractions:
        n_shocked = max(1, int(round(frac * window)))
        for shock_mult in shock_multiples:
            for bm in breach_multiples:
                detections = 0
                for trial in range(n_trials):
                    rng = np.random.default_rng(seed * 100000 + trial)
                    stable = rng.normal(backtest_mean, backtest_std, window)
                    bt = rolling_var_cvar(stable, window=window)
                    bvar, bcvar = bt["rolling_var"][-1], bt["rolling_cvar"][-1]

                    n_normal = base_length - n_shocked
                    normal_part = rng.normal(backtest_mean, backtest_std, n_normal)
                    shocked_part = rng.normal(backtest_mean, backtest_std * shock_mult, n_shocked)
                    live = np.concatenate([stable, normal_part, shocked_part])

                    flag = tail_risk_drift_flag(live, bvar, bcvar, window=window, breach_multiple=bm)
                    if flag["var_flag"] or flag["cvar_flag"]:
                        detections += 1

                results.append({
                    "contamination_fraction": frac,
                    "shock_multiple": shock_mult,
                    "breach_multiple": bm,
                    "detection_rate": detections / n_trials,
                    "n_trials": n_trials,
                })
    return results


def rolling_sharpe_comparison(live_returns, backtest_sharpe_unannualized, window=60):
    """
    Simple companion diagnostic: rolling realized Sharpe of live returns,
    compared to the single backtest Sharpe number the strategy was
    launched on. Not a substitute for cusum_decay_alarm's formal alarm
    (this has no defined significance threshold), but easy to plot
    alongside the equity curve for a human sanity check.
    """
    r = np.asarray(live_returns, dtype=float)
    rolling = []
    for i in range(len(r)):
        if i + 1 < window:
            rolling.append(np.nan)
            continue
        window_r = r[i + 1 - window: i + 1]
        std = window_r.std(ddof=1)
        rolling.append(window_r.mean() / std if std > 0 else np.nan)
    return {
        "rolling_sharpe": rolling,
        "backtest_sharpe_unannualized_reference": backtest_sharpe_unannualized,
    }


if __name__ == "__main__":
    rng = np.random.default_rng(1)
    backtest_mean, backtest_std = 0.0008, 0.01
    good_phase = rng.normal(backtest_mean, backtest_std, 60)
    decayed_phase = rng.normal(backtest_mean - 0.006, backtest_std, 60)  # ~0.6 std/period downward shift
    live = np.concatenate([good_phase, decayed_phase])

    print("=== CUSUM smoke test: performance decays halfway through the live series ===")
    result = cusum_decay_alarm(live, backtest_mean, backtest_std)
    print(f"  {result['status']}")
    print(f"  alarm_index: {result['alarm_index']} (out of {len(live)} periods; "
          f"decay was injected starting at index 60)")

    print("\n=== Tail-risk drift smoke test: mean holds, but tail risk fattens ===")
    stable_mean_phase = rng.normal(backtest_mean, backtest_std, 60)
    fat_tail_phase = np.concatenate([
        rng.normal(backtest_mean, backtest_std, 55),
        rng.normal(backtest_mean, backtest_std * 4, 5),  # a handful of much larger shocks
    ])
    live_fat_tail = np.concatenate([stable_mean_phase, fat_tail_phase])
    bt_var_cvar = rolling_var_cvar(stable_mean_phase, window=60)
    backtest_var = bt_var_cvar["rolling_var"][-1]
    backtest_cvar = bt_var_cvar["rolling_cvar"][-1]
    tail_result = tail_risk_drift_flag(live_fat_tail, backtest_var, backtest_cvar, window=60)
    print(f"  var_flag={tail_result['var_flag']}  cvar_flag={tail_result['cvar_flag']}  "
          f"latest_var={tail_result['latest_rolling_var']:.4f} vs backtest_var={backtest_var:.4f}")

    print("\n=== calibrate_breach_multiple smoke test: synthetic labeled episodes ===")
    episodes = []
    for _ in range(6):  # healthy episodes: mean+vol match backtest
        episodes.append({
            "returns": rng.normal(backtest_mean, backtest_std, 90),
            "label": "healthy",
        })
    for _ in range(6):  # degraded episodes: fatter tail injected
        base = rng.normal(backtest_mean, backtest_std, 80)
        shock = rng.normal(backtest_mean, backtest_std * 3.5, 10)
        episodes.append({
            "returns": np.concatenate([base, shock]),
            "label": "degraded",
        })
    calib = calibrate_breach_multiple(episodes, backtest_var, backtest_cvar, window=60)
    print(f"  best_breach_multiple={calib['best_breach_multiple']:.2f}  "
          f"TPR={calib['best_tpr']:.2f}  FPR={calib['best_fpr']:.2f}")

    print("\n=== sensitivity_analysis: detection rate at default breach_multiple=1.5, mild contamination ===")
    grid = sensitivity_analysis(
        backtest_mean=0.0008, backtest_std=0.01,
        contamination_fractions=[0.05], shock_multiples=[2.0, 4.0],
        breach_multiples=[1.5], n_trials=50,
    )
    for r in grid:
        print(f"  contamination={r['contamination_fraction']:.2f} shock={r['shock_multiple']}x "
              f"breach_multiple={r['breach_multiple']} -> detection_rate={r['detection_rate']:.2f} "
              f"(n_trials={r['n_trials']})")
    print("  NOTE: low detection rates here at mild contamination are the DOCUMENTED, "
          "data-backed finding written up in references/deployment-monitoring.md -- "
          "not a bug, a real sensitivity limit of the default threshold.")
