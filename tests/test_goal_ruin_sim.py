import numpy as np
import pytest

from goal_ruin_sim import (choose_leverage, format_table, goal_race_table,
                           stationary_bootstrap_indices)


@pytest.fixture(scope="module")
def edge_returns():
    r = np.random.default_rng(3).normal(0, 0.02, 1500)
    return r - r.mean() + 0.002


def _row(table, edge, lev):
    return next(r for r in table["rows"]
                if r["edge"] == edge and r["leverage"] == lev)


def test_zero_edge_matches_the_theoretical_one_third():
    # A fair game stopped at 2x or 0.5x: p*2 + (1-p)*0.5 = 1 -> p = 1/3.
    r = np.random.default_rng(0).normal(0.001, 0.01, 2000)
    t = goal_race_table(r, [2], goal=2, floor=0.5, horizon=4000,
                        edge_multipliers=[0], n_paths=4000, mean_block=1)
    row = t["rows"][0]
    assert row["p_neither"] < 0.02
    assert row["p_goal"] == pytest.approx(1 / 3, abs=0.03)
    assert row["mean_final_multiple"] == pytest.approx(1.0, abs=0.04)


def test_probabilities_sum_to_one_and_reproducible(edge_returns):
    kw = dict(goal=2, floor=0.5, horizon=90, n_paths=500, seed=5)
    a = goal_race_table(edge_returns, [1, 5], **kw)
    assert a == goal_race_table(edge_returns, [1, 5], **kw)
    for r in a["rows"]:
        assert (r["p_goal"] + r["p_floor"] + r["p_liquidated"]
                + r["p_neither"]) == pytest.approx(1)


def test_less_edge_never_helps(edge_returns):
    t = goal_race_table(edge_returns, [3], 2, 0.5, 90, n_paths=2000)
    full, half, none = (_row(t, e, 3) for e in (1.0, 0.5, 0.0))
    assert full["p_goal"] > half["p_goal"] > none["p_goal"]
    assert full["p_ruin"] < half["p_ruin"] < none["p_ruin"]
    assert none["edge_lift"] == 0


def test_liquidation_happens_only_with_visible_intraperiod_moves(edge_returns):
    mae = np.minimum(edge_returns, 0)
    mae[::50] = -0.12          # wicks that recover before the close
    kw = dict(goal=2, floor=0.0, horizon=90, n_paths=500)
    blind = goal_race_table(edge_returns, [10], **kw)
    seen = goal_race_table(edge_returns, [10], mae=mae, **kw)
    assert _row(blind, 1.0, 10)["p_liquidated"] < 0.05
    assert _row(seen, 1.0, 10)["p_liquidated"] > 0.3
    assert any(w.startswith("no_mae") for w in blind["warnings"])
    assert not any(w.startswith("no_mae") for w in seen["warnings"])


def test_deterministic_paths():
    up = np.full(60, 0.10)
    row = goal_race_table(up, [1], 2, 0.5, 20, edge_multipliers=[1],
                          n_paths=10)["rows"][0]
    assert row["p_goal"] == 1 and row["median_periods_to_goal"] == 8
    crash = np.full(60, -0.60)
    row = goal_race_table(crash, [1], 2, 0.5, 20, edge_multipliers=[1],
                          n_paths=10)["rows"][0]
    # The close gapped through the floor, so the loss is 60%, not 50%.
    assert row["p_floor"] == 1
    assert row["median_final_multiple"] == pytest.approx(0.4)


def test_touching_floor_and_goal_in_one_period_counts_as_ruin():
    r = np.full(60, 1.5)
    t = goal_race_table(r, [1], 2, 0.5, 5, mae=np.full(60, -0.55),
                        edge_multipliers=[1], n_paths=10)
    assert t["rows"][0]["p_floor"] == 1


def test_total_loss_is_absorbing():
    r = np.tile([0.5, -1.5], 30)
    row = goal_race_table(r, [1], 100, 0.0, 50, edge_multipliers=[1],
                          n_paths=200)["rows"][0]
    assert row["p_liquidated"] == 1 and row["mean_final_multiple"] == 0


def test_choose_leverage_verdicts(edge_returns):
    t = goal_race_table(edge_returns, [1, 2, 3, 5], 2, 0.5, 180, n_paths=2000)
    strict = choose_leverage(t, max_ruin_prob=0.10)
    loose = choose_leverage(t, max_ruin_prob=0.60)
    assert strict["verdict"] == loose["verdict"] == "ok"
    assert strict["leverage"] < loose["leverage"]
    assert strict["row"]["edge"] == 0.5 and strict["row"]["p_ruin"] <= 0.10
    high = goal_race_table(edge_returns, [10], 2, 0.5, 180, n_paths=500)
    assert choose_leverage(high, 0.05)["verdict"] == "ruin_budget_exceeded"

    noise = edge_returns - edge_returns.mean() + 1e-5
    t0 = goal_race_table(noise, [5], 2, 0.5, 180, n_paths=1000)
    assert choose_leverage(t0, 0.9)["verdict"] == "goal_driven_by_luck"


def test_choose_leverage_requires_zero_edge_rows(edge_returns):
    t = goal_race_table(edge_returns, [1], 2, 0.5, 30,
                        edge_multipliers=[1, 0.5], n_paths=50)
    with pytest.raises(ValueError):
        choose_leverage(t, 0.5)


def test_warnings_and_table(edge_returns):
    t = goal_race_table(edge_returns[:100] - 0.05, [1], 2, 0.5, 90, n_paths=50)
    assert {w.split(":")[0] for w in t["warnings"]} == {
        "no_mae", "short_history", "non_positive_mean"}
    assert len(format_table(t).splitlines()) == 2 + 3


def test_blocks_are_contiguous():
    idx = stationary_bootstrap_indices(1000, 200, 100, 20,
                                       np.random.default_rng(0))
    follows = (np.diff(idx, axis=1) % 1000 == 1).mean()
    assert follows == pytest.approx(0.95, abs=0.01)


@pytest.mark.parametrize("bad", [
    dict(goal=1.0), dict(floor=1.0), dict(horizon=0), dict(leverages=[0]),
    dict(leverages=[300]), dict(mae=np.full(1500, 0.01)),
    dict(mae=np.zeros(3)), dict(edge_multipliers=[-1])])
def test_invalid_inputs(edge_returns, bad):
    kw = dict(leverages=[1], goal=2, floor=0.5, horizon=10, n_paths=10)
    kw.update(bad)
    with pytest.raises(ValueError):
        goal_race_table(edge_returns, **kw)


def test_nan_returns_are_rejected(edge_returns):
    r = edge_returns.copy()
    r[3] = np.nan
    with pytest.raises(ValueError):
        goal_race_table(r, [1], 2, 0.5, 10)
