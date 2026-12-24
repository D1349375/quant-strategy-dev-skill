import pytest

from small_account import (account_feasibility, check_order, fee_drag,
                           liquidation_distance, min_tradeable_equity)

BTC = {"symbol": "BTC", "price": 100_000, "qty_step": 0.001,
       "min_qty": 0.001, "min_notional": 5}
ALT = {"symbol": "ALT", "price": 2.0, "qty_step": 0.1, "min_qty": 0.1,
       "min_notional": 5}


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("leverage", [2, 5, 20])
def test_liquidation_distance_leaves_exactly_maintenance_margin(side, leverage):
    mmr, d = 0.005, liquidation_distance(leverage, 0.005, side)
    price = 1 - d if side == "long" else 1 + d
    assert 1 / leverage - d == pytest.approx(mmr * price)


def test_short_liquidates_sooner_than_long():
    assert (liquidation_distance(5, 0.005, "short")
            < liquidation_distance(5, 0.005, "long"))


def test_impossible_leverage_raises():
    with pytest.raises(ValueError):
        liquidation_distance(200, 0.005)


def test_order_rounds_down_never_up():
    o = check_order(190, 1.0, 1, BTC)  # target 0.0019 BTC
    assert o["qty"] == pytest.approx(0.001)
    assert o["size_error"] == pytest.approx(90 / 190)
    assert o["ok"]


def test_exact_step_is_not_lost_to_float_error():
    assert check_order(300, 1.0, 1, BTC)["qty"] == pytest.approx(0.003)


def test_rejection_reasons():
    assert "below_min_qty" in check_order(50, 1.0, 1, BTC)["reasons"]
    assert check_order(12, 1 / 3, 1, ALT)["reasons"] == ["below_min_notional"]


def test_min_tradeable_equity_is_the_boundary():
    for inst in (BTC, ALT):
        need = min_tradeable_equity(0.5, 2, inst)
        assert check_order(need, 0.5, 2, inst)["ok"]
        assert not check_order(need * 0.98, 0.5, 2, inst)["ok"]


def test_account_that_cannot_trade_after_drawdown():
    r = account_feasibility(150, 0.5, 1, [(1.0, BTC)])
    assert r["verdict"] == "tradeable_only_before_drawdown"
    assert r["min_tradeable_multiple"] == pytest.approx(100 / 150)
    assert r["coarse_sizing"] == ["BTC"]
    assert account_feasibility(50, 0.5, 1, [(1.0, BTC)])["verdict"] == "not_tradeable"
    ok = account_feasibility(300, 0.5, 1, [(1 / 3, ALT)] * 3)
    assert ok["verdict"] == "tradeable" and ok["coarse_sizing"] == []


def test_account_rejects_hidden_gearing():
    with pytest.raises(ValueError):
        account_feasibility(300, 0.5, 1, [(0.8, ALT), (0.8, ALT)])


def test_fee_drag():
    assert fee_drag(1, 2, 0.001, 1) == pytest.approx(0.002)
    assert fee_drag(3, 2, 0.001, 10) == pytest.approx(1 - 0.994 ** 10)
    assert fee_drag(100, 2, 0.01, 1) == 1.0
