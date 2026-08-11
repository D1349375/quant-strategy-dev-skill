import numpy as np
import pytest

from multiple_testing import benjamini_hochberg, harvey_liu_zhu_hurdle


def test_bh_finds_true_signals_among_noise():
    res = benjamini_hochberg([0.001, 0.012, 0.30, 0.55, 0.80], q=0.05)
    assert res["n_discoveries"] == 2
    assert list(res["discoveries"]) == [True, True, False, False, False]


def test_bh_all_noise_gives_zero_discoveries():
    res = benjamini_hochberg([0.4, 0.6, 0.8, 0.9], q=0.05)
    assert res["n_discoveries"] == 0
    assert res["critical_p"] == 0.0


def test_bh_all_strong_signals_all_pass():
    res = benjamini_hochberg([0.001, 0.002, 0.003], q=0.05)
    assert res["n_discoveries"] == 3


def test_bh_order_independence():
    a = benjamini_hochberg([0.001, 0.5, 0.012], q=0.05)
    assert a["n_discoveries"] == 2
    assert list(a["discoveries"]) == [True, False, True]


def test_bh_less_strict_than_bonferroni():
    # p-values that fail Bonferroni (0.05/10=0.005) but pass BH
    ps = [0.006, 0.008, 0.010, 0.012] + [0.9] * 6
    res = benjamini_hochberg(ps, q=0.05)
    assert res["n_discoveries"] >= 1  # bonferroni would reject none


def test_bh_invalid_inputs():
    with pytest.raises(ValueError):
        benjamini_hochberg([])
    with pytest.raises(ValueError):
        benjamini_hochberg([0.5, 1.5])
    with pytest.raises(ValueError):
        benjamini_hochberg([0.5, np.nan])


def test_hlz_hurdle_scales_with_sample_length():
    short = harvey_liu_zhu_hurdle(1.5, 1.0)   # 1 year
    long = harvey_liu_zhu_hurdle(1.5, 9.0)    # 9 years
    assert not short["passes"]                # t = 1.5 < 3
    assert long["passes"]                     # t = 4.5 >= 3
    assert short["sr_annual_needed"] > long["sr_annual_needed"]


def test_hlz_invalid_years():
    with pytest.raises(ValueError):
        harvey_liu_zhu_hurdle(1.0, 0)
