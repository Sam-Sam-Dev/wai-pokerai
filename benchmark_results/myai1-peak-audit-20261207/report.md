# myAI1 peak-chip audit

The evidence file lists the match logs and capped hand replays inventoried, the extracted comparable rows, and the duplicate check. I compared explicitly named entries in shared tournaments or matched replacement seats. Peak is the maximum stack after a completed hand. It excludes placement points.

| Comparator | Format | Matched games | myAI1 mean peak | Comparator mean peak |
| --- | --- | ---: | ---: | ---: |
| Current myAI.py | All standard full-field suites | 169 | 1,242 | 1,390 |
| Current myAI.py | Round 8 full-field suites | 200 | 5,941 | 4,649 |
| Current myAI.py | Final full-field suite | 100 | 7,702 | 9,388 |
| Ultimate V2 | Three 67-player full-field suites | 58 | 2,059 | 1,648 |
| Ultimate V2 | Final-format matched replacements | 48 | 6,549 | 6,185 |

The 58-game shared subset ranks myAI1 first overall among the bots in all three 67-player fields. In those same games the current myAI.py averaged 1,680 peak chips. Extending the comparison with myAI.py to all 469 explicitly named shared full-field games produces an average peak of 5.261 starting stacks for myAI1 and 5.268 for current myAI.py. Their average shares of the field chips at peak were 22.48% and 22.62%. This gives each saved game equal weight.

The paired 95% intervals for the Final-format peak-chip difference, myAI1 minus its rival, were −4,626 to +1,253 against myAI.py and −1,883 to +2,982 against Ultimate V2. These intervals resample deal seeds, keeping matched starting seats together. A ranking in an observed sample is distinct from a reliable ranking for new fields.

Rotating tables, heads-up and 16-hand capped profiling matches are tracked separately. Earlier logs comparing the old myAI and myAI3 labels appear in the evidence as inferred predecessor aliases for sensitivity. The official Round 8 records identify entrants rather than every local bot version. Derived leaderboards do not add extra observations.

[All inventoried logs and matched evidence](evidence.json) · [58-game peak leaderboard](../peak-chips-10-more-full-field/pooled-58-peak-leaderboard.csv)
