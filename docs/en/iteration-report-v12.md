# Iteration Report v11 → v12

> English version of [`docs/zh/iteration-report-v12.md`](../zh/iteration-report-v12.md).

**Perspective:** research process design
**Trigger:** a user requirement — when the user does not write Pine themselves and instead
has the agent generate the strategy, the agent must follow evidence rules requiring
reference to practices with a live track record and to academic literature.

## What was done

SKILL.md gained **Phase 1B — the agent-generated strategy path**, with four rules:

1. Candidate mechanisms may come only from practices with a documented live track record or
   from academic literature. Both source types must be searched and cited. Inventing
   indicator combinations is not permitted.
2. **Prediction-horizon matching check.** The academic evidence's prediction timescale must
   be checked against the user's trading frequency. Order-flow imbalance (OFI) predicts at
   second-to-minute scale; carrying it into an hourly strategy is a horizon mismatch and
   must be stated explicitly. This rule came directly from a lesson learned during the OI/CVD
   research in this same round.
3. Produce a candidate comparison first (evidence strength, sample size outlook, overlap
   with existing strategies). After the user confirms a direction, the v11 Step 5
   precondition applies: hypothesis pre-registration must be complete before a backtest is
   permitted.
4. The user's long-term core requirements (return target, long-only constraint, timeframe)
   must be restated and checked in every proposal. Silent drift is not allowed.

## Scope note

Pure process rules with no new calculation logic. Under governance rule 3 this requires no
new script or tests (the 112 existing tests remain passing).

## Honest residual risks

- Proposal quality has no verifiable structured standard yet (a minimum citation count, an
  evidence-grading format); it relies on prose rules and user discipline. Recorded in TODO,
  to be settled once real cases accumulate.
- "Include citations" does not guarantee citation quality — live performance claimed on a
  blog cannot be verified. The agent should label evidence tiers (academic journal >
  industry research > practitioner blog > forum).

## Next steps

The v11 report's ordering is unchanged. Added: the first real Phase 1B case (the
OI-confirmed momentum hypothesis) is underway, and its outcome will feed back into the rule
design.
