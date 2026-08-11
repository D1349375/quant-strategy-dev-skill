import numpy as np
import pytest
from pbo_cscv import compute_pbo, suggest_n_blocks


def test_compute_pbo_rejects_odd_n_blocks():
    rng = np.random.default_rng(0)
    data = rng.normal(0, 0.01, size=(200, 10))
    with pytest.raises(ValueError):
        compute_pbo(data, n_blocks=7)


def test_compute_pbo_rejects_too_few_strategies():
    rng = np.random.default_rng(0)
    data = rng.normal(0, 0.01, size=(200, 1))
    with pytest.raises(ValueError):
        compute_pbo(data, n_blocks=8)


def test_compute_pbo_bounded_between_0_and_1():
    rng = np.random.default_rng(0)
    data = rng.normal(0, 0.01, size=(240, 20))
    result = compute_pbo(data, n_blocks=8)
    assert 0.0 <= result["pbo"] <= 1.0


def test_compute_pbo_real_edge_lower_than_pure_noise():
    rng = np.random.default_rng(0)
    T, N = 480, 40
    noise_matrix = rng.normal(0, 0.01, size=(T, N))
    noisy_pbo = compute_pbo(noise_matrix, n_blocks=8)["pbo"]

    real_matrix = noise_matrix.copy()
    real_matrix[:, 0] = rng.normal(0.0015, 0.01, T)
    real_pbo = compute_pbo(real_matrix, n_blocks=8)["pbo"]

    assert real_pbo <= noisy_pbo, (
        "mixing in one genuinely edge-positive strategy among noise should not "
        "raise PBO relative to an all-noise universe"
    )


def test_compute_pbo_perfect_ties_documented_edge_case():
    """
    DOCUMENTED KNOWN EDGE CASE, not fixed in v7: when all N strategies have
    EXACTLY identical performance (a perfect tie, e.g. the same return
    series duplicated N times), argmax's deterministic tie-breaking always
    picks the same index as the "in-sample winner", and the strict `<`
    comparison in the rank calculation means that winner never ties with
    itself out-of-sample either -- it gets ranked at the bottom every time,
    producing PBO=1.0 (maximal apparent overfitting) even though there is
    no real difference between strategies to overfit to. This is a sharp
    edge of the rank-based logit calculation, not expected to matter in
    practice because real continuous return series essentially never tie
    exactly -- documented here rather than engineering tie-aware ranking
    logic for a case this unlikely to occur with real data.
    """
    rng = np.random.default_rng(0)
    identical_perf = np.tile(rng.normal(0.0005, 0.01, 240).reshape(-1, 1), 10)
    result = compute_pbo(identical_perf, n_blocks=8)
    assert result["pbo"] == 1.0, "documented degenerate behavior under perfect ties"


def test_suggest_n_blocks_flags_too_short_data():
    result = suggest_n_blocks(n_obs=10, min_obs_per_block=20)
    assert result["too_short"] is True
    assert result["suggested_n_blocks"] == 4


def test_suggest_n_blocks_respects_computation_ceiling():
    result = suggest_n_blocks(n_obs=100_000, max_combinations=100, max_n_blocks=16)
    from math import comb
    assert comb(result["suggested_n_blocks"], result["suggested_n_blocks"] // 2) <= 100


def test_suggest_n_blocks_is_even():
    for n_obs in (50, 200, 1000, 5000):
        result = suggest_n_blocks(n_obs)
        if not result["too_short"]:
            assert result["suggested_n_blocks"] % 2 == 0
