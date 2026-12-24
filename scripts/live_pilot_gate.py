"""
Live pilot gate: do real fills cost what the backtest assumed?

WHY THIS FILE EXISTS: demo accounts do not reproduce real slippage, so a
strategy can pass every backtest and paper-trading check and still lose its
whole edge to execution. A pilot with the smallest tradeable size measures the
one number nothing else can. This module turns its fills into a decision:
scale up, keep measuring, or stop.

HONEST LIMITATION: the interval treats fills as independent, but fills from
one rebalance share the same market, so it is too narrow. Pilot size also
measures spread and latency, not the market impact of a larger order. This
gate judges COST only; use deployment_monitoring.py for edge decay.
"""
import numpy as np
from scipy.stats import t as student_t


def fill_cost_bps(side, signal_price, fill_price, fee_rate):
    """
    Cost of one fill in basis points of traded notional; positive = cost.

    side: +1 buy, -1 sell. signal_price: the price the backtest would have
    used. fee_rate: fee actually charged, e.g. 0.00055.
    """
    if side not in (1, -1):
        raise ValueError("side must be +1 or -1.")
    if signal_price <= 0 or fill_price <= 0:
        raise ValueError("prices must be positive.")
    return (side * (fill_price / signal_price - 1) + fee_rate) * 1e4


def breakeven_cost_bps(gross_return_per_period, turnover_per_period):
    """Cost per unit of traded notional at which the edge is exactly zero."""
    if turnover_per_period <= 0:
        raise ValueError("turnover_per_period must be positive.")
    return gross_return_per_period / turnover_per_period * 1e4


def pilot_cost_gate(costs_bps, breakeven_bps, max_cost_bps=None, min_fills=30,
                    confidence=0.95):
    """
    max_cost_bps: highest acceptable average cost, fixed BEFORE the pilot.
                  Default: half the break-even cost, matching the half-edge
                  decision case in goal_ruin_sim.

    Verdicts:
      stop                even the low end of the interval is at or above
                          break-even
      insufficient_sample fewer than min_fills and not already hopeless
      scale_up            the high end is within max_cost_bps
      keep_measuring      anything else
    """
    c = np.asarray(costs_bps, dtype=float)
    if c.ndim != 1 or len(c) < 2 or not np.isfinite(c).all():
        raise ValueError("need at least 2 finite fill costs.")
    limit = breakeven_bps / 2 if max_cost_bps is None else float(max_cost_bps)
    if breakeven_bps > 0 and limit >= breakeven_bps:
        raise ValueError("max_cost_bps must be below break-even.")
    n, mean = len(c), float(c.mean())
    half = float(student_t.ppf(0.5 + confidence / 2, n - 1)
                 * c.std(ddof=1) / np.sqrt(n))
    low, high = mean - half, mean + half
    if breakeven_bps <= 0 or low >= breakeven_bps:
        verdict = "stop"
    elif n < min_fills:
        verdict = "insufficient_sample"
    elif high <= limit:
        verdict = "scale_up"
    else:
        verdict = "keep_measuring"
    return {"verdict": verdict, "n_fills": n, "mean_cost_bps": mean,
            "ci_low": low, "ci_high": high, "breakeven_bps": breakeven_bps,
            "max_cost_bps": limit}


if __name__ == "__main__":
    print("=== live_pilot_gate smoke test ===")
    rng = np.random.default_rng(0)
    be = breakeven_cost_bps(0.0040, 2.0)
    print(f"  break-even {be:.0f} bps")
    for label, mu in (("cheap", 7), ("borderline", 12), ("expensive", 30)):
        print(f"  {label}:", pilot_cost_gate(rng.normal(mu, 6, 40), be)["verdict"])
    print("  OK")
