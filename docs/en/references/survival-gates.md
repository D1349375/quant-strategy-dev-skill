# Survival Gates (v14)

> English version of [`references/survival-gates.md`](../../../references/survival-gates.md).
> The Chinese file is what the agent loads at runtime; if the two disagree, it is
> authoritative.

DSR, PBO and MCPT answer "is this edge noise?". With leverage, or a small account and a
goal such as doubling, three further questions remain. Each has its own gate.

| Gate | Step | Question | Script |
|---|---|---|---|
| Robustness | 7B | Does it still earn on complete data, other rebalance starts, later fills, higher costs? | `robustness_gate.py` |
| Goal versus ruin | 9B (after the Step 3 feasibility check) | Does the account reach the goal or the floor first? | `goal_ruin_sim.py`, `small_account.py` |
| Live pilot | 14 | Do real execution costs consume the edge? | `live_pilot_gate.py` |

The order is fixed. Discussing leverage before the first gate passes only magnifies a loss.

## Reading the goal-versus-ruin table

- **The zero-edge rows are the baseline.** With no edge and no deadline, the probability of
  doubling before halving is 1/3 (a fair game: 2p + 0.5(1 − p) = 1), not 0. "A 30% chance of
  doubling" is therefore not evidence that a strategy works.
- **`edge_lift`** is P(goal) minus P(goal) at zero edge and the same leverage: the part the
  strategy contributes.
- **Decide on the half-edge rows.** A backtested mean is an optimistic estimate, and bets
  should shrink under parameter uncertainty (Baker & McHale 2013, for Kelly). Half is a
  conservative convention, not an estimate.
- **More leverage is not always better.** Past some point volatility drag lowers P(goal)
  while P(ruin) keeps rising.
- `median_final_multiple` is often far below the mean, which a few large winners pull up.
  The median describes the typical outcome.

## Known limitations (reproduce them in the report)

1. The simulation replays only what the sample contains, never a worse crash, so **P(ruin)
   is a lower bound**.
2. Without `mae`, intra-period liquidation is invisible and the understatement is larger.
3. Leverage is constant and reset each period for free. Browne (1999) shows the policy that
   maximizes P(goal by deadline) is dynamic and takes more risk when behind. It is
   **deliberately not implemented**, because it buys goal probability with a higher chance
   of losing everything.
4. Liquidation distance assumes the lowest risk-limit tier and a single position, and
   excludes liquidation fees.
5. The robustness thresholds (70% of offsets positive; half the return retained after delay
   or doubled costs) are heuristics, not calibrated.
6. A pilot measures spread and latency, not the market impact of a larger account. Its
   confidence interval treats fills from one rebalance as independent, so it is too narrow.

## References

- Browne (1999), *Reaching goals by a deadline: digital options and continuous-time active
  portfolio management*, Advances in Applied Probability 31, 551–577
- Baker & McHale (2013), *Optimal Betting Under Parameter Uncertainty: Improving the Kelly
  Criterion*, Decision Analysis 10(3), 189–199
- Politis & Romano (1994), *The Stationary Bootstrap*, JASA 89
- Hoffstein, Sibears & Faber (2019), *Rebalance Timing Luck: The Difference Between Hired
  and Fired*
