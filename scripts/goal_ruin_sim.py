"""
Goal-versus-ruin simulation: does the account double before it blows up?

WHY THIS FILE EXISTS: DSR, PBO and MCPT ask whether an edge is real. All three
are blind to leverage: multiplying every return by 10 leaves the Sharpe ratio,
and therefore DSR, unchanged. A strategy can pass them and still liquidate the
account in the first bad week. Whoever wants to "turn X into 2X within N
months" needs a different number: P(goal before ruin) by the deadline.

METHOD: stationary bootstrap (Politis & Romano 1994) of the strategy's own 1x
NET returns, replayed at each leverage until the goal, the floor, a
liquidation or the deadline. Every leverage and edge haircut replays the same
paths, so differences between rows are not simulation noise. Each run is
repeated with the edge cut in half and removed:
  - half edge is the decision case, because a backtested mean is an
    optimistic estimate (cf. Baker & McHale 2013 on shrinking bets under
    parameter uncertainty);
  - zero edge shows how much of P(goal) is just volatility. With no edge and
    no deadline, P(2x before 0.5x) is 1/3, not 0.

HONEST LIMITATIONS:
  - The bootstrap only replays what the sample contains. A crash worse than
    any in the sample cannot occur, so P(ruin) is a lower bound.
  - Without `mae`, moves inside a period are invisible and P(ruin) is
    understated further; the output says so.
  - Leverage is constant and reset every period at no extra cost. Browne
    (1999) shows the policy that maximizes P(goal by deadline) is dynamic and
    raises risk when behind schedule. That is deliberately not implemented:
    it buys goal probability with a larger chance of losing everything.
  - The default block length is the n^(1/3) rule of thumb, not the
    Politis-White automatic selection.
"""
import numpy as np

from small_account import liquidation_distance

DECISION_EDGE = 0.5


def stationary_bootstrap_indices(n_obs, n_paths, horizon, mean_block, rng):
    """Row index matrix (n_paths, horizon) with geometric block lengths."""
    if mean_block < 1:
        raise ValueError("mean_block must be >= 1.")
    idx = np.empty((n_paths, horizon), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n_obs, n_paths)
    for t in range(1, horizon):
        restart = rng.random(n_paths) < 1.0 / mean_block
        idx[:, t] = np.where(restart, rng.integers(0, n_obs, n_paths),
                             (idx[:, t - 1] + 1) % n_obs)
    return idx


def _first(mask):
    """First True column per row; the number of columns if there is none."""
    return np.where(mask.any(axis=1), mask.argmax(axis=1), mask.shape[1])


def _validate(returns, mae, goal, floor, horizon, leverages, edges):
    r = np.asarray(returns, dtype=float)
    if r.ndim != 1 or len(r) < 60:
        raise ValueError("need a 1D series of at least 60 returns.")
    if not np.isfinite(r).all():
        raise ValueError("returns contain NaN/inf; clean them first, dropping "
                         "them here would misalign returns and mae.")
    if mae is not None:
        mae = np.asarray(mae, dtype=float)
        if mae.shape != r.shape or not np.isfinite(mae).all():
            raise ValueError("mae must be finite and align with returns.")
        if (mae > 0).any():
            raise ValueError("mae is a loss: values must be <= 0.")
    if goal <= 1 or not 0 <= floor < 1 or horizon < 1:
        raise ValueError("need goal > 1, 0 <= floor < 1, horizon >= 1.")
    if not len(leverages) or min(leverages) <= 0:
        raise ValueError("leverages must be positive.")
    if not len(edges) or min(edges) < 0:
        raise ValueError("edge multipliers cannot be negative.")
    return r, mae


def goal_race_table(returns, leverages, goal, floor, horizon, mae=None,
                    mmr=0.005, edge_multipliers=(1.0, DECISION_EDGE, 0.0),
                    n_paths=10_000, mean_block=None, seed=0):
    """
    returns: per-period 1x NET returns (fees, slippage and funding included).
             Use out-of-sample returns, not the optimized in-sample segment.
    goal:    equity multiple to reach, e.g. 2.0
    floor:   equity multiple at which trading stops, e.g. 0.5. If the user
             accepts losing everything, pass
             small_account.account_feasibility()["min_tradeable_multiple"].
    horizon: deadline in periods
    mae:     worst intra-period P&L of the 1x position, <= 0, aligned with
             returns
    mmr:     maintenance margin rate; pass the live value for the symbol

    Conservative tie-breaks: the goal counts only at period close, and a
    period that touches both the floor and the goal counts as ruin.

    Returns {"rows": [...], "warnings": [...], "settings": {...}}. In each row
    p_goal + p_floor + p_liquidated + p_neither == 1.
    """
    leverages = [float(x) for x in np.atleast_1d(leverages)]
    edges = [float(x) for x in np.atleast_1d(edge_multipliers)]
    r, m = _validate(returns, mae, goal, floor, horizon, leverages, edges)
    liq_dist = {L: liquidation_distance(L, mmr) for L in leverages}
    n_obs, mean = len(r), r.mean()
    block = float(mean_block) if mean_block else max(1.0, round(n_obs ** (1 / 3)))
    rng = np.random.default_rng(seed)
    log_goal = np.log(goal)
    log_floor = np.log(floor) if floor > 0 else -np.inf

    parts = {(e, L): [] for e in edges for L in leverages}
    chunk = max(1, min(n_paths, 4_000_000 // horizon))
    for start in range(0, n_paths, chunk):
        size = min(chunk, n_paths - start)
        idx = stationary_bootstrap_indices(n_obs, size, horizon, block, rng)
        for e in edges:
            shifted = r - (1 - e) * mean
            close_r = shifted[idx]
            worst = np.minimum(shifted, 0.0 if m is None else m)[idx]
            for L in leverages:
                growth = np.log(np.maximum(1 + L * close_r, 1e-300))
                log_eq = np.cumsum(growth, axis=1)
                low = (log_eq - growth
                       + np.log(np.maximum(1 + L * worst, 1e-300)))
                t_goal = _first(log_eq >= log_goal)
                t_liq = _first(worst <= -liq_dist[L])
                t_floor = _first(low <= log_floor)
                end = np.exp(log_eq[:, -1])
                outcome = np.full(size, 3)              # neither
                won = t_goal < np.minimum(t_liq, t_floor)
                outcome[won] = 0
                liq = ~won & (t_liq < horizon) & (t_liq <= t_floor)
                outcome[liq] = 2
                stopped = ~won & ~liq & (t_floor < horizon)
                outcome[stopped] = 1
                rows_ = np.arange(size)
                end[won] = np.exp(log_eq[rows_[won], t_goal[won]])
                end[stopped] = np.minimum(
                    floor, np.exp(log_eq[rows_[stopped], t_floor[stopped]]))
                end[liq] = 0.0
                parts[(e, L)].append((outcome, t_goal, end))

    rows = []
    for (e, L), chunks in parts.items():
        out, t_goal, end = (np.concatenate(x) for x in zip(*chunks))
        won = out == 0
        rows.append({
            "edge": e, "leverage": L,
            "p_goal": float(won.mean()),
            "p_floor": float((out == 1).mean()),
            "p_liquidated": float((out == 2).mean()),
            "p_neither": float((out == 3).mean()),
            "p_ruin": float(((out == 1) | (out == 2)).mean()),
            "median_periods_to_goal":
                float(np.median(t_goal[won]) + 1) if won.any() else np.nan,
            "median_final_multiple": float(np.median(end)),
            "mean_final_multiple": float(end.mean()),
        })
    luck = {row["leverage"]: row["p_goal"] for row in rows if row["edge"] == 0}
    for row in rows:
        # Goal probability the edge adds beyond pure volatility.
        row["edge_lift"] = (row["p_goal"] - luck[row["leverage"]]
                            if row["leverage"] in luck else np.nan)

    warnings = []
    if m is None:
        warnings.append("no_mae: moves inside a period are not modelled, so "
                        "liquidation and floor probabilities are understated")
    if n_obs < 3 * horizon:
        warnings.append(f"short_history: {n_obs} observations for a "
                        f"{horizon}-period horizon; paths mostly repeat the "
                        "same few episodes")
    if mean <= 0:
        warnings.append("non_positive_mean: the sample shows no edge; any "
                        "goal probability here is volatility, not skill")
    return {"rows": rows, "warnings": warnings,
            "settings": {"goal": goal, "floor": floor, "horizon": horizon,
                         "mmr": mmr, "mean_block": block, "n_paths": n_paths,
                         "seed": seed, "n_obs": n_obs,
                         "max_standard_error": 0.5 / np.sqrt(n_paths)}}


def choose_leverage(table, max_ruin_prob, decision_edge=DECISION_EDGE,
                    min_edge_lift=0.05):
    """
    Highest-P(goal) leverage whose P(ruin) stays inside the user's budget,
    judged on the haircut edge, never on the backtested one.

    max_ruin_prob must come from the user BEFORE the table is shown, the same
    way pass criteria are pre-registered. min_edge_lift (heuristic, not
    calibrated) rejects leverages where the goal is reached mostly by luck.
    """
    if not 0 <= max_ruin_prob < 1:
        raise ValueError("max_ruin_prob must be in [0, 1).")
    rows = [r for r in table["rows"] if r["edge"] == decision_edge]
    if not rows:
        raise ValueError(f"table has no rows for edge={decision_edge}.")
    if any(np.isnan(r["edge_lift"]) for r in rows):
        raise ValueError("table needs edge multiplier 0 to measure edge_lift.")
    within = [r for r in rows if r["p_ruin"] <= max_ruin_prob]
    if not within:
        return {"verdict": "ruin_budget_exceeded", "leverage": None,
                "row": min(rows, key=lambda r: r["p_ruin"])}
    skilled = [r for r in within if r["edge_lift"] >= min_edge_lift]
    if not skilled:
        return {"verdict": "goal_driven_by_luck", "leverage": None,
                "row": max(within, key=lambda r: r["p_goal"])}
    best = max(skilled, key=lambda r: r["p_goal"])
    return {"verdict": "ok", "leverage": best["leverage"], "row": best}


def format_table(table):
    """Markdown table for the report (all rows, no cherry-picking)."""
    lines = ["| 優勢假設 | 槓桿 | 先達標 | 碰停損線 | 強平 | 都沒發生 | "
             "優勢貢獻 | 期末倍數中位數 |", "|---|---|---|---|---|---|---|---|"]
    for r in table["rows"]:
        lines.append(
            f"| {r['edge']:.0%} | {r['leverage']:g}x | {r['p_goal']:.1%} | "
            f"{r['p_floor']:.1%} | {r['p_liquidated']:.1%} | "
            f"{r['p_neither']:.1%} | {r['edge_lift']:+.1%} | "
            f"{r['median_final_multiple']:.2f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print("=== goal_ruin_sim smoke test ===")
    rng = np.random.default_rng(1)
    x = 0.001 + 0.02 * rng.standard_t(4, 1500) / np.sqrt(2)
    t = goal_race_table(x, [1, 3, 5], goal=2, floor=0.5, horizon=365,
                        mae=np.minimum(x, 0) - 0.01, n_paths=2000)
    print(format_table(t))
    print("  choice:", choose_leverage(t, max_ruin_prob=0.35)["verdict"])
    print("  OK")
