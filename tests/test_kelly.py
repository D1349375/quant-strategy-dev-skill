import pytest
from kelly import kelly_fraction, kelly_variants


def test_kelly_fraction_known_value():
    # f* = W - (1-W)/R ; W=0.55, avg_win=180, avg_loss=100 -> R=1.8
    # f* = 0.55 - 0.45/1.8 = 0.55 - 0.25 = 0.30
    f = kelly_fraction(win_rate=0.55, avg_win=180, avg_loss=100)
    assert f == pytest.approx(0.30, abs=1e-9)


def test_kelly_fraction_negative_when_edge_is_negative():
    f = kelly_fraction(win_rate=0.35, avg_win=120, avg_loss=100)
    assert f < 0


def test_kelly_fraction_rejects_invalid_win_rate():
    with pytest.raises(ValueError):
        kelly_fraction(win_rate=1.5, avg_win=100, avg_loss=100)


def test_kelly_fraction_rejects_nonpositive_magnitudes():
    with pytest.raises(ValueError):
        kelly_fraction(win_rate=0.5, avg_win=-10, avg_loss=100)
    with pytest.raises(ValueError):
        kelly_fraction(win_rate=0.5, avg_win=10, avg_loss=0)


def test_kelly_variants_halves_correctly():
    variants = kelly_variants(win_rate=0.55, avg_win=180, avg_loss=100)
    assert variants["half_kelly"] == pytest.approx(variants["full_kelly"] / 2)
    assert variants["quarter_kelly"] == pytest.approx(variants["full_kelly"] / 4)


def test_kelly_variants_negative_edge_note_warns_against_sizing():
    variants = kelly_variants(win_rate=0.35, avg_win=120, avg_loss=100)
    assert variants["full_kelly"] <= 0
    assert "do not size" in variants["note"].lower()
