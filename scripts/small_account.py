"""
Small-account feasibility: exchange order limits, liquidation distance, fee drag.

WHY THIS FILE EXISTS: a backtest sizes positions in fractions of equity and
never notices that a real order can be rejected or rounded. With a few hundred
dollars that is not a detail: a position split three ways can fall below the
exchange minimum, quantity rounding can change the real leverage, and an
account that has halved may be unable to trade the strategy at all.

HONEST SCOPE: this module holds NO built-in exchange limits. Minimum quantity,
quantity step, minimum notional and maintenance margin rate (mmr) differ per
symbol and change over time; read them from the exchange's instrument endpoint
on the day and pass them in. The liquidation distance uses the lowest
risk-limit tier and one position, and ignores liquidation fees.
"""
import math

_EPS = 1e-9


def liquidation_distance(leverage, mmr, side="short"):
    """
    Adverse price move (positive fraction) that triggers liquidation when the
    margin is position_value / leverage:

        long:  (1/L - mmr) / (1 - mmr)
        short: (1/L - mmr) / (1 + mmr)

    "short" is the default because it is the smaller, more conservative one.
    """
    if leverage <= 0:
        raise ValueError("leverage must be positive.")
    if not 0 <= mmr < 1:
        raise ValueError("mmr must be in [0, 1).")
    if side not in ("long", "short"):
        raise ValueError("side must be 'long' or 'short'.")
    room = 1.0 / leverage - mmr
    if room <= 0:
        raise ValueError(
            f"leverage {leverage} is not possible with mmr {mmr}: the position "
            "would be liquidated the moment it is opened.")
    return room / ((1 - mmr) if side == "long" else (1 + mmr))


def _check_instrument(inst):
    for key in ("price", "qty_step", "min_qty", "min_notional"):
        if key not in inst:
            raise ValueError(f"instrument is missing '{key}'")
    if inst["price"] <= 0 or inst["qty_step"] <= 0:
        raise ValueError("price and qty_step must be positive.")
    if inst["min_qty"] < 0 or inst["min_notional"] < 0:
        raise ValueError("min_qty and min_notional cannot be negative.")


def check_order(equity, weight, leverage, instrument):
    """
    Would the exchange accept this position, and how far is the size (always
    rounded down to a valid step) from the target?

    weight:     share of (equity * leverage) given to this instrument, (0, 1]
    instrument: dict with price, qty_step, min_qty, min_notional (and,
                optionally, symbol)
    """
    _check_instrument(instrument)
    if not 0 < weight <= 1:
        raise ValueError("weight must be in (0, 1].")
    if equity < 0 or leverage <= 0:
        raise ValueError("equity cannot be negative; leverage must be positive.")
    price, step = instrument["price"], instrument["qty_step"]
    target = equity * leverage * weight
    qty = math.floor(target / price / step + _EPS) * step
    notional = qty * price
    reasons = []
    if qty <= 0 or qty < instrument["min_qty"] * (1 - _EPS):
        reasons.append("below_min_qty")
    if notional < instrument["min_notional"] * (1 - _EPS):
        reasons.append("below_min_notional")
    return {"symbol": instrument.get("symbol"), "target_notional": target,
            "qty": qty, "actual_notional": notional,
            "size_error": 1 - notional / target if target > 0 else 1.0,
            # One step relative to the target: how much the real size can
            # drift as price and equity move, even if today's fit is exact.
            "step_share": step * price / target if target > 0 else math.inf,
            "ok": not reasons, "reasons": reasons}


def min_tradeable_equity(weight, leverage, instrument):
    """Smallest equity at which the exchange still accepts this position."""
    _check_instrument(instrument)
    if not 0 < weight <= 1 or leverage <= 0:
        raise ValueError("invalid weight or leverage.")
    price, step = instrument["price"], instrument["qty_step"]
    min_steps = max(
        math.ceil(instrument["min_qty"] / step - _EPS),
        math.ceil(instrument["min_notional"] / price / step - _EPS), 1)
    return min_steps * step * price / (weight * leverage)


def account_feasibility(equity, floor_multiple, leverage, positions,
                        coarse_step_share=0.10):
    """
    Check every position at the starting equity AND at the stop-out floor. An
    account that can only trade while it is winning is not feasible.

    positions: list of (weight, instrument)
    coarse_step_share: above this, one quantity step is a large part of the
        position, so real leverage will wander from the simulated leverage.
    """
    if equity <= 0 or not 0 <= floor_multiple < 1:
        raise ValueError("equity must be positive; floor_multiple in [0, 1).")
    if not positions:
        raise ValueError("positions is empty.")
    if sum(w for w, _ in positions) > 1 + _EPS:
        raise ValueError("weights sum to more than 1; put gearing in leverage.")
    at_start = [check_order(equity, w, leverage, i) for w, i in positions]
    at_floor = [check_order(equity * floor_multiple, w, leverage, i)
                for w, i in positions]
    needed = max(min_tradeable_equity(w, leverage, i) for w, i in positions)
    if not all(o["ok"] for o in at_start):
        verdict = "not_tradeable"
    elif not all(o["ok"] for o in at_floor):
        verdict = "tradeable_only_before_drawdown"
    else:
        verdict = "tradeable"
    return {"verdict": verdict, "at_start": at_start, "at_floor": at_floor,
            "coarse_sizing": [o["symbol"] for o in at_start
                              if o["step_share"] > coarse_step_share],
            "min_tradeable_equity": needed,
            # Falling below this multiple strands the account, so it is the
            # lowest honest floor for goal_ruin_sim even if the user is
            # willing to lose everything.
            "min_tradeable_multiple": needed / equity}


def fee_drag(leverage, turnover_per_period, cost_rate, n_periods):
    """
    Share of equity consumed by costs alone over n_periods.

    turnover_per_period: traded notional / position notional (open plus close
                         of the whole position = 2.0)
    cost_rate:           fee + slippage per unit of traded notional
    """
    if min(leverage, turnover_per_period, cost_rate, n_periods) < 0:
        raise ValueError("inputs cannot be negative.")
    per_period = leverage * turnover_per_period * cost_rate
    if per_period >= 1:
        return 1.0
    return 1 - (1 - per_period) ** n_periods


if __name__ == "__main__":
    print("=== small_account smoke test ===")
    # Illustrative limits only -- always read the live ones.
    btc = {"symbol": "BTC", "price": 100_000, "qty_step": 0.001,
           "min_qty": 0.001, "min_notional": 5}
    alt = {"symbol": "ALT", "price": 2.0, "qty_step": 0.1,
           "min_qty": 0.1, "min_notional": 5}
    for name, inst in (("BTC", btc), ("ALT", alt)):
        res = account_feasibility(300, 0.5, 2, [(1.0, inst)])
        print(f"  {name}: {res['verdict']}, minimum equity "
              f"{res['min_tradeable_equity']:.0f}, "
              f"coarse sizing: {bool(res['coarse_sizing'])}")
    print(f"  5x long liquidated at -{liquidation_distance(5, .005, 'long'):.2%}")
    print(f"  daily full turnover, 3x, 7bp, 90 days: "
          f"{fee_drag(3, 2, 0.0007, 90):.1%} of equity")
    print("  OK")
