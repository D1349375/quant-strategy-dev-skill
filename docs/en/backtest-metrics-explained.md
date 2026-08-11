# Reading a Deep Backtest Report — Every Metric Explained

> English version of [`docs/zh/backtest-metrics-explained.md`](../zh/backtest-metrics-explained.md).

This document walks through every figure that appears in the report the
`quant-strategy-dev` skill produces: how it is computed, what it means, and where it is
commonly misread. The goal is that you know *what a number is saying*, not merely whether it
looks good.

---

## 0. The opening simulated/backtested performance disclosure

Every report opens with a statement that these are simulated results over historical data
rather than an actual trading record, and whether the figures are **gross** (before fees and
slippage) or **net** (after).

**Why it matters.** This is the most easily skipped and most fundamental point. People see
"35% annualized" and treat it as achievable — but if that is gross, what you actually keep is
materially lower. Before reading any performance figure, establish whether it is gross or
net.

---

## 1. Parameter optimization and sample screening

### The top 10 are ranked by Calmar/Sortino, not raw return

**Why not rank on return.** High-return parameter sets are often carried by a handful of
extreme wins — high volatility, high risk, and in live trading you are likely to be stopped
out or blown up before that return materializes. Calmar (return / max drawdown) and Sortino
(risk-adjusted using downside volatility only) better reflect whether a parameter set earns
steadily or gambles its way there.

### Parameter heatmap

The whole tested parameter space plotted with performance as colour. **What to look for:** a
good parameter set sits on a **plateau** (its neighbours also perform well), not an isolated
spike (only this one set works and the adjacent parameters collapse). An isolated spike
usually means the set was assembled out of noise rather than working strategy logic.

### Top-10 correlation

Checks how similar the top 10 parameter sets' equity curves are. **What it means:** if all
10 are highly correlated, they are 10 minor variants of one strategy rather than 10 genuinely
different choices. The report will recommend keeping only 1–2 representatives, so you do not
mistake this for 10 independent validations.

---

## 2. Overfitting statistical correction (what most distinguishes this report from an ordinary backtest)

### Trial counts: n_raw / n_effective_li_ji / n_effective_clustering

**Core concept.** The more parameter combinations you test, the higher your odds of hitting
a good-looking result by luck alone. These three numbers answer "how many did you actually
test?":

- **n_raw** — the total combinations you actually ran. The most conservative choice (count
  trials generously, not sparingly).
- **n_effective_li_ji / n_effective_clustering** — if many parameter sets are highly
  correlated (a 20-day and a 21-day moving average are barely different), these two methods
  estimate how many genuinely distinct ideas remain once duplication is removed.

**What to look for.** The report's headline figure uses n_raw (conservative); the other two
provide a range showing how loose the correction could get under a more permissive
definition.

### Deflated Sharpe Ratio (DSR)

**What it is.** The Sharpe ratio with the "more trials inflate the best Sharpe" effect
removed. It runs between 0 and 1 and can be read as how much statistical credibility this
Sharpe carries.

**What to look for.** A low DSR (below 10%, say) means the attractive Sharpe you are looking
at is probably just the best of many tries, not evidence the strategy works. The closer DSR
is to 1, the better the performance survived the trial-count test.

### PBO (Probability of Backtest Overfitting)

**What it is.** A direct estimate of the probability that the best parameter set you selected
will underperform the average of the other candidates once it meets unseen data.

**What to look for.** A PBO clearly above 50% means this set has a better-than-even chance of
being a backtest winner that becomes a loser in a different period — discount it however
attractive the Calmar looks.

---

## 3. Trade statistics

- **Trade count** — with too small a sample (an OOS of only 20–30 trades, say), every
  statistic downstream is unreliable. This is the most basic check.
- **Win rate** — the proportion of winners, but a high win rate does not mean profit. Winning
  a little each time and losing a lot each time can lose money at a 90% win rate.
- **Profit factor** — gross profit / gross loss. Above 1.5 is usually workable, but read it
  alongside trade count (it is unstable when trades are few).
- **Reward/risk ratio** — average win / average loss. Read together with win rate: a low win
  rate with high RR and a high win rate with low RR can both be profitable, and the two must
  be balanced against each other.
- **Expectancy** — average profit per trade, combining win rate and RR into a single number
  that states the expected return per trade directly.
- **Average holding time** — whether the strategy is short or long term, which drives trade
  frequency and hence the fee share below.
- **Max consecutive losses** — not the average but the worst stretch, which determines
  directly whether you can survive that losing run in live trading without cutting.

---

## 4. Capital and costs

- **Position size as a share of equity** — read against the Kelly recommendation below.
- **Fee share** — how much of the profit fees consumed. Too high means the strategy trades
  too often or its per-trade profit is too thin to survive costs.
- **Slippage sensitivity test** — deliberately rerun at 1.5× and 2× the slippage assumption.
  If the strategy stops making money, it is highly sensitive to execution cost and carries
  high live risk.
- **Nonlinear market impact cost** — once position size is large relative to the instrument's
  liquidity, real cost does not scale proportionally; it grows with volatility × √(participation
  rate). This estimate tells you how cost will jump if you later scale the position up.
- **Kelly recommendation (Full/Half/Quarter)** — Kelly computes the theoretically optimal
  fraction of capital to commit, but Full Kelly is extremely volatile and almost nobody uses
  it in practice; Half or Quarter Kelly are the common conservative versions. **If Kelly is
  negative**, this parameter set has no positive statistical expectancy — which is itself
  evidence not to use it.

---

## 5. Risk-adjusted return and tail risk

- **CAGR** — annualized return, the most intuitive "roughly how much per year".
- **Sharpe (uncorrected)** — return / total volatility. A classic metric, but with no
  multiple-testing correction it is a reference only, never a verdict.
- **Sortino** — return / downside volatility, closer to the intuition of risk (nobody minds
  volatility on the way up; only volatility on the way down is risk).
- **Calmar** — return / max drawdown, answering directly whether the return justifies
  enduring that worst decline.
- **Max drawdown (with duration)** — how far the account fell at its worst, and how long it
  took to recover. Duration is often ignored, but "down 30%, recovered in six months" and
  "down 30%, recovered in three years" are entirely different psychological and capital
  pressures.
- **Exposure time** — what proportion of the time capital was actually at risk. A strategy
  with low exposure achieving the same return is more capital efficient.
- **VaR / CVaR** — the largest plausible loss at a given confidence level (VaR), and the
  average loss if that extreme scenario actually occurs (CVaR, which reflects "how bad it
  gets when it gets bad" better than VaR).

---

## 6. Out-of-sample validation

- **Validation method** — single fixed split / rolling walk-forward / CPCV, in increasing
  order of credibility and also of compute cost.
- **Embargo buffer length** — the gap left at the train/test boundary so that rolling windows
  used by technical indicators cannot let test data peek at training data.
- **IS vs OOS comparison** — training-period performance versus unseen-data performance. The
  wider the gap, the more likely this is overfitting.
- **WFE (Walk-Forward Efficiency)** — OOS return / IS return. Closer to 1 is more robust;
  clearly below 1 (under 0.5, say) is an overfitting warning.

---

## 7. Statistical significance testing (MCPT)

**What it is.** Shuffle the order of the trade returns many times (1000, say), recompute
performance each time, and see where the real strategy ranks among all those random results.

**What to look for.** If the shuffled versions frequently perform about as well as the real
strategy, its profit may be luck — happening to catch the right moments — rather than a
genuine logical edge. The smaller the p-value, the more significantly the real strategy beats
random.

**Bootstrap confidence intervals.** Resampling estimates a plausible range for Sharpe and
CAGR instead of a single point. A strategy with "Sharpe 1.2, 95% CI 0.3 to 2.1" and one with
"Sharpe 1.2, CI 1.0 to 1.4" carry completely different credibility.

---

## 8. Cross-asset robustness

The same logic tested on related instruments, checking whether performance holds up. **What
to look for:** if the original instrument stands out and everything else degrades noticeably,
the strategy is probably overfit to that instrument's history rather than capturing a
generally valid market mechanism.

## 9. Portfolio-level assessment

**Appears only when the user already runs other strategies.** The return correlation between
the new strategy and existing ones, and the marginal contribution to total portfolio risk.
**What to look for:** a new strategy looking good on its own does not mean it is worth adding
— if it correlates highly with what you already run, diversification benefit is limited and
the real marginal value may be small.

## 10. Visualization

Equity curve (with the IS/OOS boundary marked), year-by-year return comparison, MCPT
distribution, parameter heatmap. These turn the numbers above into shapes you can read at a
glance — whether the equity curve rises steadily or is carried by a few bursts, whether
annual returns contribute consistently or one exceptional year lifts the average.

## 11. Industry-standard library cross-validation

Recomputing the core metrics with a widely used tool (quantstats/pyfolio) and comparing
against the report's hand-computed figures. **Why it matters:** it confirms the numbers are
not the product of a bug in the calculation itself, with third-party corroboration.

## 12. Capacity and liquidity assessment

Position size relative to the instrument's average volume. **What to look for:** too high a
ratio (no absolute standard, but above 1–5% of average daily volume warrants attention) means
live orders may not fill at the size you expect, or your own order will move the price.

## 13. Post-deployment monitoring recommendation

If the strategy is going to paper or live trading, this explains which baseline (whose mean
and standard deviation) will be used for monitoring, what should trigger an alarm, and how to
respond.

## 14. Limitations and next steps

**This section is where the report's honesty shows.** It lists explicitly what this backtest
did not cover (whether the data carries survivorship bias, whether live slippage may exceed
the assumption) and gives a concrete next step: keep observing in paper trading, try a small
live position, or abandon it. **This section should not be filler. A backtest report with no
limitations and nothing but praise is itself a reason to doubt its credibility.**

---

## How to read this report, in one sentence

**Do not look only at the return figures.** Read section 2 (overfitting correction) and
section 6 (OOS validation) first — those two determine how much of the attractive numbers
above them is real. A low DSR, a high PBO, or a large IS/OOS gap: any one of them means
discounting the report's conclusion, however appealing everything else looks.
