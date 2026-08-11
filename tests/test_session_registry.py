import json
import os

import pytest

from session_registry import (
    cumulative_trials,
    load_registry,
    register_run,
    summarize_registry,
)


@pytest.fixture
def reg_path(tmp_path):
    return str(tmp_path / "registry.json")


def test_load_missing_registry_returns_empty(reg_path):
    reg = load_registry(reg_path)
    assert reg["runs"] == []


def test_register_and_accumulate_same_family(reg_path):
    register_run(reg_path, "btc-breakout", "v1", 40, date="2026-07-01",
                 data_range="2022..2026")
    register_run(reg_path, "btc-breakout", "v2", 25, date="2026-07-10",
                 data_range="2022..2026")
    cum = cumulative_trials(reg_path, "btc-breakout")
    assert cum["n_runs"] == 2
    assert cum["total_combinations"] == 65


def test_families_are_isolated(reg_path):
    register_run(reg_path, "btc-breakout", "v1", 40)
    register_run(reg_path, "eth-meanrev", "v1", 30)
    assert cumulative_trials(reg_path, "btc-breakout")["total_combinations"] == 40
    assert cumulative_trials(reg_path, "eth-meanrev")["total_combinations"] == 30


def test_unknown_family_gives_zero_not_error(reg_path):
    register_run(reg_path, "btc-breakout", "v1", 40)
    cum = cumulative_trials(reg_path, "never-registered")
    assert cum["n_runs"] == 0
    assert cum["total_combinations"] == 0


def test_registry_persists_across_reloads(reg_path):
    register_run(reg_path, "fam", "v1", 10)
    # simulate a fresh session: reload from disk only
    reg = load_registry(reg_path)
    assert len(reg["runs"]) == 1
    register_run(reg_path, "fam", "v2", 5)
    assert cumulative_trials(reg_path, "fam")["total_combinations"] == 15


def test_family_key_is_whitespace_normalized(reg_path):
    register_run(reg_path, "  fam  ", "v1", 10)
    assert cumulative_trials(reg_path, "fam")["total_combinations"] == 10


def test_invalid_inputs_rejected(reg_path):
    with pytest.raises(ValueError):
        register_run(reg_path, "fam", "v1", 0)
    with pytest.raises(ValueError):
        register_run(reg_path, "fam", "v1", -5)
    with pytest.raises(ValueError):
        register_run(reg_path, "   ", "v1", 10)


def test_corrupt_registry_raises_instead_of_silent_overwrite(reg_path):
    with open(reg_path, "w", encoding="utf-8") as f:
        json.dump({"something_else": True}, f)
    with pytest.raises(ValueError):
        load_registry(reg_path)
    # register_run must also refuse (it goes through load_registry)
    with pytest.raises(ValueError):
        register_run(reg_path, "fam", "v1", 10)


def test_summarize_registry(reg_path):
    register_run(reg_path, "a", "v1", 10)
    register_run(reg_path, "a", "v2", 20)
    register_run(reg_path, "b", "v1", 5)
    summary = summarize_registry(reg_path)
    assert summary["a"] == {"n_runs": 2, "total_combinations": 30}
    assert summary["b"] == {"n_runs": 1, "total_combinations": 5}


def test_no_partial_write_on_crash_between_runs(reg_path):
    # atomic replace: a temp file should never linger after success
    register_run(reg_path, "fam", "v1", 10)
    assert not os.path.exists(reg_path + ".tmp")
