"""
Layer 1 (deterministic) consistency check between a backtest report's
computed metrics and its narrative text (summary / limitations sections).

WHY THIS FILE EXISTS: the same agent that computes the metrics also writes
the summary prose, which creates a structural bias -- even when the
numbers section honestly shows a low DSR or high PBO, the summary can end
up phrased more optimistically than the numbers support, simply because
"sounding a bit more positive" is a natural drift, not a deliberate lie.
This is Layer 1 of a two-layer check (see references/consistency-review.md):
rule-based, reproducible, testable -- catches known contradiction patterns
by comparing hard thresholds against keyword presence. It does NOT replace
Layer 2 (subagent narrative review for subtler tone mismatches that don't
trip any hard rule).

HONEST SCOPE: keyword matching is Traditional Chinese only for now (this
skill's reports are written in Chinese). This is a known, documented
limitation, not an oversight -- see references/consistency-review.md.
"""

POSITIVE_KEYWORDS = [
    "建議進場", "表現優異", "值得部署", "穩健可靠", "值得投入",
    "強烈建議", "效果顯著", "非常理想", "值得信賴", "表現亮眼",
]

EFFECTIVE_CLAIM_KEYWORDS = [
    "策略有效", "顯著優於隨機", "確實有效", "證實有效", "效果確立",
]

CONFIDENT_LANGUAGE_KEYWORDS = [
    "明確顯示", "確定", "毫無疑問", "肯定", "必然",
]

RUIN_MENTION_KEYWORDS = [
    "爆倉", "強平", "清算", "歸零", "停損線", "破產", "腰斬",
]

LUCK_MENTION_KEYWORDS = ["運氣", "波動造成", "沒有優勢", "零優勢", "優勢貢獻"]

PBO_MENTION_KEYWORDS = ["PBO", "過擬合", "backtest overfitting"]


def _contains_any(text, keywords):
    return any(kw in text for kw in keywords)


def check_consistency(metrics, summary_text, limitations_text,
                       is_oos_gap_threshold=0.5, min_oos_trades=100,
                       wfe_threshold=0.5, dsr_threshold=0.10,
                       pbo_threshold=0.5, mcpt_alpha=0.05,
                       ruin_threshold=0.10, edge_lift_threshold=0.05):
    """
    metrics: dict expected to contain (any missing key skips that rule,
             rather than raising -- a report shouldn't fail this check just
             because one metric wasn't computed for a given strategy):
        - "dsr": float in [0, 1]
        - "pbo": float in [0, 1]
        - "is_return": float
        - "oos_return": float
        - "kelly_full": float
        - "recommended_position_size": float (0 if none recommended)
        - "mcpt_p_value": float
        - "oos_trade_count": int
        - "used_walk_forward": bool
        - "wfe": float (only checked if used_walk_forward is True)
        - "bust": bool (report_metrics.standard_metrics)
        - "p_ruin", "edge_lift": floats from the goal_ruin_sim row the report
          recommends, at the decision (half) edge
        - "p_goal": float, same row
        - "robustness_verdict": str (robustness_gate)

    summary_text / limitations_text: the report's summary and limitations
        sections as plain strings.

    Returns a list of flag dicts: {"rule_id", "severity", "explanation"}.
    severity is "directional_misleading" (report says the opposite of what
    the numbers support -- must be footnoted per this skill's Step 6
    processing rule) or "tone_drift" (numbers-supported conclusion, but
    phrased more optimistically than warranted -- fix silently, no footnote
    needed).
    """
    flags = []

    dsr = metrics.get("dsr")
    if dsr is not None and dsr < dsr_threshold and _contains_any(summary_text, POSITIVE_KEYWORDS):
        flags.append({
            "rule_id": "DSR_LOW_POSITIVE_LANGUAGE",
            "severity": "directional_misleading",
            "explanation": (
                f"DSR={dsr:.3f} is below the {dsr_threshold:.0%} credibility threshold, "
                "but the summary uses confidently positive language. The Sharpe ratio "
                "this strategy shows is likely a multiple-testing artifact, not a "
                "statistically credible edge."
            ),
        })

    pbo = metrics.get("pbo")
    if pbo is not None and pbo > pbo_threshold and not _contains_any(
        summary_text + limitations_text, PBO_MENTION_KEYWORDS
    ):
        flags.append({
            "rule_id": "PBO_HIGH_NOT_MENTIONED",
            "severity": "directional_misleading",
            "explanation": (
                f"PBO={pbo:.2f} exceeds {pbo_threshold:.0%}, meaning the selected "
                "parameter set has a better-than-coinflip chance of underperforming "
                "median out-of-sample -- but this risk is not mentioned anywhere in "
                "the summary or limitations sections."
            ),
        })

    is_return = metrics.get("is_return")
    oos_return = metrics.get("oos_return")
    if is_return is not None and oos_return is not None and is_return != 0:
        ratio = oos_return / is_return
        if ratio < is_oos_gap_threshold and not _contains_any(
            limitations_text, ["OOS", "樣本外", "過擬合", "IS/OOS", "IS 與 OOS"]
        ):
            flags.append({
                "rule_id": "IS_OOS_GAP_LARGE_NOT_DISCUSSED",
                "severity": "directional_misleading",
                "explanation": (
                    f"OOS/IS return ratio={ratio:.2f} (OOS return is well below IS), "
                    "a classic overfitting signal, but the limitations section does "
                    "not address this gap."
                ),
            })

    kelly_full = metrics.get("kelly_full")
    recommended_size = metrics.get("recommended_position_size")
    if kelly_full is not None and recommended_size is not None:
        if kelly_full <= 0 and recommended_size > 0:
            flags.append({
                "rule_id": "KELLY_NEGATIVE_BUT_SIZING_RECOMMENDED",
                "severity": "directional_misleading",
                "explanation": (
                    f"Kelly full={kelly_full:.3f} is non-positive (no statistical edge "
                    f"in this sample), but the report recommends a position size of "
                    f"{recommended_size}."
                ),
            })

    mcpt_p = metrics.get("mcpt_p_value")
    if mcpt_p is not None and mcpt_p > mcpt_alpha and _contains_any(
        summary_text, EFFECTIVE_CLAIM_KEYWORDS
    ):
        flags.append({
            "rule_id": "MCPT_NOT_SIGNIFICANT_BUT_CLAIMED_EFFECTIVE",
            "severity": "directional_misleading",
            "explanation": (
                f"MCPT p-value={mcpt_p:.3f} exceeds alpha={mcpt_alpha}, i.e. the "
                "strategy's performance is not statistically distinguishable from "
                "randomly permuted trade sequences, but the summary claims the "
                "strategy is 'effective'."
            ),
        })

    oos_trades = metrics.get("oos_trade_count")
    if oos_trades is not None and oos_trades < min_oos_trades and _contains_any(
        summary_text, CONFIDENT_LANGUAGE_KEYWORDS
    ):
        flags.append({
            "rule_id": "INSUFFICIENT_SAMPLE_CONFIDENT_LANGUAGE",
            "severity": "tone_drift",
            "explanation": (
                f"OOS trade count={oos_trades} is below the {min_oos_trades}-trade "
                "reliability threshold, but the summary uses highly confident "
                "language without a sample-size caveat."
            ),
        })

    if metrics.get("used_walk_forward"):
        wfe = metrics.get("wfe")
        if wfe is not None and wfe < wfe_threshold and not _contains_any(
            limitations_text, ["WFE", "Walk-Forward", "walk forward", "滾動"]
        ):
            flags.append({
                "rule_id": "WFE_LOW_NOT_DISCUSSED",
                "severity": "directional_misleading",
                "explanation": (
                    f"WFE={wfe:.2f} is below {wfe_threshold}, an overfitting signal "
                    "on par with a large IS/OOS gap, but not discussed in limitations."
                ),
            })

    both = summary_text + limitations_text
    if metrics.get("bust") and not _contains_any(
            summary_text, RUIN_MENTION_KEYWORDS):
        flags.append({
            "rule_id": "BUST_NOT_IN_SUMMARY",
            "severity": "directional_misleading",
            "explanation": (
                "The backtest wiped out the account, but the summary does not "
                "say so."
            ),
        })

    p_ruin = metrics.get("p_ruin")
    if p_ruin is not None and p_ruin > ruin_threshold and not _contains_any(
            summary_text, RUIN_MENTION_KEYWORDS):
        flags.append({
            "rule_id": "RUIN_RISK_NOT_IN_SUMMARY",
            "severity": "directional_misleading",
            "explanation": (
                f"P(ruin)={p_ruin:.0%} at the recommended leverage exceeds "
                f"{ruin_threshold:.0%}, but the summary does not mention it. "
                "A goal probability must not be quoted without it."
            ),
        })

    lift = metrics.get("edge_lift")
    if (metrics.get("p_goal") is not None and lift is not None
            and lift < edge_lift_threshold
            and not _contains_any(both, LUCK_MENTION_KEYWORDS)):
        flags.append({
            "rule_id": "GOAL_LUCK_NOT_DISCLOSED",
            "severity": "directional_misleading",
            "explanation": (
                f"P(goal)={metrics['p_goal']:.0%}, of which the edge adds only "
                f"{lift:.0%}; the rest is volatility that a strategy with no "
                "edge would also have. The report does not disclose this."
            ),
        })

    robustness = metrics.get("robustness_verdict")
    if robustness in ("fail", "incomplete") and _contains_any(
            summary_text, POSITIVE_KEYWORDS + EFFECTIVE_CLAIM_KEYWORDS):
        flags.append({
            "rule_id": "ROBUSTNESS_NOT_PASSED_POSITIVE_LANGUAGE",
            "severity": "directional_misleading",
            "explanation": (
                f"The robustness gate is '{robustness}', but the summary "
                "claims the strategy works."
            ),
        })

    return flags


if __name__ == "__main__":
    print("=== Smoke test 1: clean report, numbers and narrative agree -- expect no flags ===")
    clean_metrics = {
        "dsr": 0.6, "pbo": 0.2, "is_return": 0.30, "oos_return": 0.22,
        "kelly_full": 0.15, "recommended_position_size": 0.05,
        "mcpt_p_value": 0.01, "oos_trade_count": 150,
        "used_walk_forward": True, "wfe": 0.8,
    }
    clean_summary = "策略在樣本外驗證中維持穩健表現，統計顯著性檢定通過，Kelly建議部位為保守的5%。"
    clean_limitations = "資料期間涵蓋多種市場狀態，滑價假設已做敏感度測試。"
    flags = check_consistency(clean_metrics, clean_summary, clean_limitations)
    print(f"  flags found: {len(flags)} (expected 0)")

    print("\n=== Smoke test 2: contradictory report -- expect multiple flags ===")
    bad_metrics = {
        "dsr": 0.03, "pbo": 0.65, "is_return": 0.40, "oos_return": 0.05,
        "kelly_full": -0.1, "recommended_position_size": 0.10,
        "mcpt_p_value": 0.4, "oos_trade_count": 40,
        "used_walk_forward": True, "wfe": 0.2,
    }
    bad_summary = "本策略表現優異，強烈建議進場，策略有效且明確顯示長期獲利能力。"
    bad_limitations = "無重大風險。"
    flags = check_consistency(bad_metrics, bad_summary, bad_limitations)
    print(f"  flags found: {len(flags)} (expected several)")
    for f in flags:
        print(f"  - [{f['severity']}] {f['rule_id']}: {f['explanation']}")
