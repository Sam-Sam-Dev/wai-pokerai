# Ultimate poker bot benchmark

`myAI_ultimate.py` uses `myAI2` and its 256 → 128 opponent classifier when two seats are dealt in. It uses `myAI` (formerly `myAI3`) and its 512 → 256 → 128 classifier when three or more seats are dealt in. A player who folds still counts as a dealt seat. The routing rule keeps the classifier consistent throughout a hand and carries the same revealed-hand opponent profiles between hands.

Run a local match from `wai-pokerai` using the existing Python environment with PyTorch, NumPy and Treys installed.

```bash
python -m poker.internals.poker test 10 myAI_ultimate.py myAI.py myAI2.py examples/exploiter.py --seed 346871
```

The shipped router loads the two existing adjacent checkpoint files using their owners' normal loaders. Leave `POKER_OPPONENT_MODEL` unset to use the two distinct models measured here. The project’s one-file competition upload would need a separate bundle.

## Existing evidence

The 62-entry benchmark supplied broad field coverage. Its 24 runs put several RL and Monte Carlo bots at or near the top, including `myAI03_mc` and `myAI_rl6_self_play5k_mc`, which went into the routing pilot. The recent RL7 replay audit showed that its latest checkpoint still folded unraised premiums and continued against every heads-up river bet in the audited sample, so the results did not establish a spot where it should replace the existing policies. The clustering analyses predicted behavior and left the effect on tournament score untested. [62-entry benchmark](../rl7-100m-all-bots/peak-report.md), [RL7 replay audit](../../../rl7/runs/hand-weakness-audit/report.md)

For the two supervised bots, an archived heads-up run had `myAI2` ahead 47–44 in wins over 64 appearances each. A rerun had both at 42 wins in 64 games. The 100-game Round 8 field favored `myAI2` over `myAI` in both wins and average score, and the 100-game Final field reversed that ordering. The pilot and confirmation panel use both sets of opening stakes. [Heads-up run](../all-myai-heads-up-20261129/leaderboard.csv), [heads-up rerun](../all-myai-heads-up-rerun-20261129/leaderboard.csv), [Round 8 and Final comparison](../competition-final-20261129/competition-review.md)

## Trial setup

Each candidate replaced the same hero in separately played tournaments. Deals, starting seats and opening opponents were matched across candidates. Each deal seed was played at two hero positions. The WAI engine played each tournament to elimination with a one-second action limit. The seven-seat panels use Round 8 rules at 1,200 chips and 2/4 blinds in panel 0 and Final rules at 1,800 chips and 3/6 blinds in panel 1. Heads-up opens at 200 chips and 1/2 blinds. The 12-entrant confirmation starts across two tables with Final blinds and stacks. The reported score uses the engine's placement bonus of 20 or 30. Pooled means divide each score by that match's starting stack before averaging.

| Suite and seed base | Panel | Opponents |
| --- | ---: | --- |
| Heads-up, 460812051 | 0 through 4, one opponent per panel | `myAI`, `myAI03_selfplay80`, `myAI10_league`, `exploiter`, `sklansky_and_malmuth` |
| Pilot, 16707111 | 0 | `myAI1`, `myAI03_mc`, `myAI10_league`, `myAI_rl6_self_play5k_mc`, `exploiter`, `sklansky_and_malmuth` |
| Pilot, 16707111 | 1 | `myAI03_selfplay80`, `myAIkag`, `myAI2_no_mc`, `myAI1`, `bill_chen`, `phil_hellmuth` |
| Seven-seat confirmation, 50190611 | 0 | `myAI03_beat_examples`, `myAI9_distilled`, `myAI_rl6_self_play5k`, `player_notes`, `go_all_in_on_ace`, `real_play_statistics` |
| Seven-seat confirmation, 50190611 | 1 | `myAI03_generalize`, `myAI8`, `myAI_rl6_human_all_known_mc`, `myAI_v2_1_mc`, `raise_by_pot_when_biggest_stack`, `call` |
| Two-table confirmation, 702197291 | 0 | `myAI1`, `myAI03_mc`, `myAI10_league`, `myAI_rl6_self_play5k_mc`, `myAI03_selfplay80`, `myAI9_distilled`, `myAI2_no_mc`, `myAIkag`, `exploiter`, `phil_hellmuth`, `sklansky_and_malmuth` |

`table` is the exploratory version of the shipped two-seat rule. `active` switches once only two players remain in the hand, including on a larger table after folds. It drops the previous classifier’s cached ranges on that switch. `rl` and `shallow` replace the default policy with `myAI03_mc` and `myAI_rl6_self_play5k_mc`, respectively, at tables with at least five dealt seats. The `shallow` identifier denotes the RL6 trial regardless of stack depth.

## Heads-up check

| Policy | Wins out of 80 | Mean peak chips |
| --- | ---: | ---: |
| myAI2 | 51 | 340.8 |
| myAI | 49 | 339.6 |
| myAI10_league | 49 | 330.5 |
| myAI03_selfplay80 | 45 | 329.6 |

The paired win-rate difference between `myAI2` and `myAI` was 2.5 percentage points. The exploratory 95% bootstrap interval was roughly −6 to +11 percentage points. This follows the direction of the first archived result with substantial uncertainty.

## Multiway routing pilot

| Policy | Wins out of 24 | Mean WAI score in starting stacks |
| --- | ---: | ---: |
| myAI2 | 4 | 3.429 |
| RL6 at five or more seats | 4 | 2.813 |
| Switch after folds | 3 | 2.616 |
| Switch at two dealt seats | 4 | 2.591 |
| myAI | 3 | 2.575 |
| myAI03_mc at five or more seats | 2 | 2.213 |

The RL6 candidate was strongest among the hybrids in this pilot by average score. It tied the two-seat rule on wins, trailed standalone `myAI2` on score, and varied substantially between the two panels. These results were insufficient to choose a production RL specialist.

## Confirmation on new seeds

| Policy | Seven-seat wins / 48 | Seven-seat WAI / starting stack | Two-table wins / 20 | Two-table WAI / starting stack |
| --- | ---: | ---: | ---: | ---: |
| Ultimate | 10 | 2.967 | 3 | 4.112 |
| Switch after folds | 12 | 2.891 | 2 | 2.746 |
| myAI | 9 | 2.890 | 1 | 3.499 |
| myAI2 | 9 | 2.815 | 2 | 3.034 |

The two-seat router led both confirmation suites on average WAI score. The switch-after-folds candidate won more seven-seat tournaments. Keeping the same classifier across streets gives the router a consistent opponent range, and the measured WAI score favors that rule in these confirmation fields.

The exploratory paired 95% intervals for the router's score difference, in starting stacks, were −0.28 to +0.48 versus `myAI` and −0.63 to +0.95 versus `myAI2` in the seven-seat trials. In the two-table trials they were −1.89 to +2.95 and −1.30 to +3.38, respectively. The intervals resample deal seeds with both seat placements together within each panel. These samples leave the size and direction of the underlying advantage uncertain.

There were zero hero action errors in the 736 recorded trials. The shipped router used `myAI2` for 1,001 decisions and `myAI` for 7,178 decisions across the confirmation suites. [Per-tournament results](matches.jsonl)
