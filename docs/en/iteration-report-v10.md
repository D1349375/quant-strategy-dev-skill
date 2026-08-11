# Iteration Report v9 → v10

> English version of [`docs/zh/iteration-report-v10.md`](../zh/iteration-report-v10.md).

**Perspective:** report readability / completeness of statistical presentation
**Scope:** user-specified — deep backtest reports must include the MCPT visualization. A
small, single-feature iteration.

## What was done

1. Added `scripts/mcpt_plot.py`: permutation distribution histogram with a red marker at the
   observed value and a percentile annotation, returning percentile, p-value and the
   effective permutation count. Non-finite values (inf/NaN) are dropped automatically and
   reported; fewer than 100 permutations raises an error outright (Step 8 already requires
   ≥1000). Five pytest cases (central value gives percentile ≈ 0.5, extreme value lands in
   the tail, dirty data is dropped, insufficient sample raises, non-finite observation
   raises). **99 cumulative tests, all passing.**
2. SKILL.md Step 8 gained mandating language: MCPT cannot be reported as a number alone, the
   figure is required. Section 8 of `report-template.md` now reads "a missing figure means
   this section is incomplete".
3. The dependency list was written into SKILL.md formally for the first time: numpy, scipy,
   scikit-learn, matplotlib (added in v10), pytest. The v9 report had discovered that
   dependencies were never documented; this corrects it.
4. **Retroactive application.** Two existing reports (BTC Donchian, altcoin XS rotation) had
   MCPT figures added using the new script, and the generated numbers matched the original
   validation output exactly (98.45 and 4.9 percentile) — effectively a cross-validation of
   the script against real data.

## A lesson worth recording

The template `report-template.md` had carried "[figure: performance distribution histogram]"
since v3, yet two consecutive real reports omitted it — because the requirement lived only
in the template, not in the body of the SKILL.md step, and because no ready-made script
existed (an agent under time pressure tends to skip anything requiring matplotlib to be
written on the spot).

**For a requirement to actually be executed, it must exist in both places at once: mandating
language in the step body, and a ready implementation available to call.** This lesson is
recorded in TODO.md and applies to any future review of template items that might be
skipped.

## Industry benchmarking (governance rule 2)

This was a small presentation-layer iteration involving no new statistical method.
Presenting a permutation test as a histogram is standard practice in the White (2000)
Reality Check and Masters MCPT literature, so no additional benchmarking was needed. The
methodological state of v9 is retained; the Bagged/Adaptive CPCV assessment remains open.

## Honest residual risks

- `mcpt_plot` draws one statistic at a time; multiple statistics require multiple calls and
  separate files, with no combined subplot version (recorded in TODO).
- For heavily skewed null distributions (many permutations bunched near 0 with a few large
  values), the histogram can visually compress the bulk; there is no automatic log-axis
  switch.
- All v9 residual risks (issue 1 disclosed but not corrected, registry dependent on user
  discipline, survivorship bias pending a data source) remain untouched this round.

## Suggested next priorities

Unchanged from the v9 report: 1) continued validation on real cases (XS rotation paper
trading phase), 2) a survivorship bias data source, 3) Bagged/Adaptive CPCV assessment,
4) `uncertainty_adjusted_kelly()`.
