# Academic Peer Review Audit

> English version of [`docs/zh/academic-peer-review-audit.md`](../zh/academic-peer-review-audit.md).
>
> **Note on reading this alongside [`paper-implementation-guide.md`](paper-implementation-guide.md):**
> the two documents reach deliberately opposing conclusions. This one applies a hostile
> top-journal reviewer's standard; the other argues the case for an applied-track venue.
> Both are kept because the disagreement is the point — the project's actual publication
> prospects sit between them, and pretending otherwise would be exactly the kind of
> narrative optimism this skill exists to catch.

> **Review standard:** double-blind review at top quantitative finance journals (*JFE*,
> *RFS*, *Quantitative Finance*) and top AI-in-finance venues (*ACM ICAIF*)
> **Register:** deliberately severe, coldly objective, no flattery, on the record

---

## 1. Novelty assessment

### Verdict: **no theoretical novelty whatsoever — a pure engineering application / pipeline integration**

In the eyes of a top-tier academic reviewer, this project wraps existing econometric tests
(DSR, PBO/CSCV), an existing market impact model (the Almgren square-root law) and existing
structural break detection (CUSUM) so that an LLM agent can call them. That carries **zero
theoretical originality**.

- **From a financial econometrics perspective:** the project invents no new overfitting test
  and proposes no new market microstructure theory. It essentially rewrites López de Prado's
  theory and Almgren's formulas as Python functions for an LLM to call.
- **From an AI/ML perspective:** no new network architecture, no new loss function, no new
  foundation model training method — just prompt engineering and workflow orchestration on
  top of an off-the-shelf LLM.
- **How a reviewer would characterize it:** at journals seeking methodological breakthroughs,
  this is "a software engineering project stitching together existing techniques", and it
  meets **desk rejection** in the first round.

---

## 2. Realistic publication tier

Stripping out all packaging and optimism, the project's genuine academic positioning:

| Tier | Representative venues | Probability | Core rejection reason |
| :--- | :--- | :--- | :--- |
| **Tier 1 finance** | *JFE*, *RFS*, *Journal of Finance* | **0% (hopeless)** | Demands deep economic reasoning and a market-mechanism breakthrough; pure engineering integration is a 100% desk reject |
| **Tier 1 quantitative / econometric** | *Quantitative Finance*, *J. Fin. Econometrics* | **< 5%** | Demands rigorous mathematical derivation and econometric innovation; process automation does not clear the bar |
| **Realistic ceiling** | *ACM ICAIF* (applied track), *Journal of Financial Data Science* | **30%–50%, with experiments completed** | Willing to accept applied papers that solve a hard engineering problem and demonstrate practical value |
| **The honest destination** | **arXiv preprint, SSRN working paper, industry white paper** | **100%, no obstacle** | As an open-source engineering artifact or technical report |

---

## 3. The four fatal weaknesses reviewers will attack

If submitted to an applied journal or conference, reviewers will certainly raise these:

1. **Severe look-ahead bias from LLM pretraining data.** LLMs such as GPT-4 and Claude have
   already seen vast quantities of historical price charts, research reports and open-source
   code during pretraining. A reviewer will ask whether the LLM can generate an effective
   strategy because it **memorized the historical path**, not because it possesses genuine
   deductive reasoning.
2. **Prompt-hacking is the new p-hacking.** DSR and PBO are in place, but **how do you
   quantify the LLM agent's own number of prompt attempts — its implicit search space?**
   Without folding the LLM's internal trial-and-error count into the DSR penalty, the
   significance test is distorted.
3. **Black-box stochasticity and irreproducibility.** LLM output is stochastic; given
   identical data, the generated strategy logic can differ between runs. Without a
   convergence proof, academia will not accept a quantitative experiment that cannot be
   reproduced exactly.
4. **Weak causality / lack of economic rationale.** Even with a low PBO, do the indicators
   the agent assembles carry economic meaning? If the result is merely spurious correlation,
   it still fails by the standards of financial academia.

---

## 4. The four hard requirements for reaching a publishable threshold

To shed the "engineering collage" label and pass peer review — even at JFDS or ICAIF — the
following must be completed:

1. **A strictly time-isolated out-of-sample experiment (strict post-training cutoff).**
   Demonstrate the strategy still works on real tick data from **after the LLM's training
   cutoff** (2025–2026), ruling out data memorization.
2. **A mathematical framework for the "LLM semantic search space" plus a DSR correction.**
   Derive a way to quantify the number of semantic searches the LLM agent performs while
   exploring strategies, fold it into the DSR penalty term, and show that implicit LLM
   p-hacking has been addressed.
3. **Large-scale ablation and baseline comparison (versus genetic programming).** Compare
   "LLM agent strategy search" against traditional genetic programming or random search, and
   show the LLM genuinely narrows the ineffective search space rather than simply consuming
   more compute.
4. **L2 order-book microstructure simulation.** The backtest environment must include L2
   order book matching and dynamic queue delay. Daily or minute bars alone will be judged
   academically insufficient.

---

## 5. Conclusion, on the record

**The project as it stands is a highly polished engineering wrapper and carries no
theoretical innovation of top-tier financial academic value.**

Converting it into a publishable paper requires shifting the research question from "we
built an automation tool" to **"we identify and solve a genuinely new econometric problem
arising when LLMs are applied to financial trading — implicit multiple testing by the LLM,
and pretraining data contamination"**.
