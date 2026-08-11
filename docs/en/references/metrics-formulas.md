# Metric Formulas

> English version of [`references/metrics-formulas.md`](../../../references/metrics-formulas.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

## Trade statistics

- **Trade count** — one complete entry and exit counts as one trade.
- **Win rate** = winning trades / total trades
- **Profit factor** = gross profit / |gross loss|. Only meaningful above 1; above 1.5 is
  usually considered workable, above 2 desirable — always read together with trade count to
  judge whether the figure is statistically meaningful.
- **Reward/risk ratio (RR)** = average win / average loss
- **Expectancy** = win rate × average win − (1 − win rate) × average loss, i.e. expected
  return per trade
- **Average holding time** — mean bar count or elapsed time across all trades
- **Max consecutive losses** — the longest run of consecutive losing trades

## Capital and costs

- **Position size as a share of equity** = size of the entry / total equity at that moment
- **Fee share** = total fees paid / gross profit (or / total traded notional — either is
  acceptable as long as the report states which definition is used)
- **Slippage sensitivity test** — rerun with 1.5× and 2× the assumed slippage on top of the
  baseline fee/slippage assumption and check whether the strategy remains profitable. This
  measures fragility to execution cost.
- **Nonlinear market impact cost** — a flat fee percentage is a linear assumption and
  understates the true execution cost of larger orders. Use the square-root model in
  `scripts/market_impact_cost.py` (cost ~ volatility × √participation rate) as a *second*
  estimate presented alongside the linear assumption; they do not replace each other. The
  default `impact_coefficient` is uncalibrated. If the user has historical fill data, prefer
  `calibrate_impact_coefficient_robust()`, which compares three estimates (OLS, robust ratio
  estimator, OLS after outlier removal) — a large spread between them means the coefficient
  itself is unstable and the report should show a range rather than a point estimate. Use
  the plain `calibrate_impact_coefficient()` only when the data is known to be clean.

## Kelly criterion

**Implementation.** Call `kelly_variants()` in `scripts/kelly.py`. Do not recompute by
hand. The formula below is background for interpreting the output.

Full Kelly:

```
f* = W - (1-W)/R
```

where `W` is win rate and `R` is the reward/risk ratio (average win / average loss). `f*`
is the suggested fraction of capital per position.

- **Half Kelly** = f\*/2 and **Quarter Kelly** = f\*/4 are common in practice, reducing
  sensitivity to estimation error and lowering account volatility.
- If `f*` is negative, the backtest statistics say the strategy has no positive expectancy
  edge and no position is advisable.

## Risk-adjusted return

- **CAGR** = (ending equity / starting equity)^(1/years) − 1
- **Sharpe ratio** = (annualized return − risk-free rate) / annualized return standard
  deviation
- **Sortino ratio** = (annualized return − risk-free rate) / annualized *downside*
  deviation. Counting only negative-return volatility maps better onto most users'
  intuition of "risk" than Sharpe does.
- **Calmar ratio** = CAGR / |max drawdown|
- **Max drawdown (MDD)** — the largest peak-to-trough percentage decline in the equity curve
- **Drawdown duration** — elapsed time from a new high, through the drawdown, back to a new
  high
- **Exposure time** = time holding a position / total backtest time, a measure of capital
  efficiency and exposure

## Tail risk

- **VaR (Value at Risk)** — the maximum plausible loss over a given period at a given
  confidence level (e.g. 95%), estimated by historical simulation or parametrically
- **CVaR (Conditional VaR / Expected Shortfall)** — the average loss across scenarios that
  breach the VaR threshold. Reflects tail risk better than VaR alone.

## Robustness

- **WFE (Walk-Forward Efficiency)** = total OOS return / total IS return. Closer to 1 is
  more robust; clearly below 1 (say under 0.5) indicates high overfitting risk.
- **Parameter heatmap** — plot two principal parameters on the axes with return (or Sharpe)
  as the colour scale, and check whether the optimum sits on a stable plateau rather than an
  isolated spike.
- **Equity curve correlation** — pairwise return-series correlation across the top 10
  parameter sets, used to detect near-identical variants of the same strategy.

## Statistical significance

- **MCPT (Monte Carlo Permutation Test)** — randomly reshuffle the realized trade return
  series (or the entry/exit signal timestamps) N times (≥1000 recommended), recompute
  performance each time to build a null distribution, and locate the original strategy's
  performance as a percentile of that distribution — equivalent to a p-value. p < 0.05 is
  the usual significance threshold.
- **Bootstrap confidence interval** — resample the return series with replacement many
  times, recompute Sharpe and CAGR, and take the 2.5% and 97.5% quantiles as a 95%
  confidence interval.

## Capacity and liquidity

- **Position-to-volume ratio** = average order size / the instrument's average volume over
  the same period. There is no universally agreed absolute threshold — it depends on the
  instrument's liquidity — but anything above roughly 1–5% of average daily volume warrants
  attention as a sign that live execution may face widened slippage or partial fills.

## Overfitting corrections

Full concepts and calculation logic for **Deflated Sharpe Ratio** and **PBO** live in
[`overfitting-controls.md`](overfitting-controls.md). Both consume the actual tested
parameter-combination count reported in Step 2. Applying a raw Sharpe without going through
that calculation is not acceptable.

## Cross-asset robustness

- **Cross-asset consistency** — apply the same strategy logic to the related instruments
  chosen in Step 4 and compare whether Calmar, win rate and DSR stay within the same order
  of magnitude. If the original instrument substantially outperforms its peers (e.g. a
  Calmar gap of several times), treat it as an overfitting warning and flag it explicitly.
  Presenting only the original instrument's attractive numbers is not acceptable.

## Portfolio level (Step 10)

- **Inter-strategy return correlation** — Pearson correlation between the new strategy's
  return series and each existing strategy's, computed after aligning to a common frequency.
- **Marginal contribution to risk (MCR)** — conceptually, the change in total portfolio
  volatility from adding the new strategy, rather than the new strategy's standalone
  volatility. Higher correlation and higher standalone volatility both push MCR up, meaning
  weaker diversification benefit. Even a strategy with an attractive standalone Sharpe
  delivers limited marginal benefit if MCR is high, and the report must present that
  judgment rather than the standalone metrics alone.
