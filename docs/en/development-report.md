# Development Report

> English version of [`docs/zh/development-report.md`](../zh/development-report.md).
>
> **Note:** this report was written at v7 and describes the state of the project at that
> point (49 tests, 6 scripts). The skill has since reached v13 with 118 tests and 12 scripts.
> The narrative of *how the methodology developed* is what makes this document worth keeping;
> for current status see the [README](../../README.md) and the later
> [iteration reports](iteration-report-v13.md).

**Document type:** a full development history — motivation, methodology, and the reasoning
and concrete findings of each iteration — for anyone maintaining or evaluating this skill.

---

## 1. Motivation

The starting point was a specific irritation: every new quantitative strategy meant
re-explaining the whole pipeline to the agent — where to pull data, how to optimize
parameters, which statistical checks the backtest needed. That repetition is wasteful, and
"write the process down as a skill" is the standard remedy for this class of repeated
context setup.

What made this case unusual is that the process the user described was not a simple
checklist but a complete quantitative research pipeline:

1. Confirm the Pine Script strategy visually on TradingView first
2. Hand the confirmed logic to Python for parameter optimization and backtesting
3. Every parameter set goes through OOS, MCPT and Kelly
4. Produce a deep report written from the perspective of a senior quantitative trader and a
   professional market maker

That starting point determined that the skill could not be a step-copying script. It had to
carry real statistical methodology — which is the direction every subsequent iteration
deepened.

## 2. Development method

v1 used the standard `skill-creator` flow: interview to clarify requirements (data sources,
optimization approach, output format), write the main SKILL.md flow, split supporting
material into `references`, package into a `.skill` file. That stage solved the problem of
structuring what the user described.

The turning point that gave the skill depth was the user's next request: analyze this skill
strictly from a professional quantitative trader's perspective and compare it against
existing quant skills. That shifted the mode from one-off construction to continuous
iterative review, and every subsequent version repeats the same loop: **criticize from a
professional perspective → find the industry basis → fix it → verify → honestly record what
remains unsolved.**

## 3. Technical evolution across seven iterations

### v1: the basic pipeline skeleton

A nine-step Phase 2 flow (Pine translation → data source confirmation → parameter
optimization → OOS → MCPT → Kelly → report) plus three reference documents (OOS method
comparison, metric formulas, report template). It worked, but its statistical rigour rested
on the user's verbal specification and had never met an outside perspective.

### v2: first professional review, adding overfitting correction

The first strict review identified eight gaps against institutional practice. The two most
important: **ranking on raw return rather than a risk-adjusted metric** (which tends to
select overfit combinations), and **no multiple-comparison correction at all** (the more
parameter sets you test the more likely you are to hit a false signal, and v1 had no
mechanism reflecting that). v2 added the Deflated Sharpe Ratio, PBO via CSCV, a minimum
sample-size gate, the embargo buffer, cross-asset robustness checks, portfolio-level
correlation checks, and cross-validation against quantstats/pyfolio.

This version still had no code — the overfitting formulas lived in documents and the agent
re-derived them by hand in each conversation. That design turned out to be a problem
(see v3).

### v3: from "formulas described in documents" to "call verified code"

The reasoning was direct: having the agent hand-roll complex statistical formulas (DSR's
skew/kurtosis conventions, CSCV's combinatorics) on the spot each time carries far more
error risk than calling tested code. v3 added the `scripts/` directory, implementing DSR,
PBO, Kelly, the market impact model and post-deployment CUSUM monitoring as Python
functions, **each with a smoke test that was actually run** rather than described.

This version also produced a valuable lesson: the first CUSUM smoke test failed to trigger
an alarm on default parameters — because the tolerance parameter `k` had not been set
relative to the decay magnitude one wants to detect. That finding fed straight back into the
documentation, requiring the parameters to be confirmed with the user each time rather than
applied blindly.

### v4: the governance turn — writing "never claim perfection" into a mandatory rule

The user required continuous benchmarking against current industry practice with no
pretence of completeness. This version added `references/iteration-principles.md`, a
governance document binding on any future agent modifying the skill. Core rules: never claim
a version is finished, re-search industry practice every time (not merely compare against
your own last version), every new formula needs a smoke test, and residual risks must be
concrete rather than hand-waved.

Technically, v4 delivered three things: effective independent trial estimation (the Li-Ji
eigenvalue method, resolving whether DSR should use the raw or corrected trial count);
extension of post-deployment monitoring to the distribution level (CUSUM catches mean drift
but not tail-risk deterioration, hence `tail_risk_drift_flag()`); and a nonlinear market
impact model (the square-root law, replacing a linear assumption that understated the cost
of large orders).

### v5: searching industry convention, plus robustness and calibration work

This version searched for hedge fund tearsheet disclosure formats. It found no new
statistical methodology, but it did find the **Clover Capital no-action letter** — the
long-standing US basis for simulated/backtested performance disclosure (distinguishing model
results from actual trading results, labelling gross versus net) — which went straight into
the report template as a mandatory disclosure statement.

Technically it added three pieces: robust calibration of the market impact coefficient
(resisting extreme contamination in historical fill data), a data-driven calibration method
for the tail-risk threshold, and clustering-based effective trial estimation (closer in
spirit to López de Prado's paper than the Li-Ji eigenvalue method, using hierarchical
clustering to ask how many genuinely distinct ideas a set of parameter combinations
represents).

This was also the first time **a bug in the code itself was caught incidentally during
development**: the function definition header of `rolling_sharpe_comparison()` in
`deployment_monitoring.py` had been lost in an edit, turning it into dead code that would
never execute — and because no smoke test ever called it, this survived several versions
undetected. That incident set v6's direction.

### v6: from manual smoke tests to a formal pytest suite

The dead code bug showed a structural weakness in relying on `if __name__ == "__main__"`
verification: it can only validate code that gets called, and cannot catch a function that
has quietly vanished. v6 added the `tests/` directory, rewriting the six scripts' behaviour
as formal pytest assertions. The first run caught two problems: one was a test design
depending on random luck (the tail-risk detection test, fixed by deterministic injection);
the other was **a real calculation logic bug that had existed since v3 and survived three
versions** — `dsr.py` performed its denominator validity check *after* `np.sqrt()`, so a
negative input produced `NaN`, and `NaN <= 0` is always `False` in Python, meaning the check
had never once fired.

### v7: deliberately designing boundary cases to hunt bugs, rather than waiting for accidents

v6 caught its bug by accident; v7 judged that this should become a deliberate process —
designing test cases against each script's mathematical domain boundaries (a perfectly
singular correlation matrix, a perfectly flat return series, perfect ties, extreme
contamination ratios). That approach immediately caught two more real bugs: the clustering
method in `effective_trials.py` pointing the wrong way on identical trials (returning 40
where it should return near 1), and `dsr.py` misreading a perfectly flat return series
because floating-point cancellation left the standard deviation as a tiny non-zero value,
blowing the Sharpe up to 4.6e15 and turning DSR into NaN.

This version also replaced conjecture about `tail_risk_drift_flag()`'s sensitivity with real
data from a systematic grid test: the default threshold detects only 14%–40% under light
contamination, confirming that v6's incidental discovery was not bad luck. It also completed
a governance task — assessing whether to implement López de Prado's original ONC clustering
algorithm, judging the return worse than spending the same time on boundary-value testing
(which produced three real bug fixes), deciding to defer, and recording both the reasoning
and the trigger for reassessment in the TODO rather than shelving it vaguely.

## 4. The methodology running through every version

Looking back, several principles hold across the whole process rather than belonging to any
one version.

**Review critically first, then fix.** No version began with "what should I add?" — every one
began with "compared to industry standard, what is missing here?" The eight gaps in v2 and
the benchmarking searches in v4, v5 and v7 all follow that pattern.

**Once a statistical formula becomes code, it needs tests — and the tests have to be capable
of catching real errors.** Moving formulas from documents into code in v3 was step one;
upgrading from manual smoke tests to formal assertions in v6 was step two; deliberately
designing boundary cases in v7 was step three. Each step happened because the previous
verification method was shown to have a blind spot.

**Fix bugs on the spot; do not save them as material for the next iteration.** v6 and v7
demonstrated this concretely — the PSR NaN check, the clustering direction error, the
constant-series floating point contamination were all fixed the moment they were found, and
the iteration reports say "fixed, here is how it was verified", not "deferred". Genuinely
legitimate deferrals (a calibration function that cannot be validated without real user fill
data) state their specific reason rather than being waved through.

**Residual risks must be honest and specific** — where the current approach falls short, why
it was not addressed this round, and what comes next. "Could be optimized in future" is not
acceptable. This principle now lives in `references/iteration-principles.md` and binds anyone
who modifies the skill in future, rather than being a verbal promise inside one conversation.

## 5. Technical status (as of v7)

**Structure.** `SKILL.md` (13 steps) plus 7 `references/` documents plus 6 `scripts/` with
matching `tests/` — 49 pytest cases, all passing.

**Usability.** Fit for real strategy backtesting work. The core statistical gates (DSR, PBO,
Kelly, market impact cost, deployment monitoring) are executable, test-verified code rather
than prose descriptions.

**Known limitations** (listed honestly rather than hidden):

- Clustering-based effective trial estimation is a general approximation, not López de
  Prado's original ONC algorithm (assessed, deferred).
- Data-driven features such as `calibrate_breach_multiple()` and market impact coefficient
  calibration need real user-supplied history to be useful, and have so far only been
  validated on synthetic data.
- Tail-risk monitoring (`tail_risk_drift_flag`) has a low detection rate under light
  contamination (14%–40%). This is a data-supported known limitation, not a guess.
- Test coverage spans the core paths and some boundaries; it is not exhaustive. v7 showed
  that actively hunting boundaries keeps finding new bugs, which implies untested boundaries
  probably still hold problems.
- The pipeline has not yet been run end to end on real market data with a real strategy.
  (An attempt to fetch real SPY history to validate the full flow was made in conversation
  but could not complete within this environment's network access.)

## 6. Next steps

`references/TODO.md` is the living backlog, accumulating the "next steps" and completion
status from every iteration report. Any future iteration should read it before setting
scope. Currently near the top: validating the data-driven calibration features against real
strategy data, deeper benchmarking of contemporary institutional backtest report formats, and
continued boundary-value testing of functions not yet reviewed.
