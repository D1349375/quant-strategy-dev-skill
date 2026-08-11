"""Multiple-testing corrections across strategy families (v11).

WHY THIS FILE EXISTS: the ledger (session_registry) counts how many
trials have been run against the same historical data, and DSR uses an
expected-maximum ("worst case") correction. That is conservative when
several GENUINE edges coexist. The modern academic standard for
many-hypotheses settings is False Discovery Rate control
(Benjamini-Hochberg 1995; brought to finance by Harvey & Liu), plus the
Harvey-Liu-Zhu recommendation of a raised t-hurdle (>= 3.0) for any new
finding given the field-wide data-mining history. This module provides
both, as COMPANIONS to DSR -- not replacements.

Inputs are per-family p-values (e.g., MCPT p-values, or 1 - DSR as a
rough proxy -- label which was used in the report).
"""

import numpy as np


def benjamini_hochberg(p_values, q=0.05):
    """
    BH step-up procedure controlling FDR at level q.

    p_values: list/array of p-values, one per tested hypothesis/family.
    Returns dict with a boolean 'discoveries' mask (aligned to input
    order), the largest rejected rank k, and the adjusted threshold.

    Interpretation for reports: among the hypotheses flagged True,
    the EXPECTED fraction of false discoveries is <= q. This answers
    "how many of my claimed edges are likely real" rather than
    "is this single one real".
    """
    p = np.asarray(p_values, dtype=float)
    if p.ndim != 1 or len(p) == 0:
        raise ValueError("p_values must be a non-empty 1D sequence")
    if np.any(~np.isfinite(p)) or np.any(p < 0) or np.any(p > 1):
        raise ValueError("p_values must be finite and within [0, 1]")
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    thresh = q * (np.arange(1, m + 1) / m)
    passed = ranked <= thresh
    k = int(np.max(np.nonzero(passed)[0]) + 1) if passed.any() else 0
    discoveries = np.zeros(m, dtype=bool)
    if k > 0:
        discoveries[order[:k]] = True
    return {
        "discoveries": discoveries,
        "n_discoveries": int(discoveries.sum()),
        "k": k,
        "critical_p": float(thresh[k - 1]) if k > 0 else 0.0,
        "q": q,
        "m_hypotheses": m,
    }


def harvey_liu_zhu_hurdle(sharpe_annual, n_years, hurdle_t=3.0):
    """
    Check an annualized Sharpe against the Harvey-Liu-Zhu raised t-hurdle.

    t ~= SR_annual * sqrt(n_years); the traditional t>2 hurdle is judged
    too lax given decades of collective data mining -- HLZ recommend
    t >= 3.0 for newly claimed effects.

    Returns the implied t-stat, the minimum annual Sharpe needed to clear
    the hurdle at this sample length, and a pass flag. This is a blunt
    instrument (assumes IID, ignores skew/kurtosis) -- use it as a sanity
    gate alongside DSR, never as the sole criterion.
    """
    if n_years <= 0:
        raise ValueError("n_years must be positive")
    t_stat = float(sharpe_annual * np.sqrt(n_years))
    sr_needed = float(hurdle_t / np.sqrt(n_years))
    return {
        "t_stat": t_stat,
        "hurdle_t": hurdle_t,
        "sr_annual_needed": sr_needed,
        "passes": bool(t_stat >= hurdle_t),
    }


if __name__ == "__main__":
    print("=== multiple_testing smoke test ===")
    # 5 families: two real-looking, three noise
    ps = [0.001, 0.012, 0.30, 0.55, 0.80]
    res = benjamini_hochberg(ps, q=0.05)
    print(f"  BH: {res['n_discoveries']} discoveries of {res['m_hypotheses']} "
          f"(critical p={res['critical_p']:.4f})")
    assert res["n_discoveries"] == 2
    hlz = harvey_liu_zhu_hurdle(1.5, 5.5)
    print(f"  HLZ: SR 1.5 over 5.5y -> t={hlz['t_stat']:.2f} "
          f"passes={hlz['passes']} (need SR>={hlz['sr_annual_needed']:.2f})")
    assert hlz["passes"]
    print("  OK")
