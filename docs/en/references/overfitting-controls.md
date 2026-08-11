# Overfitting Controls (mandatory in Step 6)

> English version of [`references/overfitting-controls.md`](../../../references/overfitting-controls.md).
> The Chinese file is the one the agent loads at runtime; this document exists so the
> methodology can be reviewed without reading Chinese. If the two ever disagree, the
> Chinese file is authoritative.

**How this is implemented.** Trial-count estimation calls `scripts/effective_trials.py`.
DSR calls `deflated_sharpe_ratio()` in `scripts/dsr.py`. PBO calls `compute_pbo()` in
`scripts/pbo_cscv.py`, with the block count chosen by `suggest_n_blocks()`. This document
explains the *concepts and how to read the output* — it is deliberately not a derivation
to re-implement from. The fiddly parts (excess vs. non-excess kurtosis, the CSCV
combinatorics, the eigenvalue calculation behind the effective-trial count) are already
handled in tested code; re-deriving them by hand in conversation only adds risk.

This is the step that separates this pipeline from a typical retail backtest. Retail
tooling (vectorbt, backtrader driven by hand) gives you the ability to compute metrics;
whether the result is *statistically honest* is left entirely to the user. Here it is a
required stage.

## Why a raw Sharpe ratio or return figure cannot be trusted on its own

Once you test many parameter combinations against the same data, the probability of
finding a result that looks significant but is pure noise rises sharply — published work
puts the danger zone at roughly 50+ combinations. This is not a defect in the strategy
logic; it is arithmetic. The more combinations you try, the better your odds of stumbling
onto one that happens to look good historically. A top-10 list ranked by Calmar or Sortino
therefore has to pass the corrections below before it goes into a report.

## Minimum sample-size gate (runs before any statistical correction)

- Any parameter set whose in-sample (IS) trade count is too small to support reliable
  inference is excluded from ranking outright and never enters the candidate list.
- When the pooled out-of-sample (OOS) trade count across all folds falls below a credible
  threshold, the report must say so explicitly — "sample size insufficient, conclusions
  carry limited evidential weight". It cannot be quietly omitted.
- There is no sacred number, but the commonly cited industry rule of thumb is around 100
  pooled OOS trades as a floor. The fewer the trades, the less stable the downstream DSR
  and PBO figures become, and the report has to say that too.

## Deflated Sharpe Ratio (DSR)

**Concept.** The more parameter sets you test, the higher the expected Sharpe of the
*best* one becomes purely by selection. DSR subtracts that inflation and answers: once
corrected for the number of trials, is this Sharpe still significant?

**Inputs.**

- The observed (raw, uncorrected) Sharpe ratio
- Skewness and kurtosis of the return series — the variance of the Sharpe estimator has to
  be corrected for these under non-normal returns
- Sample length (trade count or number of observation periods)
- The number of independent parameter sets tested — see below

**Which trial count to use.** `scripts/effective_trials.py` returns three numbers: the raw
combination count (`n_raw`), the Li-Ji eigenvalue estimate of effective independent trials
(`n_effective_li_ji`), and a hierarchical-clustering estimate (`n_effective_clustering`,
clustering on correlation distance with the cluster count chosen by silhouette score).
The governing principle is **overestimate rather than underestimate**: overestimating
raises the deflated benchmark and makes DSR harder to pass, which errs toward catching
false positives. Underestimating hides overfitting risk. So the report should quote the
`n_raw`-based DSR as the primary number, and present the two effective-count variants as
a range showing how loose the correction could get. Show all of them; do not pick one.

**How the two effective-count estimators differ (verified on synthetic data).** Li-Ji
reliably returns an estimate close to `n_raw` when the parameter sets are near-independent.
The clustering method, because silhouette score is *designed* to find separable structure,
will still pick a "best" cluster count on essentially random data, and can therefore
return a low, unstable estimate when no real grouping exists. But when the parameter sets
genuinely share latent structure — say 40 parameter sets that really orbit two core ideas
— clustering reflects "how many distinct ideas are actually here" better than Li-Ji does.
On a synthetic two-cluster structure, clustering correctly recovered 2 while Li-Ji returned
a higher estimate. The two are complements, not substitutes.

Both are methods from statistical genetics and general statistics that were later borrowed
into financial multiple-testing settings. Neither is the original solution from
López de Prado (2019), whose ONC algorithm is a purpose-built unsupervised clustering
method with materially higher implementation complexity. This skill approximates with the
two methods above and has **not** implemented ONC — see the residual-risk sections of the
iteration reports.

**Calculation logic (conceptual).**

1. Estimate the highest expected Sharpe reachable by luck alone across N random/independent
   trials — this benchmark rises with the trial count.
2. Using the observed Sharpe, sample length, skewness and kurtosis, compute a standardized
   statistic and from it the probability that the observed Sharpe genuinely exceeds the
   luck benchmark.
3. That probability (or the implied corrected Sharpe) is the DSR. Report the raw Sharpe and
   the DSR side by side, clearly labelled, so the reader can see the gap between surface
   performance and post-correction credibility.

**Presentation rule.** The uncorrected Sharpe is a supporting column only, explicitly
labelled "uncorrected, not adjusted for multiple testing". The DSR (or its significance
verdict) is the number the conclusion is built on.

## PBO — Probability of Backtest Overfitting (via CSCV)

**Concept.** PBO directly estimates the probability that the selected best parameter set
will underperform the in-sample median once it meets data it has not seen. It is a more
intuitive overfitting measure than DSR.

**CSCV (Combinatorially Symmetric Cross-Validation) procedure.**

1. Call `suggest_n_blocks()` in `scripts/pbo_cscv.py` to choose how many equal-length
   blocks S to split the return series into, given sample length and a compute ceiling. If
   it returns `too_short=True`, the data cannot support even the minimum block count — the
   PBO result must be flagged as evidentially weak rather than simply reported.
2. Enumerate every way of assigning half the blocks to training and half to testing.
3. In each split, find the best-performing parameter set on the training half and check
   where it ranks on the corresponding test half.
4. PBO is the fraction of splits in which the training-set winner lands below the median
   on the test set.

**How to read it.** There is no universal pass mark, but a clearly elevated value (say
above 50%, meaning the training-set winner is more likely than not to be below average out
of sample) requires an explicit warning in the conclusion — "out-of-sample reliability of
this parameter set is questionable" — no matter how attractive the Calmar or return figures
look. A good-looking metric elsewhere is not a reason to soften this.

## The IID assumption and what happens when it breaks (added in v9; read before computing DSR)

The variance correction behind PSR/DSR comes from Bailey & López de Prado (2014) and
assumes returns are **independent and identically distributed**. CSCV's block partitioning
similarly assumes approximate independence between blocks. Trading-strategy returns — trend
continuation logic especially — carry structural positive serial correlation, because
consecutive trades within one trend are not independent of each other. Positive
autocorrelation **understates** the standard error of the Sharpe ratio, which makes DSR
**systematically optimistic**. That is more dangerous than being conservative-but-useless,
because it lets an insufficiently robust strategy appear to pass a statistical test.

**Requirements.**

1. Run `dsr.ljung_box_test()` before computing DSR. If IID is rejected at the 5% level, the
   report must carry the note "DSR may be optimistic due to serial correlation".
2. Present `dsr.lo_adjusted_annual_sharpe()` (Lo 2002) alongside the naive sqrt(q)
   annualization. Under positive autocorrelation the adjusted figure is lower, and the size
   of the gap is itself a direct readout of how severe the serial correlation is.
3. This is a **disclosure mechanism, not a correction mechanism.** The autocorrelation
   adjustment is deliberately not folded into the DSR formula itself — doing so would mean
   re-deriving the variance term, where the risk of error exceeds the value of the fix. The
   limitation goes in the report as stated.
4. On the PBO side: sufficiently long CSCV blocks partially absorb within-block
   autocorrelation. When choosing the block count, keep block length well above the
   strategy's average holding period, or a single trade may straddle a block boundary.

## The cross-run statistical ledger (added in v9: session registry and implicit snooping)

Counting only the parameter sets tried *within the current run* leaves two systematic holes:

1. **Cross-run accumulation.** Major revisions of the same core logic (a different ATR mode,
   a different sensitivity setting) each run the pipeline separately and each compute their
   own DSR — which turns one multiple-comparison problem into a series of apparently
   independent single comparisons, systematically understating the denominator. The fix is
   the local ledger in `scripts/session_registry.py`: Step 6 registers the current run, then
   queries cumulative trials for the same strategy family, and feeds the cumulative total
   into DSR. Honest limitation: the ledger depends on the user naming families consistently
   and maintaining file continuity across machines and conversations. That is not fully
   automatable, and the report has to say so.
2. **Phase 1 implicit snooping.** Repeatedly eyeballing charts and adjusting rules before
   any Python is written is data snooping, and it leaves no countable record. The fix is the
   mandatory Step 0 question asking the user for an order-of-magnitude estimate, used as a
   lower bound on hidden trials inside the DSR sensitivity range — plus carving out a frozen
   holdout from the very start of new strategy development (see Step 0).

## Relationship to Step 7

If Step 7 selects CPCV as the OOS method, CPCV's own exhaustive combination process already
produces a full PBO distribution, so the two steps merge and nothing needs recomputing. If
Step 7 selects walk-forward or a single fixed split, PBO still has to be computed
independently via the CSCV procedure above as a required Step 6 output — running
walk-forward is not a substitute for PBO.

## Where this lands in the report

DSR, PBO, and the list of parameter sets excluded by the sample-size gate all belong in the
"Robustness and Overfitting Correction" section of the report. None of them is optional.
