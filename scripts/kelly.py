"""
Kelly Criterion position sizing.

WHY THIS FILE EXISTS: the formula itself is simple, but v1/v2 relied on the
agent re-typing it correctly (and remembering to flag negative f*) every
single time. Centralizing it removes that repeated risk of a sign/ratio
mixup, and standardizes the Half/Quarter Kelly presentation required by
Step 9 of SKILL.md.
"""


def kelly_fraction(win_rate, avg_win, avg_loss):
    """
    Full Kelly fraction f* = W - (1-W)/R, where R = avg_win / avg_loss.

    win_rate: fraction of trades that are winners, in [0, 1]
    avg_win:  average profit of winning trades (positive number)
    avg_loss: average loss of losing trades (positive number, i.e. already
              expressed as a magnitude, not a negative sign)
    """
    if not (0 <= win_rate <= 1):
        raise ValueError("win_rate must be in [0, 1].")
    if avg_loss <= 0 or avg_win <= 0:
        raise ValueError("avg_win and avg_loss must both be positive magnitudes.")
    rr = avg_win / avg_loss
    return win_rate - (1 - win_rate) / rr


def kelly_variants(win_rate, avg_win, avg_loss):
    """
    Returns Full/Half/Quarter Kelly plus a practitioner note, per Step 9
    of SKILL.md (this skill never recommends Full Kelly outright).
    """
    f_star = kelly_fraction(win_rate, avg_win, avg_loss)
    if f_star <= 0:
        note = (
            "f* <= 0: this parameter combination does not show a positive "
            "expectancy edge in this sample. Do not size a live position "
            "using Kelly here -- this is itself evidence against deploying "
            "this strategy, and should be stated plainly in the report."
        )
    else:
        note = (
            "Full Kelly is rarely used in live practice because it maximizes "
            "long-run growth at the cost of very large drawdowns on the way "
            "there. Half or Quarter Kelly is the common practitioner default; "
            "recommend one of these as the headline number in the report, "
            "with Full Kelly shown only as the theoretical ceiling."
        )
    return {
        "full_kelly": f_star,
        "half_kelly": f_star / 2,
        "quarter_kelly": f_star / 4,
        "note": note,
    }


if __name__ == "__main__":
    print("=== Kelly smoke test: positive-edge example ===")
    for k, v in kelly_variants(win_rate=0.55, avg_win=180, avg_loss=100).items():
        print(f"  {k}: {v}")

    print("\n=== Kelly smoke test: negative-edge example (should warn, not size) ===")
    for k, v in kelly_variants(win_rate=0.35, avg_win=120, avg_loss=100).items():
        print(f"  {k}: {v}")
