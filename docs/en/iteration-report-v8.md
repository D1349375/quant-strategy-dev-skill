# Iteration Report v7 → v8

> English version of [`docs/zh/iteration-report-v8.md`](../zh/iteration-report-v8.md).

**Perspective:** senior quantitative trader / market-maker risk control
**Scope:** added the narrative consistency review (Step 13), addressing the structural
optimism bias that arises because the agent computing the numbers is the same agent writing
the report summary.

## What was done

A two-layer architecture: `scripts/consistency_flags.py` (Layer 1, seven deterministic
red-flag rules, testable) plus a subagent review template (Layer 2,
`references/consistency-review.md`, executed only where a Task tool is available; in
environments without one the same agent self-reviews against the same rubric, rather than
pretending to call a tool that does not exist).

The seven rules cover number-versus-narrative contradictions across six dimensions: DSR,
PBO, IS/OOS gap, Kelly, MCPT, sample size and WFE. Fourteen new pytest cases were added,
including boundary cases such as "a clean report produces no false positives", "a
contradictory report trips every rule", and "the WFE rule only fires when walk-forward was
actually used". All pass (63 cumulative).

The handling policy follows what the user specified: fix issues silently, and leave a brief
note in the report only at the *directional misleading* severity level.

## Honest residual risks

- The rule list has only seven entries and recognizes Traditional Chinese keywords only. It
  is not exhaustive and needs to keep growing.
- Layer 2 subagent review exists only as a task template and has not been tested on a real
  case.
- There is no mechanism to feed "Layer 2 caught it, Layer 1 has no rule for it" cases back
  into new Layer 1 rules. The division of labour between the layers is currently static and
  does not self-improve.

## Next steps

Once real usage accumulates, convert the patterns Layer 2 catches most often into new Layer
1 rules; add English keyword support; find an opportunity to validate Layer 2's real-world
effectiveness on an actual report.
