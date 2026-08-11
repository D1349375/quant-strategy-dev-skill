# Iteration Report v6 → v7

> English version of [`docs/zh/iteration-report-v7.md`](../zh/iteration-report-v7.md).

**Perspective:** senior quantitative trader / market-maker risk control
**Scope:** worked through `references/TODO.md`, handling what was technically achievable
this round — root-cause fix for packaging temp files, boundary-value tests for
`effective_trials.py` / `pbo_cscv.py` / `dsr.py`, systematic sensitivity analysis of
`tail_risk_drift_flag()`, high-contamination stress testing of the market impact
calibration, and an assessment of whether to implement the ONC algorithm. Items legitimately
deferred (real-data validation of `calibrate_breach_multiple()`, deep benchmarking of
professional report formats) are explained with specific reasons in section 6, not waved
away.

---

## 1. The packaging temp-file problem: a root-cause fix this time, not another cleanup

v6 solved this by running `rm -rf .pytest_cache` manually. v7 adds a `pytest.ini` pointing
the cache directory outside the skill folder, so `.pytest_cache` never appears there in the
first place. `__pycache__` was already excluded by the shared packaging script's
`EXCLUDE_DIRS`; that was verified this round and needs no further handling. The packaging
flow was rerun without manual cleanup and confirmed clean.

## 2. Boundary-value testing: two real production bugs caught this time, not dead code

Continuing v6's approach of deliberately designing boundary cases to hunt for bugs, this
round targeted the mathematical domain boundaries of three scripts, feeding extreme inputs
in one at a time.

### 2.1 `dsr.py`: the PSR denominator validity check was logically wrong (present since v3, undetected through v6)

The original code computed `denominator = np.sqrt(variance_term)` and then checked
`denominator <= 0`. But when `variance_term` is negative, `np.sqrt(negative)` returns `NaN`,
and `NaN <= 0` is always `False` in Python — so the check never fired, and the NaN
propagated straight into the final DSR. **Fix:** move the check before the square root and
test `variance_term <= 0` directly. This was the first genuine logic bug found this round,
pinned by `test_psr_raises_on_invalid_kurtosis_sign_convention`.

### 2.2 `dsr.py`: floating-point contamination on constant or near-constant return series

Testing a perfectly flat return series (`np.full(200, 0.001)`) revealed that although the
standard deviation should be exactly zero, catastrophic cancellation during mean subtraction
produces a tiny non-zero value around `2e-19`. That passed the original `std > 0` check,
which blew the Sharpe up to roughly 4.6e15, turned skewness and kurtosis into NaN, and made
the final DSR NaN — instead of raising a clear error as designed. **Fix:** replace the naive
`std > 0` check with a floating-point tolerance relative to the magnitude of the mean
(`std_floor`), raising `ValueError` with a clear message below the threshold. Pinned by
`test_dsr_raises_on_constant_returns_series` and
`test_dsr_never_returns_nan_on_normal_input`.

### 2.3 `effective_trials.py`: the clustering method pointed the wrong way on identical trials

Testing 40 identical return series (`avg_pairwise_corr=1.0`) revealed that Li-Ji correctly
returned about 1.0 — reasonable, since identical trials are essentially one independent idea
— but **the clustering method returned 40.0**, the exact opposite. The cause: the distance
matrix degenerates to all zeros in this scenario, so `linkage`/`fcluster` finds no valid
multi-cluster split and triggers the fallback that was designed for the "genuinely
independent, no structure found" case (return raw N). But the actual cause here is "so
completely duplicated they cannot be separated", the opposite failure mode — and both were
sharing one fallback path. **Fix:** before entering the cluster search loop, check whether
the mean distance is already near zero (meaning trials are nearly identical or perfectly
anticorrelated), and if so return a low effective count (1.0) rather than falling into the
independence fallback. Pinned by
`test_clustering_near_identical_trials_gives_low_not_high_effective_count`.

### Boundary cases found but deliberately not fixed (recorded honestly, not hidden)

- **`pbo_cscv.py` returns PBO = 1.0 under a perfect tie.** Deterministic tie handling in
  `argmax` combined with a strict `<` comparison ranks the "winner" last in every split.
  This is understandable extreme boundary behaviour, but rewriting the ranking logic is not
  worth it — real continuous return data essentially never produces point-for-point ties,
  and the engineering cost/benefit is poor. Recorded explicitly by
  `test_compute_pbo_perfect_ties_documented_edge_case`, so that anyone who does hit it finds
  documentation rather than an unknown trap.
- **`effective_trials.py` can have Li-Ji and clustering disagree in direction for N < 4**
  (a perfectly anticorrelated pair gives 1.0 from Li-Ji, while clustering short-circuits on
  N < 4 and returns the raw N = 2). Same reasoning: real optimization runs rarely test only
  2–3 parameter sets, so the impact is narrow. Recorded by
  `test_clustering_with_fewer_than_4_trials_falls_back_to_raw_n_documented_limitation`.

## 3. Systematic sensitivity analysis of `tail_risk_drift_flag()`: replacing conjecture with data

Added `sensitivity_analysis()`, running the full grid of contamination fraction (3%/5%/10%/
20%) × anomaly magnitude (2×/4×/6× normal volatility) × `breach_multiple` (1.2/1.5/2.0),
with 50 random seeds per cell to measure detection rate. **The result is less sensitive than
expected**: at the default `breach_multiple=1.5`, light contamination (5% of the window,
2–4× anomaly magnitude) yields detection rates of only 14%–40%. Detection climbs above 70%
only at 10–20% contamination or 6×-plus anomaly magnitude.

This confirms that v6's incidental discovery — a single random test failing to trigger the
alarm — was not bad luck but a real systematic sensitivity limit of the default setting. The
finding and its specific numbers are now in `references/deployment-monitoring.md`, and
`test_sensitivity_analysis_confirms_default_is_insensitive_to_mild_contamination` nails the
conclusion down as an assertion that will fail if this quietly changes later.

## 4. High-contamination stress test of the market impact calibration

v5 and v6 only tested the mild scenario of 5 contaminated points in 200. This round pushed
to 15% and 30% contamination with anomaly magnitudes raised to 0.02–0.05. The robust method
(`robust_median_ratio_coefficient`) stayed close to the true value across every scenario
(1.400–1.411), while plain OLS drifted badly from 1.28 to 1.86. Recorded as
`test_robust_calibration_stays_close_to_truth_under_heavy_contamination`.

## 5. López de Prado's original ONC algorithm: assessed, deferred

The TODO required an assessment of whether to invest in this. The reasoning:

- ONC (Optimal Number of Clusters) is his purpose-built algorithm for this problem: initial
  clustering by silhouette score, then recursive re-clustering of low-quality clusters — a
  more complex iterative process than the general hierarchical clustering used here.
- The current Li-Ji plus general hierarchical clustering combination already handles three
  representative scenarios reasonably in synthetic testing: (a) near-independent trials give
  an estimate close to N, (b) a clear latent factor structure recovers the true cluster
  count, and (c) fully duplicated trials give a correctly low estimate (just fixed in v7).
- Implementing ONC fully would require handling his paper's cluster quality function and
  recursive termination conditions. The marginal improvement from that time investment,
  against the alternative of spending it on boundary-value testing (which actually caught 3
  real bugs), favoured the latter.

**Decision: not implementing for now, but not shelved indefinitely.** If user feedback shows
the clustering method performing poorly in real strategy parameter optimization — as opposed
to this round's synthetic data — that is the trigger to reassess ONC. That criterion is
recorded in TODO.md.

## 6. Legitimately deferred items (with specific reasons)

- **Real-data validation of `calibrate_breach_multiple()`.** The function's design
  presupposes user-supplied labelled historical segments. No user has yet run this skill on
  real strategy data, so no such data exists. This is not reluctance, it is impossibility —
  and it matches the "requires user-supplied data" condition in rule 6 of
  `iteration-principles.md`.
- **Deep benchmarking of professional institutional backtest report formats.** v5 searched
  once. This round judged it lower priority than the boundary-value testing under way (which
  produced verifiable bug fixes, whereas the search's return was uncertain), so it was not
  repeated. It stays in the TODO for a round with more slack.

---

## 7. Test suite status

`python3 -m pytest tests/ -v`: **49 test cases, all passing** (v6 had 40; the 9 new ones are
3 regression tests for the bugs, 2 tests documenting boundary behaviour, 3 sensitivity
analysis verifications and 1 high-contamination stress test). All six scripts' `__main__`
smoke tests were rerun and confirmed working.

---

## 8. Suggested next steps (for a v8)

1. If the user runs real strategy data, collect "healthy" and "decayed" labelled segments and
   validate `calibrate_breach_multiple()` on them.
2. Complete the deep benchmarking of contemporary institutional backtest report formats (v5
   only did a shallow search).
3. Keep applying boundary-value testing to functions not yet reviewed individually —
   `kelly.py` and `market_impact_cost.py` currently have relatively fewer boundary tests than
   the other modules.
4. If accumulated user feedback shows the clustering method underperforming in real
   scenarios, reassess investing in the ONC algorithm.
