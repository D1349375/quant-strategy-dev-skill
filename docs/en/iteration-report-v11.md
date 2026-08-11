# Iteration Report v10 → v11

> English version of [`docs/zh/iteration-report-v11.md`](../zh/iteration-report-v11.md).

**Perspective:** multiple-testing governance / research process design
**Trigger:** the user asked why the ledger's accumulation raises the hurdle, and how to
avoid that legitimately — the answer is that established industry and academic practice
already exists, and it was worth institutionalizing into the skill.

## Industry benchmarking (governance rule 2)

This round rests on three mature sources, none of them invented here:

1. **Arnott, Harvey & Markowitz (2019), *A Backtesting Protocol in the Era of Machine
   Learning*** — hypothesis first, pre-registration, economic mechanism before statistics
2. **Harvey–Liu–Zhu** — the lesson of the factor zoo: new findings should clear a
   t-statistic hurdle of ≥ 3.0
3. **Benjamini–Hochberg (1995) FDR control**, brought into financial multiple testing by
   Harvey & Liu

## What was done

1. **Hypothesis pre-registration (the core change).** `session_registry.py` gained
   `register_hypothesis()` / `get_hypothesis()`. Before running a new family's grid, you
   must register: the economic mechanism (who is persistently losing on the other side, and
   why), the prediction, the pre-committed grid size, and the hard-coded pass criteria.
   SKILL.md Step 5 gained a mandatory precondition: **no registered hypothesis, no grid
   run.** A new reference, `hypothesis-first.md`, documents all five mitigation tools
   (pre-registration, reducing degrees of freedom, FDR/HLZ, cross-market replication,
   fresh-data adjudication).
2. **`scripts/multiple_testing.py`.** `benjamini_hochberg()` for FDR control (answering
   "among N claimed discoveries, the false proportion is ≤ q") and `harvey_liu_zhu_hurdle()`
   for the t ≥ 3 screen. Positioned as a **companion to DSR** for cross-family summaries,
   not a replacement.
3. Thirteen new pytest cases (BH order-invariance, correct direction of being less strict
   than Bonferroni, zero discoveries on pure noise; hypothesis registration rejecting an
   empty mechanism, most-recent registration taking precedence). **112 cumulative, all
   passing.**

## Conceptual clarification (for future readers)

The ledger raising the hurdle is not bureaucracy — it is the arithmetic of the expected
maximum over N draws rising with N. The legitimate mitigation is **fewer draws, and draws
with a reason** (hypothesis first), reinforced by **evidence that does not consume the
ledger** (cross-market replication, forward data). It is not to leave attempts unrecorded.

## Honest residual risks

- "Refuse to run the grid" currently depends on the agent following prose rules;
  `register_run()` has no programmatic hard check (backward compatibility for families
  registered before v11 would need handling — judged a legitimate deferral, recorded in
  TODO).
- FDR input uses MCPT p-values or 1 − DSR as a proxy; the two rest on different test
  assumptions, limiting cross-family comparability (recorded in TODO).
- The HLZ hurdle assumes IID, the same root problem recorded in v9, so it can only serve as
  a coarse screen.
- Pre-registration guards against changing the criteria after the fact. It does not guard
  against looking at the data before registering and then writing the hypothesis to match
  (HARKing) — that depends on user discipline, and the documentation says so explicitly.

## Suggested next priorities

1. Backfill an FDR summary table across the five existing families (a real usage case)
2. A soft warning in `register_run()` when no hypothesis exists
3. Otherwise unchanged from the v10 ordering
