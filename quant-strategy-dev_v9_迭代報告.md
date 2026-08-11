# quant-strategy-dev Skill 迭代報告 v8 → v9

**視角**:機構量化研究 / 統計嚴謹性角度
**本次範圍**:依「`quant-strategy-dev` Skill 限制分析報告」的優先序,處理問題二(高)、問題三(高)、問題四(中)、問題一(中,揭露版)。問題五、六依該報告判定為低優先,本次不動。

## 業界比對(治理原則第 2 條)

本次搜尋確認:DSR/PBO/CPCV 仍是 2026 年的現行標準做法;新發現 Arian, Norouzi & Seco (2024, Knowledge-Based Systems) 提出的 **Bagged CPCV / Adaptive CPCV** 變體,宣稱在抑制過擬合上優於標準 CPCV——已記入 TODO 待評估,本次未實作(需先評估運算成本與實作複雜度,屬合理延後)。資金費率建模的業界共識是用歷史費率序列逐 8 小時結算、而非固定假設,v9 的 `funding_rate_cost.py` 依此設計。

## 做了什麼

1. **問題二(Phase 1 隱性窺探)**:Step 0 新增強制問題——要求使用者誠實估計 Phase 1 主觀迭代次數的數量級,作為隱性測試次數下限納入 DSR 敏感度區間;新增「凍結保留區」機制——新策略開發時在規則設計開始前先切出尾端 15-20% 資料,全程不碰,最終參數凍結後才跑一次。
2. **問題三(跨執行累加)**:新增 `scripts/session_registry.py`,本地 JSON 登記簿記錄每次流程執行的策略家族、變體、參數組合數、資料區間;Step 6 改為「先登記、再查累積、DSR 用累積總數」。10 個 pytest,含損毀檔案拒絕靜默覆蓋、原子寫入、跨 session 重載等邊界案例。
3. **問題四(資金費率)**:新增 `scripts/funding_rate_cost.py`,用歷史費率序列對每筆交易逐結算時點計算資金費率損益(Binance 慣例:費率為正時多方付費),另有平均費率退階假設(強制標註未校正);Step 3 新增永續合約必問子問題。13 個 pytest,含邊界時點慣例(進場時點不收、出場時點收)、正負費率方向、多空方向等。
4. **問題一(IID 假設,揭露版)**:`dsr.py` 新增 `ljung_box_test()`(Ljung-Box 自相關檢定)與 `lo_adjusted_annual_sharpe()`(Lo 2002 自相關調整年化 Sharpe);Step 6 要求算 DSR 前先檢定,拒絕 IID 時報告必須標註 DSR 偏樂觀風險。8 個 pytest,含 IID 序列不誤報、AR(1) 序列正確拒絕、正自相關使年化 Sharpe 縮小、負自相關使其放大等方向性驗證。

**測試:63 → 94 個,全數通過**(venv 需補裝 scipy、pytest、scikit-learn)。

## 開發過程中誠實記錄的問題

- **新測試當場抓到一個真實 bug**:`lo_adjusted_annual_sharpe()` 初版用 `std <= 0` 檢查常數序列,但浮點消去會讓 std 是極小非零值而非精確 0——與 v7 在 `deflated_sharpe_ratio()` 修過的是同型問題,初版沒有沿用 `std_floor` 防護。已當場修正並在程式碼註解記錄。
- 既有分群測試在乾淨環境失敗,原因是 `effective_trials.py` 依賴 scikit-learn 但任何文件都沒寫這個依賴——本次在此報告記錄:**本 skill 的完整依賴是 numpy、scipy、scikit-learn、pytest**。

## 誠實的殘留風險

- **問題一只做了揭露、沒做修正**:自相關下的 DSR 公式本身沒有重推(重推變異數項的出錯風險高於揭露的價值),Ljung-Box 拒絕 IID 時使用者拿到的仍是偏樂觀的 DSR 數字加一句警語。
- **session_registry 依賴使用者紀律**:家族名稱不一致、換機器、刪檔都會讓累積數斷裂;沒有邏輯相似度自動偵測。這是設計上對「無法完全自動化」的誠實妥協,不是技術債。
- **funding_rate_cost 假設單筆交易 notional 固定**:加碼/減碼需手動拆段;歷史費率資料的時間戳對齊問題(文獻指出的主要坑)由呼叫端負責,script 只驗證長度一致。
- **凍結保留區對「已經看過全部歷史」的策略無法補救**,只能揭露;Phase 1 窺探次數是使用者自報的數量級,無法驗證。
- Bagged/Adaptive CPCV 未評估;問題五、六未處理(低優先,見 TODO.md)。

## 下一步建議優先序

1. 在真實策略開發案例上實測 v9 新機制(本次接下來的 BTC 短線策略開發就是第一個案例)
2. 評估 Bagged CPCV / Adaptive CPCV 的實作成本
3. 問題六:`uncertainty_adjusted_kelly()`(可複用 MCPT 的 Bootstrap 結果,實作成本不高)
4. 一致性審查規則庫隨案例持續累積(問題五)
