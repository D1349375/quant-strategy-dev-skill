# Limitations Analysis — Institutional Quantitative Research Perspective

> English version of [`docs/zh/skill-limitations-analysis.md`](../zh/skill-limitations-analysis.md).
>
> **Note:** this review was conducted against the v8 state (63 tests passing). Issues 1–4
> were subsequently addressed in v9; issues 5 and 6 remain open. The document is kept
> unchanged because the *reasoning* it lays out is what drove the v9 roadmap, and because
> deleting a critique after acting on it is precisely the dishonest pattern
> [`iteration-principles.md`](references/iteration-principles.md) forbids. See
> [`iteration-report-v9.md`](iteration-report-v9.md) for what was actually done.

**Under review:** `quant-strategy-dev.skill` (SKILL.md, 8 references, 7 scripts, and the
matching pytest suite).
**Method:** fully unpacked and read all source and documentation, actually executed the
pytest suite (63 passing) to verify the statistical implementations, and checked each item
against the original methodology in the Bailey & López de Prado papers.
**Stance:** this report does not repeat previously confirmed strengths (correct DSR/PBO/CSCV
implementation, disciplined process, honest iteration governance). It focuses only on what
**this pipeline fundamentally cannot solve even when implemented correctly, or what requires
the user to supplement it.**

---

## Overall judgment

This skill solves the **Type I error control problem**: given a set of backtest results,
honestly estimating the probability that they are noise rather than a real edge. It does not
solve, and does not claim to solve, the **alpha discovery problem**: whether an exploitable
inefficiency exists in the market and whether your strategy logic captures it.

An institutional research process has two halves — research hypothesis generation and
hypothesis validation. This skill covers the second completely and the first not at all.
Every limitation below sits inside that framing.

---

## Issue 1: the statistical framework assumes IID, which conflicts with the real character of trading return series

**Description.** The variance correction term in `dsr.py`'s PSR/DSR
(`variance_term = 1 - skew*sr + ((kurtosis-1)/4)*sr²`) comes from Bailey & López de Prado
(2014), whose statistical basis assumes returns are independent and identically distributed.
CSCV's block partitioning in `pbo_cscv.py` similarly assumes approximate independence
between blocks. But strategy return series — particularly trend-continuation logic of the
BOS/MSS family — carry structural serial correlation: consecutive trades within one trend are
not independent, and overlapping positions produce overlapping returns.

**Impact.** Under positive autocorrelation, the standard error of the in-sample Sharpe is
understated, making DSR/PSR systematically optimistic. When block independence is violated,
CSCV's significance judgment is likewise distorted — and the direction is typically to
**understate** true overfitting risk rather than overstate it. That is more dangerous than
being conservative but useless, because it lets an insufficiently robust strategy appear to
pass a statistical test.

**Root cause.** This is a known limitation of the DSR/PBO methodology in the original papers,
not an implementation error here. But SKILL.md and the references never mention the
assumption and never require it to be checked or corrected.

**Recommended fixes.**

1. Add a section to `overfitting-controls.md` on the IID assumption and the consequences of
   violating it, requiring the agent to run a Ljung-Box test or compute Newey-West adjusted
   standard errors before computing DSR, and to flag in the report that "DSR may be
   optimistic due to serial correlation, and real overfitting risk may exceed the figure
   shown" when significant autocorrelation is detected.
2. Medium term: add an `autocorrelation_adjusted_sharpe()` helper to `dsr.py` using
   Newey-West or the Lo (2002) autocorrelation-adjusted Sharpe standard error, presented
   alongside the original DSR as a supplement rather than a replacement.
3. For PBO: CSCV's blocking already partially mitigates autocorrelation (sufficiently long
   blocks absorb within-block correlation), but `suggest_n_blocks()` should incorporate the
   strategy's average holding period as a constraint — block length should be well above
   average holding period, or a single trade may be split across two blocks. This boundary
   case is currently unhandled.

---

## Issue 2: trial counting covers only the formal optimization stage; Phase 1 implicit data snooping is entirely outside the calculation

**Description.** The combination count in Step 2 and the effective independent trial count in
Step 6 both cover only **the grid actually run after entering the Python backtest**. But
SKILL.md explicitly defines Phase 1 (TradingView visual confirmation) as the stage where the
user watches charts, judges subjectively, and iterates on the Pine code with the agent.
Repeatedly inspecting the same historical chart and adjusting rules is data snooping by
nature — and it is the hardest form to quantify while probably being the largest in volume,
because it leaves no countable record of how many variants were tried.

**Impact.** A BOS/MSS rule set that took 20 subjective chart iterations to "look right" will,
even if the Python side runs only 40 formal parameter combinations, have a DSR/PBO
denominator reflecting only those 40 — completely missing how the preceding 20 implicit
trials eroded statistical significance. For methodologies that lean heavily on subjective
chart reading (the SMC/ICT family), this is a structural risk, because the rules themselves
may already be post-hoc rationalization of a particular historical path rather than a
generalizable principle.

**Root cause.** Implicit snooping cannot be counted directly by any automated tool. That is
an inherent methodological limit — but the skill currently asks the user for no compensation
or disclosure whatsoever.

**Recommended fixes.**

1. Add a mandatory question to Step 0: "roughly how many major versions did this logic go
   through in Phase 1, and did you review the same historical window repeatedly?" Precision
   is not required, but an honest order of magnitude is, and that number becomes a lower
   bound on hidden trials feeding the DSR sensitivity range (e.g. "if Phase 1 implicit
   snooping is conservatively estimated at an extra 10–20 independent attempts, DSR falls
   from X% to Y%").
2. A stricter approach: once the strategy logic is frozen, run a final confirmation test on
   a **completely fresh time period or asset that was never used to design the rules** — not
   the Step 4 cross-asset robustness test, but independent validation specifically against
   Phase 1 snooping, on data the user never saw during Phase 1. This requires carving out a
   frozen holdout at the very start of the process, before Phase 1 begins. No such mechanism
   currently exists.

---

## Issue 3: multiple-testing correction does not accumulate across runs — repeatedly feeding one strategy through the pipeline bypasses the entire defence

**Description.** Trial counting in `effective_trials.py`, `dsr.py` and `pbo_cscv.py` is
scoped to the parameter combinations tested **within a single invocation** of the pipeline.
If the user runs several complete Phase 2 passes on different versions of the same BOS/MSS
logic — a changed ATR mode here, a changed ZigZag sensitivity there — each computes its own
independent DSR/PBO, and they never accumulate.

**Impact.** This is the classic statistical failure of decomposing one multiple-comparison
problem into a series of apparently independent single comparisons. The total number of
strategy variants actually tested far exceeds what any single report shows, and because the
runs and reports are batched separately, the overfitting correction's denominator is
systematically understated. The user's current development pattern — three version
iterations of a BOS/MSS indicator — is exactly this scenario: if each version runs the
pipeline once and each produces a report showing a significant DSR, the cumulative real
overfitting risk far exceeds what any single report presents.

**Root cause.** The pipeline was designed stateless, with each invocation independent and no
persistent cross-run record.

**Recommended fixes.**

1. Add `scripts/session_registry.py`, using a simple local JSON/CSV file to record, at each
   Step 5–6 execution, a signature of the strategy logic version tested (a rule hash or short
   description) plus that run's combination count, accumulating across runs.
2. Before computing DSR/PBO in Step 6, read the accumulated record. If the same user has run
   the pipeline several times on highly similar logic (minor ATR parameter changes, say),
   compute DSR on the cumulative trial count rather than the single-run figure, and state in
   the report that "this DSR incorporates a cumulative historical trial count of N rather
   than only this run's M".
3. This requires the user to maintain continuity of that record (manually supplying prior
   records across conversation threads, for instance). The design must disclose that
   dependency honestly rather than pretending cross-run consistency can be fully automated.

---

## Issue 4: the market impact and execution cost model is not calibrated to crypto perpetual futures mechanics

**Description.** The square-root impact model in `market_impact_cost.py` is the industry
standard approximation for equity market impact, but it covers none of the cost structure
specific to crypto perpetuals: periodic funding rate payments affecting holding cost;
liquidity fragmentation across exchanges (depth for the same asset varies enormously between
venues); nonlinear slippage amplification from liquidation cascades in extreme conditions;
and order book depth collapsing during low-liquidity hours on some venues.

**Impact.** For intraday or swing BTC strategies, funding is a persistent cost or income item
that can account for a meaningful share of total return. If Step 3's cost assumption is only
a flat fee percentage plus the square-root impact model, accumulated funding P&L is entirely
absent from backtest performance — and for strategies running both directions with holding
periods spanning multiple settlements, that may be a larger source of backtest-versus-live
divergence than market impact itself.

**Root cause.** The model is a general approximation and was never designed for perpetual
futures microstructure.

**Recommended fixes.**

1. Add a perpetuals-specific sub-question to Step 3: "does the strategy involve perpetual
   futures? If so, is the historical funding rate series incorporated into the backtest
   rather than simulating from spot prices alone?" If the user backtests on spot or futures
   settlement prices but will deploy on perpetuals, the report must flag that gap explicitly.
2. Add `scripts/funding_rate_cost.py`, letting the user supply a historical funding rate
   series (or a simplified annualized assumption) so accumulated funding P&L over the holding
   period is added into net returns and presented alongside fee and slippage cost rather than
   omitted.
3. For cross-exchange liquidity fragmentation and liquidation cascade risk, require explicit
   textual disclosure in the report's limitations section even where it cannot be modelled
   quantitatively — so the user does not assume the impact model already covers execution
   risk completely.

---

## Issue 5: the narrative consistency review (Step 13) has low rule coverage, and Layer 2 has never been validated on a real case

**Description.** `consistency_flags.py` currently has only 7 red-flag rules, and `TODO.md`
already records that it handles Traditional Chinese keywords only, that Layer 2 subagent
review exists only as a task template and has never been run on a real case, and that there
is no mechanism to track cases Layer 2 catches but Layer 1 has no rule for.

**Impact.** Step 13's design intent — preventing the narrative from running ahead of the
numbers — is one of the most valuable mechanisms in this skill, but the current rule base
plainly does not cover every possible narrative-versus-number contradiction. Seven rules
catch known, explicit contradiction types (a high PBO going unmentioned, a negative Kelly
alongside a sizing recommendation). What they cannot catch is **tone-level** optimism bias —
describing a result whose DSR barely clears the line as "robust", or emphasizing positive
figures in the active voice while softening negative ones in the passive. Rhetorical bias of
that kind is outside what rule-based checking can address, and Layer 2 is designed precisely
for it — yet Layer 2 has never been shown to actually work.

**Root cause.** The rule base is induced from cases that have already happened, so it
inherently lags new contradiction patterns. Layer 2 depends on a Task tool environment and
degrades to "the same agent self-reviews" in ordinary claude.ai conversation, and
self-review has a theoretical ceiling on its ability to find its own blind spots.

**Recommended fixes.**

1. Short term: after each Step 13 execution, if the user later finds the report still carried
   narrative optimism (live performance not matching the report's tone), require that
   specific contradiction pattern be added manually to `scripts/consistency_flags.py` with a
   tracking record in `TODO.md`. No such feedback loop currently exists, which means the rule
   base only grows when the skill's developer happens to think of a new case.
2. Medium term: change the Layer 2 task template to require a **structured confidence score**
   rather than free-text review comments — for example a 0–100 optimism-bias risk score with
   justification for each of the conclusion, risk disclosure and summary sections — so the
   user can track review quality quantitatively instead of receiving prose whose reliability
   cannot be assessed.
3. For the self-review path: at minimum require an explicit perspective switch in the prompt
   ("assume you are a senior risk manager who took no part in this analysis and is sceptical
   of this strategy") to reduce confirmation bias from context continuity — while honestly
   labelling in the report that this remains self-review by the same model and is less
   credible than a genuinely independent Layer 2 subagent.

---

## Issue 6: Kelly sizing does not incorporate parameter estimation uncertainty

**Description.** The Full/Half/Quarter Kelly in `kelly.py` computes the optimal bet fraction
for a **known, precise** win rate and payoff ratio. But your win rate and payoff estimates
carry sampling error — uncertainty that DSR already quantifies but which never feeds back
into the Kelly calculation. The current answer (discount to Half or Quarter Kelly) is a
common industry rule of thumb, but the size of the discount is arbitrary and unconnected to
the strategy's actual parameter confidence intervals.

**Impact.** Two strategies with the same 60% DSR but very different confidence interval
widths currently receive identical Kelly sizing recommendations, because the Kelly
calculation never sees the confidence interval. Their betting risk is fundamentally
different — a wider interval means more uncertainty about the true edge, and should
theoretically imply a more conservative position.

**Root cause.** Kelly's original derivation assumes known parameters. That is a mathematical
premise of the formula, not an implementation error — but the current integration (compute
Kelly, compute DSR, never connect the two) leaves the known limitation unbridged.

**Recommended fixes.**

1. Add `uncertainty_adjusted_kelly()` to `kelly.py`, using bootstrap resampling (Step 8's
   MCPT stage already bootstraps, so the same resamples can be reused) to obtain confidence
   intervals on the win rate and payoff ratio, and computing Kelly from the lower bound (the
   more conservative edge estimate) rather than the point estimate.
2. Require the report to present both the point-estimate Kelly and the uncertainty-adjusted
   Kelly, so the user understands that the gap between them is itself another expression of
   statistical confidence — the lower the DSR, the wider that gap should be.

---

## Summary: recommended priority

These six issues are not equally important. If time is to be invested, the suggested order:

| Priority | Issue | Reasoning |
|---|---|---|
| High | Issue 2 (Phase 1 implicit snooping uncounted) | For chart-reading-dependent methodologies like SMC/ICT this is the largest statistical hole in the whole pipeline, and no step touches it at all |
| High | Issue 3 (cross-run multiple testing not accumulated) | Maps directly onto the user's current development pattern of iterating BOS/MSS versions; the risk is already active, not hypothetical |
| Medium | Issue 4 (perpetual funding not modelled) | Possibly the single largest source of backtest-versus-live divergence for BTC strategies, but a self-contained module that can be added independently |
| Medium | Issue 1 (IID assumption undisclosed) | An inherent methodological limit; disclosure plus sensitivity analysis has a far better return than re-deriving the formula |
| Low | Issue 5 (consistency review rule coverage) | The mechanism is already more complete than most comparable pipelines; this is incremental accumulation, not an urgent gap |
| Low | Issue 6 (Kelly without uncertainty) | Conservative rules of thumb like Quarter Kelly already partially mitigate this in practice; refinement rather than a gap |

**Final position.** On the task of validating whether a hypothesis is credible, this skill
has reached a genuinely solid engineering and methodological standard — the code tests
correct, the iteration governance is honest. But institutional research completeness lies not
only in validation; it also lies in **snooping control on the hypothesis generation side**
and in a **statistical ledger accumulating across time**. Those two are the largest
structural gaps, and they happen to be exactly where the user's actual development pattern
(repeated subjective Pine Script iteration, multi-version indicator evolution) is most likely
to fall in. Address issues 2 and 3 first; the rest can be strengthened as resources allow.
