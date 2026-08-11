# quant-strategy-dev Skill 迭代報告 v7 → v8

**視角**：資深量化交易員 / 造市商風控角度
**本次範圍**：新增敘事一致性審查（Step 13），解決「算數字的 agent 跟寫報告摘要的 agent 是同一個」造成的結構性樂觀偏誤。

## 做了什麼

兩層架構：`scripts/consistency_flags.py`（Layer 1，7條 deterministic 紅旗規則，可測試）+ subagent 複核模板（Layer 2，`references/consistency-review.md`，僅在 Task tool 可用時執行，沒有的環境退回同一 agent 自我審查，避免假裝呼叫不存在的工具）。7條規則涵蓋 DSR、PBO、IS/OOS落差、Kelly、MCPT、樣本數、WFE 六個維度的數字-敘事矛盾。14個新pytest測試，含「乾淨報告不誤報」「矛盾報告全部抓到」「WFE規則只在有用Walk-Forward時檢查」等邊界案例，全數通過（累計63個）。

處理原則採納使用者指定的方案：抓到問題悄悄修好，只有「方向性誤導」等級才在報告留簡短註記。

## 誠實的殘留風險

- 規則清單只有7條、只認繁體中文關鍵字，不是窮舉，之後要持續補
- Layer 2 subagent 複核只有任務模板，還沒在真實案例上實測過
- 沒有「Layer 2 抓到但 Layer 1 沒規則」案例回饋成新規則的機制，兩層之間目前是靜態分工，不會自動優化

## 下一步

累積實際使用案例後，把 Layer 2 常抓到的模式轉成 Layer 1 新規則；補英文關鍵字支援；找機會在真實報告上驗證 Layer 2 的實際效果。
