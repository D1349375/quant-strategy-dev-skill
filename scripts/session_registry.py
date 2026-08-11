"""
Cross-session strategy test registry -- a persistent "statistical ledger".

WHY THIS FILE EXISTS: every DSR/PBO correction in this skill counts only
the parameter combinations tested WITHIN a single run of the pipeline.
If the same core strategy logic is iterated across multiple sessions
(v1 with one ATR mode, v2 with another, each getting its own "independent"
report), the true number of trials against the same data is the CUMULATIVE
count -- but each report's DSR denominator only reflects its own batch.
That is the classic multiple-comparisons problem disguised as a series of
single comparisons. This registry accumulates trial counts across runs so
Step 6 can feed the cumulative number into DSR instead of the per-run one.

HONEST LIMITATION (do not hide this from the user): the registry is a
local JSON file keyed by a user-declared strategy family name. It cannot
detect that two runs belong to the same family if the user names them
differently, and it cannot follow the user across machines or deleted
files. Continuity depends on the user cooperating; the report must state
whether cumulative counts were available or not.

Usage pattern (Step 6):
    from session_registry import register_run, cumulative_trials
    register_run(path, family="btc-donchian-breakout",
                 variant="v3 ATR trailing", n_combinations=40,
                 date="2026-07-18", data_range="2022-01..2026-06")
    cum = cumulative_trials(path, family="btc-donchian-breakout")
    # feed cum["total_combinations"] into dsr.deflated_sharpe_ratio(...)
"""

import json
import os
from datetime import date as _date

REGISTRY_VERSION = 1


def _empty_registry():
    return {"registry_version": REGISTRY_VERSION, "runs": []}


def load_registry(path):
    """Load the registry JSON, returning an empty structure if absent."""
    if not os.path.exists(path):
        return _empty_registry()
    with open(path, "r", encoding="utf-8") as f:
        reg = json.load(f)
    if "runs" not in reg or not isinstance(reg["runs"], list):
        raise ValueError(
            f"Registry file {path} exists but has no valid 'runs' list -- "
            "refusing to silently overwrite it. Inspect the file manually."
        )
    return reg


def register_run(path, family, variant, n_combinations, date=None,
                 data_range=None, notes=None):
    """
    Append one pipeline run to the registry and persist it.

    family:          user-declared strategy family key. Runs that test
                     variations of the SAME core idea must share this key --
                     this is a user honesty dependency, state it in reports.
    variant:         short human description of what changed this run.
    n_combinations:  raw number of parameter combinations tested in Step 5
                     (n_raw, not an effective-trials estimate -- keep the
                     ledger in raw, conservative units).
    date:            ISO date string; defaults to today.
    data_range:      which historical range was used (overlapping ranges
                     across runs are what makes trials cumulative; disjoint
                     ranges weaken the accumulation argument -- record it
                     so the report can reason about this).
    """
    n_combinations = int(n_combinations)
    if n_combinations <= 0:
        raise ValueError("n_combinations must be a positive integer")
    if not family or not str(family).strip():
        raise ValueError("family must be a non-empty strategy family key")
    reg = load_registry(path)
    entry = {
        "family": str(family).strip(),
        "variant": str(variant),
        "n_combinations": n_combinations,
        "date": date or _date.today().isoformat(),
        "data_range": data_range,
        "notes": notes,
    }
    reg["runs"].append(entry)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)
    return entry


def register_hypothesis(path, family, mechanism, prediction,
                        planned_combinations, success_criteria, date=None):
    """
    v11: PRE-REGISTER a hypothesis BEFORE running any backtest on it
    (theory-first protocol, after Arnott-Harvey-Markowitz 2019).

    mechanism:            WHY should this make money -- who is on the
                          other side of the trade and why do they keep
                          paying? A hypothesis without a mechanism is a
                          data-mining expedition; record it honestly.
    prediction:           what the backtest should show if the mechanism
                          is real (direction, rough magnitude).
    planned_combinations: grid size committed to IN ADVANCE. Running more
                          than this later must be visible as a violation.
    success_criteria:     the pass/fail thresholds, decided now, e.g.
                          "OOS WF positive AND PBO<30% AND MDD<60%".

    Step 5 must refuse to run a grid for a family whose latest hypothesis
    entry is missing -- that refusal is the enforcement mechanism.
    """
    if not str(mechanism).strip() or not str(success_criteria).strip():
        raise ValueError("mechanism and success_criteria must be non-empty "
                         "-- an empty pre-registration defeats its purpose")
    reg = load_registry(path)
    reg.setdefault("hypotheses", [])
    entry = {
        "family": str(family).strip(),
        "mechanism": str(mechanism),
        "prediction": str(prediction),
        "planned_combinations": int(planned_combinations),
        "success_criteria": str(success_criteria),
        "date": date or _date.today().isoformat(),
    }
    reg["hypotheses"].append(entry)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)
    return entry


def get_hypothesis(path, family):
    """Latest pre-registered hypothesis for a family, or None."""
    reg = load_registry(path)
    fam = str(family).strip()
    entries = [h for h in reg.get("hypotheses", [])
               if h.get("family") == fam]
    return entries[-1] if entries else None


def cumulative_trials(path, family):
    """
    Cumulative trial count for one strategy family across all recorded runs.

    Returns a dict with the total, per-run breakdown, and the distinct data
    ranges involved. The TOTAL is what Step 6 should feed into DSR as the
    conservative n_trials when the runs overlap the same historical data.
    """
    reg = load_registry(path)
    fam = str(family).strip()
    runs = [r for r in reg["runs"] if r.get("family") == fam]
    return {
        "family": fam,
        "n_runs": len(runs),
        "total_combinations": sum(r["n_combinations"] for r in runs),
        "runs": runs,
        "data_ranges": sorted({str(r.get("data_range")) for r in runs}),
    }


def summarize_registry(path):
    """Per-family totals for the whole ledger (for report appendices)."""
    reg = load_registry(path)
    families = {}
    for r in reg["runs"]:
        fam = r.get("family", "<missing>")
        families.setdefault(fam, {"n_runs": 0, "total_combinations": 0})
        families[fam]["n_runs"] += 1
        families[fam]["total_combinations"] += r["n_combinations"]
    return families


if __name__ == "__main__":
    import tempfile

    print("=== session_registry smoke test ===")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "registry.json")
        register_run(p, "btc-breakout", "v1 baseline", 40,
                     date="2026-07-01", data_range="2022-01..2026-06")
        register_run(p, "btc-breakout", "v2 ATR filter", 25,
                     date="2026-07-10", data_range="2022-01..2026-06")
        register_run(p, "eth-meanrev", "v1", 30, date="2026-07-12")
        cum = cumulative_trials(p, "btc-breakout")
        print(f"  btc-breakout: {cum['n_runs']} runs, "
              f"{cum['total_combinations']} cumulative combinations")
        assert cum["total_combinations"] == 65
        assert cumulative_trials(p, "eth-meanrev")["total_combinations"] == 30
        assert cumulative_trials(p, "unknown")["total_combinations"] == 0
        print("  summary:", summarize_registry(p))
    print("  OK")
