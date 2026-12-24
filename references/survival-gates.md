# 生存關卡（v14）：優勢是真的之後，還要撐得到目標

DSR、PBO、MCPT 回答「這個優勢是不是雜訊」。使用槓桿、或本金小且有翻倍目標時，還有三個問題它們答不了，各由一道關卡負責。

| 關卡 | 步驟 | 問題 | Script |
|---|---|---|---|
| 穩健性 | 7B | 換成完整的資料、別的起點、慢一點、貴一點，還賺嗎？ | `robustness_gate.py` |
| 達標與爆倉 | 9B（前置：Step 3 的可行性檢查） | 先達標還是先出局？ | `goal_ruin_sim.py`、`small_account.py` |
| 小額真倉 | 14 | 真實成交成本吃不吃得掉優勢？ | `live_pilot_gate.py` |

順序不可對調。第一關沒過就談槓桿，只是把虧損放大。

## 達標與爆倉表怎麼讀

- **零優勢那幾列是基準線**。沒有優勢、沒有期限時，「先翻倍、後腰斬」的機率是 1/3（公平賭局：p×2 + (1−p)×0.5 = 1），不是 0。所以「三成機率翻倍」本身不是策略有效的證據
- **`edge_lift`（優勢貢獻）** = 達標機率 − 同槓桿下零優勢的達標機率。這才是策略帶來的部分
- **看「優勢打對折」那幾列做決定**。回測均值是偏樂觀的估計，參數不確定時應該縮小下注（Baker & McHale 2013 針對 Kelly 的結論）。打對折是保守慣例，不是估計出來的數字
- **槓桿不是越高越好**。超過某個點後，波動拖累會讓達標機率下降、爆倉機率繼續上升
- `median_final_multiple` 常比平均值低很多：平均值被少數大賺的路徑拉高，中位數才是「一般會發生的結果」

## 已知限制（報告必須照寫）

1. 模擬只重播樣本裡出現過的行情，沒有更糟的崩盤，**爆倉機率是下限**
2. 沒有 `mae` 時看不到盤中強平，低估更多
3. 槓桿固定、每期免費重設。Browne (1999) 證明最大化期限內達標機率的策略是動態的，落後時會加大風險。這裡**刻意不實作**，因為它用更高的歸零機率換達標機率
4. 強平距離用最低風險限額級距、單一部位計算，不含強平手續費
5. 穩健性門檻（七成起點為正、延遲與加倍成本後保留一半）是經驗值，未經校正
6. 小額真倉測得到點差和延遲，測不到放大資金後的市場衝擊；信賴區間把同一次調倉的成交視為獨立，會偏窄

## 參考文獻

- Browne (1999), *Reaching goals by a deadline: digital options and continuous-time active portfolio management*, Advances in Applied Probability 31, 551–577
- Baker & McHale (2013), *Optimal Betting Under Parameter Uncertainty: Improving the Kelly Criterion*, Decision Analysis 10(3), 189–199
- Politis & Romano (1994), *The Stationary Bootstrap*, JASA 89
- Hoffstein, Sibears & Faber (2019), *Rebalance Timing Luck: The Difference Between Hired and Fired*
