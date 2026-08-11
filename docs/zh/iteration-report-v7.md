# quant-strategy-dev Skill 迭代報告 v6 → v7

**視角**：資深量化交易員 / 造市商風控角度
**本次範圍**：照 `references/TODO.md` 執行，處理技術上這次做得到的項目——打包暫存檔排除（根源修正）、`effective_trials.py`/`pbo_cscv.py`/`dsr.py` 邊界值測試、`tail_risk_drift_flag()` 系統性敏感度分析、市場衝擊校正高污染壓力測試、ONC 演算法投入評估。合理延後的項目（`calibrate_breach_multiple()` 真實資料驗證、專業報告格式深度比對）在第四節說明具體原因，不是含糊帶過。

---

## 一、打包暫存檔問題：這次是根源修正，不是再清一次

v6 是手動 `rm -rf .pytest_cache` 解決的，v7 改成加一份 `pytest.ini` 把快取目錄指到 `/tmp` 之外，讓 `.pytest_cache` 從一開始就不會出現在 skill 資料夾裡。`__pycache__` 原本就被共用打包腳本的 `EXCLUDE_DIRS` 排除，這次驗證確認過，不需要額外處理。重新跑一次不手動清理的打包流程，確認乾淨。

## 二、邊界值測試：這次真的抓到兩個生產程式碼的 bug，不是死碼問題

延續 v6「主動設計邊界案例去找 bug」的方向，這次鎖定三支 script 的數學定義域邊界，逐一手動餵入極端輸入觀察行為，抓到：

### 1. `dsr.py`：PSR 分母合法性檢查邏輯錯誤（v3 就存在，貫穿到 v6 都沒被抓到）

原本寫法是先算 `denominator = np.sqrt(variance_term)`，再檢查 `denominator <= 0`。但 `variance_term` 為負時，`np.sqrt(負數)` 回傳 `NaN`，而 `NaN <= 0` 在 Python 裡恆為 `False`，導致檢查從未真正生效，NaN 直接污染最終的 DSR 結果。**修法**：把檢查搬到開根號之前，直接檢查 `variance_term <= 0`。這是這次第一個抓到的真實邏輯 bug，用 `test_psr_raises_on_invalid_kurtosis_sign_convention` 鎖定。

### 2. `dsr.py`：常數/近乎常數報酬序列的浮點數精度污染

手動測試「完全平坦的報酬序列」（`np.full(200, 0.001)`）時發現：理論上標準差應該精確為0，但因為均值相減時的浮點數消去誤差（catastrophic cancellation），實際算出的 std 是約 `2e-19` 的極小非零雜訊，通過了原本 `std > 0` 的檢查，導致 Sharpe 爆成約 460 兆（4.6e15），偏態峰態變 NaN，最終 DSR 也是 NaN——而不是照設計拋出清楚的錯誤訊息。**修法**：改用相對於均值量級的浮點數容忍門檻（`std_floor`）取代原本天真的 `std > 0` 檢查，低於門檻直接拋出 `ValueError` 並附上清楚的錯誤說明。用 `test_dsr_raises_on_constant_returns_series` 與 `test_dsr_never_returns_nan_on_normal_input` 鎖定。

### 3. `effective_trials.py`：分群法在「完全相同試驗」情境下方向完全錯誤

用「40組完全相同的報酬序列」（`avg_pairwise_corr=1.0`）測試時發現：Li-Ji 法正確給出約1.0（合理——完全相同的試驗本質上就是1個獨立想法），但**分群法卻給出40.0**——方向完全相反。追查後發現原因：距離矩陣在這種情境下全部退化為0，`linkage`/`fcluster` 找不到任何有效的多群分割，觸發了原本設計給「真正獨立、找不到結構」情境用的 fallback（回傳原始N），但這裡的成因其實是「完全重複、太像了以致於分不開」，跟「真正獨立」是完全相反的兩種失敗模式，卻共用同一個 fallback 邏輯。**修法**：在進入分群搜尋迴圈前，先檢查平均距離是否已經接近0（代表試驗幾乎完全相同/完全負相關），若是則直接回傳低有效次數（1.0），不再落入「假設獨立」的 fallback。用 `test_clustering_near_identical_trials_gives_low_not_high_effective_count` 鎖定。

### 有發現但判斷不修正的邊界情況（誠實記錄，不是隱藏）

- **`pbo_cscv.py` 完全平手（perfect tie）情境下 PBO 恆為1.0**：因為 `argmax` 的決定性平手處理，加上嚴格 `<` 比較，導致「贏家」在每次切分裡都被排到最後一名。這在數學上是可以理解的極端邊界行為，但判斷不值得為此改寫排名邏輯——因為真實連續報酬資料幾乎不可能出現逐點完全相同的平手，工程投入產出比太低。已寫成 `test_compute_pbo_perfect_ties_documented_edge_case` 明確記錄這個行為，讓未來如果真的踩到這個情況，至少有文件可查，而不是一個沒人知道的陷阱。
- **`effective_trials.py` 在 N<4 時，Li-Ji 法與分群法可能給出方向不同的估計**（例如完全負相關的一對，Li-Ji給1.0，分群法因為 N<4 短路直接回傳原始N=2）：判斷同上，真實優化流程很少只測2-3組參數，這個落差影響範圍小，已寫成 `test_clustering_with_fewer_than_4_trials_falls_back_to_raw_n_documented_limitation` 記錄。

## 三、`tail_risk_drift_flag()` 系統性敏感度分析：把臆測換成數據

新增 `sensitivity_analysis()`，跑了「污染比例（3%/5%/10%/20%）× 異常幅度（2x/4x/6x正常波動）× breach_multiple（1.2/1.5/2.0）」的完整網格，每格重複50次隨機種子取偵測率。**結果比原本以為的更不敏感**：預設 `breach_multiple=1.5`，在輕度污染（5%窗口、2-4倍異常幅度）下，偵測率只有14%-40%；要到污染比例10-20%、或異常幅度6倍以上，偵測率才提升到70%以上。

這證實了 v6 意外發現「單次隨機測試沒觸發警報」不是運氣不好，是預設設定真實存在的系統性靈敏度限制。已把這個發現連同具體數字寫進 `references/deployment-monitoring.md`，並用 `test_sensitivity_analysis_confirms_default_is_insensitive_to_mild_contamination` 把這個結論釘死成一個會失敗的斷言，避免以後改動時這個發現又默默流失。

## 四、市場衝擊校正高污染壓力測試

v5/v6 只測過「200筆資料中5筆污染」這種溫和情境。這次測到15%、30%污染比例、且異常幅度加大到0.02-0.05，穩健方法（`robust_median_ratio_coefficient`）在所有情境下都穩定貼近真實值（1.400-1.411），plain OLS 則從1.28大幅飄到1.86。已寫成 `test_robust_calibration_stays_close_to_truth_under_heavy_contamination`。

## 五、López de Prado 原始 ONC 演算法：評估後決定暫不實作

TODO 清單要求評估是否值得投入。判斷依據：

- ONC（Optimal Number of Clusters）是他專門為這個問題設計的演算法，核心是用輪廓係數做初始分群後，遞迴地對「品質偏低的群」再次嘗試重新分群，是一個比這次用的通用階層分群更複雜的疊代流程
- 目前的 Li-Ji + 通用階層分群組合，在這次的合成資料測試中已經能：(a) 在近乎獨立情境下給出接近N的估計、(b) 在有明確潛在因子結構時準確抓到真實群數、(c) 在完全重複情境下給出正確的低估計（v7剛修正）——三個代表性情境都有合理表現
- 完整實作 ONC 需要額外處理他論文裡的品質函數定義與遞迴分群終止條件，這次投入時間換來的邊際改善，相對於這次選擇拿去做邊界值測試（實際抓到3個真bug）的產出，判斷後者優先度更高

**決策：暫不實作，但不是無限期擱置**——如果未來使用者反饋分群法在真實策略參數優化情境下（不是這次的合成資料）表現不佳，會是重新評估投入 ONC 的觸發點，這個判斷標準已寫入 TODO.md。

## 六、合理延後的項目（有具體原因，不是含糊帶過）

- **`calibrate_breach_multiple()` 用真實資料驗證**：這個函式的設計前提就是需要使用者提供標記過的歷史片段，目前沒有任何使用者拿真實策略資料跑過這個 skill，沒有這類資料可用，不是不想做，是做不到——這符合 `iteration-principles.md` 第6條「需要使用者提供資料才能做」的合理延後條件。
- **專業機構回測報告格式的深度比對**：v5 已經搜尋過一次，這次判斷優先度低於當下正在進行的邊界值測試（因為後者直接產出可驗證的bug修正，前者的搜尋報酬不確定），選擇不在這次重複搜尋，留在 TODO 待下次有餘裕時處理。

---

## 七、測試套件現況

`python3 -m pytest tests/ -v`：**49 個測試案例全數通過**（v6是40個，本次新增9個：3個bug的回歸測試、2個文件化邊界行為的說明測試、3個敏感度分析驗證、1個高污染壓力測試）。所有6支 script 的 `__main__` smoke test 也重新跑過一次確認正常。

---

## 八、下一步建議（若要迭代 v8）

優先順序：
1. 若使用者實際跑過真實策略資料，回收「健康/衰退」標記片段，驗證 `calibrate_breach_multiple()` 在真實資料上的表現
2. 補齊當代專業機構回測報告格式的深度比對（v5 只做了一次淺層搜尋）
3. 持續用邊界值測試方式檢查其餘尚未逐一檢視過的函式（例如 `kelly.py`、`market_impact_cost.py` 目前的邊界測試相對其他模組較少）
4. 若累積使用者反饋顯示分群法在真實情境下表現不佳，重新評估投入 ONC 演算法
