"""
Data and implementation robustness gate.

WHY THIS FILE EXISTS: DSR and PBO correct for how many parameters were tried.
They cannot see a biased input. A strategy that this pipeline had conditionally
passed turned from a gain to a loss per period once it was rerun on a complete
universe and averaged over every rebalance start. The report template only
asked "is there survivorship bias?" in its limitations section, and a listed
question without a script gets skipped (the v10 and v13 lesson). Here a check
that was not run counts as not passed.

Four checks, all on 1x NET returns of the SAME frozen rules:
  universe: point-in-time universe including delisted symbols
  offsets:  every possible rebalance start (rebalance timing luck,
            Hoffstein, Sibears & Faber 2019)
  delays:   execution later than the signal
  costs:    cost multiples

HONEST LIMITATION: the default thresholds are heuristics, not calibrated.
Fix them in the hypothesis registration before looking at results.
"""
import numpy as np

CHECKS = ("universe", "offsets", "delays", "costs")


def geometric_mean_return(returns):
    """Per-period compound growth; -1.0 once a period loses everything."""
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 10:
        raise ValueError(f"only {len(r)} returns -- too few to judge.")
    if (r <= -1).any():
        return -1.0
    return float(np.expm1(np.log1p(r).mean()))


def offset_summary(returns_by_offset):
    """Dispersion caused only by the choice of rebalance start."""
    if len(returns_by_offset) < 2:
        raise ValueError("need at least 2 rebalance offsets.")
    geo = {k: geometric_mean_return(v) for k, v in returns_by_offset.items()}
    v = np.array(list(geo.values()))
    return {"by_offset": geo, "mean": float(v.mean()), "min": float(v.min()),
            "max": float(v.max()), "timing_luck_std": float(v.std(ddof=1)),
            "share_positive": float((v > 0).mean())}


def _result(passed, detail):
    return {"status": "pass" if passed else "fail", "detail": detail}


def _stress(series_by_level, base, level, min_retention):
    if base not in series_by_level or level not in series_by_level:
        return {"status": "missing",
                "detail": f"needs both level {base} and level {level}"}
    g0 = geometric_mean_return(series_by_level[base])
    g1 = geometric_mean_return(series_by_level[level])
    kept = g1 / g0 if g0 > 0 else np.nan
    return _result(g0 > 0 and g1 > 0 and kept >= min_retention,
                   {"base": g0, "stressed": g1, "retention": kept})


def robustness_gate(universe=None, offsets=None, delays=None, costs=None,
                    not_applicable=None, min_share_positive=0.7,
                    min_retention=0.5):
    """
    universe: {"full": returns, optional "survivors": returns}
    offsets:  {offset: returns}, all possible starts, not a selection
    delays:   {0: returns, 1: returns, ...} bars of extra delay
    costs:    {1: returns, 2: returns, ...} cost multiples
    not_applicable: {check: reason}, e.g. {"offsets": "event driven"}

    Verdict: "fail" if any check fails, "incomplete" if any is missing, else
    "pass".
    """
    not_applicable = dict(not_applicable or {})
    given = {"universe": universe, "offsets": offsets, "delays": delays,
             "costs": costs}
    for name, reason in not_applicable.items():
        if name not in CHECKS:
            raise ValueError(f"unknown check '{name}'.")
        if not str(reason or "").strip():
            raise ValueError(f"'{name}' needs a reason to be waived.")
        if given[name] is not None:
            raise ValueError(f"'{name}' has data and is also waived.")
    checks = {}
    for name in CHECKS:
        data = given[name]
        if name in not_applicable:
            checks[name] = {"status": "not_applicable",
                            "detail": not_applicable[name]}
        elif not data:
            checks[name] = {"status": "missing", "detail": "check was not run"}
        elif name == "universe":
            if "full" not in data:
                checks[name] = {"status": "missing",
                                "detail": "needs the 'full' universe"}
                continue
            detail = {"full": geometric_mean_return(data["full"])}
            if "survivors" in data:
                detail["survivors"] = geometric_mean_return(data["survivors"])
                detail["bias"] = detail["survivors"] - detail["full"]
            checks[name] = _result(detail["full"] > 0, detail)
        elif name == "offsets":
            s = offset_summary(data)
            checks[name] = _result(
                s["mean"] > 0 and s["share_positive"] >= min_share_positive, s)
        elif name == "delays":
            checks[name] = _stress(data, 0, 1, min_retention)
        else:
            checks[name] = _stress(data, 1, 2, min_retention)
    states = {c["status"] for c in checks.values()}
    verdict = ("fail" if "fail" in states
               else "incomplete" if "missing" in states else "pass")
    return {"verdict": verdict, "checks": checks}


if __name__ == "__main__":
    print("=== robustness_gate smoke test ===")
    rng = np.random.default_rng(0)
    good = rng.normal(0.004, 0.03, 600)
    res = robustness_gate(universe={"full": good},
                          offsets={k: good + rng.normal(0, .002, 600)
                                   for k in range(7)},
                          delays={0: good, 1: good - 0.0005},
                          costs={1: good, 2: good - 0.0007})
    print("  all four supplied:", res["verdict"])
    print("  universe only:", robustness_gate(universe={"full": good})["verdict"])
    print("  OK")
