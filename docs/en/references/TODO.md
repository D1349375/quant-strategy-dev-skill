# Skill Iteration Backlog

> English version of [`references/TODO.md`](../../../references/TODO.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

This is the development backlog for the skill itself, not a reference for users running
backtests. **Any agent about to iterate on this skill reads this list first to decide
scope, then comes back afterwards to update the statuses.** Do not leave entries stale. The
governance rules that produce this list live in
[`iteration-principles.md`](iteration-principles.md).

## Status key

- `[ ]` open
- `[x]` done (version noted)
- `[~]` partial — progress made but not fully resolved (with explanation)

---

## From the v5 report

- `[x]` Robust calibration of the market impact coefficient, including outlier handling —
  done in v5. v7 added a high-contamination (15%–30%) stress test confirming the robust
  method holds up across that range.
- `[x]` Data-driven calibration of the tail-risk threshold — done in v5
  (`calibrate_breach_multiple()`).
- `[~]` Re-search and benchmark against contemporary institutional backtest disclosure
  formats — v5 found only the Clover Capital disclosure convention and folded it into the
  report template. **v7 did not spend additional search effort** (judged lower priority than
  the boundary-value bugs caught that round). Still outstanding.
- `[x]` Clustering-based effective independent trial estimation — done in v5; v7 fixed a
  genuine bug (wrong direction on identical trials, see the v7 section below).
- `[~]` Evaluate whether implementing López de Prado's original ONC clustering algorithm is
  worth the investment — evaluation completed in v7 (rationale in the v7 iteration report).
  **Decision: not implementing for now**, reason recorded. This is settled, not pending.
- `[x]` Build a formal pytest unit test suite — done in v6 (40 tests), extended to 49 in v7,
  where the new boundary-value tests directly caught 2 real bugs.

## From the v6 report

- `[~]` Systematic sensitivity analysis for `tail_risk_drift_flag()` — **done in v7**: ran
  the full contamination_fraction × shock_multiple × breach_multiple grid via
  `sensitivity_analysis()`, producing concrete numbers (the default threshold detects only
  14%–40% under light contamination). This was previously conjecture and is now
  data-supported; `deployment-monitoring.md` has been updated.
- `[x]` Add boundary-value tests for `effective_trials.py` and `pbo_cscv.py` — done in v7;
  caught 2 real bugs (below).
- `[x]` Make the packaging process exclude temp files automatically — done in v7, using
  `pytest.ini` to redirect the cache at source rather than relying on manual cleanup or
  editing the read-only shared packaging script.
- `[x]` Extreme stress test for robust market impact calibration — done in v7; stable up to
  30% contamination.
- `[~]` Validate `calibrate_breach_multiple()` against more realistic data — **still open,
  judged a legitimate deferral**: this requires user-supplied labelled historical segments,
  and no such data is currently available. See rule 6 of `iteration-principles.md`.

---

## From v7 (newly discovered that round)

- `[x]` PSR denominator check bug in `dsr.py` (`NaN <= 0` is always False, so the check
  never fired) — fixed on the spot in v7.
- `[x]` `clustering_effective_tests()` in `effective_trials.py` returned the wrong direction
  on identical or near-identical trials (40 instead of near 1) — fixed on the spot in v7.
- `[x]` Constant return series in `dsr.py` contaminated the Sharpe and DSR calculation
  through floating-point imprecision (std not exactly zero was not intercepted) — fixed on
  the spot in v7.
- `[~]` `pbo_cscv.py` returns PBO = 1.0 under a perfect tie — **judged a documented known
  boundary behaviour, not a fix for this round**: real continuous return data essentially
  never produces a perfect tie and the engineering cost/benefit is poor. Recorded explicitly
  as a regression test rather than hidden.
- `[~]` For N < 4, Li-Ji and the clustering method in `effective_trials.py` can disagree in
  direction (e.g. a perfectly anticorrelated N = 2 pair) — **documented known boundary
  behaviour**, same reasoning, recorded as a regression test.

---

## From v9 (worked in the priority order of the six issues in the limitations analysis)

- `[x]` Issue 2: Phase 1 implicit data-snooping disclosure — done in v9: mandatory Step 0
  question (order-of-magnitude estimate of subjective iterations, folded into the DSR
  sensitivity range) plus the frozen holdout mechanism.
- `[x]` Issue 3: cross-run trial accumulation — done in v9: `scripts/session_registry.py`
  (local JSON ledger, `register_run()` / `cumulative_trials()`); Step 6 now registers first
  and computes DSR on the cumulative count. 10 pytest cases.
- `[x]` Issue 4: perpetual futures funding cost — done in v9: `scripts/funding_rate_cost.py`
  (per-trade settlement against historical rates plus a flat-rate fallback); a new mandatory
  sub-question in Step 3. 13 pytest cases.
- `[x]` Issue 1 (disclosure version): the IID assumption — done in v9:
  `dsr.ljung_box_test()` and `dsr.lo_adjusted_annual_sharpe()` (Lo 2002); Step 6 gained an
  IID check before DSR; new section in `overfitting-controls.md`. 8 pytest cases. **Note
  this is disclosure, not correction** — an autocorrelation-corrected DSR formula is not
  implemented.
- `[ ]` Issue 5: consistency review rule coverage (judged low priority in the limitations
  report; remains at v8 state).
- `[ ]` Issue 6: Kelly does not incorporate parameter estimation uncertainty —
  `uncertainty_adjusted_kelly()` (Kelly computed on the bootstrap CI lower bound) not yet
  implemented; judged low priority.
- `[ ]` Evaluate whether Bagged CPCV / Adaptive CPCV (Arian, Norouzi & Seco 2024,
  *Knowledge-Based Systems*) is worth adding to Step 7 — a new variant found during the v9
  literature comparison; implementation cost not yet assessed.
- `[ ]` `session_registry.py` keys on a user-declared family name with no automatic logical
  similarity detection; the correctness of cumulative counts depends entirely on the user's
  registration discipline.
- `[ ]` `funding_rate_cost.py` assumes notional is fixed within a single trade; scaling in
  and out requires segmented calls, and there is no automatic segmentation helper.
  Cross-exchange liquidity fragmentation and liquidation cascade risk remain text-only
  disclosures.

## From v14 (survival gates for leverage and small accounts)

- `[x]` Goal-versus-ruin simulation — done in v14: `scripts/goal_ruin_sim.py` (Step 9B)
- `[x]` Order limits, liquidation distance and fee drag for small accounts — done in v14:
  `scripts/small_account.py` (Step 3)
- `[x]` Survivorship bias, rebalance offsets, delay and costs as a mandatory gate — done in
  v14: `scripts/robustness_gate.py` (Step 7B)
- `[x]` Live pilot cost gate — done in v14: `scripts/live_pilot_gate.py` (Step 14)
- `[x]` `standard_metrics()` kept compounding after a bust and left opening losses out of the
  drawdown; the README's DSR example lacked a required argument — fixed on the spot in v14
- `[ ]` The ruin simulation never produces anything worse than the sample. It needs synthetic
  crash scenarios, whose size and frequency must first have a basis
- `[ ]` Block length uses the n^(1/3) rule of thumb; Politis-White automatic selection (2004,
  corrected 2009) is not implemented
- `[ ]` The 7B and 9B thresholds (70%, one half, 5 points) are uncalibrated; that needs several
  strategies with live outcomes
- `[ ]` With several open positions, liquidation is approximated as one position, and the user
  must first combine `mae` to portfolio level
- `[ ]` 7B depends on the agent following the process; `goal_race_table()` does not check that
  7B passed (the same weakness as the Step 5 refusal)

## From v13 (user request: standardized report data)

- `[x]` Mandatory standard metrics table and standard four-panel chart — done in v13:
  `scripts/report_metrics.py` (`standard_metrics()` covering profit factor, Sharpe, Sortino,
  Calmar, drawdown and underwater period, win rate, reward/risk, expectancy, consecutive
  losses, skewness and kurtosis; `standard_charts()` covering equity, underwater, per-period
  returns, rolling volatility). Step 12 and template sections 4 and 11 are now mandatory,
  with missing tables or charts treated as an incomplete report; the IS/OOS side-by-side
  requirement is retained. 6 pytest cases. Same root cause as v10: the template listed the
  items but had no mandating language and no ready implementation.
- `[ ]` `standard_metrics()` annualizes via `periods_per_year`; for event-driven strategies
  with irregular entries, the report must state how the annualization was estimated. No
  automatic estimation is provided.

## From v12 (user request: evidence-source rules for agent-generated strategies)

- `[x]` The Phase 1B "agent generates the strategy" path — done in v12: SKILL.md gained the
  entry point and four rules (dual live/academic sourcing with citations, prediction-horizon
  matching check, candidate comparison before hypothesis pre-registration, and no silent
  drift away from the user's core requirements). Process text only, no new calculation
  logic, hence no new script or tests.
- `[ ]` Phase 1B has no verifiable "proposal quality" standard yet (a minimum citation
  count, an evidence-grading format); it currently relies on prose rules. Revisit after
  several real uses.

## From v11 (triggered by a user question: legitimate ways to relieve the multiple-testing burden)

- `[x]` Hypothesis pre-registration — done in v11:
  `session_registry.register_hypothesis()` / `get_hypothesis()` (mechanism, prediction, grid
  commitment, pass criteria); SKILL.md Step 5 gained the mandatory precondition "no
  registered hypothesis, no grid run"; new reference `hypothesis-first.md`. 5 pytest cases.
- `[x]` FDR control plus the HLZ hurdle — done in v11: `scripts/multiple_testing.py`
  (Benjamini-Hochberg plus Harvey-Liu-Zhu t ≥ 3), 8 pytest cases. Positioned alongside DSR
  for cross-family summaries.
- `[ ]` "Step 5 refuses to run" currently depends on the agent following prose rules, with
  no programmatic enforcement (`register_run` does not check whether a hypothesis exists).
  Consider a warning or hard check in `register_run`, handling backward compatibility for
  families registered before v11.
- `[ ]` Feeding FDR with "MCPT p or 1 − DSR" is a crude proxy; the two rest on different
  test assumptions. Ideally every family would produce comparable p-values from the same
  test.

## From v10 (user request: make the MCPT plot mandatory)

- `[x]` Permutation distribution histogram mandatory in the report — done in v10:
  `scripts/mcpt_plot.py` (5 pytest cases); SKILL.md Step 8 made mandatory, and section 8 of
  the report template now treats a missing figure as incomplete. Origin: the template
  already listed this figure, but with no mandating language and no reusable implementation
  two consecutive reports skipped it. The lesson — a requirement only becomes real when the
  step text mandates it *and* a ready-made script exists; putting it in the template alone
  is not enough.
- `[ ]` `mcpt_plot` currently draws a histogram for a single statistic. Running MCPT on
  several statistics in one report (Calmar and Sharpe, say) requires multiple calls and
  separate files; there is no combined subplot version.

## From v8 (narrative consistency review)

- `[x]` Two-layer narrative consistency review (Layer 1 deterministic rules plus Layer 2
  subagent) — done in v8: `scripts/consistency_flags.py` (7 red-flag rules) plus
  `references/consistency-review.md` (with the subagent task template) plus the new Step 13
  in SKILL.md.
- `[ ]` The Layer 1 red-flag list has only 7 rules and handles Traditional Chinese keywords
  only. New contradiction patterns should keep accumulating, and English report support
  needs assessing.
- `[ ]` Layer 2 subagent review currently exists only as a task template and has not been
  validated on a real case. The "same agent self-reviews" path for environments without a
  Task tool is likewise untested.
- `[ ]` There is no mechanism tracking cases that Layer 2 catches but Layer 1 has no rule
  for. Ideally such cases would periodically become new Layer 1 rules so the division of
  labour keeps improving; that feedback loop is not yet designed.
