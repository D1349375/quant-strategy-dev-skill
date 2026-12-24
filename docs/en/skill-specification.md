# Skill Specification — the Quant Strategy Development Pipeline

> English rendering of [`SKILL.md`](../../SKILL.md), the instruction set the agent actually
> loads. `SKILL.md` is written in Traditional Chinese and stays that way: the pipeline's
> narrative-consistency layer (`scripts/consistency_flags.py`) matches Traditional Chinese
> report wording, so translating the runtime file would break a working component. This
> document exists so the methodology can be reviewed and adopted without reading Chinese.
> Where the two differ, `SKILL.md` is authoritative.

## When this skill triggers

Any time a user is developing, backtesting or optimizing a quantitative trading strategy —
converting a confirmed TradingView Pine Script strategy into a Python backtest, running
parameter optimization, out-of-sample testing, walk-forward or CPCV validation, overfitting
controls (Deflated Sharpe, PBO), Monte Carlo Permutation Testing, Kelly sizing, cross-asset
robustness checks, portfolio correlation checks, or producing a deep backtest report.

The skill governs the entire Python-side pipeline. It does not assume defaults for data
source, parameter ranges, cost assumptions or validation method — each is confirmed with the
user every time.

## Overall flow

Strategy development runs in two phases.

- **Phase 1 — TradingView Pine Script visual confirmation.** The user watches charts on
  TradingView and judges subjectively whether the entry and exit logic is correct, iterating
  on the Pine code with the agent. **Do not start the Python backtest until the user
  explicitly says the Pine strategy is confirmed.**
- **Phase 1B — agent-generated strategy path (v12; an alternative entry point).** When the
  user does not want to write Pine and instead hands the agent requirements (market,
  frequency, direction, return target, available data), the agent **must follow the evidence
  sourcing rules**:
  1. Candidate mechanisms may come only from **practices with a live track record or from
     academic literature**. Both source types must be actively searched, with citation links
     included in the proposal. Inventing indicator combinations is not permitted.
  2. Academic evidence must be checked for **prediction-horizon match** against the user's
     trading frequency. Order-flow imbalance predicts at second-to-minute scale; carrying it
     into an hourly strategy is a horizon mismatch and must be stated as such.
  3. Proposals start as a candidate comparison (evidence strength, sample size outlook,
     overlap with already-validated strategies). After the user confirms a direction, the
     **hypothesis must be pre-registered per the Step 5 precondition before any backtest is
     permitted to run**.
  4. The user's long-term core requirements (return target, long-only constraint, timeframe)
     must be restated and checked against in every new proposal. Silent drift is not allowed.
- **Phase 2 — Python-side quantitative backtesting.** This is what the skill primarily
  governs, triggered when the user pastes confirmed Pine code and asks for a Python backtest.

The design principle behind the whole pipeline: **no single performance number counts as
evidence that a strategy works until it has passed overfitting correction, a sample-size
check, and cross-asset / cross-parameter robustness testing.** That is the core difference
between institutional quant work and a casual retail backtest in vectorbt or backtrader, and
it is the reason this skill exists — retail tooling gives you the ability to compute
numbers, but it does not force you to make a statistically honest judgment.

**If the user asks to modify or iterate on the skill itself** (rather than use it), read
[`references/iteration-principles.md`](references/iteration-principles.md) first and follow
its mandatory rules: never claim this version is complete, re-benchmark against current
industry practice every time, write any new formula as a script with tests, and list
residual risks concretely.

## Phase 2 standard flow

Execute in order. Do not skip steps, and do not answer the user's questions on their behalf.

### Step 0 — translate the Pine code, and disclose Phase 1 implicit snooping (asked every time)

Convert the pasted Pine code line by line into Python entry/exit logic, and verify with the
user that the translation matches the original: scaling rules, stops and targets, long/short
direction, and signal delay or close-triggered timing.

**Mandatory implicit data-snooping question.** Ask: "roughly how many major versions did
this logic go through during Phase 1, and did you review the same historical window
repeatedly?" Precision is not the point; an honest order of magnitude is. That number is a
*lower bound* on hidden trials and must enter the DSR sensitivity range in Step 6 — for
example, "if Phase 1 implicit snooping is conservatively estimated at an extra 10–20
independent attempts, DSR falls from X% to Y%."

The reasoning: repeatedly adjusting rules by eye against the same chart *is* data snooping.
It is the hardest form to quantify and probably the largest in volume. For methodologies
that lean heavily on subjective chart reading (the SMC/ICT family), this is a structural
risk, and not asking is equivalent to pretending it does not exist.

**Frozen holdout (strongly recommended for new strategy development).** If the pipeline is
involved from the data acquisition stage — the strategy is being built directly in Python
rather than translated from Pine — carve out a frozen holdout from the end of the data
before any rule design begins (at least 15–20%, or enough to span one full regime change).
It is withheld from rule design and parameter selection entirely, and run exactly once after
the final parameters are frozen, as independent evidence against implicit snooping. Where
the user has already reviewed all history on TradingView this cannot be retrofitted, but the
report must disclose that honestly.

### Step 1 — ask about the data source (every time)

1. Which instrument or market?
2. What timeframe?
3. Data source: user-supplied CSV, or agent-fetched via API?
4. What backtest period?

### Step 2 — ask about the optimization search space (every time, and warn about overfitting)

1. Which parameters are being optimized, over what ranges and step sizes?
2. Full grid search, or random / Bayesian optimization?
3. **Compute and report the total combination count.** Published work indicates that once
   more than roughly 50 combinations are tested against the same data, the probability of a
   result that looks significant but is actually overfit rises sharply. Above 50, the user
   must be told about this risk explicitly, with recommendations: narrow the search space,
   reduce the number of free parameters, or apply Deflated Sharpe correction downstream
   (Step 6). Running the grid silently is not acceptable — the warning at this step is
   required.

### Step 3 — ask about capital and cost assumptions (every time)

1. Starting capital?
2. Fee rate, including the slippage assumption?
3. Position sizing rule per entry?
4. **Perpetual futures funding rate (mandatory when the instrument is a crypto perpetual).**
   Will the strategy deploy on perpetuals? If so, has the historical funding rate series
   been incorporated? Funding settles every 8 hours, and for intraday-to-swing strategies
   whose holding periods span several settlements, accumulated funding P&L can exceed market
   impact as a source of backtest-versus-live divergence. With a historical rate series, use
   `funding_pnl_for_trades()` in `scripts/funding_rate_cost.py` to settle per trade into net
   returns. With only an average-rate assumption, use `flat_funding_assumption_pnl()` and
   label the report "average-rate assumption, historical series not used" — funding
   clusters and spikes during trending conditions, which is exactly when a breakout strategy
   profits, so an average assumption systematically understates the cost of the long side.
   That belongs in the report. If the user backtests on spot data but will deploy on
   perpetuals, the report must flag that structural gap explicitly.
5. **Whether to add a nonlinear market impact estimate.** A flat fee percentage is a linear
   model and understates real execution cost for orders that are large relative to the
   instrument's liquidity. If the user's position size is not small relative to average daily
   volume (or the user is unsure), run the square-root impact model in
   `scripts/market_impact_cost.py` as an additional estimate presented alongside the linear
   fee/slippage figures — not as a replacement. `impact_coefficient` defaults to an
   uncalibrated value; where the user has historical fills, calibrate with
   `calibrate_impact_coefficient_robust()` (which adds outlier robustness over the plain OLS
   version) and check whether its three estimates — OLS, robust ratio, and OLS after outlier
   removal — agree. A wide spread means the coefficient itself is unstable and the report
   must show a range rather than a point estimate. Without historical data, keep the default
   and label it clearly as uncalibrated.
6. **Three questions about the capital goal (v14; mandatory whenever leverage is used or the
   user mentions a goal such as doubling within N months).** (a) What multiple, by when?
   (b) At what equity multiple does trading stop? Losing everything is an acceptable answer
   if stated outright. (c) What probability of ruin by the deadline is acceptable? **(c) must
   be answered and recorded before the Step 9B results are shown**, for the same reason pass
   criteria are pre-registered.
7. **Small-account feasibility (v14; same condition).** Read each instrument's minimum
   quantity, quantity step, minimum notional and maintenance margin rate from the exchange
   that day, never from memory, and call `account_feasibility()` in
   `scripts/small_account.py`. `not_tradeable` means change instruments or hold fewer
   positions. `tradeable_only_before_drawdown` means orders will be rejected before the
   floor is reached, so raise the floor. Report costs as a share of equity with
   `fee_drag()`; leverage multiplies them too.

### Step 4 — ask whether cross-asset robustness testing is wanted (every time)

Before optimization begins, ask whether the same logic should be run against one or two
related instruments as a consistency check — a strategy developed on TSMC could also be
tested on UMC or other large caps. Strong performance on a single instrument that vanishes
on a highly correlated one is a strong overfitting signal. The user may decline (the
strategy may be deliberately built around one instrument's event-driven quirks), but the
question must be asked and the user's choice and reasoning recorded in the report.

### Step 5 — run the optimization (rank on risk-adjusted metrics, not raw return)

**Precondition (mandatory from v11): hypothesis pre-registration.** Before running the grid
for any new family or variant batch, `session_registry.register_hypothesis()` must already
hold: the economic mechanism (who is persistently losing money on the other side, and why),
the prediction, the pre-committed grid size, and the hard-coded pass criteria. **A family
with no registered hypothesis does not get its grid run.** This is the enforcement mechanism
that turns "test 100 random ideas and keep the best" into "test a few ideas that have a
reason", and it is the recognized way to reduce the multiple-testing burden (the
Arnott–Harvey–Markowitz 2019 backtesting protocol). See
[`references/hypothesis-first.md`](references/hypothesis-first.md). The report must quote
the registration and compare the result against the prediction.

Run all parameter combinations. **Rank on Calmar or Sortino, not raw return.** Optimizing on
raw return tends to select high-volatility, one-sided-windfall combinations that draw down
severely in live trading — a well-known industry mistake this pipeline does not repeat.
Return stays in the report as a reference column but is never the ranking key.

**Sample-size gate (a requirement, not a suggestion).** Any parameter set whose in-sample
trade count is too small to support reliable inference is marked "insufficient sample,
excluded" and may not enter the top-10 candidate list. The report lists what was excluded
and why.

### Step 6 — overfitting statistical correction (the core of the whole pipeline)

Once the top 10 candidates exist, **a heatmap plus a correlation eyeball is not enough.**
The following corrections are mandatory:

1. **Parameter heatmap** — the return/Calmar distribution across the parameter space,
   checking whether the optimum sits on a stable plateau or an isolated spike.
2. **Top-10 equity curve correlation** — to avoid ten highly correlated variants of one idea.
3. **Cross-run trial accumulation (do this before computing DSR).** Call
   `scripts/session_registry.py`: `register_run()` records this run's strategy family,
   variant description, combination count and data period into the local ledger (confirm the
   ledger path with the user; a fixed location inside the strategy project folder is
   recommended), then `cumulative_trials()` returns the historical total for that family.
   **If the same core logic has been through this pipeline before — different ATR modes,
   different sensitivity settings — DSR's `n_trials` uses the cumulative total, not this
   run's count**, and the report states "this DSR incorporates a cumulative historical trial
   count of N rather than only this run's M". Honest disclosure: the ledger depends on the
   user registering under consistent family names and maintaining file continuity across
   machines and conversations. Where the ledger does not exist or is being used for the
   first time, proceed but note "no historical accumulation available".
4. **IID assumption check (before computing DSR).** The variance correction in DSR/PSR
   assumes independent, identically distributed returns, but trend-continuation strategies
   carry structural positive autocorrelation, which makes DSR systematically optimistic —
   the dangerous direction. Call `ljung_box_test()` in `scripts/dsr.py`. If IID is rejected
   at 5%, the report must state "DSR may be optimistic due to serial correlation". Present
   `lo_adjusted_annual_sharpe()` (Lo 2002) alongside the naive sqrt(q) annualization; the gap
   between them quantifies how severe the serial correlation is. **This is disclosure, not
   correction** — the autocorrelation adjustment is deliberately not folded into the DSR
   formula, and that limitation goes in the report.
5. **Trial count estimation.** Call `estimate_effective_trials()` in
   `scripts/effective_trials.py` for three numbers: the raw combination count (`n_raw`), the
   Li-Ji eigenvalue estimate (`n_effective_li_ji`), and the clustering estimate
   (`n_effective_clustering`, using hierarchical clustering with the cluster count selected
   by silhouette score — conceptually closer to "how many genuinely different ideas are
   these parameter sets"). **All three go in the report.** `n_raw` is the primary,
   conservative input (overcount rather than undercount, so overfitting risk is not
   understated); the other two are secondary, with the note that the clustering method can
   return a low and unstable estimate when parameter sets are near-independent (verified
   behaviour, not a theoretical guess) and is less trustworthy than Li-Ji there — but is
   better than Li-Ji at reflecting the true number of distinct ideas when latent shared
   structure genuinely exists. Do not use only one of the numbers, and never let an
   effective count silently replace the raw count.
6. **Deflated Sharpe Ratio.** Call `deflated_sharpe_ratio()` in `scripts/dsr.py` on the
   selected strategy's return series, computing it separately for `n_raw` (including the
   cross-run accumulation from item 3 and the implicit-snooping estimate from Step 0, as the
   upper edge of the sensitivity range) and for `n_effective_li_ji`. Report the range — "DSR
   between 3% and 12%, depending on how independent trials are defined" — rather than
   pretending a single precise number exists. **Do not re-derive the formula by hand**;
   skew/kurtosis conventions and annualization details are easy to get subtly wrong, and the
   script already handles them with smoke tests. An uncorrected Sharpe is a supporting
   reference only, explicitly labelled as uncorrected.
7. **PBO via CSCV.** Call `suggest_n_blocks()` in `scripts/pbo_cscv.py` first to get a block
   count appropriate to the sample length (if it returns `too_short=True`, the report must
   flag the PBO result as evidentially insufficient), then `compute_pbo()`. Again, do not
   re-derive the CSCV combinatorics by hand. A high PBO — no universal threshold, but
   clearly elevated, say above 50% — means the parameter set is probably fitting noise, and
   the conclusion must warn about it however good the Calmar looks.

Background and interpretation live in
[`references/overfitting-controls.md`](references/overfitting-controls.md). Implementation
always goes through the scripts. **This step cannot be skipped or reduced to a qualitative
remark** — it is the heart of the pipeline's statistical rigour.

### Step 7 — ask which out-of-sample method to use (every time, with tailored trade-offs, including embargo)

Explain the strengths and weaknesses of three methods *for this particular strategy* and let
the user choose:

1. **A single fixed split**
2. **Rolling walk-forward** (anchored or rolling, optionally regime-aware: segmenting by
   volatility or market state rather than purely by time)
3. **CPCV (Combinatorial Purged Cross-Validation)** — recent academic work regards it as
   superior for suppressing overfitting risk, at the highest implementation and compute
   cost. Suited to large data sets and strategies heading toward serious capital allocation.

**Whichever is chosen, any train/test boundary requires an embargo buffer** at least as long
as the strategy's longest rolling-window feature, to prevent look-ahead leakage across the
boundary from feature computation. This is routinely overlooked; here it is executed and the
buffer length recorded in the report.

The full comparison framework, including regime-aware splitting and CPCV, is in
[`references/oos-methods.md`](references/oos-methods.md).

For walk-forward, compute **WFE = total OOS return / total IS return**. For CPCV, compute
and report the full PBO distribution.

### Step 7B — robustness gate (mandatory from v14)

DSR and PBO correct only for how many parameter sets were tried; they cannot see biased
input data. Once the rules are frozen and before Step 8, produce these series with **the same
rules, 1x leverage, net returns** and pass them to `robustness_gate()` in
`scripts/robustness_gate.py`:

1. `universe` — a complete point-in-time universe including delisted instruments (survivors
   alone are reported as `missing`)
2. `offsets` — every possible rebalance start, not a selection. **Picking the best start is
   another round of parameter testing** and must be entered in the session registry
3. `delays` — immediate execution and one bar later
4. `costs` — 1x and 2x

A check that was not run counts as not passed. Waive a check that truly does not apply
through `not_applicable`, with a reason. **On `fail`, stop: leverage in Step 9B is not a
remedy.** On `incomplete`, name the missing checks in the summary. The default thresholds
are uncalibrated heuristics; change them only in the Step 5 pre-registration. See
[`references/survival-gates.md`](references/survival-gates.md).

### Step 8 — Monte Carlo Permutation Test

Run MCPT on the final candidate parameter set, stating the permutation method explicitly
(recommended: permute the order of the trade return series, preserving the distribution of
individual trade P&L while shuffling the time ordering, which tests whether performance
depends on specific timing rather than on the P&L distribution alone). Repeat ≥1000 times
and compute the original strategy's percentile within the resulting distribution — equivalent
to a p-value. Pair this with bootstrap resampling for 95% confidence intervals on Sharpe and
CAGR.

**The MCPT figure is mandatory from v10 — a number alone is not acceptable.** Call
`mcpt_plot()` in `scripts/mcpt_plot.py` to save the permutation histogram with the observed
value marked as a PNG and embed it in section 8 of the report. Reporting only a percentile
hides exactly what the reader needs: whether the observation sits in the bulk, the shoulder
or the far tail of the null distribution.

### Step 9 — Kelly criterion and position sizing

Call `kelly_variants()` in `scripts/kelly.py` for Full, Half and Quarter Kelly. Do not
recompute by hand. If Full Kelly is negative, the script returns an explicit warning that
must be reproduced verbatim in the report — not omitted, not softened.

### Step 9B — goal versus ruin (v14; mandatory with leverage or a capital goal)

DSR, PBO and MCPT are blind to leverage: multiply every return by 10 and DSR is identical.
Whether the edge is real and whether the account survives long enough to reach the goal are
separate questions. This step answers the second.

1. Call `goal_race_table()` in `scripts/goal_ruin_sim.py` with **out-of-sample** 1x net
   returns and the goal, floor and deadline from Step 3. The floor may not be below
   `min_tradeable_multiple` from `account_feasibility()`
2. **Supply `mae` (worst intra-period move) whenever possible.** Without it intra-period
   liquidation is invisible and ruin is understated. Put every returned warning in the report
3. Choose leverage with `choose_leverage()`, using the `max_ruin_prob` the user gave
   beforehand. It decides on the half-edge case; do not substitute the backtested edge
4. If the verdict is `ruin_budget_exceeded` or `goal_driven_by_luck`, the conclusion is that
   no leverage suits these conditions. Do not loosen the limits until something passes
5. The report must contain the full `format_table()` output, zero-edge rows included.
   **P(goal) is never quoted without P(ruin)**

P(ruin) is a lower bound, since the bootstrap cannot produce a crash worse than the sample's.
Say so in the limitations section.

### Step 10 — portfolio-level correlation check (every time)

Ask whether the user already runs other strategies live or on paper. If so:

1. Obtain the existing strategies' historical return series
2. Compute the return correlation between the new strategy and each existing one
3. Estimate the new strategy's marginal contribution to portfolio risk, rather than looking
   only at its standalone Sharpe

A highly correlated new strategy offers limited diversification benefit however good it
looks alone, and the report must say so. If the user has no other strategies, note the skip
briefly — but still ask.

### Step 11 — cross-validate against industry-standard libraries

In addition to the hand-computed metrics, generate a standardized tearsheet for the same
return series with `quantstats` (or `pyfolio`) and compare the two sets of numbers. Material
disagreement — beyond rounding-level differences — must be investigated in the hand-rolled
formula or the data handling before the report ships. A report cannot go out with the two
sides contradicting each other. The library tearsheet can be attached as an appendix as
third-party corroboration. See
[`references/library-integration.md`](references/library-integration.md).

### Step 12 — produce the deep backtest report

**Standard metrics and charts (mandatory from v13).** Every deep report must call
`scripts/report_metrics.py`: `standard_metrics()` produces the complete metrics table
(profit factor, Sharpe, Sortino, Calmar, max drawdown and underwater period, win rate,
reward/risk ratio, expectancy, consecutive losses, skewness and kurtosis — every item
listed, none cherry-picked, with IS and OOS in the same format side by side), and
`standard_charts()` produces the standard four-panel chart (log equity, underwater drawdown,
per-period returns, rolling annualized volatility). The reason this is mandatory: through
v10–v12 successive reports each picked their own metrics and formats, because the template
listed items without mandating them or providing an implementation.

Follow the structure in [`references/report-template.md`](references/report-template.md).
The voice is a senior quantitative trader and professional market maker: the point is to
surface risk and limitations, not to showcase performance. Formulas are in
[`references/metrics-formulas.md`](references/metrics-formulas.md). Save the report as
`.md` with charts as `.png` referenced by relative path.

**The report must open with a simulated/backtested performance disclosure**: stating clearly
that these are model or backtest results rather than an actual trading record, that past or
simulated performance does not guarantee future results, and whether each figure is gross
(before fees and slippage) or net. Do not give a single number and leave the reader
guessing. This follows long-standing US industry convention on simulated performance
disclosure (traceable to the SEC's Clover Capital no-action letter). Even for purely
internal use, the habit prevents backtest numbers from later being mistaken for live ones.

### Step 13 — narrative consistency review (mandatory, after the draft)

Before the draft reaches the user, review it once to counter the structural bias of the
same agent both computing the numbers and writing the summary:

1. **Layer 1 (mandatory, deterministic)** — call `check_consistency()` in
   `scripts/consistency_flags.py` with the key figures (DSR, PBO, IS/OOS returns, Kelly,
   MCPT p-value, OOS trade count, WFE, the Step 7B verdict, p_goal/p_ruin/edge_lift of the
   chosen Step 9B row, and `bust` from `standard_metrics()`) and the summary and limitations text, to get a list
   of rule-based contradictions.
2. **Layer 2 (only where a Task tool exists)** — hand Layer 1's output plus the full report
   to a fresh-context subagent using the task template in
   [`references/consistency-review.md`](references/consistency-review.md), to catch tone
   mismatches no hard rule caught. **In environments without a Task tool (ordinary
   claude.ai conversation, for instance), the same agent self-reviews against the same
   rubric. Do not skip this step, and do not pretend to have called a tool that does not
   exist.**
3. **Handling** — fix the wording directly so narrative matches numbers, without enumerating
   the changes. Only when the issue is *directional misleading* (the conclusion points
   opposite to what the numbers support) does the final report carry a brief note that this
   passage was revised after review. Tone drift is corrected silently.

The red-flag rule list is explicitly not exhaustive; new contradiction patterns should be
added back into `scripts/consistency_flags.py`.

### Step 14 — ask about post-deployment monitoring (once, after the report)

A finished report is not the end of the process. However rigorous, a backtest is a
statistical inference about the past; real performance in paper or live trading is the final
test. Ask the user:

1. Is this strategy going into paper trading or a small live position next?
2. If so, should monitoring setup instructions be included now?

If the user wants monitoring, provide the usage of `scripts/deployment_monitoring.py`:

- `cusum_decay_alarm()` for CUSUM detection of mean-level drift in subsequently accumulated
  live or paper returns, with the baseline mean and standard deviation taken from the
  backtest's OOS or walk-forward segment — never the IS optimization segment
- `tail_risk_drift_flag()` as an additional check on tail risk. CUSUM detects only downward
  drift in the mean and cannot see a case where the mean is acceptable but the loss tail has
  fattened — a gap explicitly recorded in v3 and filled in v4. It is a ratio-based rule of
  thumb rather than a formal statistical test, and that difference must be explained to the
  user. The `breach_multiple` default of 1.5 is unvalidated; where the user has accumulated
  at least four historical segments labelled both healthy and decayed,
  `calibrate_breach_multiple()` can calibrate it from data. Otherwise keep the default and
  label it uncalibrated.

**Live pilot gate (v14; required after paper trading and before adding capital).** Demo
accounts do not reproduce real slippage. Trade the smallest tradeable size live, convert each
fill with `fill_cost_bps()` in `scripts/live_pilot_gate.py`, and let `pilot_cost_gate()`
return `scale_up`, `keep_measuring`, `insufficient_sample` or `stop`. Fix the acceptable cost
beforehand. Only `scale_up` permits more capital. Edge decay is still CUSUM's job, so check
both.

This is not an automated trading system. It is a lightweight loop the user returns to
whenever they have accumulated a new batch of live data. See
[`references/deployment-monitoring.md`](references/deployment-monitoring.md).

If the user is not yet trading this strategy (still comparing candidates, say), note the
skip briefly — but still ask, and remind them to come back before going live.

## Scripts

Always call these; never re-derive the formulas in conversation.

| Script | Purpose |
|---|---|
| `dsr.py` | Deflated / Probabilistic Sharpe Ratio; from v9 also `ljung_box_test()` (IID test) and `lo_adjusted_annual_sharpe()` (Lo 2002 autocorrelation-adjusted annualization) |
| `session_registry.py` | Cross-run trial ledger: `register_run()`, `cumulative_trials()`; from v11 `register_hypothesis()` / `get_hypothesis()` for Step 5 pre-registration |
| `funding_rate_cost.py` | Perpetual funding cost: `funding_pnl_for_trades()` per-trade settlement against a historical series, `flat_funding_assumption_pnl()` as a labelled fallback |
| `effective_trials.py` | Effective independent trial count via Li-Ji eigenvalue and hierarchical clustering |
| `pbo_cscv.py` | PBO via CSCV, with `suggest_n_blocks()` sizing the split to the sample |
| `kelly.py` | Full / Half / Quarter Kelly |
| `market_impact_cost.py` | Square-root market impact, capacity check, and `calibrate_impact_coefficient()` / `calibrate_impact_coefficient_robust()` |
| `deployment_monitoring.py` | CUSUM mean-level detection, `tail_risk_drift_flag()`, `calibrate_breach_multiple()`, `sensitivity_analysis()` |
| `consistency_flags.py` | Step 13 Layer 1 narrative consistency rules |
| `mcpt_plot.py` | Step 8 permutation distribution histogram (mandatory in reports from v10) |
| `report_metrics.py` | v13 mandatory `standard_metrics()` table and `standard_charts()` four-panel figure |
| `multiple_testing.py` | v11 cross-family corrections: `benjamini_hochberg()` FDR control and `harvey_liu_zhu_hurdle()` t ≥ 3 screen; presented alongside DSR, not replacing it |
| `small_account.py` | v14 small-account feasibility: `account_feasibility()`, `liquidation_distance()`, `fee_drag()` |
| `robustness_gate.py` | v14 Step 7B gate: universe, rebalance offsets, delay, costs |
| `goal_ruin_sim.py` | v14 Step 9B simulation: `goal_race_table()`, `choose_leverage()`, `format_table()` |
| `live_pilot_gate.py` | v14 Step 14 live cost gate |

Every script carries an `if __name__ == "__main__"` smoke test. When in doubt about a
result, run the file directly before applying it to real strategy data.

## Tests

Full Python dependencies: numpy, scipy, scikit-learn (for the clustering in
`effective_trials.py`), matplotlib (for `mcpt_plot.py`), and pytest. `tests/` holds a pytest
unit test for every script. After changing anything under `scripts/`, run
`python -m pytest tests/ -v` and confirm everything passes — do not rely on manual smoke
tests alone. This rule comes from a real dead-code bug found in v6; see the iteration
governance principles.
