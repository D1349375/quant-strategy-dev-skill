import os

import numpy as np
import pytest

from mcpt_plot import mcpt_plot


@pytest.fixture
def perm():
    return np.random.default_rng(1).normal(0, 1, 2000)


def test_creates_png_and_correct_percentile(tmp_path, perm):
    out = str(tmp_path / "m.png")
    res = mcpt_plot(0.0, perm, out)
    assert os.path.exists(out)
    assert os.path.getsize(out) > 5000
    # observed at the null's center -> percentile near 0.5
    assert res["percentile"] == pytest.approx(0.5, abs=0.05)
    assert res["p_value_ge"] == pytest.approx(1 - res["percentile"], abs=1e-9)


def test_extreme_observed_gives_tail_percentile(tmp_path, perm):
    res = mcpt_plot(10.0, perm, str(tmp_path / "m.png"))
    assert res["percentile"] == 1.0
    assert res["p_value_ge"] == 0.0


def test_nonfinite_permutations_dropped_and_reported(tmp_path, perm):
    dirty = np.concatenate([perm, [np.inf, np.nan, -np.inf]])
    res = mcpt_plot(1.0, dirty, str(tmp_path / "m.png"))
    assert res["n_nonfinite_dropped"] == 3
    assert res["n_permutations"] == len(perm)


def test_too_few_permutations_raises(tmp_path):
    with pytest.raises(ValueError):
        mcpt_plot(1.0, np.random.default_rng(2).normal(0, 1, 50),
                  str(tmp_path / "m.png"))


def test_nonfinite_observed_raises(tmp_path, perm):
    with pytest.raises(ValueError):
        mcpt_plot(np.inf, perm, str(tmp_path / "m.png"))
