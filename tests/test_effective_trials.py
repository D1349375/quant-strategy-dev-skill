import numpy as np
from effective_trials import (
    li_ji_effective_tests,
    clustering_effective_tests,
    estimate_effective_trials,
)


def test_li_ji_independent_trials_close_to_n():
    rng = np.random.default_rng(7)
    independent = rng.normal(0, 0.01, size=(500, 40))
    corr = np.corrcoef(independent, rowvar=False)
    meff = li_ji_effective_tests(corr)
    assert meff > 30, "near-independent trials should give Meff well above half of N"


def test_li_ji_correlated_trials_much_less_than_n():
    rng = np.random.default_rng(7)
    base = rng.normal(0, 0.01, size=(500, 1))
    correlated = base + rng.normal(0, 0.002, size=(500, 40))
    corr = np.corrcoef(correlated, rowvar=False)
    meff = li_ji_effective_tests(corr)
    assert meff < 10, "highly correlated trials sharing one factor should give a small Meff"


def test_li_ji_bounded_between_1_and_n():
    rng = np.random.default_rng(3)
    data = rng.normal(0, 0.01, size=(200, 15))
    corr = np.corrcoef(data, rowvar=False)
    meff = li_ji_effective_tests(corr)
    assert 1.0 <= meff <= 15.0


def test_clustering_recovers_two_factor_structure():
    rng = np.random.default_rng(11)
    T = 500
    factor_a = rng.normal(0, 0.01, size=(T, 1))
    factor_b = rng.normal(0, 0.01, size=(T, 1))
    cluster_a = factor_a + rng.normal(0, 0.002, size=(T, 20))
    cluster_b = factor_b + rng.normal(0, 0.002, size=(T, 20))
    two_clusters = np.concatenate([cluster_a, cluster_b], axis=1)

    result = clustering_effective_tests(two_clusters)
    assert result["n_clusters_chosen"] in (2, 3), (
        "clustering should recover close to the true number of underlying "
        "factors (2) for this synthetic two-cluster structure"
    )


def test_clustering_near_identical_trials_gives_low_not_high_effective_count():
    """
    Regression test for a v7 boundary-value bug: when all trials are
    (near-)identical (avg |correlation| close to 1), the old fallback
    logic conflated "clustering search found no valid multi-cluster split"
    with "trials are independent", and returned n_effective_clustering=N
    (e.g. 40) -- exactly backwards. Near-identical trials are the single
    clearest case of "this is really just ~1 effective trial", which is
    what li_ji_effective_tests correctly returns for the same input.
    """
    rng = np.random.default_rng(0)
    base = rng.normal(0, 0.01, 300)
    identical = np.tile(base.reshape(-1, 1), 40)
    result = clustering_effective_tests(identical)
    assert result["n_effective_clustering"] < 5, (
        f"near-identical trials should give a low effective count, got {result}"
    )


def test_estimate_effective_trials_returns_all_required_keys():
    rng = np.random.default_rng(5)
    data = rng.normal(0, 0.01, size=(300, 20))
    result = estimate_effective_trials(data)
    for key in ("n_raw", "n_effective_li_ji", "n_effective_clustering", "avg_pairwise_corr", "note"):
        assert key in result
    assert result["n_raw"] == 20


def test_estimate_effective_trials_n_raw_always_upper_bound_reference():
    """
    n_raw must never silently change -- it's the conservative default this
    skill's DSR guidance depends on. This just guards against a future
    refactor accidentally swapping it for an effective count by default.
    """
    rng = np.random.default_rng(9)
    data = rng.normal(0, 0.01, size=(400, 35))
    result = estimate_effective_trials(data)
    assert result["n_raw"] == 35


def test_clustering_with_fewer_than_4_trials_falls_back_to_raw_n_documented_limitation():
    """
    DOCUMENTED KNOWN LIMITATION, not a bug fixed in v7: with N<4 trials,
    clustering_effective_tests() short-circuits to n_effective=N before
    ever computing correlation, because "clustering" is not a meaningful
    concept below ~4 points. This means a perfectly anti-correlated PAIR
    (N=2, corr=-1) will report n_effective_clustering=2 even though
    li_ji_effective_tests() correctly reports ~1 for the same input --
    the two methods can genuinely disagree at very small N. This is
    considered acceptable because testing only 2-3 parameter combinations
    in a real optimization run is rare; the discrepancy is recorded here
    (and in the v7 changelog) rather than engineered around, per this
    skill's own governance rule against silently letting known gaps go
    unrecorded.
    """
    rng = np.random.default_rng(0)
    base = rng.normal(0, 0.01, 300)
    anti_correlated_pair = np.column_stack([base, -base])
    result = clustering_effective_tests(anti_correlated_pair)
    assert result["n_effective_clustering"] == 2.0, (
        "documented behavior: N<4 short-circuits to raw N regardless of correlation"
    )
