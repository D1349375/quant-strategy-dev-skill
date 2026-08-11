"""
Effective number of independent trials, for use as the `n_trials` input to
scripts/dsr.py's deflated_sharpe_ratio().

WHY THIS FILE EXISTS: v3's DSR implementation used the raw count of tested
parameter combinations as `n_trials`. Lopez de Prado (2019, "A Data Science
Solution to the Multiple-Testing Crisis in Financial Research") points out
that the raw count overstates the correction when many tested combinations
are highly correlated (e.g. a 20-period and 21-period moving average are
barely different trials). His own solution uses an unsupervised clustering
algorithm on the trials -- that is NOT what is implemented here (it's
materially more involved: clustering trial return series, then counting
clusters). What IS implemented here is a simpler, more established
statistical heuristic for "effective number of tests under correlation"
(Nyholt 2004; Li & Ji 2005), originally from genetics (correcting for
linkage disequilibrium among correlated SNPs) and commonly repurposed as a
general-purpose effective-test-count estimator. This is a real
simplification relative to Lopez de Prado's purpose-built method --
flagged explicitly here and in references/iteration-principles.md /
the v4 changelog as a known gap, not hidden.

PRACTICAL GUIDANCE (Lopez de Prado's own advice, quoted in industry
commentary on the DSR paper): it is safer to OVERESTIMATE the trial count
than to underestimate it -- overestimating pushes the deflated benchmark
SR0 up, making DSR a more conservative (harder to pass) test, which errs
on the side of catching false positives rather than missing them. This
module's default recommendation is therefore: use the raw trial count as
the primary, conservative number in the report; use the effective count
(Meff) computed here as a secondary, lower-bound estimate to show the
reader a range, not as an automatic replacement for the raw count.
"""

import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform


def li_ji_effective_tests(corr_matrix):
    """
    Li & Ji (2005) effective number of independent tests, given a
    correlation matrix (M x M) of the M tested trials' return series.

    Meff = sum over eigenvalues lambda_i of [ I(lambda_i >= 1) + frac(lambda_i) ]

    where frac(lambda_i) = lambda_i - floor(lambda_i) for lambda_i >= 0.
    Meff is bounded between 1 and M; Meff == M when all trials are mutually
    uncorrelated (identity correlation matrix), and shrinks as trials
    become more correlated.
    """
    eigvals = np.linalg.eigvalsh(corr_matrix)
    eigvals = np.clip(eigvals, 0, None)  # numerical noise can give tiny negative eigenvalues
    meff = 0.0
    for lam in eigvals:
        indicator = 1.0 if lam >= 1 else 0.0
        frac = lam - np.floor(lam)
        meff += indicator + frac
    return float(np.clip(meff, 1.0, len(eigvals)))


def clustering_effective_tests(returns_matrix, max_clusters=None, linkage_method="average"):
    """
    Clustering-based effective number of independent trials -- a closer
    (though still not identical) approximation to the spirit of Lopez de
    Prado (2019)'s own solution, which uses unsupervised clustering to
    group trials into "effectively independent ideas" rather than relying
    on a closed-form eigenvalue formula like Li & Ji.

    HONEST SCOPE: this is hierarchical clustering (correlation distance,
    average linkage) with the number of clusters chosen by maximizing
    silhouette score -- a standard, generic clustering-validation approach.
    It is NOT Lopez de Prado's specific ONC ("Optimal Number of Clusters")
    algorithm from his other work, which uses a different internal
    validation scheme. Treat this as a second, independent estimate to
    compare against li_ji_effective_tests(), not as a faithful
    reimplementation of his exact method.

    KNOWN BEHAVIORAL DIFFERENCE from li_ji_effective_tests(), found during
    this module's own smoke testing (see __main__ below): on genuinely
    independent (uncorrelated) trials, silhouette-based cluster selection
    does NOT reliably recover "each trial is its own cluster" the way
    Li-Ji's eigenvalue formula reliably returns Meff close to N -- silhouette
    scoring is looking for separable structure, and independent random data
    has no clear cluster structure to find, so it can pick a small,
    arbitrary k. This means clustering_effective_tests() is most trustworthy
    when trials ARE meaningfully correlated (its intended use case) and
    should be treated with more caution than li_ji_effective_tests() in the
    near-independent regime. Report both numbers and this caveat together,
    do not silently prefer one over the other.

    returns_matrix: 2D array, shape (T, N), same layout as pbo_cscv.py.
    max_clusters: search range ceiling; defaults to min(N-1, 20).
    """
    T, N = returns_matrix.shape
    if N < 4:
        return {
            "n_effective_clustering": float(N),
            "n_clusters_chosen": N,
            "silhouette_score": None,
            "note": "Fewer than 4 trials -- clustering not meaningful, returning raw N.",
        }

    try:
        from sklearn.metrics import silhouette_score
    except ImportError:
        return {
            "n_effective_clustering": None,
            "n_clusters_chosen": None,
            "silhouette_score": None,
            "note": "scikit-learn not available -- cannot compute silhouette-based clustering estimate.",
        }

    corr = np.corrcoef(returns_matrix, rowvar=False)
    dist = 1 - np.abs(corr)
    np.fill_diagonal(dist, 0.0)
    dist = (dist + dist.T) / 2  # enforce exact symmetry against floating-point noise

    # Degenerate case discovered via boundary testing (v7): when trials are
    # (near-)identical, avg_pairwise_corr -> 1 and dist -> 0 everywhere.
    # linkage()/fcluster() on an all-zero distance matrix cannot produce
    # meaningful multi-cluster splits, so the search loop below falls
    # through with no valid silhouette score -- and the OLD fallback
    # unconditionally returned N (treating "no structure found" as if it
    # meant "trials are independent"). That is correct when the failure is
    # due to genuine independence, but exactly backwards when the failure
    # is due to near-total correlation: near-identical trials are the
    # single clearest case of "this is really just 1 effective trial", not N.
    # Guard against this specific, opposite failure mode explicitly before
    # falling back to the generic "assume independence" default.
    off_diag_dist = dist[~np.eye(N, dtype=bool)]
    avg_dist = float(np.mean(off_diag_dist))
    NEAR_IDENTICAL_DIST_THRESHOLD = 0.05  # avg |corr| >= 0.95 across all pairs
    if avg_dist < NEAR_IDENTICAL_DIST_THRESHOLD:
        return {
            "n_effective_clustering": 1.0,
            "n_clusters_chosen": 1,
            "silhouette_score": None,
            "note": (
                f"Trials are near-identical (avg pairwise distance={avg_dist:.4f}, "
                "i.e. avg |correlation| >= ~0.95) -- clustering degenerates and "
                "cannot split into multiple groups, which correctly means these "
                "N trials are effectively just 1 independent idea, not N."
            ),
        }

    condensed = squareform(dist, checks=False)
    Z = linkage(condensed, method=linkage_method)

    max_clusters = max_clusters or min(N - 1, 20)
    best_k, best_score = None, -1.0
    for k in range(2, max_clusters + 1):
        labels = fcluster(Z, t=k, criterion="maxclust")
        if len(set(labels)) < 2:
            continue
        try:
            score = silhouette_score(dist, labels, metric="precomputed")
        except ValueError:
            continue
        if score > best_score:
            best_score = score
            best_k = k

    if best_k is None:
        return {
            "n_effective_clustering": float(N),
            "n_clusters_chosen": N,
            "silhouette_score": None,
            "note": "No valid clustering found across the search range -- falling back to raw N.",
        }

    return {
        "n_effective_clustering": float(best_k),
        "n_clusters_chosen": best_k,
        "silhouette_score": float(best_score),
    }


def estimate_effective_trials(returns_matrix):
    """
    returns_matrix: 2D array, shape (T, N) -- T time periods x N tested
                     parameter combinations (same layout as pbo_cscv.py's
                     compute_pbo input).

    Returns both the raw count (N) and the Li-Ji effective count (Meff),
    plus the average pairwise correlation for context. Report BOTH numbers
    in the deep-dive report per this module's docstring guidance -- do not
    silently substitute Meff for N.
    """
    T, N = returns_matrix.shape
    if N < 2:
        return {"n_raw": N, "n_effective_li_ji": float(N), "avg_pairwise_corr": None}

    corr = np.corrcoef(returns_matrix, rowvar=False)
    off_diag = corr[~np.eye(N, dtype=bool)]
    avg_corr = float(np.mean(off_diag))

    meff = li_ji_effective_tests(corr)
    clustering_result = clustering_effective_tests(returns_matrix)

    return {
        "n_raw": N,
        "n_effective_li_ji": meff,
        "n_effective_clustering": clustering_result.get("n_effective_clustering"),
        "clustering_silhouette_score": clustering_result.get("silhouette_score"),
        "avg_pairwise_corr": avg_corr,
        "note": (
            "Use n_raw as the primary, conservative n_trials input to dsr.py. "
            "n_effective_li_ji and n_effective_clustering are two independent "
            "secondary estimates, computed by different methods (closed-form "
            "eigenvalue formula vs. unsupervised clustering) -- report both as "
            "a range, not a single number, and note that n_effective_clustering "
            "is less reliable than n_effective_li_ji when trials are close to "
            "independent (see clustering_effective_tests() docstring)."
        ),
    }


if __name__ == "__main__":
    rng = np.random.default_rng(7)
    T = 500

    print("=== Smoke test 1: 40 mutually independent trials (expect Meff close to 40) ===")
    independent = rng.normal(0, 0.01, size=(T, 40))
    r1 = estimate_effective_trials(independent)
    print(f"  n_raw={r1['n_raw']}  n_effective_li_ji={r1['n_effective_li_ji']:.1f}  "
          f"n_effective_clustering={r1['n_effective_clustering']:.1f}  "
          f"avg_pairwise_corr={r1['avg_pairwise_corr']:.3f}")
    print("  NOTE: watch whether n_effective_clustering tracks n_effective_li_ji here or diverges --")
    print("  this is exactly the behavioral difference flagged in clustering_effective_tests()'s docstring.")

    print("=== Smoke test 2: 40 highly correlated trials (expect Meff much lower than 40) ===")
    base = rng.normal(0, 0.01, size=(T, 1))
    correlated = base + rng.normal(0, 0.002, size=(T, 40))  # small idiosyncratic noise on a shared factor
    r2 = estimate_effective_trials(correlated)
    print(f"  n_raw={r2['n_raw']}  n_effective_li_ji={r2['n_effective_li_ji']:.1f}  "
          f"n_effective_clustering={r2['n_effective_clustering']:.1f}  "
          f"avg_pairwise_corr={r2['avg_pairwise_corr']:.3f}")

    print("=== Smoke test 3: two distinct clusters of 20 trials each (expect clustering to find ~2) ===")
    factor_a = rng.normal(0, 0.01, size=(T, 1))
    factor_b = rng.normal(0, 0.01, size=(T, 1))
    cluster_a = factor_a + rng.normal(0, 0.002, size=(T, 20))
    cluster_b = factor_b + rng.normal(0, 0.002, size=(T, 20))
    two_clusters = np.concatenate([cluster_a, cluster_b], axis=1)
    r3 = estimate_effective_trials(two_clusters)
    print(f"  n_raw={r3['n_raw']}  n_effective_li_ji={r3['n_effective_li_ji']:.1f}  "
          f"n_effective_clustering={r3['n_effective_clustering']:.1f}  "
          f"(clustering should be close to 2, the true number of underlying factors)")
