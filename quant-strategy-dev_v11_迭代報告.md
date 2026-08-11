# quant-strategy-dev Skill 迭代報告 v10 → v11

**視角**:多重測試治理 / 研究流程設計
**觸發**:使用者問「帳本累加使門檻升高的成因,以及如何正規地避免」——答案是業界/學術已有標準做法,值得制度化進 skill。

## 業界比對(治理原則第 2 條)

本次依據三個成熟來源,非自創:
1. **Arnott, Harvey & Markowitz (2019)《A Backtesting Protocol in the Era of Machine Learning》**——假設先行、預登記、經濟機制優先
2. **Harvey-Liu-Zhu**——因子動物園的教訓:新發現 t 統計量門檻應 ≥3.0
3. **Benjamini-Hochberg (1995) FDR 控制**,經 Harvey & Liu 引入金融多重檢定情境

## 做了什麼

1. **假設預登記(核心)**:`session_registry.py` 新增 `register_hypothesis()`/`get_hypothesis()`——跑新家族網格前必須登記:經濟機制(誰在另一邊持續虧錢、為什麼)、預測、預先承諾的網格大小、預先寫死的通過標準。SKILL.md Step 5 新增強制前置條件:**無假設登記拒跑網格**。新 reference `hypothesis-first.md` 完整說明五種緩解工具(預登記、縮小自由度、FDR/HLZ、跨市場複製、新鮮資料裁決)。
2. **`scripts/multiple_testing.py`**:`benjamini_hochberg()`(FDR 控制,回答「宣稱的 N 個發現裡假貨比例 ≤ q」)與 `harvey_liu_zhu_hurdle()`(t≥3 粗篩)。定位為 DSR 的**並列補充**(跨家族總結時使用),不取代 DSR。
3. 13 個新 pytest(BH 的順序無關性、比 Bonferroni 寬鬆的正確方向、全雜訊零發現;假設登記的空機制拒絕、最新登記優先等),**累計 112 個全過**。

## 概念釐清(寫給未來讀者)

帳本使門檻升高不是官僚,是「N 次抽獎的期望最大值隨 N 上升」的數學;正當的緩解方式是**少抽獎、抽有理由的獎**(假設先行),以及用**不佔帳本的證據**(跨市場複製、前瞻資料)補強,而不是讓嘗試不被記錄。

## 誠實的殘留風險

- 「拒跑網格」目前靠 agent 遵守文字規則,`register_run()` 沒有程式層硬檢查(要處理 v11 前歷史家族的相容性,本次判斷合理延後,已記 TODO)
- FDR 輸入用 MCPT p 值或 1-DSR 作代理,兩者檢定假設不同,跨家族可比性有限(已記 TODO)
- HLZ 門檻假設 IID,與 v9 記錄的序列相關問題同源,只能當粗篩
- 預登記防的是「事後改標準」,防不了「登記前先偷看過資料再寫假設」(HARKing)——這只能靠使用紀律,文件已明示

## 下一步建議優先序

1. 對現有 5 個家族回填 FDR 總結表(實際使用案例)
2. `register_run()` 的假設存在性軟警告
3. 其餘維持 v10 排序
