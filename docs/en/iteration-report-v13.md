# Iteration Report v12 → v13

> English version of [`docs/zh/iteration-report-v13.md`](../zh/iteration-report-v13.md).

**Perspective:** report standardization / comparability
**Trigger:** user feedback — deep reports varied in format and listed too few metrics
(missing profit factor, Sharpe and others). The request was a mandatory standard metrics
table plus a return volatility chart, with the IS/OOS comparison retained.

## What was done

1. **`scripts/report_metrics.py`**
   - `standard_metrics()`: one call produces the complete mandatory metrics table — periods,
     total return, CAGR, annualized volatility, Sharpe (naive), Sortino, max drawdown,
     **longest underwater period**, Calmar, **profit factor**, win rate, average win /
     average loss, **reward/risk ratio**, expectancy, **max consecutive losses**, skewness,
     kurtosis.
   - `standard_charts()`: the standard four-panel figure — equity curve (log), underwater
     drawdown, per-period returns, and **rolling annualized volatility** (the return
     volatility chart the user asked for).
2. SKILL.md Step 12 and sections 4 and 11 of `report-template.md` became **mandatory**:
   missing tables or charts mean the report is incomplete; every metric is listed without
   cherry-picking; **IS and OOS each get a table in the same format, side by side** (an
   existing requirement, retained).
3. Six new pytest cases (hand-checked values for profit factor, reward/risk ratio and
   expectancy; consecutive losses and underwater period; the all-wins boundary producing
   infinite profit factor and NaN Calmar; figure generation). **118 cumulative, all
   passing.**

## Root-cause diagnosis (same type as v10, worth recording)

Section 4 of the template had **always** listed profit factor, expectancy and max
consecutive losses, and section 6 had listed Sharpe and Sortino — yet several consecutive
real reports emitted only a self-selected subset. This is the second confirmation of the
v10 lesson: **being written in the template does not mean it gets executed; mandating
language plus a ready script does.**

After two instances of the same failure mode, the rule is upgraded: any template item
listed without a corresponding script should be treated as a likely skip zone during future
reviews.

## Honest residual risks

- For event-driven strategies with irregular entries, the semantics of `periods_per_year`
  annualization require human judgment and a note in the report; the script does not
  estimate it automatically (recorded in TODO).
- The Sharpe in the standard table is the naive version; DSR and autocorrelation correction
  are still handled separately in Step 6. The table labels it "uncorrected" explicitly to
  avoid confusion.
- Reports already delivered (XS, Donchian, flash-crash and others) have not been
  retroactively updated; the standard applies from new reports onward.

## Next steps

The report following the position-ratio contrarian determination will be the first
application of the v13 standard.
