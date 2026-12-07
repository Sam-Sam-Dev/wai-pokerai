# Ultimate V2 score experiments

The earlier survival experiments traded some score for fewer opening busts. This comparison uses mean WAI score as the primary metric. Wins, median score and busts by hand 30 are secondary. Each candidate replaces V2 in the same seat against the same lineup and the same deal seed. Games use 12 entrants across two tables with 1,800 starting chips, 3/6 blinds, and a 30-point placement bonus. Random streams exposed by the opponents were seeded.

## Changes tested

| Candidate | Difference from V2 |
| --- | --- |
| Additional raise sizes | Includes one-third pot and a shove when the stack left after calling is at most two pots or 12 big blinds, in addition to V2's half-pot and pot raises. |
| Paired raise estimates | Uses the variance of the raise-minus-call payoff on each shared simulated deal to set the raise threshold when the call has positive EV. |
| Additional sizes and paired estimates | Combines those two changes. |
| Fold response | Learns opponent fold frequencies from public histories. In one-opponent pots with little or nothing to call, it gives weaker holdings a greater probability of folding and discounts the chance that all raises are called. |
| Fold response and additional sizes | Combines the fold response with the broader bet menu. |
| Model blend | Uses 65% of the current classifier's probabilities and 35% from the other classifier. |
| Range shrinkage | Mixes in a larger share of the board's unweighted legal range, especially preflop. |
| Exact two-way river | Integrates all legal opponent holdings instead of sampling them on a completed board. |
| Short-stack shove only | Adds the shove from the broader sizing experiment and keeps V2's regular raise sizes. |
| Opponent stack breakpoints and shove | Also tests raise sizes that put a live opponent exactly all in, when those sizes are legal and within two pots. |

All candidates retain V2's short-stack Bill Chen override and reviewed large calls. Score intervals are paired bootstrap intervals that resample deal seeds within fields, keeping the two seat placements for a seed together. The screen guides candidate selection. Fresh fields and seeds are used afterward.

## Results

### Initial screen against two 12-entrant fields

| Bot | Games | Wins | Busts by 30 | Median WAI | Mean WAI | Difference vs. V2 | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 28 | 7 | 9 | 5,438.0 | 8,991.4 | — | — |
| Additional sizes + paired estimates | 28 | 7 | 7 | 6,956.5 | 10,440.2 | +1,448.8 | -499 to +3,585 |
| Paired raise estimates | 28 | 8 | 8 | 8,286.5 | 10,386.1 | +1,394.8 | -341 to +3,356 |
| Additional raise sizes | 28 | 9 | 7 | 5,971.5 | 10,193.2 | +1,201.9 | -51 to +2,949 |
| Fold response | 28 | 6 | 9 | 6,561.0 | 9,130.1 | +138.7 | -1,608 to +1,800 |
| Exact two-way river | 28 | 6 | 9 | 5,438.0 | 8,532.7 | -458.6 | -1,649 to +227 |
| Model blend | 28 | 5 | 10 | 4,099.5 | 7,262.8 | -1,728.6 | -5,112 to +1,760 |
| Range shrinkage | 28 | 3 | 12 | 3,384.0 | 6,244.1 | -2,747.2 | -5,951 to +458 |

### Confirmation on new seeds and lineups

| Bot | Games | Wins | Busts by 30 | Median WAI | Mean WAI | Difference vs. V2 | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 32 | 6 | 10 | 3,701.0 | 7,093.1 | — | — |
| Fold response | 32 | 4 | 10 | 3,737.5 | 7,143.0 | +49.9 | -1,336 to +1,159 |
| Paired raise estimates | 32 | 5 | 8 | 3,485.0 | 6,669.4 | -423.7 | -2,257 to +1,391 |
| Fold response + sizes | 32 | 4 | 10 | 3,729.5 | 6,476.8 | -616.3 | -2,896 to +1,416 |
| Additional sizes + paired estimates | 32 | 5 | 8 | 3,226.5 | 6,410.8 | -682.3 | -2,900 to +1,462 |
| Opponent stack breakpoints + shove | 32 | 5 | 10 | 3,271.5 | 6,348.5 | -744.6 | -2,931 to +1,348 |
| Short-stack shove only | 32 | 5 | 10 | 3,271.5 | 6,250.4 | -842.7 | -2,658 to +704 |
| Additional raise sizes | 32 | 4 | 10 | 3,271.5 | 5,808.9 | -1,284.2 | -3,264 to +364 |

### Replication on a third set of fields and seeds

| Bot | Games | Wins | Busts by 30 | Median WAI | Mean WAI | Difference vs. V2 | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 20 | 4 | 6 | 5,495.5 | 8,937.2 | — | — |
| Paired raise estimates | 20 | 6 | 5 | 7,365.5 | 10,360.2 | +1,423.0 | -1,847 to +4,462 |
| Additional raise sizes | 20 | 5 | 6 | 5,495.5 | 9,778.2 | +841.0 | +0 to +2,354 |
| Fold response + sizes | 20 | 6 | 4 | 5,391.5 | 9,452.1 | +514.9 | -2,317 to +3,401 |
| Fold response | 20 | 5 | 4 | 5,391.5 | 9,030.4 | +93.2 | -2,384 to +2,376 |
| Additional sizes + paired estimates | 20 | 4 | 5 | 6,221.5 | 8,814.7 | -122.5 | -3,514 to +3,314 |

### Confirmation and replication pooled

| Bot | Games | Wins | Busts by 30 | Median WAI | Mean WAI | Difference vs. V2 | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 52 | 10 | 16 | 3,730.5 | 7,802.4 | — | — |
| Paired raise estimates | 52 | 11 | 13 | 4,060.0 | 8,088.9 | +286.6 | -1,420 to +1,919 |
| Fold response | 52 | 9 | 14 | 3,853.5 | 7,868.9 | +66.6 | -1,182 to +1,209 |
| Fold response + sizes | 52 | 10 | 14 | 3,802.0 | 7,621.1 | -181.2 | -1,971 to +1,512 |
| Additional raise sizes | 52 | 9 | 16 | 3,693.5 | 7,335.6 | -466.8 | -1,746 to +737 |
| Additional sizes + paired estimates | 52 | 9 | 13 | 3,693.5 | 7,335.4 | -467.0 | -2,341 to +1,438 |

### Crowded 17-entrant Final-format check

| Bot | Games | Wins | Busts by 30 | Median WAI | Mean WAI | Difference vs. V2 | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ultimate V2 | 16 | 2 | 6 | 3,806.5 | 7,270.0 | — | — |
| Paired raise estimates | 16 | 1 | 4 | 4,020.0 | 7,077.2 | -192.8 | -3,090 to +2,289 |

## Best candidate

The paired-raise variant estimates the payoff difference between raising and calling or checking on each simulated deal. Its advantage estimate uses the same runouts and opponent holdings for both actions, so it measures uncertainty around the choice itself. It topped the initial screen and the 20-game replication. It trailed V2 in the 32-game confirmation and the 16-game crowded check.

The 52 games per bot across four fresh 12-entrant fields produced a 3.7% mean score gain, one additional win, and three fewer exits by hand 30. In the crowded field its mean was 2.7% lower, with two fewer exits by hand 30. The paired intervals include zero. These results make it the strongest experimental candidate here, with V2 remaining the conservative choice for the larger Final field.

The published data contain 632 tournaments and zero engine action errors. The paired-raise export passed all 1,000 WAI score states from an isolated directory. A focused check verified zero incremental variance on a forced split with equal value across actions.

[Standalone paired-raise myAI.py](../../exports/ultimate-v2-paired/myAI.py) · [Per-tournament results](matches.jsonl)
