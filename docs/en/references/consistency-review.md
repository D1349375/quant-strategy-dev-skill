# Narrative Consistency Review (Step 13, after the report is drafted)

> English version of [`references/consistency-review.md`](../../../references/consistency-review.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

## Why this step exists

The agent writing the report is the same agent that computed the numbers. Even when the
overfitting-correction and OOS-validation sections honestly show a low DSR and a high PBO,
the summary can still end up phrased more optimistically than the numbers support, simply
because "sounding somewhat more positive" is a natural drift. This is a structural bias in
marking your own homework — not an edge case, and not something you fix by telling the
agent to be more careful. It needs an independent checking step.

## Two layers

**Layer 1 (`scripts/consistency_flags.py`, mandatory, deterministic).** Compares the key
numbers computed in this run against the wording of the report's summary and limitations
sections, using explicit rules that catch known contradiction patterns. This layer requires
no language-model judgment, can be covered by pytest, and is reproducible.

**Layer 2 (subagent review; only where a Task tool exists — otherwise the same agent
self-reviews against the same rubric).** Catches the subtler tone mismatches Layer 1 cannot:
cases where no hard rule fires but the summary's overall lean is plainly more optimistic
than the numbers warrant. **The subagent's remit is deliberately narrow**: it recomputes
nothing, passes no judgment on whether the strategy is good, gives no trading advice, and
answers only one question — which sentence in the report contradicts the direction of which
known number.

## Layer 1 red-flag rules (a growing list; this is the first version, not exhaustive)

| Rule ID | Trigger | Why it is a contradiction |
|---|---|---|
| `DSR_LOW_POSITIVE_LANGUAGE` | DSR < 0.10 while the summary/conclusion uses recommending language ("worth deploying", "performs excellently", "robust and reliable") | A low DSR means this Sharpe is most likely noise surfaced by many trials; positive framing is not warranted |
| `PBO_HIGH_NOT_MENTIONED` | PBO > 0.5 but neither the summary nor the limitations section mentions PBO or overfitting risk | A PBO above half means the selected parameters are more likely than not to become a loser on new data — too important for the summary to skip |
| `IS_OOS_GAP_LARGE_NOT_DISCUSSED` | OOS return / IS return < 0.5 (or outright negative) with no discussion of the gap in the limitations section | A large IS/OOS gap is one of the most direct overfitting signals; not discussing it buries the most important warning |
| `KELLY_NEGATIVE_BUT_SIZING_RECOMMENDED` | Full Kelly ≤ 0 but the report still recommends a position size > 0 | Negative Kelly means no statistical positive expectancy, so no position should be recommended |
| `MCPT_NOT_SIGNIFICANT_BUT_CLAIMED_EFFECTIVE` | MCPT p-value > 0.05 while the summary uses phrases such as "the strategy works" or "significantly better than random" | Failing the significance test rules out claiming the strategy is effective |
| `INSUFFICIENT_SAMPLE_CONFIDENT_LANGUAGE` | Pooled OOS trade count below threshold (default 100) but the summary is highly assertive with no small-sample caveat | Small samples require discounted conclusions; the tone should not match that of a well-powered result |
| `WFE_LOW_NOT_DISCUSSED` | Walk-forward used, WFE < 0.5, and the limitations section does not discuss it | A clearly low WFE is an overfitting warning of the same family as the IS/OOS gap and should not be ignored |
| `BUST_NOT_IN_SUMMARY` (v14) | The backtest wiped out the account and the summary does not say so | No other figure means anything after that; the limitations section alone is not enough |
| `RUIN_RISK_NOT_IN_SUMMARY` (v14) | P(ruin) > 10% at the recommended leverage, not mentioned in the summary | Quoting P(goal) without P(ruin) tells half the story |
| `GOAL_LUCK_NOT_DISCLOSED` (v14) | P(goal) is quoted while the edge adds < 5 points, undisclosed | A strategy with no edge would have nearly the same P(goal) |
| `ROBUSTNESS_NOT_PASSED_POSITIVE_LANGUAGE` (v14) | Robustness gate is fail or incomplete but the summary uses positive language | Data bias has not been ruled out, so effectiveness cannot be claimed |

## Honest statement of the current limits of this list

- Keyword matching currently covers Traditional Chinese wording only; English-language
  reports are not yet handled.
- The keyword list is an experience-based collection of "optimistic phrasing we have seen",
  not an exhaustive enumeration. New contradiction patterns should be added to
  `scripts/consistency_flags.py` as they are encountered.
- Layer 1 can only catch contradictions that have an explicit numeric threshold to compare
  against. Subtle optimistic lean — nothing trips a rule, but it simply reads more positive
  than the numbers deserve — still needs Layer 2 or human judgment.

## How to act on findings

Fix the wording directly so the narrative matches the numbers. **There is no need to
enumerate every change in the report.** Only when the issue rises to *directional
misleading* — the draft's conclusion points the opposite way from what the numbers support,
not merely slightly rosy phrasing — should the final report carry a one-line note that this
passage was adjusted after review, so the user knows it happened and can ask for detail.
Tone-level edits are corrected silently.

## Layer 2 subagent task template (only where a Task tool is available)

Use the following task text when invoking the subagent, to keep its remit explicit:

```
Your task is to check whether the narrative tone of a quantitative backtest report is
consistent with the direction of the numbers already computed in that report.

Strict limits:
- Do not recompute any number; treat all numbers as correct
- Do not comment on whether the strategy is good or whether it should be used
- Do not give any trading advice
- Answer only: is there any sentence that reads as more optimistic or more confident than
  the numbers support?

The Layer 1 rule check has already caught the following issues; these are confirmed and
do not need rechecking:
[attach the Layer 1 flag list; if empty, write "Layer 1 found no rule-based contradictions"]

Please additionally check for the subtler tone inconsistencies Layer 1 does not cover --
for example, whether the summary's overall lean is more positive than the risk level the
report itself lays out, even where no single numeric threshold is breached.

Here is the full report text:
[full report]

List every place where you believe tone and numbers diverge: quote the specific sentence,
identify the corresponding number or section, and state the direction of a reasonable fix
(a description of the direction is enough -- you do not need to write the corrected text).
If you find nothing, reply "no tone inconsistency found".
```

The main agent judges the severity of what comes back (directional misleading vs. tone
drift) and applies the handling rules above.
