# Skill 迭代待辦清單（TODO backlog）

這份文件是這個 skill 本身的開發待辦，不是給使用者做策略回測時參考的。**任何要迭代這個 skill 的 agent，開工前先看這份清單，決定這次要處理哪些項目；做完後回來更新狀態，不要留著不更新。** 清單來源見 `references/iteration-principles.md`。

## 狀態說明
- `[ ]` 未處理
- `[x]` 已完成（附完成版本）
- `[~]` 部分處理 / 有進展但未完全解決（附說明）

---

## 來自 v5 報告

- `[x]` 市場衝擊係數穩健校正（含極端值處理）—— v5 完成，v7 補上高污染比例（15%-30%）壓力測試，確認穩健方法在此範圍內仍可靠
- `[x]` 尾端風險門檻資料驅動校正 —— v5 完成（`calibrate_breach_multiple()`）
- `[~]` 重新搜尋、比對當代專業機構回測報告揭露格式 —— v5 只找到 Clover Capital 揭露慣例並納入報告模板，**這次 v7 沒有再花額外搜尋**（判斷優先度低於這次抓到的邊界值 bug），仍待補
- `[x]` 分群式有效獨立次數估計 —— v5 完成，v7 修正了一個真實 bug（完全相同試驗時方向錯誤，見下方 v7 段落）
- `[~]` 評估是否值得投入實作 López de Prado 原始 ONC 分群演算法 —— v7 完成評估（決策理由見 `quant-strategy-dev_v7_迭代報告.md`），**判斷暫不實作**，理由已記錄，非懸而未決
- `[x]` 建立正式 pytest 單元測試套件 —— v6 完成（40個），v7 擴充到 49 個，且新增的邊界值測試直接抓到2個真實bug

## 來自 v6 報告

- `[~]` 針對 `tail_risk_drift_flag()` 做系統性敏感度分析 —— **v7 完成**：跑了 contamination_fraction × shock_multiple × breach_multiple 的完整網格（`sensitivity_analysis()`），得到具體數據：預設門檻在輕度污染下偵測率僅14%-40%，此前僅是臆測，現在有數據支撐，已更新進 `deployment-monitoring.md`
- `[x]` 為 `effective_trials.py` 與 `pbo_cscv.py` 補邊界值測試 —— v7 完成，抓到2個真實bug（見下方）
- `[x]` 打包流程自動排除暫存檔 —— v7 完成，用 `pytest.ini` 從根源讓快取寫到 `/tmp`，不再依賴手動清理或修改唯讀的共用打包腳本
- `[x]` 穩健市場衝擊校正的極端壓力測試 —— v7 完成，測到30%污染比例仍穩定
- `[~]` `calibrate_breach_multiple()` 用更貼近真實情境的資料驗證 —— **仍未處理，本次判斷合理延後**：這需要使用者提供真實標記過的歷史片段，目前沒有這類資料可用，見 `iteration-principles.md` 第6條「合理延後」的判斷標準

---

## 來自 v7（本次新發現，累加進清單）

- `[x]` `dsr.py` 的 PSR 分母檢查邏輯 bug（NaN <= 0 恆為 False，檢查從未生效）—— v7 當場修正
- `[x]` `effective_trials.py` 的 `clustering_effective_tests()` 在完全相同/近乎相同試驗時給出錯誤方向（40 而非接近1）—— v7 當場修正
- `[x]` `dsr.py` 常數報酬序列因浮點數精度問題污染 Sharpe 與 DSR 計算（std未精確為0時未被攔截）—— v7 當場修正
- `[~]` `pbo_cscv.py` 在完全平手（perfect tie）情境下 PBO 恆為 1.0 —— **判斷為文件化的已知邊界行為，非本次修正項目**，理由：真實連續報酬資料幾乎不可能出現完全平手，工程修正的投入產出比過低，已寫成回歸測試明確記錄行為而非隱藏
- `[~]` `effective_trials.py` 在 N<4 時 Li-Ji 與分群法可能給出方向不同的估計（如完全負相關的 N=2 配對）—— **判斷為文件化的已知邊界行為，非本次修正項目**，理由同上，已寫成回歸測試記錄

---

## 來自 v9（依「限制分析報告」六大問題的優先序處理）

- `[x]` 問題二：Phase 1 隱性資料窺探揭露 —— v9 完成：Step 0 強制問題（估計主觀迭代次數的數量級，納入 DSR 敏感度區間）+ 凍結保留區機制（新策略開發時先切出尾端資料不給規則設計使用）
- `[x]` 問題三：跨執行測試次數累加 —— v9 完成：`scripts/session_registry.py`（本地 JSON 登記簿，`register_run()`/`cumulative_trials()`），Step 6 改為先登記再用累積數算 DSR；10 個 pytest
- `[x]` 問題四：永續合約資金費率成本 —— v9 完成：`scripts/funding_rate_cost.py`（歷史費率逐筆結算 + 平均費率退階假設），Step 3 新增必問子問題；13 個 pytest
- `[x]` 問題一（揭露版）：IID 假設 —— v9 完成：`dsr.ljung_box_test()` + `dsr.lo_adjusted_annual_sharpe()`（Lo 2002），Step 6 新增算 DSR 前的 IID 檢查，`overfitting-controls.md` 新增章節；8 個 pytest。**注意這是揭露不是修正**，自相關修正版 DSR 公式未實作
- `[ ]` 問題五：一致性審查規則覆蓋率（限制報告判為低優先，維持 v8 狀態）
- `[ ]` 問題六：Kelly 未整合參數估計不確定性 —— `uncertainty_adjusted_kelly()`（用 Bootstrap 信賴區間下界算 Kelly）尚未實作，限制報告判為低優先
- `[ ]` 評估 Bagged CPCV / Adaptive CPCV（Arian, Norouzi & Seco 2024, Knowledge-Based Systems）是否值得納入 Step 7 —— v9 文獻比對時發現的新變體，尚未評估實作成本
- `[ ]` `session_registry.py` 目前以使用者宣告的家族名稱為 key，沒有邏輯相似度自動偵測；累積數的正確性完全依賴使用者登記紀律
- `[ ]` `funding_rate_cost.py` 假設 notional 在單筆交易內固定；加碼/減碼策略需拆段呼叫，尚無自動拆段輔助函式；交易所間流動性碎片化與清算連鎖風險仍只能文字揭露

## 來自 v14（槓桿與小資金情境的生存關卡）

- `[x]` 達標與爆倉模擬 —— v14 完成：`scripts/goal_ruin_sim.py`（Step 9B）
- `[x]` 小資金下單限制、強平距離、費用佔比 —— v14 完成：`scripts/small_account.py`（Step 3）
- `[x]` 倖存者偏差、調倉起點、延遲、成本改為強制關卡 —— v14 完成：`scripts/robustness_gate.py`（Step 7B）
- `[x]` 小額真倉成本關卡 —— v14 完成：`scripts/live_pilot_gate.py`（Step 14）
- `[x]` `standard_metrics()` 爆倉後仍繼續複利、開局虧損不計入回撤；README 的 DSR 範例缺必要參數 —— v14 當場修正
- `[ ]` 爆倉模擬不會產生比樣本更糟的行情：需要加入人工崩盤情境，崩盤幅度與頻率要先有依據
- `[ ]` 區塊長度用 n^(1/3) 經驗法則，未實作 Politis-White（2004，2009 修正版）自動選擇
- `[ ]` 7B、9B 的門檻（七成、一半、5 個百分點）未校正：需要累積多個有實盤結果的策略
- `[ ]` 多部位同時持有時，強平以單一部位近似；`mae` 需由使用者先合併成投組層級
- `[ ]` 7B 靠 agent 遵守流程，`goal_race_table()` 不會檢查 7B 是否通過（與 Step 5 拒跑同一類問題）

## 來自 v13（使用者要求：報告數據標準化）

- `[x]` 標準指標表 + 標準四面板圖強制化 —— v13 完成:`scripts/report_metrics.py`(`standard_metrics()` 含獲利因子/Sharpe/Sortino/Calmar/回撤與水下期/勝率/盈虧比/期望值/連虧/偏態峰態;`standard_charts()` 權益/水下/逐期報酬/滾動波動率),Step 12 與模板第四、十一節改為強制、缺表缺圖視為未完成;IS/OOS 同格式並列保留。6 個 pytest。病灶與 v10 相同:模板列了項目但無強制字句與現成實作
- `[ ]` `standard_metrics()` 的年化以 periods_per_year 換算,事件型策略(不定期進場)的年化語意要在報告註明估算方式;未提供自動估算

## 來自 v12（使用者要求：Agent 生成策略的證據來源規範）

- `[x]` Phase 1B「Agent 生成策略路徑」—— v12 完成:SKILL.md 新增入口與四條規範(實盤/學術雙來源+附出處、預測地平線匹配檢查、先候選比較再假設預登記、使用者核心需求不可靜默漂移)。純流程文字,無新計算邏輯故無新 script/測試
- `[ ]` Phase 1B 尚無「提案品質」的可檢驗標準(如出處數量下限、證據分級格式),目前靠文字規範;累積幾次實際使用後再決定是否結構化

## 來自 v11（使用者提問觸發：多重測試負擔的正規緩解法）

- `[x]` 假設預登記機制 —— v11 完成：`session_registry.register_hypothesis()`/`get_hypothesis()`(機制/預測/網格承諾/通過標準),SKILL.md Step 5 加強制前置條件「無假設登記拒跑網格」,新 reference `hypothesis-first.md`;5 個 pytest
- `[x]` FDR 控制 + HLZ 門檻 —— v11 完成:`scripts/multiple_testing.py`(Benjamini-Hochberg + Harvey-Liu-Zhu t≥3),8 個 pytest。定位:跨家族總結時與 DSR 並列
- `[ ]` 「Step 5 拒跑」目前靠 agent 遵守文字規則,沒有程式層強制(register_run 不檢查假設是否存在)——考慮在 register_run 加 warning 或硬檢查,但要處理歷史家族(v11 前登記的)的相容性
- `[ ]` FDR 輸入用「MCPT p 或 1-DSR」是粗糙代理,兩者的檢定假設不同;理想上各家族應有同一種檢定產生的可比 p 值

## 來自 v10（使用者要求：MCPT 可視圖強制化）

- `[x]` MCPT 排列分布直方圖強制附於報告 —— v10 完成：`scripts/mcpt_plot.py`（含 5 個 pytest），SKILL.md Step 8 改為強制、report-template.md 第八節標註缺圖視為未完成。起因：模板本來就有此圖項，但無強制字句與可重用實作，實際執行連續兩份報告都被跳過——「模板寫了但沒人做」的教訓：要求必須落在 SKILL.md 步驟本文 + 有現成 script,只寫在模板裡不夠
- `[ ]` mcpt_plot 目前只畫單一統計量的直方圖；若同一報告對多個統計量各跑 MCPT（如 Calmar 與 Sharpe 各一次），需呼叫多次、各存一張,尚無合併子圖版本

## 來自 v8（本次新增：敘事一致性審查功能）

- `[x]` 兩層架構的敘事一致性審查（Layer 1 deterministic 規則 + Layer 2 subagent 複核）—— v8 完成，`scripts/consistency_flags.py`（7條紅旗規則）+ `references/consistency-review.md`（含 subagent 任務模板）+ SKILL.md 新增 Step 13
- `[ ]` Layer 1 紅旗規則清單目前只有7條、只處理繁體中文關鍵字，之後應持續累積新的矛盾模式，並評估是否需要支援英文報告
- `[ ]` Layer 2 subagent 複核目前只有任務模板，還沒有在真實案例上實際跑過驗證（沒有 Task tool 的環境「同一個agent自我審查」這條路徑，這次也還沒實測過）
- `[ ]` 目前沒有機制追蹤「Layer 2 抓到、但 Layer 1 沒有規則可以涵蓋」的案例，理想上應該定期把這類案例轉成新的 Layer 1 規則，讓兩層的分工隨時間持續優化，這次沒有設計這個回饋機制
