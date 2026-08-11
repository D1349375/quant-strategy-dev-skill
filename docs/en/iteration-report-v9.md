# Iteration Report v8 → v9

> English version of [`docs/zh/iteration-report-v9.md`](../zh/iteration-report-v9.md).

**Perspective:** institutional quantitative research / statistical rigour
**Scope:** worked the priority order set out in the skill limitations analysis — issue 2
(high), issue 3 (high), issue 4 (medium) and issue 1 (medium, disclosure version). Issues 5
and 6 were judged low priority by that report and were not touched.

## Industry benchmarking (governance rule 2)

This round confirmed that DSR/PBO/CPCV remain current standard practice as of 2026. Newly
found: the **Bagged CPCV / Adaptive CPCV** variants proposed by Arian, Norouzi & Seco (2024,
*Knowledge-Based Systems*), claimed to suppress overfitting better than standard CPCV —
recorded in the TODO for evaluation, not implemented this round (compute cost and
implementation complexity need assessing first; a legitimate deferral). On funding-rate
modelling, industry consensus is per-8-hour settlement against a historical rate series
rather than a fixed assumption, and v9's `funding_rate_cost.py` follows that design.

## What was done

1. **Issue 2 (Phase 1 implicit snooping).** Step 0 gained a mandatory question asking the
   user for an honest order-of-magnitude estimate of their Phase 1 subjective iterations,
   used as a lower bound on hidden trials in the DSR sensitivity range. Added the frozen
   holdout mechanism: for new strategy development, carve out the final 15–20% of data
   before rule design begins, never touch it, and run it once after the parameters are
   frozen.
2. **Issue 3 (cross-run accumulation).** Added `scripts/session_registry.py`, a local JSON
   ledger recording each run's strategy family, variant, combination count and data period.
   Step 6 became "register first, query cumulative, compute DSR on the cumulative total".
   Ten pytest cases, covering boundary behaviour such as refusing to silently overwrite a
   corrupt file, atomic writes, and reload across sessions.
3. **Issue 4 (funding rate).** Added `scripts/funding_rate_cost.py`, computing funding P&L
   per trade at each settlement point against a historical rate series (Binance convention:
   longs pay when the rate is positive), plus a flat-rate fallback that must be labelled
   uncalibrated. Step 3 gained the mandatory perpetuals sub-question. Thirteen pytest cases,
   covering the boundary settlement convention (not charged at entry, charged at exit),
   positive and negative rate directions, and long versus short.
4. **Issue 1 (IID assumption, disclosure version).** `dsr.py` gained `ljung_box_test()`
   (Ljung-Box autocorrelation test) and `lo_adjusted_annual_sharpe()` (Lo 2002
   autocorrelation-adjusted annualized Sharpe). Step 6 requires the test before computing
   DSR, and a rejection of IID requires the report to flag the optimism risk. Eight pytest
   cases, including directional verification: IID series do not produce false positives,
   AR(1) series are correctly rejected, positive autocorrelation shrinks the annualized
   Sharpe and negative autocorrelation inflates it.

**Tests: 63 → 94, all passing** (the venv needed scipy, pytest and scikit-learn installed).

## Problems recorded honestly during development

- **The new tests caught a real bug on the spot.** The first version of
  `lo_adjusted_annual_sharpe()` checked for a constant series with `std <= 0`, but floating
  point cancellation leaves std as a tiny non-zero value rather than exactly 0 — the same
  class of problem fixed in `deflated_sharpe_ratio()` back in v7, where the first version
  had not reused the `std_floor` guard. Fixed on the spot and recorded in a code comment.
- Existing clustering tests failed in a clean environment because `effective_trials.py`
  depends on scikit-learn and no document had ever stated that dependency. Recorded here:
  **the skill's full dependency set is numpy, scipy, scikit-learn and pytest.**

## Honest residual risks

- **Issue 1 was disclosed, not corrected.** The DSR formula itself has not been re-derived
  under autocorrelation (the risk of error in re-deriving the variance term exceeds the
  value of the fix), so when Ljung-Box rejects IID the user still receives an optimistic DSR
  plus a warning sentence.
- **`session_registry` depends on user discipline.** Inconsistent family names, switching
  machines or deleting files all break the cumulative count, and there is no automatic
  logical-similarity detection. This is an honest compromise with what cannot be fully
  automated, not technical debt.
- **`funding_rate_cost` assumes fixed notional within a trade.** Scaling in and out requires
  manual segmentation; timestamp alignment of historical rate data — the main pitfall noted
  in the literature — is the caller's responsibility, and the script only validates length
  consistency.
- **The frozen holdout cannot be retrofitted** to a strategy whose full history has already
  been reviewed; it can only be disclosed. The Phase 1 snooping count is a self-reported
  order of magnitude and cannot be verified.
- Bagged/Adaptive CPCV not evaluated; issues 5 and 6 not addressed (low priority, see
  TODO.md).

## Suggested next priorities

1. Validate the new v9 mechanisms on a real strategy development case (the BTC short-term
   strategy work starting next is the first).
2. Assess the implementation cost of Bagged CPCV / Adaptive CPCV.
3. Issue 6: `uncertainty_adjusted_kelly()` (can reuse the MCPT bootstrap results; low
   implementation cost).
4. Keep growing the consistency review rule base case by case (issue 5).
