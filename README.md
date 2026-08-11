# Quantitative Strategy Development Skill (`quant-strategy-dev-skill`)

> A comprehensive quantitative strategy development, statistical audit, and academic peer-review framework designed for LLM coding agents and autonomous quantitative research assistants.

[![Skill Version](https://img.shields.io/badge/skill-v13-blue.svg)](quant-strategy-dev.skill)
[![Test Suite](https://img.shields.io/badge/tests-118%20passed-brightgreen.svg)](README.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📌 Framework Overview

The `quant-strategy-dev` skill defines a standardized specification and verification methodology for quantitative model development. Evolving from v7 through v13 across 118 verified integration tests, it equips LLM agents with rigorous statistical safeguards against overfit, data leakage, and false alpha claims.

---

## 🔬 Core Statistical Modules & Safeguards

### 1. Overfit & Deflation Testing
- **Deflated Sharpe Ratio (DSR)** & **Probability of Backtest Overfitting (PBO)**: Adjusts statistical significance based on the number of trial iterations ($N$) to prevent data mining bias.
- **Walk-Forward Analysis with Embargo**: Enforces mandatory temporal buffers between training and out-of-sample (OOS) testing windows to prevent feature leakage.

### 2. Probability Calibration & Classification Audit
- **Brier Score Calibration Loss**: Evaluates probability forecast accuracy via $BS = \frac{1}{N} \sum (p_i - o_i)^2$.
- **Monte Carlo Permutation Testing (MCPT)**: Conducts non-parametric random label shuffling ($\ge 1,000$ iterations) to calculate empirical p-values.
- **Bootstrap 95% Confidence Intervals**: Replaces point estimates with non-parametric bootstrap intervals for all key performance metrics.

### 3. Narrative Consistency & Drift Auditing
- **Consistency Reviewer (`consistency_flags.py`)**: Automatically audits generated report text against underlying numerical metrics to eliminate narrative optimism bias.
- **CUSUM Drift Detection**: Monitors ongoing post-deployment performance metrics against OOS baselines to detect model decay.

---

## 📄 Repository Contents

- `quant-strategy-dev.skill`: Core executable instruction set and prompt specification for LLM agents.
- `quant-strategy-dev_v7` through `v13` Iteration Reports: Technical documentation detailing statistical evolution, bug fixes, and methodology upgrades.
- `quant_academic_peer_review_audit.md`: Academic peer-review checklist for quant research verification.
- `quant_paper_implementation_guide.md`: Implementation guide for converting academic literature into robust quantitative code.

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for details.
