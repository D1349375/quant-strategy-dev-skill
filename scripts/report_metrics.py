"""Standard report metrics + charts (v13).

WHY THIS FILE EXISTS: deep backtest reports were drifting in format --
each one hand-picked a different subset of metrics, and profit factor /
Sortino / drawdown duration were often missing. Per the v10 lesson
(a requirement is only real when the step text mandates it AND a
ready-made implementation exists), this module computes the FULL
mandatory metrics table and the standard 4-panel chart so every report
shows the same numbers in the same order.

Usage:
    from report_metrics import standard_metrics, standard_charts
    m = standard_metrics(returns, periods_per_year=104)   # per-period/trade returns
    standard_charts(returns, periods_per_year=104, out_path="charts.png")
"""

import numpy as np


def _truncate_at_bust(r):
    """
    Stop the series at the first period that loses 100% or more (v14).

    Compounding past that point is meaningless: 1 + r turns negative, and a
    second such period flips equity back to positive. Before v14 a 5x run
    that went bust was reported as total return -924% and max drawdown -159%
    with no warning. Returns (series ending in -1.0, 1-based bust period or
    None).
    """
    hit = np.flatnonzero(r <= -1.0)
    if len(hit) == 0:
        return r, None
    r = r[:hit[0] + 1].copy()
    r[-1] = -1.0
    return r, int(hit[0]) + 1


def standard_metrics(returns, periods_per_year):
    """
    Full mandatory metrics dict from a per-period (or per-trade) NET
    returns series. periods_per_year: how many such periods fit in a
    year (e.g. 84h rebalances -> 104; daily -> 365; per-trade series ->
    use trades-per-year estimate and SAY SO in the report).
    """
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    n = len(r)
    if n < 10:
        raise ValueError(f"only {n} returns -- too few for a metrics table")
    ppy = float(periods_per_year)
    if ppy <= 0:
        raise ValueError("periods_per_year must be positive")

    r, bust_period = _truncate_at_bust(r)
    n = len(r)

    eq = np.cumprod(1.0 + r)
    total_return = float(eq[-1] - 1)
    years = n / ppy
    cagr = float(eq[-1] ** (1 / years) - 1) if eq[-1] > 0 else -1.0

    mean = float(r.mean())
    std = float(r.std(ddof=1)) if n > 1 else 0.0
    vol_ann = std * np.sqrt(ppy)
    sharpe_ann = mean / std * np.sqrt(ppy) if std > 0 else np.nan
    downside = r[r < 0]
    sortino_ann = (mean / downside.std(ddof=1) * np.sqrt(ppy)
                   if len(downside) > 1 and downside.std(ddof=1) > 0
                   else np.nan)

    # The peak includes the starting equity of 1.0, so an opening loss counts
    # as drawdown (before v14 it was measured from the first close).
    peak = np.maximum(np.maximum.accumulate(eq), 1.0)
    dd = eq / peak - 1
    max_dd = float(dd.min())
    # longest underwater stretch (periods from a peak until recovery)
    underwater = dd < 0
    longest, cur = 0, 0
    for u in underwater:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)

    wins, losses = r[r > 0], r[r <= 0]
    gross_win, gross_loss = float(wins.sum()), float(abs(losses.sum()))
    profit_factor = gross_win / gross_loss if gross_loss > 0 else np.inf
    win_rate = float(len(wins) / n)
    avg_win = float(wins.mean()) if len(wins) else np.nan
    avg_loss = float(losses.mean()) if len(losses) else np.nan
    payoff = (avg_win / abs(avg_loss)
              if len(wins) and len(losses) and avg_loss != 0 else np.nan)

    max_consec_loss, cur = 0, 0
    for x in r:
        cur = cur + 1 if x <= 0 else 0
        max_consec_loss = max(max_consec_loss, cur)

    from scipy.stats import kurtosis as _k, skew as _s
    return {
        "n_periods": n,
        "total_return": total_return,
        "cagr": cagr,
        "vol_annualized": float(vol_ann),
        "sharpe_annualized_naive": float(sharpe_ann),
        "sortino_annualized": float(sortino_ann),
        "max_drawdown": max_dd,
        "calmar": float(cagr / abs(max_dd)) if max_dd < 0 else np.nan,
        "longest_underwater_periods": int(longest),
        "profit_factor": float(profit_factor),
        "win_rate": win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "payoff_ratio": float(payoff) if payoff == payoff else np.nan,
        "expectancy_per_period": mean,
        "max_consecutive_losses": int(max_consec_loss),
        "skew": float(_s(r)),
        "kurtosis_non_excess": float(_k(r, fisher=False)),
        "periods_per_year_used": ppy,
        "bust": bust_period is not None,
        "bust_period": bust_period,
    }


def standard_charts(returns, periods_per_year, out_path, title=""):
    """Mandatory 4-panel chart: equity (log), underwater drawdown,
    per-period returns, rolling annualized volatility."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 10:
        raise ValueError("too few returns for charts")
    r, bust_period = _truncate_at_bust(r)
    if bust_period is not None:
        title = f"{title} [BUST at period {bust_period}]".strip()
    eq = np.cumprod(1.0 + r)
    dd = eq / np.maximum(np.maximum.accumulate(eq), 1.0) - 1
    win = max(10, min(len(r) // 10, 90))
    roll_vol = np.full(len(r), np.nan)
    for i in range(win, len(r) + 1):
        roll_vol[i - 1] = r[i - win:i].std(ddof=1) \
            * np.sqrt(periods_per_year)

    fig, axes = plt.subplots(4, 1, figsize=(11, 11), sharex=True)
    axes[0].plot(eq)
    axes[0].set_yscale("log")
    axes[0].set_title(f"{title} equity (log, start=1)".strip())
    axes[1].fill_between(range(len(dd)), dd, 0, color="tab:red", alpha=0.5)
    axes[1].set_title("underwater (drawdown)")
    axes[2].bar(range(len(r)), r, width=1.0)
    axes[2].set_title("per-period net returns")
    axes[3].plot(roll_vol)
    axes[3].set_title(f"rolling annualized volatility (window={win})")
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return {"out_path": str(out_path), "rolling_window": win}


if __name__ == "__main__":
    import os
    import tempfile

    print("=== report_metrics smoke test ===")
    rng = np.random.default_rng(0)
    r = rng.normal(0.004, 0.05, 400)
    m = standard_metrics(r, periods_per_year=104)
    for k in ("total_return", "cagr", "sharpe_annualized_naive",
              "profit_factor", "win_rate", "max_drawdown"):
        print(f"  {k}: {m[k]:.4f}")
    assert 0 < m["win_rate"] < 1 and m["profit_factor"] > 0
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "charts.png")
        res = standard_charts(r, 104, p)
        assert os.path.getsize(p) > 20000
        print(f"  charts: {os.path.getsize(p)}B window={res['rolling_window']}")
    print("  OK")
