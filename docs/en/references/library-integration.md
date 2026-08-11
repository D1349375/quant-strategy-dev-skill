# Cross-Validation Against Industry-Standard Libraries (Step 11)

> English version of [`references/library-integration.md`](../../../references/library-integration.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

## Why this step exists

Most quantitative developers working in vectorbt or backtrader produce their final
performance report by piping returns into `quantstats` or `pyfolio` to generate a tearsheet.
Those libraries' formulas have been validated by the community over years, and they are the
shared vocabulary of the field — when you tell someone "Sharpe 2.1", they assume you used
the standard definition.

This skill's reports require a number of custom statistical corrections (DSR, PBO) that no
off-the-shelf library produces in one call, so the core report has to be computed manually.
That also means the risk of a hand-rolled formula error is higher here than it would be
calling a library. The purpose of this step is to check the manual results against the
output of standard tooling.

## Recommended procedure

1. Feed the final candidate strategy's return series (daily or trade-level) into
   `quantstats.reports.metrics()` or a `pyfolio` tearsheet function to obtain standard
   Sharpe, Sortino, Calmar, max drawdown and CAGR figures.
2. Place those numbers side by side with the corresponding hand-computed figures from
   Step 6.
3. If the differences fall within a reasonable rounding or annualization-convention band —
   for example the small gap between annualizing on 252 trading days versus 365 calendar
   days — that is normal, and the report only needs to note the conversion basis.
4. If the gap is material (differences on the order of several percent or more), investigate
   before writing anything down:
   - are both sides computed on the same basis (equity-curve returns versus per-trade
     returns)?
   - are the annualization method and risk-free rate assumptions the same?
   - is there a data alignment or fee calculation error?

   Until this is resolved, do not put both sets of numbers in the report; a report that
   contradicts itself is worse than one that waits.

## Presentation in the report

- The main metrics table uses the hand-computed results, because they have to sit alongside
  DSR, PBO and the other custom corrections and keep one consistent narrative.
- The library-generated tearsheet can be attached in full as an appendix, labelled
  "third-party library cross-validation", as supporting evidence that these numbers are not
  self-certified.

## When this can be skipped

If the user says explicitly that this run is a quick iteration test rather than input to a
capital-deployment decision, this step can be reduced to a single `quantstats` basic metrics
comparison without attaching a full tearsheet. Running it at least once is still
recommended — it is the fastest way to catch a bug in a hand-rolled formula.
