"""
Probability of Backtest Overfitting (PBO) via Combinatorially Symmetric
Cross-Validation (CSCV).

Reference: Bailey, D., Borwein, J., Lopez de Prado, M., and Zhu, Q.J. (2017),
"The Probability of Backtest Overfitting", Journal of Computational Finance,
20(4), 39-69.

WHY THIS FILE EXISTS: Step 6 of this skill requires PBO as a mandatory
statistical check, not a qualitative "does the heatmap look stable" judgment.
This is a direct reference implementation so the agent calls tested code
instead of re-deriving the CSCV combinatorics from a text description
each time.
"""

import numpy as np
from itertools import combinations
from math import comb


def suggest_n_blocks(n_obs, min_obs_per_block=20, max_combinations=20000, max_n_blocks=16):
    """
    Suggest an even n_blocks for compute_pbo(), given the sample length.

    WHY THIS FUNCTION EXISTS: v3 required the user/agent to pick n_blocks
    manually with only a text rule-of-thumb ("at least 8"). This makes that
    choice concrete and reproducible, trading off two constraints:
      - each block needs enough observations to compute a stable performance
        metric (min_obs_per_block, default 20)
      - the number of CSCV combinations C(n_blocks, n_blocks/2) grows
        combinatorially and must stay computationally feasible
        (max_combinations, default 20000 -- C(16,8)=12870 is the practical
        ceiling most personal machines can run without a long wait)

    Returns the largest even n_blocks (capped at max_n_blocks) that satisfies
    both constraints, or the smallest feasible even n_blocks (4) with an
    explicit "too_short" flag if the data can't even support that -- callers
    must surface that flag in the report rather than silently proceeding.
    """
    candidates = [n for n in range(4, max_n_blocks + 1, 2)]
    feasible = []
    for n in candidates:
        block_len = n_obs // n
        if block_len < min_obs_per_block:
            continue
        if comb(n, n // 2) > max_combinations:
            continue
        feasible.append(n)

    if not feasible:
        return {
            "suggested_n_blocks": 4,
            "too_short": True,
            "note": (
                f"Even the minimum n_blocks=4 does not give each block at least "
                f"{min_obs_per_block} observations with n_obs={n_obs}. PBO computed "
                "on this data will be statistically unreliable -- state this "
                "limitation explicitly in the report rather than silently running it."
            ),
        }

    best = max(feasible)
    return {
        "suggested_n_blocks": best,
        "too_short": False,
        "n_combinations_at_suggestion": comb(best, best // 2),
        "obs_per_block": n_obs // best,
    }


def _sharpe(returns_block):
    std = returns_block.std(ddof=1)
    if std == 0:
        return 0.0
    return returns_block.mean() / std


def compute_pbo(returns_matrix, n_blocks=16, metric_fn=_sharpe):
    """
    returns_matrix: 2D array, shape (T, N) -- T time periods (rows) x N
                     parameter combinations that were tested (columns).
                     Each column is the per-period return series of one
                     parameter combination over the FULL sample period.
    n_blocks:        S, number of equal-length blocks to split the T periods
                     into. Must be even. 16 is the common default in the
                     literature; if T is small, lower it, but PBO becomes
                     statistically less reliable below roughly 8 blocks --
                     flag this in the report rather than silently using a
                     small n_blocks.
    metric_fn:       performance metric applied to each (block-combo, strategy)
                     sub-series. Defaults to a simple Sharpe ratio; you can
                     pass a Calmar-based metric instead to match the Step 5
                     ranking criterion used elsewhere in this skill.

    Returns a dict with:
      pbo: float in [0, 1] -- fraction of train/test splits where the
           in-sample winner performed BELOW the out-of-sample median.
           No universal pass/fail line, but materially above 0.5 is a
           strong overfitting warning per Step 6 of SKILL.md.
      n_combinations_evaluated: how many CSCV splits were run (C(n_blocks, n_blocks/2))
      logits: raw logit distribution, useful for plotting per the report template
    """
    T, N = returns_matrix.shape
    if n_blocks % 2 != 0:
        raise ValueError("n_blocks must be even.")
    if T < n_blocks:
        raise ValueError("Not enough observations to form n_blocks blocks.")
    if N < 2:
        raise ValueError("Need at least 2 tested parameter combinations to compute PBO.")

    block_indices = np.array_split(np.arange(T), n_blocks)
    half = n_blocks // 2

    logits = []
    for train_blocks in combinations(range(n_blocks), half):
        test_blocks = [i for i in range(n_blocks) if i not in train_blocks]

        train_rows = np.concatenate([block_indices[i] for i in train_blocks])
        test_rows = np.concatenate([block_indices[i] for i in test_blocks])

        train_perf = np.array([metric_fn(returns_matrix[train_rows, j]) for j in range(N)])
        test_perf = np.array([metric_fn(returns_matrix[test_rows, j]) for j in range(N)])

        best_in_train = int(np.argmax(train_perf))

        # relative rank of the in-sample winner, evaluated out-of-sample:
        # 1 = worst OOS performer, N = best OOS performer
        rank = int((test_perf < test_perf[best_in_train]).sum()) + 1
        rel_rank = rank / (N + 1)  # in (0, 1), 0.5 = median

        eps = 1e-6
        rel_rank = min(max(rel_rank, eps), 1 - eps)
        logit = np.log(rel_rank / (1 - rel_rank))
        logits.append(logit)

    logits = np.array(logits)
    pbo = float((logits <= 0).mean())

    return {
        "pbo": pbo,
        "n_blocks": n_blocks,
        "n_combinations_evaluated": len(logits),
        "logits": logits,
    }


if __name__ == "__main__":
    print("=== suggest_n_blocks smoke test ===")
    for n_obs in [80, 480, 2000]:
        s = suggest_n_blocks(n_obs)
        print(f"  n_obs={n_obs}: {s}")

    # Smoke test 1: pure noise, no real edge anywhere -> PBO should be high,
    # roughly around 0.5 or above, confirming the in-sample "winner" carries
    # no genuine out-of-sample advantage.
    rng = np.random.default_rng(0)
    T, N = 480, 40
    noise_matrix = rng.normal(0, 0.01, size=(T, N))
    noisy_result = compute_pbo(noise_matrix, n_blocks=8)
    print("=== PBO smoke test: pure-noise strategies (expect high PBO) ===")
    print(f"  pbo: {noisy_result['pbo']:.3f}  "
          f"(n_combinations_evaluated={noisy_result['n_combinations_evaluated']})")

    # Smoke test 2: one genuinely good strategy mixed in with noise ->
    # PBO should be meaningfully lower than test 1.
    real_matrix = noise_matrix.copy()
    real_matrix[:, 0] = rng.normal(0.0015, 0.01, T)  # strategy 0 has a real edge
    real_result = compute_pbo(real_matrix, n_blocks=8)
    print("=== PBO smoke test: one real-edge strategy among noise (expect lower PBO) ===")
    print(f"  pbo: {real_result['pbo']:.3f}  "
          f"(n_combinations_evaluated={real_result['n_combinations_evaluated']})")
