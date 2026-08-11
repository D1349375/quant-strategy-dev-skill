# Out-of-Sample Validation: Comparison Framework

> English version of [`references/oos-methods.md`](../../../references/oos-methods.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

When discussing Step 7 with the user, do not read the text below out as a script. Adapt it
to the actual data length, market, and logic of the strategy at hand. The goal is to help
the user make an informed choice, not to make the choice for them.

## Option 1: a single fixed split (70/30, 80/20, …)

**Strengths.** Simple and cheap to compute. Appropriate when the data is too short to
support multiple folds.

**Weaknesses.** One validation only, small sample, and the result is easily dominated by
whichever market regime the OOS window happens to land in — a large luck component. It
cannot produce WFE or PBO, so it is the weakest option statistically.

**When to use.** Short data, or as a final sealed test *in addition to* walk-forward or
CPCV. Not recommended as the sole validation method.

## Option 2: rolling walk-forward (multiple folds)

**Two window modes.**

- **Anchored** (fixed start, window grows): suits strategies whose logic is stable over
  long horizons.
- **Rolling** (fixed window length, slid forward): suits cases where you are worried market
  structure changes over time.

**Advanced option: regime-aware splitting.** Instead of splitting purely on time, first
label history into regimes by volatility (e.g. ATR quantiles) or market state
(trending/ranging), then ensure every fold's training and test sets span multiple regimes.
This avoids the false robustness of "training happened to be all bull market, testing all
bear market". It validates cross-regime robustness far better than a plain time split, but
requires defining the regime classification first and is more complex to implement.

**Strengths.** Larger sample, supports WFE = total OOS return / total IS return, and maps
closely onto the real practice of periodically recalibrating parameters in live trading.

**Weaknesses.** Computationally heavy, and statistically thin below about 5 folds.

**Minimum fold reminder.** The pooled trade count across all OOS windows needs to reach a
meaningful size — the rule of thumb is around 100 trades. When fold count and data length
cannot support that, the report must state "insufficient statistical power" plainly rather
than paper over it.

## Option 3: CPCV (Combinatorial Purged Cross-Validation)

**Logic.** Split the data into N blocks and enumerate every combination of "k blocks as
test set, the rest as training" — rather than a single time-ordered rolling split. Train
and test on each combination, then aggregate into a PBO (overfitting probability)
distribution instead of a single performance number. Recent academic work regards CPCV as
more rigorous than traditional walk-forward for suppressing overfitting and quantifying the
probability that a parameter set was selected by luck. Traditional walk-forward nonetheless
remains the more widespread industry practice.

**Strengths.** The most rigorous statistical quantification of overfitting available here,
and it outputs PBO directly rather than inferring it indirectly through WFE.

**Weaknesses.** Far more expensive than walk-forward (combination count grows exponentially
in block count), complex to implement, and requires additional purging logic to remove
samples that leak across the train/test boundary through overlapping features. Appropriate
when the data is large enough and the strategy is heading toward a serious capital
allocation decision; walk-forward is sufficient for day-to-day iteration.

## Embargo — required regardless of which method you choose

The moment you cut a train/test boundary, and the strategy's features use rolling windows
(moving averages, ATR, RSI, …), the first test-set observations can "peek" at the tail of
the training set, because the rolling window spans the boundary. You must leave an embargo
buffer on both sides of the cut, at least as long as the longest rolling window in the
strategy, and use the buffered data on neither side. Tutorial articles routinely skip this;
institutional pipelines treat it as basic hygiene. Execute it, and record the buffer length
in the report.

## Suggested framework for advising the user

1. Report the actual data length, how many walk-forward folds that implies, and whether the
   fold count clears the ~100 pooled OOS trade threshold.
2. If the user wants a report at capital-deployment rigour and the data supports it,
   recommend CPCV to obtain PBO.
3. For routine strategy iteration, recommend walk-forward (regime-aware where practical)
   plus embargo — a reasonable balance of speed and rigour.
4. Fall back to a single fixed split only when data is genuinely insufficient, and label the
   weaker evidential weight explicitly in the report.
