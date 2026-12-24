# quant-strategy-dev

**A statistical audit pipeline for LLM coding agents that build trading strategies.**

Backtesting tools give an agent the ability to compute performance numbers. They do not force
it to be statistically honest about them. This skill is the missing half: a 14-step pipeline
that an agent cannot walk through without confronting overfitting correction, sample-size
gates, out-of-sample design, and a narrative review that checks the summary against the
numbers it is summarizing.

[![tests](https://github.com/D1349375/quant-strategy-dev-skill/actions/workflows/tests.yml/badge.svg)](https://github.com/D1349375/quant-strategy-dev-skill/actions/workflows/tests.yml)
[![python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![license](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

---

## What this is

The core of the repository is sixteen tested Python modules implementing the statistical
checks that separate an institutional backtest from a retail one, plus the agent instruction
set (`SKILL.md`) that makes calling them mandatory rather than optional.

The modules are usable on their own — `import dsr` and compute a Deflated Sharpe Ratio
without touching the agent side at all.

**Scope.** This pipeline addresses **Type I error control**: given a backtest result, how
credibly can you say it is an edge rather than noise? It does not address alpha discovery —
whether an exploitable inefficiency exists at all. That distinction is stated here because
overclaiming it would defeat the purpose. From v14 it also asks a second question for
leveraged or small accounts: given that edge, does the account survive long enough to reach
its goal? The
[limitations analysis](docs/en/skill-limitations-analysis.md) goes further.

## Quick start

```bash
git clone https://github.com/D1349375/quant-strategy-dev-skill.git
cd quant-strategy-dev-skill
pip install -r requirements.txt
python -m pytest
```

That runs 177 tests across the sixteen modules. Every script also carries a self-contained
smoke test you can run directly:

```bash
python scripts/dsr.py
```

### Using a module directly

```python
import sys; sys.path.insert(0, "scripts")
import numpy as np
from dsr import deflated_sharpe_ratio, ljung_box_test

returns = np.random.default_rng(0).normal(0.001, 0.02, 500)

# Check the IID assumption before trusting DSR -- trend-following returns are
# serially correlated, which makes DSR optimistic in the dangerous direction.
print(ljung_box_test(returns))

# sr_trials: per-period Sharpe ratios of every combination you tested.
# n_trials: how many there were, including earlier sessions. Overestimate it:
# a higher count makes the test harder to pass, which errs toward caution.
sr_trials = np.random.default_rng(1).normal(0, 0.03, 120)
print(deflated_sharpe_ratio(returns, sr_trials, n_trials=120))
```

```python
from pbo_cscv import suggest_n_blocks, compute_pbo
from report_metrics import standard_metrics, standard_charts
from kelly import kelly_variants
```

### Using it as an agent skill

`quant-strategy-dev.skill` is a packaged bundle (a zip containing `SKILL.md`, `references/`,
`scripts/` and `tests/`) for agent runtimes that load skill packages. The same contents are
unpacked in this repository, so a runtime that reads a directory can point at the repo root
instead.

Once loaded, the skill triggers whenever the user is developing, backtesting or optimizing a
quantitative strategy, and drives the full pipeline from there.

## The pipeline

Fourteen steps, executed in order, with no defaults assumed on the user's behalf. The
statistically load-bearing ones:

| Step | What it enforces |
|---|---|
| **0** | Discloses **implicit data snooping** — asks how many times the rules were revised by eye during chart-based development, and folds that into the DSR sensitivity range. Chart iteration is data snooping that leaves no countable record; not asking is pretending it does not exist. |
| **2** | Computes and reports the total combination count, warning explicitly past ~50 combinations. |
| **5** | **Refuses to run the grid without a pre-registered hypothesis** — the economic mechanism (who is losing money on the other side, and why), the prediction, the committed grid size, and pass criteria fixed in advance. Ranks on Calmar/Sortino, never raw return. |
| **6** | Deflated Sharpe Ratio, PBO via CSCV, effective trial counts, an IID check before DSR, and a **cross-run ledger** so iterating on the same strategy across sessions accumulates trials rather than resetting the denominator. |
| **7** | Out-of-sample design, with a mandatory **embargo buffer** at every train/test boundary. |
| **7B** | **Robustness gate** — complete universe including delisted symbols, every rebalance start, delayed execution, doubled costs. A check that was not run counts as not passed. |
| **8** | MCPT over ≥1000 permutations, with the distribution plot mandatory — a percentile alone hides whether the observation sits in the bulk or the tail. |
| **9B** | **Goal versus ruin** — DSR is unchanged by leverage, so this simulates whether the account reaches its goal before its floor, decides on half the backtested edge, and shows what zero edge would have achieved. |
| **13** | **Narrative consistency review** — deterministic rules compare the report's wording against its own numbers, because the agent writing the summary is the agent that computed them. |
| **14** | Post-deployment CUSUM and tail-risk monitoring against the OOS baseline, plus a **live pilot gate** on real execution costs before capital is added. |

The full specification is in [docs/en/skill-specification.md](docs/en/skill-specification.md).

## Modules

| Module | Implements |
|---|---|
| [`dsr.py`](scripts/dsr.py) | Deflated / Probabilistic Sharpe Ratio (Bailey & López de Prado 2014), Ljung-Box IID test, Lo (2002) autocorrelation-adjusted annualization |
| [`pbo_cscv.py`](scripts/pbo_cscv.py) | Probability of Backtest Overfitting via CSCV (Bailey, Borwein, López de Prado & Zhu 2017) |
| [`effective_trials.py`](scripts/effective_trials.py) | Effective independent trial count — Li-Ji eigenvalue method and hierarchical clustering |
| [`multiple_testing.py`](scripts/multiple_testing.py) | Benjamini-Hochberg FDR control and the Harvey-Liu-Zhu t ≥ 3 hurdle |
| [`session_registry.py`](scripts/session_registry.py) | Cross-session trial ledger and hypothesis pre-registration |
| [`market_impact_cost.py`](scripts/market_impact_cost.py) | Square-root market impact law, capacity checks, outlier-robust coefficient calibration |
| [`funding_rate_cost.py`](scripts/funding_rate_cost.py) | Perpetual futures funding settled per trade against a historical rate series |
| [`deployment_monitoring.py`](scripts/deployment_monitoring.py) | CUSUM decay alarm, tail-risk drift flag, threshold calibration, sensitivity analysis |
| [`report_metrics.py`](scripts/report_metrics.py) | The mandatory metrics table and standard four-panel chart |
| [`mcpt_plot.py`](scripts/mcpt_plot.py) | Permutation distribution histogram with the observed value marked |
| [`consistency_flags.py`](scripts/consistency_flags.py) | Deterministic narrative-versus-numbers contradiction rules |
| [`kelly.py`](scripts/kelly.py) | Full / Half / Quarter Kelly with explicit negative-edge warnings |
| [`goal_ruin_sim.py`](scripts/goal_ruin_sim.py) | P(goal before ruin) by leverage and edge haircut, via stationary bootstrap |
| [`small_account.py`](scripts/small_account.py) | Exchange order limits, liquidation distance and fee drag for small accounts |
| [`robustness_gate.py`](scripts/robustness_gate.py) | Survivorship, rebalance timing luck, delay and cost gate |
| [`live_pilot_gate.py`](scripts/live_pilot_gate.py) | Real fill costs versus the break-even cost |

Each module opens with a `WHY THIS FILE EXISTS` block explaining the failure it was written
to prevent, and states its own known limitations in the docstring rather than in a footnote.

## Documentation

[**docs/**](docs/README.md) is the index. Everything exists in English (`docs/en/`) and
Traditional Chinese (`docs/zh/`).

Worth reading first, depending on why you are here:

- Evaluating the methodology → [skill specification](docs/en/skill-specification.md) and
  [overfitting controls](docs/en/references/overfitting-controls.md)
- Reading a report this pipeline produced →
  [backtest metrics explained](docs/en/backtest-metrics-explained.md)
- Judging whether to trust it →
  [limitations analysis](docs/en/skill-limitations-analysis.md), which is a hostile critique
  of this project, kept in the repository unedited

## On language

`SKILL.md` and `references/` are in Traditional Chinese, and stay that way. This is not an
oversight. `consistency_flags.py` matches Traditional Chinese report wording to detect
optimism drift, so translating the runtime files would break a working component and silently
degrade the pipeline. English equivalents of every runtime document live under
[`docs/en/`](docs/en/), and the Chinese originals under `docs/zh/`.

Adding English keyword support to the consistency layer is
[an open item](docs/en/references/TODO.md) in the backlog.

## Development

Governance rules for anyone modifying this skill are in
[iteration principles](docs/en/references/iteration-principles.md) and are mandatory reading
before changes. The short version: never claim the version is finished, re-benchmark against
current industry practice rather than only against the previous version, write every new
formula as a script with tests, fix bugs on the spot rather than saving them for the next
release, and state residual risks concretely.

Every version ships an iteration report recording what was found — including bugs discovered
mid-development and boundary behaviours deliberately left unfixed. Those reports are in
[docs/en/](docs/README.md#iteration-reports).

## License

MIT — see [LICENSE](LICENSE).

The statistical methods implemented here come from published literature and are cited in the
module docstrings; this repository claims only the implementation and the pipeline design
around them.
