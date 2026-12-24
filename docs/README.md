# Documentation

Every document exists in both languages. The **English version under `en/` is the one to
read**; `zh/` holds the Traditional Chinese originals, which remain authoritative where the
two disagree (the skill is operated in Chinese, so the Chinese text is what the agent and
its users actually work from).

## The skill itself

| Document | What it covers |
|---|---|
| [Skill specification](en/skill-specification.md) | English rendering of `SKILL.md` — the full 14-step pipeline, the two development phases, and the script inventory |

## Runtime references

These are the documents the agent loads while running the pipeline. The Chinese files under
`../references/` are what it actually reads; these are their English counterparts.

| Document | What it covers |
|---|---|
| [Overfitting controls](en/references/overfitting-controls.md) | DSR, PBO/CSCV, effective trial counts, the IID assumption, the cross-run ledger |
| [OOS methods](en/references/oos-methods.md) | Fixed split vs. walk-forward vs. CPCV, regime-aware splitting, embargo |
| [Metric formulas](en/references/metrics-formulas.md) | Every metric the report computes |
| [Hypothesis-first protocol](en/references/hypothesis-first.md) | Pre-registration, FDR/HLZ, replication, fresh-data adjudication |
| [Report template](en/references/report-template.md) | The full 15-section deep backtest report structure |
| [Consistency review](en/references/consistency-review.md) | The two-layer narrative consistency check and its eleven red-flag rules |
| [Deployment monitoring](en/references/deployment-monitoring.md) | CUSUM decay alarms, tail-risk drift, and their measured sensitivity limits |
| [Library integration](en/references/library-integration.md) | Cross-validating against quantstats/pyfolio |
| [Survival gates](en/references/survival-gates.md) | Robustness, goal-versus-ruin and live-pilot gates: how to read them and what they miss |
| [Iteration principles](en/references/iteration-principles.md) | Governance rules binding on anyone modifying this skill |
| [TODO backlog](en/references/TODO.md) | The living backlog with per-item status |

## Background and assessment

| Document | What it covers |
|---|---|
| [Development report](en/development-report.md) | The full development history and the methodology running through it |
| [Limitations analysis](en/skill-limitations-analysis.md) | An institutional-research critique of six structural limitations, which set the v9 roadmap |
| [Backtest metrics explained](en/backtest-metrics-explained.md) | A reader's guide to every number in a generated report |
| [Academic peer review audit](en/academic-peer-review-audit.md) | A hostile top-journal review concluding zero theoretical novelty |
| [Paper implementation guide](en/paper-implementation-guide.md) | The opposing case for an applied-track venue, with an experiment design |

The last two documents deliberately disagree with each other. Both are kept: the honest
position sits between them, and removing the critical one would be exactly the narrative
optimism this project exists to catch.

## Iteration reports

One per version, each recording what changed, the industry basis for it, bugs found during
development, and the residual risks left open.

| Version | Focus |
|---|---|
| [v7](en/iteration-report-v7.md) | Boundary-value testing; three real bugs caught and fixed |
| [v8](en/iteration-report-v8.md) | The narrative consistency review |
| [v9](en/iteration-report-v9.md) | Implicit snooping, the cross-run ledger, funding costs, the IID disclosure |
| [v10](en/iteration-report-v10.md) | Mandatory MCPT visualization |
| [v11](en/iteration-report-v11.md) | Hypothesis pre-registration, FDR control |
| [v12](en/iteration-report-v12.md) | Evidence rules for agent-generated strategies |
| [v13](en/iteration-report-v13.md) | Standardized metrics table and four-panel chart |
| [v14](en/iteration-report-v14.md) | Survival gates: robustness, goal versus ruin, live pilot; three bugs fixed |
