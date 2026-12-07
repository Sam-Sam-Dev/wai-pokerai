# Ultimate hand audit

The baseline is the two-seat router in `myAI_ultimate.py`. This audit used 54 six-seat local WAI tournaments, with equal numbers at 200 chips and 1/2 blinds, 1,200 and 2/4, and 1,800 and 3/6. The audit covered **2,831 hands and 7,089 Ultimate decisions**. Both the offline audit and the tournaments used the same WAI engine as the previous router benchmark. [Baseline audit data](baseline-audit.json) · [All 54 baseline replays](baseline-replays.zip)

| Observation | Count |
| --- | ---: |
| Last voluntary chip commitment was a call among busts with a voluntary action | 31 of 39 |
| Two-way all-in calls at least 10 percentage points below break-even against the actual holding | 25 of 108 |
| Heads-up river folds that were ahead of the actual holding | 11 of 115 |
| Unraised premiums folded at the first preflop action | 0 of 95 |
| Unraised weak offsuit hands at the first action that limped in | 198 of 532 |
| Unraised weak offsuit hands at the first action that raised | 0 of 532 |

An all-in call can be correct against the opponent’s range while losing equity against the hand recorded in the replay. River folds can also be correct against a betting range that includes occasional bluffs. The audit uses actual holdings retrospectively and supplies test cases for the policy comparisons.

- **Preflop, 55 against AA.** The call needed 49.3% equity and had 21.1% against the dealt holding. The classifier receives the bet size, while the sampler weights all legal holdings within each predicted preflop class equally. [Replay, hand 12 frame 10](replay-examples/audit-2-60317123-1-base.json.gz)
- **Turn, QJ against QQ.** The call needed 31.3% and had 4.5% on 8♣ 7♦ J♠ 2♦. The hand cost 300 big blinds. [Replay, hand 1 frame 18](replay-examples/audit-2-60317126-2-base.json.gz)
- **River, 94 against KJ.** Ultimate bet the river and then called an all-in raise with no showdown equity. It needed 32.0% on J♥ T♥ A♥ K♠ 7♥. [Replay, hand 60 frame 17](replay-examples/audit-0-60317118-5-base.json.gz)

The raise simulator puts every live opponent’s additional call into the pot. That favors value bets and omits the immediate payoff when opponents fold. The steal experiments used recorded fold frequencies and discounted the estimated equity when called. The short-stack experiments tested if an existing policy could replace a limp or check with a raise in an unraised preflop pot. They kept Ultimate’s response to an existing raise.

## Candidate rules

| Trial identifier | Change |
| --- | --- |
| `risk` | Add a margin for model error when calls cost at least six big blinds and 20% of the remaining stack. |
| `steal` | Consider the smaller simulated bet against a sole live opponent with sufficient recorded folds. |
| `steal_wide` | A lower fold threshold with eligibility to override proposed folds and adjust raise sizes. |
| `both` | Apply the large-call margin and the conservative steal rule. |
| `rlshort` | Use a raise proposed by `myAI03_selfplay80` to replace a check or call in an unraised short-stack preflop spot. |
| `chenshort` | Use `examples/bill_chen.py` as the raise specialist in the same spot. |
| `exploitshort_clean` | Use `examples/exploiter.py` as the raise specialist in that spot, with a separate random stream for the specialist. |
| `oldpost` | Allow `myAIold2` to veto a marginal two-way turn or river call. |
| `rank` | Reweight big preflop raises within each predicted hand class using Chen score and observed aggression. |
| `risk_chen` | Combine the large-call margin with the Chen short-stack specialist. |

The short-stack gate requires at most ten big blinds of effective stack behind. Every candidate replaced the same seat against the same opposing lineup with paired deal seeds. A mean score is the official engine WAI score divided by the starting chips for that match. Exploratory confidence intervals resample whole seeds within their lineup, keeping both seat assignments together.

The first candidate pass used the same three lineups as the audit. Those fields included `myAIold`, `myAIold2`, the `myAI03` family, `myAI10_league`, RL6, `myAI2`, and scripted opponents. The second pass used fresh deals and new lineups. A third pass stressed short-stack situations across heads-up, four-seat and 12-entrant fields.

## What an override changes

The large-call guard removed a 372-chip flop call with A♦9♠ on 7♦ 3♦ 8♥ in one matched replay. Ultimate lost the full 372 chips it committed from that decision onward. The same guard folded a Q♦J♠ preflop call in another matched replay where the baseline eventually recovered 81 chips more than it committed from that decision onward. These are realized outcomes from the first decision where the matched replays diverged. [372-chip call, baseline](replay-examples/holdout-1-86621911-1-base.json.gz) · [372-chip call, variant](replay-examples/holdout-1-86621911-1-risk_chen.json.gz) · [81-chip gain, baseline](replay-examples/holdout-2-86621912-0-base.json.gz) · [81-chip gain, variant](replay-examples/holdout-2-86621912-0-risk_chen.json.gz)

## Results

Ultimate V2 combines the large-call guard and Bill Chen’s short-stack raises. It keeps Ultimate’s two-seat and multiway classifiers and their existing checkpoints. In the new six-seat lineups the large-call guard by itself had the highest average WAI score. The combined policy scored higher than baseline in each of its three confirmation suites and had its largest measured advantage when stacks opened at 24–33 big blinds. The checked-in entry point was then played on another fresh set of deals. All paired intervals for the combination still include zero.

In the 72-game six-seat replay comparison, baseline made 147 two-way all-in calls and the combined policy made 121. The number at least 10 percentage points below break-even against the actual holding fell from 26 to 18. Final chip commitments on calls appeared in 38 busts for baseline and 31 for the combined policy. The changed policy takes different lines, so these totals include later hands that diverged from the baseline. [Baseline confirmation audit](holdout-base-audit.json) · [Combined policy confirmation audit](holdout-risk_chen-audit.json)

The published results cover 1,380 tournaments with zero bad actions recorded by the engine. The published exploiter row uses an isolated random stream so its additional Monte Carlo calls cannot consume an opposing bot's random draws. [Per-tournament results](matches.jsonl)

### Audit-field pilot

| Policy | Wins / 54 | Mean WAI / starting stack | Difference vs Ultimate | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Ultimate | 14 | 3.125 | — | — |
| Guard + fold-aware raises | 16 | 3.356 | +0.231 | -0.209 to +0.695 |
| Bill Chen short-stack raises | 17 | 3.243 | +0.118 | -0.310 to +0.551 |
| Exploiter short-stack raises | 13 | 2.951 | -0.175 | -0.660 to +0.245 |
| myAIold2 late-street veto | 18 | 3.320 | +0.195 | -0.102 to +0.485 |
| Preflop range reweighting | 15 | 3.125 | -0.000 | -0.690 to +0.728 |
| Large-call guard | 18 | 3.477 | +0.352 | -0.331 to +1.049 |
| myAI03_selfplay80 short-stack raises | 13 | 2.984 | -0.142 | -0.655 to +0.317 |
| Fold-aware raises | 16 | 3.286 | +0.160 | -0.321 to +0.630 |
| Wider fold-aware raises | 15 | 3.147 | +0.022 | -0.611 to +0.668 |

### New six-seat lineups

| Policy | Wins / 72 | Mean WAI / starting stack | Difference vs Ultimate | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Ultimate | 22 | 3.172 | — | — |
| Guard + fold-aware raises | 24 | 3.305 | +0.133 | -0.256 to +0.493 |
| Bill Chen short-stack raises | 23 | 3.317 | +0.144 | -0.149 to +0.433 |
| myAIold2 late-street veto | 18 | 3.158 | -0.014 | -0.265 to +0.248 |
| Preflop range reweighting | 20 | 3.057 | -0.116 | -0.663 to +0.433 |
| Large-call guard | 28 | 3.425 | +0.253 | -0.120 to +0.615 |
| Guard + Bill Chen | 25 | 3.292 | +0.120 | -0.292 to +0.519 |

### Short-stack stress test

| Policy | Wins / 48 | Mean WAI / starting stack | Difference vs Ultimate | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Ultimate | 15 | 2.556 | — | — |
| Bill Chen short-stack raises | 17 | 2.481 | -0.075 | -0.973 to +0.820 |
| myAIold2 late-street veto | 15 | 2.450 | -0.106 | -0.733 to +0.329 |
| Guard + Bill Chen | 21 | 3.163 | +0.607 | -0.525 to +1.807 |

### Final entry-point check

| Policy | Wins / 48 | Mean WAI / starting stack | Difference vs Ultimate | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Ultimate | 14 | 2.467 | — | — |
| Guard + fold-aware raises | 16 | 2.687 | +0.220 | -0.265 to +0.684 |
| Ultimate V2 entry point | 14 | 2.877 | +0.410 | -0.232 to +1.054 |

## Run V2 locally

From the `wai-pokerai` directory, with the same Python dependencies and checkpoint files used by Ultimate:

```bash
python -m poker.internals.poker test 20 V2=myAI_ultimate_v2.py Ultimate=myAI_ultimate.py myAI03.py examples/bill_chen.py --seed 485991
```

## Direct Final-format comparison

The standalone V2, original Ultimate, and current `myAI.py` each replaced the same seat in 24 new 12-entrant tournaments. Two fields started across two tables with 1,800 chips, 3/6 blinds, and a 30-point placement bonus. The engine logged zero bad actions. The paired intervals resample deal seeds within each field.

| Bot | Wins out of 24 | Mean WAI score |
| --- | ---: | ---: |
| myAI | 4 | 7,689.9 |
| Ultimate | 3 | 7,229.5 |
| V2 | 6 | 9,433.1 |

The paired 95% score-difference interval versus `myAI.py` was −1,555 to +382 WAI points for Ultimate and −862 to +4,519 for V2. These local results favor V2 on average and leave the size and direction of its underlying advantage uncertain.

[Per-tournament Final-format results](final-format-matches.jsonl)
