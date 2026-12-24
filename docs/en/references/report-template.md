# Deep Backtest Report Template

> English version of [`references/report-template.md`](../../../references/report-template.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

Step 12 fills in this structure. The voice is that of a senior quantitative trader and a
professional market maker: honestly identify risks and limitations rather than showcasing
attractive performance. Every number carries its calculation basis — no bare figures
without context.

```markdown
# [Strategy Name] — Deep Backtest Report

> **Simulated / backtested performance disclosure**: every performance figure in this
> report comes from a simulated backtest over historical data and does not represent an
> actual trading record. Simulation has inherent limitations; past or simulated performance
> does not guarantee future results. Unless otherwise stated, all return and performance
> metrics in this report are [gross (before fees and slippage) / net (after fees and
> slippage) — pick one to match how they were actually computed, and stay consistent
> throughout].

## Summary
- Strategy type, instrument, timeframe, backtest period
- A one-paragraph verdict: is this parameter set worth taking forward (live / paper /
  abandon)? Take a clear position; do not hedge into vagueness.
- If DSR or PBO indicates elevated overfitting risk, the verdict must reflect that. It
  cannot be drowned out by other attractive metrics.
- The robustness gate verdict (v14). Any quoted goal probability must appear in the same
  sentence as the ruin probability.

## 1. Strategy logic summary
Entry and exit rules, stop-loss and take-profit settings, long/short direction — the
confirmed version translated from Pine.

## 2. Parameter optimization and sample screening
### 2.1 Combination count and overfitting risk notice
Total parameter combinations tested, whether that exceeds the safe reference line (~50), and
whether DSR correction was consequently added downstream.

### 2.2 Top 10 parameter sets (ranked by Calmar/Sortino; raw return for reference only)
Table: parameter set / Calmar / Sortino / raw return (reference) / IS trade count / excluded
for insufficient sample?

### 2.3 Parameter heatmap
[Figure] plus commentary: does a stable plateau form around the optimum, or is it an
isolated spike?

### 2.4 Top 10 correlation
Table or heatmap, flagging near-duplicate variants and stating how many sets should
ultimately be retained.

## 3. Overfitting statistical correction
- **Trial counts**: raw combination count `n_raw`, Li-Ji effective independent count
  `n_effective_li_ji`, and clustering-based count `n_effective_clustering`, all three shown
  together, with the note that the clustering method can return a low estimate when
  parameter sets are near-independent (known behaviour, not a theoretical guess).
- **Deflated Sharpe Ratio**: compute a DSR range using at least `n_raw` and one effective
  count, presented alongside the uncorrected Sharpe, with an explanation of what the gap
  means.
- **PBO (via CSCV)**: the block count used (including whether it came from
  `suggest_n_blocks()` and whether the data supports it), the PBO value, and its
  interpretation. If elevated, warn explicitly here.
- If Step 7 used CPCV, this section can cite the PBO distribution CPCV produced, noting the
  source.

## 4. Trade statistics (mandatory standard metrics table from v13; a missing table means the report is incomplete)
**Must call `standard_metrics()` from `scripts/report_metrics.py` to generate the full
table, listing every item without cherry-picking**: periods/trades, total return, CAGR,
annualized volatility, Sharpe (naive, labelled uncorrected), Sortino, max drawdown, longest
underwater period, Calmar, **profit factor**, win rate, average win / average loss,
reward/risk ratio, expectancy, max consecutive losses, skewness, kurtosis, and whether the
account went bust (`bust`; if true, it opens the summary). Add the items the
script does not cover: average holding time, and the fee and funding-rate contribution. Emit
one table each for IS and OOS in the same format, side by side (the IS/OOS comparison is a
standing requirement).

## 5. Capital and costs
- Position size as a share of equity
- Fee share
- Slippage sensitivity results (baseline vs. 1.5× vs. 2×)
- If nonlinear market impact was estimated: square-root model results next to the linear
  assumption, noting that `impact_coefficient` is uncalibrated
- Kelly recommendation: Full / Half / Quarter Kelly values and which to adopt (from
  `scripts/kelly.py`; if negative, reproduce the warning verbatim)

### 5.1 Goal versus ruin (v14; mandatory with leverage or a capital goal; a missing table means the report is incomplete)
- The goal multiple, deadline, floor and acceptable ruin probability the user set beforehand
- The `account_feasibility()` result and the date the contract limits were read
- The full `format_table()` output, zero-edge rows included, and every warning
- The `choose_leverage()` verdict; if no leverage qualifies, say so

## 6. Risk-adjusted return and tail risk
Table: CAGR, Sharpe (uncorrected), DSR, Sortino, Calmar, max drawdown (with duration),
exposure time, VaR, CVaR.

## 7. Out-of-sample validation
- The validation method used (fixed split / walk-forward / CPCV) and why
- Embargo buffer length and its basis
- IS vs. OOS performance comparison table, and whether the pooled OOS trade count clears the
  credibility threshold
- Walk-forward: WFE value and per-fold performance chart; if regime-aware, per-regime
  comparison
- CPCV: the PBO distribution plot

### 7.1 Robustness gate (mandatory from v14; a missing table means the report is incomplete)
Status and figures of the four `robustness_gate()` checks: universe, rebalance offsets,
delay, costs. Give the reason for each waiver and write "not run" for anything missing.

## 8. Statistical significance testing (MCPT)
[Figure: permutation distribution histogram with the observed strategy marked — **mandatory**,
generated by `scripts/mcpt_plot.py`. A report without this figure has not completed this
section.]
- Permutation method used (this pipeline permutes the return series)
- p-value and interpretation
- Bootstrap 95% confidence intervals (Sharpe, CAGR)

## 9. Cross-asset robustness
If Step 4 ran a cross-asset test: Calmar/DSR comparison table across instruments, whether
performance stays within the same order of magnitude, and a warning if the original
instrument clearly dominates. If the user opted out, record the reason.

## 10. Portfolio-level assessment
If the user runs other strategies: correlation with existing strategies and marginal
contribution to risk (MCR). If not, note briefly that this was skipped.

## 11. Visualization (mandatory four-panel chart from v13; missing charts mean the report is incomplete)
**Must call `standard_charts()` from `scripts/report_metrics.py`** for the standard four
panels: equity curve (log), underwater drawdown, per-period returns, and **rolling
annualized volatility**. Additional charts:
- Equity curve with the IS/OOS boundary marked
- Year-by-year return comparison
- (These are referenced in their own sections above; this section can be omitted or serve as
  an overview.)

## 12. Industry-standard library cross-validation
The comparison metrics produced by quantstats/pyfolio, whether they agree with this report's
hand-computed numbers, with the tearsheet attached as an appendix.

## 13. Capacity and liquidity assessment
Position size relative to the instrument's average volume, and an assessment of live
feasibility.

## 14. Post-deployment monitoring recommendation
If the user wants monitoring: the CUSUM baseline (which OOS or walk-forward segment's mean
and standard deviation), the tail-risk monitoring baseline and threshold
(`tail_risk_drift_flag`), how often to come back and check, and the recommended action on an
alarm (re-examine, rather than continuing to scale as planned) — noting that tail-risk
monitoring is a rule of thumb rather than a formal statistical test. If the user opted out,
note it briefly. Before live trading, also state the pilot gate's cost limit and minimum
number of fills (v14).

## 15. Limitations and next steps
Honestly list the risks this backtest did not cover, for example:
- whether the data carries survivorship bias
- live slippage possibly exceeding backtest assumptions
- whether the sample period spans enough market regimes
- if DSR/PBO indicated overfitting concerns, restate them here with a conservative
  recommendation
- recommended next step: a paper-trading observation period, a small live position, or
  abandoning the strategy
```
