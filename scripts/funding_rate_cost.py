"""
Perpetual-futures funding rate cost model.

WHY THIS FILE EXISTS: the square-root market impact model in
market_impact_cost.py and a flat fee% both ignore a cost term that is
UNIQUE to crypto perpetual swaps: periodic funding payments (typically
every 8 hours) exchanged between longs and shorts. For intraday-to-swing
strategies whose holding periods span multiple settlement times, the
accumulated funding P&L can be a larger source of backtest-vs-live
divergence than market impact itself. A backtest that uses spot prices
(or ignores funding) but deploys on perps has a structural gap that this
module quantifies.

Sign convention (Binance-style):
  funding rate > 0  -> longs PAY shorts
  funding rate < 0  -> shorts PAY longs
A LONG position at a settlement with rate r pays  r * notional.
A SHORT position at a settlement with rate r RECEIVES r * notional.

Settlement inclusion convention: a position pays/receives funding at
settlement time t if it is open at that instant, i.e. entry_time < t and
t <= exit_time is NOT used -- we use entry_time < t <= exit_time is also
ambiguous at the exit boundary. The convention implemented here is:
    entry_time < t <= exit_time  -> position is charged at t
Rationale: exchanges charge positions that exist AT the settlement
timestamp; a position opened exactly at t was not held over the
preceding interval but is typically still charged if open at t, however
backtests cannot know intra-second ordering -- we pick the conservative
side for typical trend-following (a trade opened at t pays nothing extra
at its own entry instant, a trade closed exactly at t is charged one
final time). The choice must be DISCLOSED in the report; for holding
periods >> 8h the boundary choice changes results negligibly.

All timestamps are plain numbers (e.g. epoch seconds or milliseconds --
any monotone numeric unit, as long as trades and funding events use the
SAME unit). This avoids timezone/parsing bugs, which the funding-data
literature flags as a leading source of silent errors.
"""

import numpy as np

SETTLEMENTS_PER_DAY_DEFAULT = 3  # 8-hour funding cycle


def funding_pnl_for_trade(entry_time, exit_time, direction, notional,
                          funding_times, funding_rates):
    """
    Funding P&L (positive = credited to the trader) for one trade.

    direction: +1 long, -1 short.
    notional:  position notional in quote currency (assumed constant over
               the trade; for strategies with pyramiding, split the trade
               into constant-notional segments and call this per segment).
    funding_times/funding_rates: full historical settlement series.
    """
    if direction not in (1, -1):
        raise ValueError("direction must be +1 (long) or -1 (short)")
    if exit_time <= entry_time:
        raise ValueError("exit_time must be after entry_time")
    if notional < 0:
        raise ValueError("notional must be non-negative")
    t = np.asarray(funding_times, dtype=float)
    r = np.asarray(funding_rates, dtype=float)
    if t.shape != r.shape:
        raise ValueError("funding_times and funding_rates length mismatch")
    mask = (t > entry_time) & (t <= exit_time)
    # long pays when rate>0  ->  pnl = -direction * rate * notional
    return float(np.sum(-direction * r[mask] * notional)), int(mask.sum())


def funding_pnl_for_trades(trades, funding_times, funding_rates):
    """
    Aggregate funding P&L across a trade list.

    trades: iterable of dicts with keys
            entry_time, exit_time, direction (+1/-1), notional.
    Returns totals plus per-trade breakdown so the report can show which
    trades were most funding-exposed.
    """
    per_trade = []
    total = 0.0
    total_events = 0
    for i, tr in enumerate(trades):
        pnl, n_events = funding_pnl_for_trade(
            tr["entry_time"], tr["exit_time"], tr["direction"],
            tr["notional"], funding_times, funding_rates)
        per_trade.append({"trade_index": i, "funding_pnl": pnl,
                          "n_settlements": n_events})
        total += pnl
        total_events += n_events
    return {
        "total_funding_pnl": total,
        "total_settlements_charged": total_events,
        "per_trade": per_trade,
    }


def flat_funding_assumption_pnl(trades, assumed_rate_per_settlement,
                                settlement_interval):
    """
    Fallback when no historical funding series is available: approximate
    funding P&L using a single assumed average rate per settlement.

    settlement_interval must be in the SAME time unit as the trade
    timestamps (e.g. 8*3600 if timestamps are epoch seconds).

    This is a crude approximation -- funding rates cluster and spike in
    exactly the trending regimes breakout strategies profit from, so the
    flat assumption can materially understate costs for trend-following
    longs in bull runs. Any report using this fallback must label the
    number as "assumed flat funding, uncalibrated", never present it as
    modeled from history.
    """
    if settlement_interval <= 0:
        raise ValueError("settlement_interval must be positive")
    total = 0.0
    for tr in trades:
        held = tr["exit_time"] - tr["entry_time"]
        if held <= 0:
            raise ValueError("trade with non-positive holding period")
        n_settlements = held / settlement_interval
        total += -tr["direction"] * assumed_rate_per_settlement \
            * tr["notional"] * n_settlements
    return float(total)


def funding_cost_summary(gross_pnl, funding_result):
    """
    Contextualize funding P&L against gross strategy P&L for the report.
    Returns the ratio |funding| / |gross| and a flag when funding is a
    material fraction (>10%) of gross P&L -- the threshold is a reporting
    heuristic, not a statistical test, and should be described as such.
    """
    f = funding_result["total_funding_pnl"]
    if gross_pnl == 0:
        ratio = float("inf") if f != 0 else 0.0
    else:
        ratio = abs(f) / abs(gross_pnl)
    return {
        "funding_pnl": f,
        "gross_pnl": gross_pnl,
        "funding_to_gross_ratio": ratio,
        "material": bool(ratio > 0.10),
    }


if __name__ == "__main__":
    print("=== funding_rate_cost smoke test ===")
    HOUR = 3600.0
    # settlements every 8h at rate +0.01% (longs pay)
    times = np.arange(0, 40 * HOUR, 8 * HOUR)  # t=0,8h,16h,24h,32h
    rates = np.full(times.shape, 0.0001)

    # long 10_000 notional held from t=1h to t=25h -> settlements at 8h,16h,24h
    pnl, n = funding_pnl_for_trade(1 * HOUR, 25 * HOUR, +1, 10_000, times, rates)
    print(f"  long pays over 3 settlements: pnl={pnl:.4f}, n={n}")
    assert n == 3 and abs(pnl - (-3.0)) < 1e-9  # -0.0001*10000*3

    # short over same window receives the same amount
    pnl_s, _ = funding_pnl_for_trade(1 * HOUR, 25 * HOUR, -1, 10_000, times, rates)
    assert abs(pnl_s - 3.0) < 1e-9

    trades = [
        {"entry_time": 1 * HOUR, "exit_time": 25 * HOUR, "direction": 1,
         "notional": 10_000},
        {"entry_time": 2 * HOUR, "exit_time": 6 * HOUR, "direction": 1,
         "notional": 5_000},  # intraday, no settlement crossed
    ]
    agg = funding_pnl_for_trades(trades, times, rates)
    print(f"  aggregate: {agg['total_funding_pnl']:.4f} over "
          f"{agg['total_settlements_charged']} settlements")
    assert agg["per_trade"][1]["n_settlements"] == 0

    flat = flat_funding_assumption_pnl(trades, 0.0001, 8 * HOUR)
    print(f"  flat-assumption approximation: {flat:.4f}")
    summ = funding_cost_summary(100.0, agg)
    print(f"  ratio vs gross pnl 100: {summ['funding_to_gross_ratio']:.3f} "
          f"material={summ['material']}")
    print("  OK")
