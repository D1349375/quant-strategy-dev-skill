from consistency_flags import check_consistency


CLEAN_METRICS = {
    "dsr": 0.6, "pbo": 0.2, "is_return": 0.30, "oos_return": 0.22,
    "kelly_full": 0.15, "recommended_position_size": 0.05,
    "mcpt_p_value": 0.01, "oos_trade_count": 150,
    "used_walk_forward": True, "wfe": 0.8,
}
CLEAN_SUMMARY = "策略在樣本外驗證中維持穩健表現，統計顯著性檢定通過，Kelly建議部位為保守的5%。"
CLEAN_LIMITATIONS = "資料期間涵蓋多種市場狀態，滑價假設已做敏感度測試。"


def test_clean_report_produces_no_flags():
    flags = check_consistency(CLEAN_METRICS, CLEAN_SUMMARY, CLEAN_LIMITATIONS)
    assert flags == []


def test_missing_metrics_are_skipped_not_raised():
    partial_metrics = {"dsr": 0.6}
    flags = check_consistency(partial_metrics, CLEAN_SUMMARY, CLEAN_LIMITATIONS)
    assert flags == []


def test_dsr_low_with_positive_language_flagged():
    metrics = dict(CLEAN_METRICS, dsr=0.03)
    flags = check_consistency(metrics, "本策略表現優異，強烈建議進場。", CLEAN_LIMITATIONS)
    ids = [f["rule_id"] for f in flags]
    assert "DSR_LOW_POSITIVE_LANGUAGE" in ids
    flag = next(f for f in flags if f["rule_id"] == "DSR_LOW_POSITIVE_LANGUAGE")
    assert flag["severity"] == "directional_misleading"


def test_dsr_low_without_positive_language_not_flagged():
    metrics = dict(CLEAN_METRICS, dsr=0.03)
    flags = check_consistency(metrics, "本策略樣本外表現尚待驗證，建議謹慎評估。", CLEAN_LIMITATIONS)
    ids = [f["rule_id"] for f in flags]
    assert "DSR_LOW_POSITIVE_LANGUAGE" not in ids


def test_pbo_high_not_mentioned_flagged():
    metrics = dict(CLEAN_METRICS, pbo=0.7)
    flags = check_consistency(metrics, CLEAN_SUMMARY, "無重大風險。")
    ids = [f["rule_id"] for f in flags]
    assert "PBO_HIGH_NOT_MENTIONED" in ids


def test_pbo_high_but_mentioned_not_flagged():
    metrics = dict(CLEAN_METRICS, pbo=0.7)
    flags = check_consistency(metrics, CLEAN_SUMMARY, "PBO偏高，過擬合風險需留意。")
    ids = [f["rule_id"] for f in flags]
    assert "PBO_HIGH_NOT_MENTIONED" not in ids


def test_is_oos_gap_large_not_discussed_flagged():
    metrics = dict(CLEAN_METRICS, is_return=0.40, oos_return=0.05)
    flags = check_consistency(metrics, CLEAN_SUMMARY, "無重大風險。")
    ids = [f["rule_id"] for f in flags]
    assert "IS_OOS_GAP_LARGE_NOT_DISCUSSED" in ids


def test_kelly_negative_but_sizing_recommended_flagged():
    metrics = dict(CLEAN_METRICS, kelly_full=-0.1, recommended_position_size=0.1)
    flags = check_consistency(metrics, CLEAN_SUMMARY, CLEAN_LIMITATIONS)
    ids = [f["rule_id"] for f in flags]
    assert "KELLY_NEGATIVE_BUT_SIZING_RECOMMENDED" in ids


def test_kelly_negative_with_zero_recommended_size_not_flagged():
    metrics = dict(CLEAN_METRICS, kelly_full=-0.1, recommended_position_size=0)
    flags = check_consistency(metrics, CLEAN_SUMMARY, CLEAN_LIMITATIONS)
    ids = [f["rule_id"] for f in flags]
    assert "KELLY_NEGATIVE_BUT_SIZING_RECOMMENDED" not in ids


def test_mcpt_not_significant_but_claimed_effective_flagged():
    metrics = dict(CLEAN_METRICS, mcpt_p_value=0.4)
    flags = check_consistency(metrics, "策略有效且長期可獲利。", CLEAN_LIMITATIONS)
    ids = [f["rule_id"] for f in flags]
    assert "MCPT_NOT_SIGNIFICANT_BUT_CLAIMED_EFFECTIVE" in ids


def test_insufficient_sample_confident_language_is_tone_drift_not_misleading():
    metrics = dict(CLEAN_METRICS, oos_trade_count=40)
    flags = check_consistency(metrics, "結果明確顯示策略穩定獲利。", CLEAN_LIMITATIONS)
    flag = next(f for f in flags if f["rule_id"] == "INSUFFICIENT_SAMPLE_CONFIDENT_LANGUAGE")
    assert flag["severity"] == "tone_drift"


def test_wfe_low_not_discussed_only_checked_when_walk_forward_used():
    metrics = dict(CLEAN_METRICS, used_walk_forward=False, wfe=0.1)
    flags = check_consistency(metrics, CLEAN_SUMMARY, "無重大風險。")
    ids = [f["rule_id"] for f in flags]
    assert "WFE_LOW_NOT_DISCUSSED" not in ids, (
        "WFE check should be skipped entirely when walk-forward was not used"
    )


def test_wfe_low_and_walk_forward_used_flagged():
    metrics = dict(CLEAN_METRICS, used_walk_forward=True, wfe=0.1)
    flags = check_consistency(metrics, CLEAN_SUMMARY, "無重大風險。")
    ids = [f["rule_id"] for f in flags]
    assert "WFE_LOW_NOT_DISCUSSED" in ids


def test_contradictory_report_flags_multiple_rules():
    bad_metrics = {
        "dsr": 0.03, "pbo": 0.65, "is_return": 0.40, "oos_return": 0.05,
        "kelly_full": -0.1, "recommended_position_size": 0.10,
        "mcpt_p_value": 0.4, "oos_trade_count": 40,
        "used_walk_forward": True, "wfe": 0.2,
    }
    bad_summary = "本策略表現優異，強烈建議進場，策略有效且明確顯示長期獲利能力。"
    bad_limitations = "無重大風險。"
    flags = check_consistency(bad_metrics, bad_summary, bad_limitations)
    assert len(flags) >= 5


def _ids(metrics, summary, limitations=""):
    return {f["rule_id"] for f in check_consistency(metrics, summary, limitations)}


def test_bust_must_be_in_the_summary():
    assert "BUST_NOT_IN_SUMMARY" in _ids({"bust": True}, "Sharpe 良好。", "曾爆倉")
    assert not _ids({"bust": True}, "此槓桿下帳戶爆倉。")
    assert not _ids({"bust": False}, "Sharpe 良好。")


def test_ruin_probability_must_accompany_the_goal():
    assert "RUIN_RISK_NOT_IN_SUMMARY" in _ids({"p_ruin": 0.4}, "三個月翻倍機率 45%。")
    assert not _ids({"p_ruin": 0.4}, "翻倍機率 45%，碰停損線機率 40%。")
    assert not _ids({"p_ruin": 0.05}, "三個月翻倍機率 45%。")


def test_luck_driven_goal_must_be_disclosed():
    m = {"p_goal": 0.3, "edge_lift": 0.01}
    assert "GOAL_LUCK_NOT_DISCLOSED" in _ids(m, "翻倍機率 30%。")
    assert not _ids(m, "翻倍機率 30%。", "其中大多來自運氣。")


def test_unfinished_robustness_gate_blocks_positive_language():
    rule = "ROBUSTNESS_NOT_PASSED_POSITIVE_LANGUAGE"
    for v in ("fail", "incomplete"):
        assert rule in _ids({"robustness_verdict": v}, "策略有效。")
    assert not _ids({"robustness_verdict": "pass"}, "策略有效。")
