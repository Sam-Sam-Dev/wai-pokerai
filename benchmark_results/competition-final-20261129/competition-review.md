# WAI Round 8 and Final benchmark

All 17 current myAI scripts entered 100 full-field tournaments in each stage. Each tournament started across three tables, with the same opening lineups and deal seeds across stages. Every tournament reached elimination. The field consists of the local scripts.

| Stage | Games | Starting chips | Opening blinds | Placement bonus | Median total hands | Bad actions |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Round 8 | 100 | 1,200 | 2/4 | 20 | 162 | 0 |
| Final | 100 | 1,800 | 3/6 | 30 | 165 | 0 |

The local WAI blind schedule and ante settings were used for parameters outside the supplied format. Blinds rise on the default 15-hand schedule. The default ante starts at level four, scales with the big blind, and rounds to whole chips. The engine timeout is one second per action.

Each score is peak chips plus the stage bonus times (18 − finishing place). I recomputed this from the logged standings using the supplied 20- and 30-point bonuses. The combined column adds the two stage means. This is equivalent in ranking to a 40/60 blend of the stage scores in starting-stack units, based on the approximate 20% and 30% shares provided for the two stages.

| Rank | Bot | Round 8 mean score | Round 8 wins | Final mean score | Final wins | Combined mean score |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | myAI2 | 6916.88 | 18 | 8049.71 | 13 | 14966.59 |
| 2 | myAI1 | 6580.69 | 17 | 7976.22 | 9 | 14556.91 |
| 3 | myAI | 4674.96 | 9 | 9675.94 | 18 | 14350.90 |
| 4 | myAI03_selfplay80 | 4618.79 | 6 | 7039.62 | 9 | 11658.41 |
| 5 | myAI03_beat_examples | 4735.21 | 9 | 6906.59 | 5 | 11641.80 |
| 6 | myAI03_mc | 4654.66 | 8 | 6779.62 | 6 | 11434.28 |
| 7 | myAI03 | 4154.10 | 4 | 7221.24 | 7 | 11375.34 |
| 8 | myAI2_no_mc | 4591.91 | 4 | 6486.96 | 3 | 11078.87 |
| 9 | myAIkag | 2977.75 | 1 | 7106.07 | 9 | 10083.82 |
| 10 | myAI01 | 3710.92 | 3 | 6248.61 | 6 | 9959.53 |
| 11 | myAI03_generalize | 3975.16 | 5 | 5950.56 | 5 | 9925.72 |
| 12 | myAIrun2 | 4063.63 | 6 | 5097.19 | 3 | 9160.82 |
| 13 | myAI03_examples80 | 3186.59 | 3 | 5268.58 | 3 | 8455.17 |
| 14 | myAI02 | 3210.07 | 4 | 4695.46 | 4 | 7905.53 |
| 15 | myAIrlmps | 2707.59 | 2 | 3906.32 | 0 | 6613.91 |
| 16 | myAIold | 2600.51 | 1 | 3230.45 | 0 | 5830.96 |
| 17 | myAIold2 | 2309.37 | 0 | 2875.97 | 0 | 5185.34 |

## Leaders and paired differences

- **Round 8.** myAI2 led myAI1 by 336.19 mean points. The exploratory paired 95% bootstrap interval was -1872.90 to 2528.13 points.
- **Final.** myAI led myAI2 by 1626.23 mean points. The exploratory paired 95% bootstrap interval was -1444.34 to 4690.50 points.
- **Combined.** myAI2 led myAI1 by 409.68 mean points. The exploratory paired 95% bootstrap interval was -3543.53 to 4345.14 points.

The intervals resample whole tournament seeds and retain the pairing between stages. The leaders were selected from these same results, so the intervals describe sampling variation and give no independent confirmation.

[Round 8 matches](../competition-round8-20261129/matches.jsonl) · [Round 8 rules](../competition-round8-20261129/config.json) · [Final matches](matches.jsonl) · [Final rules](config.json)
