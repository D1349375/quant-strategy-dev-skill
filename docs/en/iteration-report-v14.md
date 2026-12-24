# Iteration Report v13 → v14

> English version of [`docs/zh/iteration-report-v14.md`](../zh/iteration-report-v14.md).

**Perspective:** survival under leverage and with a small account
**Trigger:** the user wants to validate small-account strategies with a doubling goal. The
existing pipeline was checked first and found insufficient.

## Gaps found

1. **Blind to leverage.** The same returns scaled from 1x to 20x give an identical DSR (0.617
   throughout on synthetic data), although the account was wiped out from 5x upward
2. **No probability of reaching the goal before ruin.** Kelly alone ignores deadlines, floors
   and liquidation
3. **Data bias was one question in the template's limitations section**, with no script: the
   third occurrence of the v10 and v13 failure mode
4. **No exchange minimums or liquidation distance**, so a small-account backtest may describe
   orders that would be rejected
5. **No decision rule for live costs**, only a reminder that they may be higher

## What was done

| Addition | Where | Content |
|---|---|---|
| `robustness_gate.py` | Step 7B | Complete universe, all rebalance starts, delay, doubled costs; not run means not passed |
| `small_account.py` | Step 3 | Order feasibility at the start and at the floor, liquidation distance, fee drag |
| `goal_ruin_sim.py` | Step 9B | Stationary bootstrap of goal versus ruin; chooses leverage on half the edge and shows the zero-edge baseline |
| `live_pilot_gate.py` | Step 14 | Real fill cost against break-even cost |

Also: four new rules in `consistency_flags.py` (bust not stated, ruin probability not
mentioned, luck-driven goal not disclosed, positive language without a robustness pass),
`has_total_loss_period` in the `dsr.py` output, and template sections 5.1 and 7.1. Tests went
from 118 to 177.

## Existing bugs fixed on the spot

1. **`standard_metrics()` kept compounding after a bust.** A period losing more than 100% made
   equity negative and a second one made it positive again. It once printed a total return of
   −924% and a drawdown of −159% without warning. The series now stops there and reports
   `bust`
2. **`standard_metrics()` and `standard_charts()` left out opening losses.** Drawdown was
   measured from the first close, so a 30% loss in the first period showed as none. **Earlier
   reports whose first period was a loss may understate drawdown and underwater length**
3. **The README's DSR example did not run**; it lacked the required `sr_trials`

## A mistake made during development

The first `small_account` used one threshold for both "will the exchange reject this" and "how
large is the rounding error", and so called the same account both tradeable and underfunded.
Rejection now decides the verdict; an overly coarse quantity step is listed as
`coarse_sizing`.

## Verification

- Zero edge without a deadline is checked against the fair-game value of 1/3, and its mean
  final multiple against 1.0
- Liquidation distance is checked by confirming that the remaining margin equals maintenance
  margin at that price, for long and short at three leverages each
- The packaged `.skill` was unpacked into a clean directory and the full suite run there

## Comparison with current practice (governance rule 2)

- **Overfitting control:** the search found nothing that replaces DSR/PBO/CPCV or adds leverage
  and ruin to them, so they stay. The search was limited in depth and should be repeated
- **Reaching goals by a deadline:** Browne's (1999) optimum raises leverage dynamically and is
  deliberately not adopted; see `references/survival-gates.md`. Only the abstract and citing
  works were available, not the full text
- **Bet shrinkage:** Baker & McHale (2013) support smaller bets under parameter uncertainty.
  Half is a convention, not their formula
- **Timing luck:** Hoffstein, Sibears & Faber (2019) support running every start
- **Execution cost models and institutional disclosure formats** were not searched again this
  round and should be next time

## Residual risks

| Risk | Why not now | Next step |
|---|---|---|
| The simulation never crashes harder than the sample | Crash size and frequency need a basis; invented numbers are false precision | Build scenarios from extreme days including delisted symbols |
| Rule-of-thumb block length | First establish whether conclusions are sensitive to it | Compare several lengths on a real strategy; implement corrected Politis-White if sensitive |
| Uncalibrated thresholds | Needs several strategies with live outcomes | Compare gate results with live results once available |
| Several positions liquidated as one | Needs per-symbol margin and correlation data | Move to portfolio level once a backtest engine is connected |
| 9B does not check that 7B passed | Needs state across steps, affecting the registry format and older families | Design together with the Step 5 refusal |

In addition, the four new scripts have been verified on synthetic data only. **They have not
yet been through the full pipeline on a real strategy.**
