import pytest

from session_registry import (
    cumulative_trials,
    get_hypothesis,
    register_hypothesis,
    register_run,
)


@pytest.fixture
def reg_path(tmp_path):
    return str(tmp_path / "registry.json")


def test_register_and_fetch_hypothesis(reg_path):
    register_hypothesis(
        reg_path, "alt-xs-momentum",
        mechanism="retail FOMO herding sustains winner persistence",
        prediction="top-3 7d winners outperform over next 1-4d",
        planned_combinations=18,
        success_criteria="WF OOS>0 AND PBO<30%")
    h = get_hypothesis(reg_path, "alt-xs-momentum")
    assert h is not None
    assert h["planned_combinations"] == 18


def test_missing_hypothesis_returns_none(reg_path):
    register_run(reg_path, "some-family", "v1", 10)
    assert get_hypothesis(reg_path, "never-registered") is None


def test_latest_hypothesis_wins(reg_path):
    register_hypothesis(reg_path, "fam", "m1", "p1", 10, "c1")
    register_hypothesis(reg_path, "fam", "m2", "p2", 20, "c2")
    assert get_hypothesis(reg_path, "fam")["planned_combinations"] == 20


def test_empty_mechanism_rejected(reg_path):
    with pytest.raises(ValueError):
        register_hypothesis(reg_path, "fam", "  ", "p", 10, "c")
    with pytest.raises(ValueError):
        register_hypothesis(reg_path, "fam", "m", "p", 10, "")


def test_hypotheses_and_runs_coexist(reg_path):
    register_hypothesis(reg_path, "fam", "m", "p", 18, "c")
    register_run(reg_path, "fam", "v1", 18)
    assert cumulative_trials(reg_path, "fam")["total_combinations"] == 18
    assert get_hypothesis(reg_path, "fam") is not None
