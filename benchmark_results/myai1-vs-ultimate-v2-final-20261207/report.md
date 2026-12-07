# myAI1 versus Ultimate V2 at Final stakes

Each bot played 48 local WAI tournaments as a replacement for the same seat, at 1,800 chips, 3/6 blinds and a 30-point placement bonus. Two 17-entrant fields were used. One used the other 16 bots from the archived Final-format benchmark. The second mixed opponent-model bots, RL bots and scripted examples. Each field used 12 fresh deal seeds with two starting seats per seed. Both policies and all opponents recorded zero action errors.

| Metric | myAI1 | Original Ultimate V2 |
| --- | ---: | ---: |
| Average WAI score | 6,791.3 | 6,420.2 |
| Median WAI score | 2,758.5 | 2,945.0 |
| Score standard deviation | 8,919.0 | 7,806.9 |
| Wins | 5 | 3 |
| Top-four finishes | 10 | 11 |
| Busts by hand 15 | 13 | 14 |
| Busts by hand 30 | 20 | 20 |
| Busts by hand 60 | 36 | 35 |
| Higher score on same lineup, seat and seed | 17 | 21 |

Ten matched results tied on score. myAI1 led the archived-style field 8,019 to 6,390 on mean score. Ultimate V2 led the mixed field 6,450 to 5,564. The pooled difference was +371 WAI points for myAI1 (+5.8%). The exploratory paired 95% interval was −1,887 to +2,985 WAI points when resampling deal seeds within fields and keeping paired starting seats together.

myAI1 had the higher observed mean in this Final comparison and in the two prior shared 67-player fields. Ultimate V2 had the higher median and lower score variance in both comparisons. At Final stakes, their opening bust counts were equal by hand 30. [First 67-player benchmark](../rl7-audit-50m-all-bots/leaderboard.csv) · [Second 67-player benchmark](../beat-examples-vs-ultimate-v2-full/leaderboard.csv)

The standalone myAI1 file includes the exact float32 weights and normalization from the benchmarked checkpoint. It matched the workspace script on 246 live decisions and passed all 1,000 WAI score states from an isolated directory.

[Standalone myAI1](../../exports/myai1/myAI.py) · [Original Ultimate V2](../../exports/ultimate-v2/myAI.py) · [Per-tournament results](matches.jsonl)
