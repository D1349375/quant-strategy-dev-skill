---
name: quant-strategy-dev
description: Use this skill whenever the user is developing, backtesting, or optimizing a quantitative trading strategy — including converting a confirmed TradingView Pine Script strategy into a Python backtest, running parameter optimization, out-of-sample (OOS) testing, walk-forward/CPCV validation, overfitting controls (Deflated Sharpe / PBO), Monte Carlo Permutation Test (MCPT), Kelly criterion position sizing, leverage and risk-of-ruin analysis, cross-asset and portfolio correlation checks, or producing a deep backtest report. Trigger this any time the user pastes Pine Script code and asks to backtest it, or mentions "策略回測", "quant strategy", "Pine script 轉 Python", "OOS", "walk-forward", "MCPT", "凱莉公式", "參數優化", "過擬合", "回測報告", "小資金", "翻倍", "槓桿", "爆倉", even if they don't use these exact terms. This skill governs the entire Python-side backtesting pipeline — do not skip steps or assume defaults for data source, parameter ranges, cost assumptions, or validation method; these must be confirmed with the user each time as specified below.
---

# Quant Strategy Development & Backtesting

## 整體流程

策略開發分兩個階段：

- **Phase 1 — TradingView Pine Script 視覺化確認**：使用者自己在 TradingView 上盯圖表，用主觀判斷檢查進出場邏輯是否正確，過程中會反覆跟 agent 討論修改 Pine 程式碼。**在使用者明確表示 Pine 策略已經確認、可以往下之前，不要開始 Python 回測。**
- **Phase 1B — Agent 生成策略路徑（v12，取代 Phase 1 的另一入口）**：使用者不想自己寫 Pine、而是把需求（市場、頻率、方向、報酬目標、可用資料）告訴 agent 請它生成策略時，agent **必須遵守證據來源規範**：(1) 候選機制只能來自**有實盤使用紀錄的做法或學術文獻**，兩類來源都要主動搜尋、在提案中附上出處連結，不可憑空發明指標組合；(2) 學術證據要檢查「預測地平線」與使用者交易頻率是否匹配（例：訂單流失衡的預測力在秒-分鐘級，拿到小時級策略上就是地平線錯配，要明確講）；(3) 提案先寫成候選比較（含證據強度、樣本數展望、與既有已驗證策略的重疊度），與使用者確認方向後，**依 Step 5 前置條件先做假設預登記，才准跑回測**；(4) 使用者的長期核心需求（如報酬目標、限多單、時間框架）要在每個新提案中重述並對照，不可靜默漂移。
- **Phase 2 — Python 端量化回測**：本 skill 主要負責這個階段，觸發點是使用者貼上確認過的 Pine 代碼要求轉成 Python 回測。

本流程的設計原則：**任何單一績效數字，在沒有經過過擬合校正、樣本數檢查、跨資產/跨參數穩健性檢驗之前，都不能視為策略有效的證據。** 這是機構級量化與多數散戶用 vectorbt/backtrader 隨手回測的核心差異，也是這份 skill 存在的理由——散戶工具給你算數字的能力，不會逼你做統計上誠實的判斷。

**若使用者要求修改、迭代、優化這份 skill 本身**（而不是用這份 skill 做策略回測），必須先讀 `references/iteration-principles.md` 並遵守其中的強制規則——核心是絕不宣稱這版已經完美、每次都要重新跟業界最新做法比對、任何新公式都要寫成有 smoke test 的 script、殘留風險要具體列出。

## Phase 2 標準流程（依序執行，不要跳步，不要幫使用者預設答案）

### Step 0 — 轉譯 Pine 代碼 + Phase 1 隱性窺探揭露（每次必問）
把貼上的 Pine 代碼逐條轉換成 Python 進出場邏輯，跟使用者核對轉譯後的邏輯是否與原始 Pine 策略一致（加減碼規則、停損停利、多空方向、訊號延遲/收盤觸發時機）。

**Phase 1 隱性資料窺探揭露（強制問題）**：問使用者「Phase 1 階段這個邏輯規則大概修改/調整過幾次主要版本？是否曾對照同一段歷史區間反覆檢視？」答案不求精確、只求數量級誠實估計。這個數字是「隱性測試次數」的下限，Step 6 計算 DSR 時要把它加進敏感度分析區間（例如「若把 Phase 1 隱性窺探保守估為額外 10-20 次獨立嘗試，DSR 從 X% 降到 Y%」）。理由：對同一段圖表反覆目視調整規則本身就是 data snooping，是統計上最難量化、卻可能最大宗的一種；對高度依賴主觀圖表判讀的方法論（SMC/ICT 系）這是結構性風險，不問等於假裝它不存在。

**凍結保留區（strongly recommended，新策略開發時）**：若流程從資料取得階段就介入（例如策略不是從 Pine 轉譯而是直接在 Python 端開發），在任何規則設計開始前，先切出資料尾端一段「凍結保留區」（建議至少 15-20% 或涵蓋一個完整市場狀態切換），全程不給規則設計過程使用、也不做參數選擇，只在最終參數凍結後跑一次作為對抗隱性窺探的獨立驗證。已經用 TradingView 看完全部歷史的情況無法補救，但要在報告中誠實揭露這一點。

### Step 1 — 詢問資料來源（每次必問）
1. 回測商品/市場？
2. 時間頻率？
3. 資料來源：使用者提供 CSV，還是 agent 透過 API 抓取？
4. 回測區間？

### Step 2 — 詢問參數優化搜尋空間（每次必問，並主動示警過擬合風險）
1. 哪些參數要優化？範圍與 step size？
2. 全網格搜尋還是隨機/貝葉斯優化？
3. **計算並回報總參數組合數**。已有研究指出，同一份資料上測試的參數組合一旦超過約 50 組，出現看似顯著、實則過擬合結果的機率會顯著升高。若組合數 > 50，必須明確告知使用者這個統計風險，並建議：縮小搜尋空間、減少自由參數個數，或在後續步驟採用 Deflated Sharpe Ratio 做事後校正（見 Step 6）。不要靜默跑完就好，這一步的警示是必要的。

### Step 3 — 詢問資金與成本假設（每次必問）
1. 起始資金？
2. 手續費率（含滑價假設）？
3. 單筆進場資金比例規則？
4. **永續合約資金費率（若標的是加密貨幣永續合約，必問）**：策略是否會部署在永續合約上？若是，是否已把歷史資金費率序列納入回測？資金費率每 8 小時結算一次，對持倉跨多個結算時點的短線/波段策略，累積費率損益可能比市場衝擊成本更大，是回測與實盤落差的主要來源之一。有歷史費率序列時用 `scripts/funding_rate_cost.py` 的 `funding_pnl_for_trades()` 逐筆結算疊加進淨報酬；只有平均費率假設時用 `flat_funding_assumption_pnl()` 並在報告中標註「平均費率假設、未用歷史序列」——趨勢行情中費率會聚集飆高（剛好是突破策略獲利的時段），平均假設會系統性低估做多方向的成本，這點要寫進報告。若使用者用現貨資料回測卻要部署在永續上，必須在報告中明確標註這項結構性缺口。
5. **是否需要額外做非線性市場衝擊成本估算**：固定手續費%假設是線性模型，低估大單相對於商品流動性的真實執行成本。若使用者的部位規模相對於商品日均量不小（或使用者不確定），用 `scripts/market_impact_cost.py` 的平方根衝擊模型額外估算一次，與線性假設的手續費/滑價數字並列呈現，不要互相取代。`impact_coefficient` 預設是未校正值；若使用者手上有歷史實際成交/滑價紀錄，用 `calibrate_impact_coefficient_robust()` 校正（比單純 OLS 版本多了極端值穩健性），檢查三個估計值（OLS、穩健比率估計、剔除極端值後的OLS）是否一致——若差異很大，代表係數本身不穩定，報告中要呈現範圍而非單一數字；若沒有歷史資料，維持用預設值並在報告中清楚標註「未校正」。
6. **資金目標三問（v14；只要會用槓桿、或使用者講到「翻倍」「N 個月內」這類目標就必問）**：(a) 目標倍數與期限？(b) 權益跌到幾倍就停手？願意整筆歸零也可以，但要講明白；(c) 期限內最多能接受多高的爆倉／停手機率？**(c) 必須在看到 Step 9B 的結果之前回答並記錄**，理由跟預登記通過標準一樣：看完表再定門檻，門檻就沒有意義。
7. **小資金可行性（v14；同上條件必做）**：從交易所當天的合約規格取得每個商品的最小下單量、數量級距、最小名目金額、維持保證金率，呼叫 `scripts/small_account.py` 的 `account_feasibility()`。不可用記憶中的規格。結果為 `not_tradeable` 就停下來換商品或減少持倉檔數；`tradeable_only_before_drawdown` 代表虧到停手線之前就會下不了單，要提高停手線。費用用 `fee_drag()` 換算成佔本金的比例呈現，槓桿會把費用同倍放大。

### Step 4 — 詢問是否需要跨資產穩健性測試（每次必問）
在開始優化前先問使用者：這個策略邏輯是否要同時在 1-2 個相關/同類商品上跑一次一致性檢查（例如策略是在台積電上開發的，就問要不要也丟到聯電、其他權值股測一次）。單一商品上表現好、換到高度相關的商品完全失效，是過擬合的強訊號。使用者可以選擇跳過（例如策略本來就是設計給單一商品的特殊事件驅動邏輯），但一定要問過、並在報告中註記使用者的選擇與理由。

### Step 5 — 執行參數優化回測（排序邏輯：風險調整後指標優先，不是原始報酬率）

**前置條件（v11 強制）：假設預登記。**跑任何新家族（或新變體批次）的網格之前，必須已用 `session_registry.register_hypothesis()` 登記：經濟機制（誰在交易另一邊持續虧錢、為什麼）、預測、預先承諾的網格大小、預先寫死的通過標準。**家族沒有假設登記時拒跑網格**——這是把「測 100 個隨機想法挑最好」變成「測少數有理由的假設」的執行機制，也是降低多重測試負擔的正規做法（Arnott-Harvey-Markowitz 2019 回測協議）。詳見 `references/hypothesis-first.md`。報告需引用登記內容並對照結果與預測是否一致。
跑過所有參數組合。**排序主指標用 Calmar 或 Sortino Ratio，不是原始收益率。** 原始報酬率優化容易篩選出高波動、單邊爆賺、實盤極易大幅回撤的過擬合組合，這是業界公認的常見錯誤，本流程不重蹈覆轍。收益率作為報告中的參考欄位保留，但不作為排序依據。

**樣本數門檻（必要條件，不是建議）**：任何參數組合，若其樣本內（IS）交易筆數過少不足以支撐可靠的統計推論，直接標記為「樣本不足，排除評比」，不得進入前10名候選名單，並在報告中列出被排除的原因。

### Step 6 — 過擬合統計校正（標準必做，這是本流程與多數散戶回測最大的差異）
在得到候選前10名後，**不能只用參數熱力圖 + 相關性做目視判斷**，必須做以下統計校正：

1. **參數熱力圖**：整個參數空間的收益率/Calmar 分布，檢查最佳點周圍是否形成穩定「高原」而非孤立尖峰。
2. **前10名權益曲線相關性**：避免10組其實是同一邏輯的高相關變體。
3. **跨執行測試次數累加（先做這個，再算 DSR）**：呼叫 `scripts/session_registry.py`——先用 `register_run()` 把本次的策略家族名稱、變體描述、參數組合數、資料區間登記進本地登記簿（登記簿路徑與使用者確認，建議放在策略專案資料夾內固定位置），再用 `cumulative_trials()` 查同一策略家族歷史累積測試次數。**若同一核心邏輯過去已跑過本流程（例如不同 ATR 模式的大版本迭代），DSR 的 n_trials 要用累積總數而非本次數字**，並在報告標註「本次 DSR 已計入歷史累積測試次數 N，而非僅本次的 M」。誠實揭露：登記簿依賴使用者以一致的家族名稱登記、且跨機器/跨對話需自行維護檔案連續性，這個依賴要在報告中說明，登記簿不存在或首次使用時照常進行但註記「無歷史累積記錄可查」。
4. **IID 假設檢查（算 DSR 前必做）**：DSR/PSR 的變異數修正假設報酬序列獨立同分布（IID），但趨勢延續型策略的交易報酬結構性帶有正自相關，會讓 DSR 系統性偏樂觀（危險方向）。呼叫 `scripts/dsr.py` 的 `ljung_box_test()` 檢定交易報酬序列自相關；若 5% 水準下拒絕 IID，報告必須明確標註「DSR 可能因序列相關性偏樂觀，實際過擬合風險可能高於呈現數字」。同時用 `lo_adjusted_annual_sharpe()`（Lo 2002 自相關調整年化）與天真 sqrt(q) 年化並列呈現，兩者落差本身就是序列相關嚴重程度的量化展示。這是揭露機制，不是修正機制——目前沒有把自相關修正直接放進 DSR 公式，這個限制要如實寫進報告。
5. **測試次數的估計**：呼叫 `scripts/effective_trials.py` 的 `estimate_effective_trials()`，取得三個數字：原始測試組合數（`n_raw`）、Li-Ji 特徵值法有效獨立次數（`n_effective_li_ji`）、分群法有效獨立次數（`n_effective_clustering`，用階層式分群+輪廓係數選最佳群數，概念上更貼近「這些參數組本質上是幾個不同的想法」）。**報告中三個數字都要呈現**：`n_raw` 作為主要、保守的輸入（測試次數用多不用少，才不會低估過擬合風險）；後兩者作為次要參考，且要註明分群法在參數組彼此接近獨立時可能給出偏低、不穩定的估計（這是實測驗證過的已知行為差異，不是理論猜測），可信度不如 Li-Ji 法；但分群法在參數組確實存在潛在共同結構時（例如很多組其實共享同一個核心邏輯），比 Li-Ji 法更能反映「真正有幾個不同想法」。不要只用其中一個數字、也不要用任何一個有效次數直接取代原始次數。
6. **Deflated Sharpe Ratio (DSR)**：呼叫 `scripts/dsr.py` 的 `deflated_sharpe_ratio()`，用選中策略的報酬序列，分別代入 `n_raw`（含第 3 點的跨執行累積數與 Step 0 的隱性窺探估計，作為敏感度區間上緣）與 `n_effective_li_ji` 算多次，報告中呈現這個範圍（例如「DSR 在 3%〜12% 之間，取決於如何界定獨立測試次數」），不要假裝只有單一精確數字。**不要手動重新推導這條公式**——偏態/峰態定義（excess vs non-excess）、年化與否等細節很容易出錯，這份 script 已經處理好並附有 smoke test。未校正的 Sharpe 只能當輔助參考並明確標註「未校正」。
7. **PBO (Probability of Backtest Overfitting，透過 CSCV)**：先呼叫 `scripts/pbo_cscv.py` 的 `suggest_n_blocks()`，依實際樣本長度取得建議的區塊數（若回傳 `too_short=True`，必須在報告中明確標註 PBO 結果證據力不足），再呼叫 `compute_pbo()` 取得 PBO。同樣不要手動重新推導 CSCV 的組合邏輯。PBO 過高（無絕對通用閾值，但明顯偏高，如 >50%）代表這組參數很可能只是雜訊擬合，即使 Calmar 再漂亮也要在結論中明確示警。

公式背景與判讀原則見 `references/overfitting-controls.md`，實作一律呼叫 `scripts/dsr.py`、`scripts/pbo_cscv.py`、`scripts/effective_trials.py`，不要在對話中重新手刻。**這一步不可省略、不可只做定性判斷帶過**，這是整份流程統計嚴謹性的核心。

### Step 7 — 詢問樣本外驗證方法（每次必問，且要客製化講解優缺點，並包含 embargo 概念）
向使用者說明三種方法對當前策略的優缺點，讓使用者選擇：
1. **固定比例切一次**
2. **滾動式 Walk-Forward**（Anchored 或 Rolling，可選 regime-aware 切分：依波動度/市場狀態分段而非純時間切分）
3. **CPCV (Combinatorial Purged Cross-Validation)**：近年學界研究認為在抑制過擬合風險上優於傳統 walk-forward，但實作與運算成本最高，適合資料量夠大、且策略要拿去做嚴肅資金部署決策的情況

**不論選哪一種，只要切分訓練/測試邊界，都必須在邊界留 embargo 緩衝區**（緩衝長度至少涵蓋策略中最長的 rolling window 特徵長度），避免訓練/測試邊界因特徵計算的前視性造成資料洩漏。這點過去容易被忽略，必須明確執行並在報告中註記緩衝長度。

詳細比較框架、regime-aware 與 CPCV 說明見 `references/oos-methods.md`。

若選擇 Walk-Forward，計算 **WFE = OOS總報酬 / IS總報酬**；若選擇 CPCV，計算並報告完整的 PBO 分布。

### Step 7B — 穩健性關卡（v14，強制）
DSR/PBO 只校正「試了幾組參數」，看不到輸入資料本身的偏差。規則凍結後、跑 Step 8 之前，用**同一套規則、1 倍槓桿、淨報酬**產生以下四組序列，交給 `scripts/robustness_gate.py` 的 `robustness_gate()`：
1. `universe`：含已下市商品、逐時點認定的完整商品池（只有存活商品不算通過，會判 `missing`）
2. `offsets`：每一種可能的調倉起點，全部都跑，不可只挑幾個；**從中挑最好的起點等於多測一輪參數**，要登記進 session registry
3. `delays`：訊號後立刻成交，以及再晚一根 K 棒
4. `costs`：1 倍與 2 倍成本

沒跑的項目算「未通過」，不是「沒問題」。確實不適用的（例如單一商品沒有商品池問題）用 `not_applicable` 附理由豁免。**結果是 `fail` 就停止，不得進入 Step 9B 用槓桿補救**；`incomplete` 要在摘要寫明缺哪幾項。預設門檻是經驗值、未校正，要改就在 Step 5 假設預登記時先寫死。詳見 `references/survival-gates.md`。

### Step 8 — Monte Carlo Permutation Test (MCPT)
對最終候選參數組跑 MCPT，明確指定排列方法（建議：排列交易報酬序列的順序，保留個別交易的損益分布但打亂時間順序，藉此檢驗績效是否依賴特定的時間排列/市場時機，而非單純的損益分布本身），重複 ≥1000 次，計算原始策略績效在隨機分布中的百分位（等同 p-value）。搭配 Bootstrap 重抽樣對 Sharpe/CAGR 估計 95% 信賴區間。

**MCPT 可視圖（v10 起強制，不可只報數字）**：呼叫 `scripts/mcpt_plot.py` 的 `mcpt_plot()`，把排列分布直方圖 + 原始策略位置標記存成 PNG，並嵌入報告第八節。只報一個百分位數字會隱藏讀者最需要判斷的資訊——觀測值落在 null 分布的主體、肩部還是遠尾，視覺呈現與數字缺一不可。此 script 需要 matplotlib（本 skill 依賴清單見下方 Tests 段）。

### Step 9 — 凱莉公式與部位管理
呼叫 `scripts/kelly.py` 的 `kelly_variants()` 計算 Full / Half / Quarter Kelly，不要手動重算。若 Full Kelly 為負值，script 會回傳明確的警語，report 中要原樣呈現這個警語，不能省略或淡化。

### Step 9B — 達標與爆倉模擬（v14；使用槓桿或有資金目標時強制）
DSR、PBO、MCPT 對槓桿完全無感：報酬全部乘 10，DSR 一模一樣。「優勢是不是真的」和「撐不撐得到目標」是兩個問題，這一步回答後者。
1. 用**樣本外**的 1 倍淨報酬呼叫 `scripts/goal_ruin_sim.py` 的 `goal_race_table()`，帶入 Step 3 的目標、停手線、期限；停手線不得低於 `account_feasibility()` 的 `min_tradeable_multiple`
2. **盡量提供 `mae`（每期盤中最大不利變動）**。沒有它就看不到盤中強平，爆倉機率會被低估；輸出的 `warnings` 要全部寫進報告
3. 用 `choose_leverage()` 選槓桿，`max_ruin_prob` 用使用者事先給的數字。它以「優勢打對折」的情境做決定，不可改用回測原始優勢
4. 判定為 `ruin_budget_exceeded` 或 `goal_driven_by_luck` 時，結論就是「在這個條件下沒有合適的槓桿」，不可放寬門檻重跑到通過
5. 報告必須附 `format_table()` 的完整表格，包含零優勢那幾列。**達標機率不可單獨引用，一定要和爆倉機率並列**

爆倉機率是下限：bootstrap 不會產生比樣本更糟的崩盤，這點要寫進局限章節。

### Step 10 — 投組層級相關性檢查（每次必問）
詢問使用者：目前是否已經有其他策略在實盤或紙上交易中運行。若有：
1. 取得（或請使用者提供）既有策略的歷史報酬序列
2. 計算新策略與既有策略的報酬相關係數
3. 估算新策略對整體投組風險的邊際貢獻（marginal contribution to portfolio risk），而不是只看新策略自己的獨立 Sharpe

高相關的新策略即使自己單獨看起來不錯，對整體投組的分散效果也有限，這點必須在報告中明確指出。若使用者目前沒有其他策略，這步驟可以簡短註記略過，但仍要問過。

### Step 11 — 與業界標準函式庫交叉驗證
除了手動計算的指標，額外用 `quantstats`（或 `pyfolio`）針對同一組報酬序列生成一次標準化 tearsheet，兩者數字互相比對。若手算結果與函式庫結果有顯著落差（非四捨五入誤差等級），必須先排查手算公式或資料處理是否有誤，不能兩邊數字打架還照樣出報告。函式庫版本的 tearsheet 圖表可以直接附在報告附錄，作為第三方可信度佐證。詳見 `references/library-integration.md`。

### Step 12 — 產出深度回測報告

**標準指標與圖表(v13 強制,不可跳過)**:每份深度報告(含變體判定報告)必須呼叫 `scripts/report_metrics.py`——`standard_metrics()` 生成完整指標表(獲利因子、Sharpe、Sortino、Calmar、最大回撤與水下期、勝率、盈虧比、期望值、連虧、偏態峰態等,逐項照列不可挑選;IS 與 OOS 各一張同格式並列),`standard_charts()` 生成標準四面板圖(權益 log、水下回撤、逐期報酬、滾動年化波動率)。此要求的由來:v10-v12 期間連續多份報告各自挑選指標、格式不一致,模板雖列出項目但無強制與現成實作而被跳過——v10 教訓的再次應用。
依 `references/report-template.md` 的架構產出 Markdown 報告，語氣站在「資深量化交易員 + 專業造市商」角度：重點在指出風險與局限，不是只呈現亮眼績效。所有指標公式見 `references/metrics-formulas.md`，過擬合校正細節見 `references/overfitting-controls.md`。報告存成 `.md` 檔，圖表存成 `.png` 並用相對路徑於 markdown 中引用。

**報告開頭必須有明確的「模擬/回測績效」揭露聲明**：清楚註明這是模型/回測結果，不是實際交易紀錄，過去或模擬績效不保證未來表現；所有績效數字要清楚標註是「總報酬（gross，未扣費用）」還是「淨報酬（net，已扣手續費/滑價）」，不能只給一個數字讓讀者自己猜。這是美國業界對模擬績效揭露的長期慣例（可追溯至 SEC 對 Clover Capital 的不採取行動函釋），即使使用者只是自己內部參考用，養成這個習慣也能避免日後把回測數字誤當實盤數字使用。

### Step 13 — 敘事一致性審查（報告產出後，強制執行，不可跳過）
報告草稿寫完後，在交給使用者之前，先做一次審查，避免「算數字的 agent 跟寫摘要的 agent 是同一個」造成敘事比數字樂觀的結構性偏誤：

1. **Layer 1（強制、deterministic）**：呼叫 `scripts/consistency_flags.py` 的 `check_consistency()`，輸入這次算出的關鍵數字（DSR、PBO、IS/OOS報酬、Kelly、MCPT p-value、OOS交易筆數、WFE、Step 7B 的 verdict、Step 9B 選定列的 p_goal/p_ruin/edge_lift、`standard_metrics()` 的 bust 等）與報告的摘要/局限段落文字，取得規則性矛盾清單。
2. **Layer 2（僅在 Task tool 可用時）**：若當下環境有 subagent 可用，把 Layer 1 的結果連同完整報告全文交給一個全新 context 的 subagent，依 `references/consistency-review.md` 的任務模板，檢查 Layer 1 規則沒抓到的語氣不一致。**沒有 Task tool 的環境（例如 claude.ai 一般對話），由同一個 agent 依同一份 rubric 自我審查一次，不要略過這一步、也不要假裝呼叫了不存在的工具。**
3. **處理**：抓到的問題直接修正報告用詞，讓敘事跟數字一致，不用逐項列出改了什麼。只有問題等級是「方向性誤導」（結論方向跟數字支持的方向相反）時，才在最終報告留一句簡短註記，說明這裡經過複核後調整；語氣微調（tone_drift）不需要註記，悄悄修正即可。

詳見 `references/consistency-review.md`。這一步的紅旗規則清單目前不是窮舉，遇到新的矛盾模式應該回頭補進 `scripts/consistency_flags.py`。

### Step 14 — 詢問是否需要部署後監控機制（報告產出後，每次問一次）
報告完成不代表流程結束。回測再嚴謹，都只是對歷史的統計推論，實盤/紙上交易階段的真實表現才是最終檢驗。詢問使用者：
1. 這個策略接下來是否會進入紙上交易或小部位實盤？
2. 若是，是否要現在就附上監控設定說明？

若使用者要監控機制：提供 `scripts/deployment_monitoring.py` 的使用方式——
- 用 `cusum_decay_alarm()` 對之後累積的實盤/紙上交易報酬序列做 CUSUM 偵測均值層級的漂移，基準用回測 OOS 或 Walk-Forward 段的均值/標準差（不要用 IS 優化段）
- 用 `tail_risk_drift_flag()` 額外檢查尾端風險是否惡化——CUSUM 只能抓均值往下漂移，抓不到「均值還好、但尾端風險變胖」這種情況，這是 v3 明確記錄的已知缺口，v4 補上這個輔助檢查，但它只是比率型的經驗法則，不是正式統計檢定，要跟使用者說清楚這點差異。`breach_multiple` 預設值 1.5 未經驗證；若使用者累積了至少4個以上、且同時有「健康」與「衰退」標記的歷史實盤/紙上交易片段，可用 `calibrate_breach_multiple()` 做資料驅動校正，否則維持預設值並明確標註未校正

**小額真倉關卡（v14；紙上交易後、放大資金前必做）**：Demo 測不到真實滑價。先用最小可下單部位跑真倉，每筆成交用 `scripts/live_pilot_gate.py` 的 `fill_cost_bps()` 換算成本，再用 `pilot_cost_gate()` 判定 `scale_up`／`keep_measuring`／`insufficient_sample`／`stop`。可接受的成本上限要在開始前寫死。只有 `scale_up` 才能加碼；優勢是否衰退仍由上面的 CUSUM 負責，兩者都要看。

這不是自動化交易系統，是每次使用者累積一批新的實盤資料後，回來讓 agent 跑一次檢查的輕量流程。詳見 `references/deployment-monitoring.md`。

若使用者目前還不會實盤/紙上交易（例如還在多策略比較階段），這步驟可以簡短註記略過，但仍要問過，並可以提醒使用者之後要進入實盤前記得回來設定。

## 參考文件
- `references/iteration-principles.md` — **修改此 skill 本身時必讀**，每次迭代的強制治理規則
- `references/TODO.md` — 跨版本累積的待辦清單，迭代此 skill 前先看這份決定範圍
- `references/consistency-review.md` — Step 13 敘事一致性審查的紅旗規則清單與 subagent 任務模板
- `references/oos-methods.md` — Step 7 討論樣本外驗證方法時使用的詳細比較框架（含 embargo、regime-aware、CPCV）
- `references/overfitting-controls.md` — Step 6 過擬合統計校正的公式與實作細節（DSR、PBO/CSCV、最低樣本數門檻），實作對應 `scripts/dsr.py`、`scripts/pbo_cscv.py`
- `references/metrics-formulas.md` — 所有指標的計算公式，Kelly 對應 `scripts/kelly.py`，市場衝擊成本對應 `scripts/market_impact_cost.py`
- `references/library-integration.md` — Step 11 與 quantstats/pyfolio 交叉驗證的做法
- `references/deployment-monitoring.md` — Step 13 部署後監控機制，對應 `scripts/deployment_monitoring.py`
- `references/survival-gates.md` — v14：Step 7B 穩健性、Step 9B 達標與爆倉、Step 14 小額真倉三道關卡的判讀方式與限制
- `references/report-template.md` — 深度回測報告的完整 Markdown 模板結構

## Scripts（一律呼叫，不要在對話中重新手刻公式）
- `scripts/dsr.py` — Deflated Sharpe Ratio / Probabilistic Sharpe Ratio；v9 起含 `ljung_box_test()`（IID 假設檢定）與 `lo_adjusted_annual_sharpe()`（Lo 2002 自相關調整年化）
- `scripts/session_registry.py` — 跨執行策略測試登記簿：`register_run()` 登記本次測試、`cumulative_trials()` 查同家族累積測試次數，供 Step 6 的 DSR 使用累積數
- `scripts/funding_rate_cost.py` — 永續合約資金費率成本：`funding_pnl_for_trades()` 用歷史費率序列逐筆結算、`flat_funding_assumption_pnl()` 平均費率退階假設（須標註未校正）
- `scripts/effective_trials.py` — 有效獨立測試次數估計，含 Li-Ji 特徵值法與階層分群法兩種獨立估計
- `scripts/pbo_cscv.py` — PBO via CSCV，含 `suggest_n_blocks()` 依樣本長度自動建議切法
- `scripts/kelly.py` — Full/Half/Quarter Kelly
- `scripts/market_impact_cost.py` — 非線性市場衝擊成本（平方根模型）、容量檢查、`calibrate_impact_coefficient()`/`calibrate_impact_coefficient_robust()` 歷史資料係數校正（含極端值穩健版本）
- `scripts/deployment_monitoring.py` — CUSUM 均值層級偵測、`tail_risk_drift_flag()` 尾端風險層級偵測、`calibrate_breach_multiple()` 資料驅動門檻校正、`sensitivity_analysis()` 系統性敏感度分析
- `scripts/consistency_flags.py` — Step 13 敘事一致性 Layer 1 規則檢查
- `scripts/mcpt_plot.py` — Step 8 MCPT 排列分布直方圖（v10 起報告強制附圖）
- `scripts/report_metrics.py` — v13：Step 12 強制的標準指標表 `standard_metrics()`（獲利因子/Sharpe/Sortino/回撤/勝率/盈虧比等完整清單）與標準四面板圖 `standard_charts()`（權益/水下/逐期報酬/滾動波動率）
- `scripts/small_account.py` — v14：小資金可行性，`account_feasibility()`（最小下單限制）、`liquidation_distance()`（強平距離）、`fee_drag()`（費用佔本金比例）
- `scripts/robustness_gate.py` — v14：Step 7B 穩健性關卡（商品池、調倉起點、延遲、成本）
- `scripts/goal_ruin_sim.py` — v14：Step 9B 達標與爆倉模擬，`goal_race_table()`、`choose_leverage()`、`format_table()`
- `scripts/live_pilot_gate.py` — v14：Step 14 小額真倉成本關卡
- `scripts/multiple_testing.py` — v11：跨家族多重測試校正，`benjamini_hochberg()`（FDR 控制）與 `harvey_liu_zhu_hurdle()`（t≥3 粗篩）；跨家族總結報告時使用，與 DSR 並列不互相取代
- `scripts/session_registry.py` 的 `register_hypothesis()`/`get_hypothesis()` — v11：Step 5 前置的假設預登記（機制/預測/網格承諾/通過標準）

所有 script 都內建 `if __name__ == "__main__"` smoke test，若對計算結果有疑慮，先直接執行該檔案確認邏輯正常，再套用到實際策略資料上。

## Tests
本 skill 的完整 Python 依賴：numpy、scipy、scikit-learn（`effective_trials.py` 分群法）、matplotlib（`mcpt_plot.py`）、pytest。`tests/` 底下有對應每支 script 的 pytest 單元測試（`pip install pytest --break-system-packages` 若環境未安裝），修改任何 `scripts/` 底下的邏輯後，跑 `python3 -m pytest tests/ -v` 確認全部通過，不要只靠手動執行 smoke test——這是 v6 從一次實際踩到的死碼 bug 中得到的教訓，見迭代治理原則。
