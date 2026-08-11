import numpy as np
import pytest

from funding_rate_cost import (
    flat_funding_assumption_pnl,
    funding_cost_summary,
    funding_pnl_for_trade,
    funding_pnl_for_trades,
)

HOUR = 3600.0


@pytest.fixture
def eight_hour_series():
    times = np.arange(0, 100 * HOUR, 8 * HOUR)
    rates = np.full(times.shape, 0.0001)  # +0.01%: longs pay
    return times, rates


def test_long_pays_positive_funding(eight_hour_series):
    times, rates = eight_hour_series
    pnl, n = funding_pnl_for_trade(1 * HOUR, 25 * HOUR, +1, 10_000,
                                   times, rates)
    assert n == 3  # settlements at 8h, 16h, 24h
    assert pnl == pytest.approx(-3.0)  # -0.0001 * 10000 * 3


def test_short_receives_positive_funding(eight_hour_series):
    times, rates = eight_hour_series
    pnl, n = funding_pnl_for_trade(1 * HOUR, 25 * HOUR, -1, 10_000,
                                   times, rates)
    assert n == 3
    assert pnl == pytest.approx(3.0)


def test_negative_funding_reverses_direction(eight_hour_series):
    times, _ = eight_hour_series
    rates = np.full(times.shape, -0.0002)  # shorts pay
    pnl_long, _ = funding_pnl_for_trade(1 * HOUR, 25 * HOUR, +1, 10_000,
                                        times, rates)
    pnl_short, _ = funding_pnl_for_trade(1 * HOUR, 25 * HOUR, -1, 10_000,
                                         times, rates)
    assert pnl_long == pytest.approx(6.0)
    assert pnl_short == pytest.approx(-6.0)


def test_intraday_trade_crossing_no_settlement_pays_nothing(eight_hour_series):
    times, rates = eight_hour_series
    pnl, n = funding_pnl_for_trade(9 * HOUR, 15 * HOUR, +1, 10_000,
                                   times, rates)
    assert n == 0
    assert pnl == 0.0


def test_boundary_convention_entry_at_settlement_excluded(eight_hour_series):
    # entry exactly AT a settlement time: that settlement not charged
    times, rates = eight_hour_series
    pnl, n = funding_pnl_for_trade(8 * HOUR, 17 * HOUR, +1, 10_000,
                                   times, rates)
    assert n == 1  # only 16h


def test_boundary_convention_exit_at_settlement_included(eight_hour_series):
    times, rates = eight_hour_series
    pnl, n = funding_pnl_for_trade(9 * HOUR, 16 * HOUR, +1, 10_000,
                                   times, rates)
    assert n == 1  # 16h charged


def test_variable_rates_summed_correctly():
    times = np.array([8 * HOUR, 16 * HOUR, 24 * HOUR])
    rates = np.array([0.0001, -0.0003, 0.0005])
    pnl, n = funding_pnl_for_trade(0.0, 30 * HOUR, +1, 10_000, times, rates)
    assert n == 3
    assert pnl == pytest.approx(-(0.0001 - 0.0003 + 0.0005) * 10_000)


def test_aggregate_matches_sum_of_trades(eight_hour_series):
    times, rates = eight_hour_series
    trades = [
        {"entry_time": 1 * HOUR, "exit_time": 25 * HOUR, "direction": 1,
         "notional": 10_000},
        {"entry_time": 2 * HOUR, "exit_time": 6 * HOUR, "direction": 1,
         "notional": 5_000},
        {"entry_time": 10 * HOUR, "exit_time": 50 * HOUR, "direction": -1,
         "notional": 3_000},
    ]
    agg = funding_pnl_for_trades(trades, times, rates)
    manual = sum(
        funding_pnl_for_trade(t["entry_time"], t["exit_time"], t["direction"],
                              t["notional"], times, rates)[0]
        for t in trades
    )
    assert agg["total_funding_pnl"] == pytest.approx(manual)
    assert agg["per_trade"][1]["n_settlements"] == 0


def test_invalid_inputs_rejected(eight_hour_series):
    times, rates = eight_hour_series
    with pytest.raises(ValueError):
        funding_pnl_for_trade(0, 10, 0, 100, times, rates)  # bad direction
    with pytest.raises(ValueError):
        funding_pnl_for_trade(10, 10, 1, 100, times, rates)  # zero duration
    with pytest.raises(ValueError):
        funding_pnl_for_trade(0, 10, 1, -100, times, rates)  # negative notional
    with pytest.raises(ValueError):
        funding_pnl_for_trade(0, 10, 1, 100, times[:-1], rates)  # mismatch


def test_flat_assumption_scales_with_holding_period():
    trades = [{"entry_time": 0.0, "exit_time": 24 * HOUR, "direction": 1,
               "notional": 10_000}]
    flat = flat_funding_assumption_pnl(trades, 0.0001, 8 * HOUR)
    assert flat == pytest.approx(-3.0)  # 3 settlement intervals


def test_summary_material_flag():
    res = {"total_funding_pnl": -15.0}
    summ = funding_cost_summary(100.0, res)
    assert summ["material"] is True
    assert summ["funding_to_gross_ratio"] == pytest.approx(0.15)
    summ2 = funding_cost_summary(1000.0, res)
    assert summ2["material"] is False


def test_summary_zero_gross_pnl_no_crash():
    assert funding_cost_summary(
        0.0, {"total_funding_pnl": 0.0})["funding_to_gross_ratio"] == 0.0
    assert funding_cost_summary(
        0.0, {"total_funding_pnl": -1.0})["funding_to_gross_ratio"] == float("inf")
