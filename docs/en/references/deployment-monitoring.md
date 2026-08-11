# Post-Deployment Monitoring (Step 14)

> English version of [`references/deployment-monitoring.md`](../../../references/deployment-monitoring.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

## Why this step exists

However rigorous, a backtest is fundamentally a statistical inference about the past. DSR,
PBO and CPCV reduce overfitting risk but cannot guarantee that market structure will not
change or that the strategy logic will not decay. Versions 1 and 2 of this pipeline ended
at report delivery — validate once, then leave it alone. Institutional processes do not
work that way; they keep tracking whether live or paper performance is diverging from
backtest expectations. This step supplies that missing piece.

## How to use it

This is not an automated trading-monitor system. It is a lightweight loop: the user
accumulates a batch of new live/paper returns and comes back to have the agent run a check.

1. The user supplies a return series from live or paper trading covering a reasonable span
   (at least 20–30 observations; anything shorter is statistically meaningless).
2. Call `cusum_decay_alarm()` in `scripts/deployment_monitoring.py`. Take the baseline mean
   and standard deviation **from the backtest's OOS or walk-forward segment**, never from
   the IS optimization segment — the IS segment was optimized by construction, so using it
   as the baseline makes live performance look permanently in decline.
3. If the alarm fires, it does not prove the strategy is dead, but it does mean current live
   performance is significantly worse than backtest expectation and you should no longer
   assume the backtest conclusions still hold. The recommended action is to re-examine — and
   possibly pause adding capital — rather than continue scaling up as planned.
4. **Also call `tail_risk_drift_flag()` to check tail risk.** CUSUM only detects downward
   drift in the *mean*; it cannot see the case where the mean is still acceptable but the
   loss distribution's tail has fattened. That case is common when a strategy still behaves
   normally in ordinary conditions while its resilience to extreme moves has quietly
   degraded. This function compares rolling VaR/CVaR against the backtest baseline and warns
   past a configured multiple. **It is a ratio-based rule of thumb, not a formal test with a
   significance basis like CUSUM** — when it fires, explain that difference to the user
   rather than presenting both alarms as equally formal. If the user has accumulated at
   least four historical segments labelled both "healthy" and "decayed",
   `calibrate_breach_multiple()` can perform a data-driven threshold calibration (a grid
   search selecting the cut point by Youden's J statistic). Without labelled data, keep the
   default of 1.5 and label it uncalibrated.
5. **The real sensitivity of the default `breach_multiple` of 1.5 has been systematically
   verified using `sensitivity_analysis()`, and it is less sensitive than intuition
   suggests.** Under light contamination (only 5% of points in the rolling window anomalous,
   at 2–4× normal volatility) the default threshold detects only 14%–40% of cases. Detection
   climbs above 70% only when contamination reaches 10–20% or anomaly magnitude reaches 6×.
   **In other words, the default setting is not sensitive to mild, gradual tail-risk
   deterioration; it is suited to catching obvious, sharp deterioration.** Always explain
   this limitation, so the user does not assume the mechanism reliably warns about any
   degree of tail-risk decay. If early detection of mild deterioration matters to the user,
   suggest lowering `breach_multiple` (to around 1.2) while noting that this raises the
   false-alarm rate — see the TPR/FPR trade-off in `calibrate_breach_multiple()`.
6. `rolling_sharpe_comparison()` can additionally plot a rolling Sharpe curve against the
   backtest Sharpe as a visual aid for human judgment. It too carries no formal significance
   verdict and is a reference chart only.

## Choosing k and h

Both CUSUM parameters are expressed in multiples of the backtest return standard deviation:

- Set `k` to about half the smallest decay you want to detect. For example, if the backtest
  OOS mean is 0.08% per period and you consider a fall to half that mean the point where
  something is genuinely wrong, the decay is roughly 0.5 standard deviations, so `k` lands
  near 0.25.
- Smaller `h` detects faster but raises the false-alarm rate. Common industry defaults sit
  between 4 and 5 standard deviations. That is not an absolute standard and should be tuned
  to the user's tolerance for false alarms.
- Confirm both parameters with the user each time rather than applying defaults and calling
  it done.

## What this step cannot do

- It connects to no live data source and will not watch the market for the user; the user
  has to come back and supply data.
- `tail_risk_drift_flag()` adds a distribution-level check, but its `breach_multiple`
  threshold is an unvalidated empirical value, not a statistically calibrated significance
  level. Periodic manual review with the full risk metric set (Sharpe, Sortino, VaR, CVaR)
  is still required — do not rely solely on whether these two automated alarms have fired.
