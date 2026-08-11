"""MCPT visualization: permutation distribution histogram + observed marker.

WHY THIS FILE EXISTS (v10): report-template.md always asked for an MCPT
histogram ("[圖片:績效分布直方圖 + 原始策略位置標記]"), but SKILL.md Step 8
never made it mandatory and there was no reusable implementation, so in
practice agents skipped the chart and reported only the percentile number.
A permutation test without its distribution plot hides exactly the thing
the reader needs to judge: whether the observed statistic sits in the
bulk, the shoulder, or the far tail of the null distribution. v10 makes
the chart mandatory and gives it a tested implementation.

Requires matplotlib (added to the skill's dependency list in v10).
"""

import numpy as np


def mcpt_plot(observed_stat, permuted_stats, out_path,
              stat_name="statistic", title=None, n_bins=50):
    """
    Save a histogram of the permutation distribution with the observed
    value marked, and return the summary numbers used in the figure.

    observed_stat:  the statistic computed on the real (unpermuted) data.
    permuted_stats: array of the same statistic across permutations.
    out_path:       PNG path to write.

    Returns dict: percentile (fraction of permutations strictly below the
    observed value), p_value_ge (fraction >= observed, the usual one-sided
    p for "is the observed unusually high"), n_permutations, and the
    finite range plotted. Infinite/NaN permutation values are dropped from
    the plot but COUNTED in the reported percentile/p-value denominators
    only if finite -- callers should not be passing inf/NaN; a note is
    returned when any were dropped so the report can disclose it.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    perm = np.asarray(permuted_stats, dtype=float)
    finite_mask = np.isfinite(perm)
    n_dropped = int((~finite_mask).sum())
    perm_f = perm[finite_mask]
    if len(perm_f) < 100:
        raise ValueError(
            f"Only {len(perm_f)} finite permutation values -- too few for a "
            "meaningful permutation distribution (skill Step 8 requires "
            ">= 1000 permutations)."
        )
    if not np.isfinite(observed_stat):
        raise ValueError("observed_stat must be finite")

    percentile = float((perm_f < observed_stat).mean())
    p_value_ge = float((perm_f >= observed_stat).mean())

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(perm_f, bins=n_bins, alpha=0.75, edgecolor="white",
            label=f"permutation distribution (n={len(perm_f)})")
    ax.axvline(observed_stat, color="red", lw=2,
               label=f"observed {stat_name} = {observed_stat:.4g} "
                     f"(percentile {percentile*100:.1f}%)")
    ax.set_xlabel(stat_name)
    ax.set_ylabel("count")
    ax.set_title(title or f"MCPT: {stat_name} vs permutation null")
    ax.legend()
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)

    return {
        "percentile": percentile,
        "p_value_ge": p_value_ge,
        "n_permutations": int(len(perm_f)),
        "n_nonfinite_dropped": n_dropped,
        "out_path": str(out_path),
    }


if __name__ == "__main__":
    import os
    import tempfile

    print("=== mcpt_plot smoke test ===")
    rng = np.random.default_rng(0)
    perm = rng.normal(0, 1, 2000)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "mcpt.png")
        res = mcpt_plot(2.5, perm, p, stat_name="seq_calmar")
        assert os.path.exists(p) and os.path.getsize(p) > 5000
        print(f"  percentile={res['percentile']:.3f} "
              f"p_ge={res['p_value_ge']:.3f} file={os.path.getsize(p)}B")
        assert res["percentile"] > 0.98
    print("  OK")
