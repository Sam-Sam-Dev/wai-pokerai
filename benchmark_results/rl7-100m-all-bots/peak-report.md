# RL7 100M full-field evaluation

24 complete native WAI tournaments with the same 62 bots in every field.
Starting seats and deals vary by seed. Rankings use average peak chips.
Paired gaps and confidence intervals in the CSV use tournaments as the sampling unit.
These results measure performance in this field and the exact ranks can move with repeated samples.
Bad actions include exceptions, invalid actions and timeouts handled by WAI fallback.

| Peak rank | Bot | Mean peak | Median peak | Wins | Avg finish | Top 8 | Bad actions |
| --: | --- | --: | --: | --: | --: | --: | --: |
| 1 | bots/ss | 2308.3 | 657.5 | 2 | 14.79 | 8 | 0 |
| 2 | myAI03_mc | 2037.3 | 536.5 | 2 | 24.62 | 6 | 0 |
| 3 | examples/sklansky_and_malmuth | 1927.0 | 394.5 | 2 | 15.92 | 10 | 0 |
| 4 | myAI_rl6_self_play5k_mc | 1791.2 | 378.0 | 2 | 21.54 | 4 | 0 |
| 5 | bots/rl6/myAI_rl6_self_play5k | 1760.8 | 254.5 | 1 | 17.38 | 8 | 0 |
| 6 | myAIkag | 1662.4 | 452.5 | 1 | 18.75 | 6 | 0 |
| 7 | monte_carlo | 1603.1 | 200.0 | 2 | 41.21 | 3 | 0 |
| 8 | myAI10_league | 1592.7 | 364.5 | 1 | 22.12 | 5 | 0 |
| 9 | bots/s | 1534.4 | 600.0 | 1 | 18.25 | 7 | 0 |
| 10 | examples/exploiter | 1480.7 | 306.0 | 2 | 17.46 | 6 | 0 |
| 11 | examples/phil_hellmuth | 1466.1 | 619.5 | 1 | 14.88 | 14 | 0 |
| 12 | myAI03_beat_examples | 1445.6 | 210.0 | 2 | 30.21 | 2 | 0 |
| 13 | myAI2_no_mc | 1326.4 | 350.0 | 0 | 17.46 | 12 | 0 |
| 14 | bots/myAI_rl5_mps_smoke | 1247.8 | 539.5 | 0 | 18.04 | 6 | 0 |
| 15 | examples/player_notes | 1172.1 | 279.5 | 0 | 24.67 | 5 | 0 |
| 16 | myAI | 1158.9 | 490.5 | 0 | 27.92 | 5 | 0 |
| 17 | examples/bill_chen | 1130.7 | 620.0 | 0 | 14.62 | 10 | 0 |
| 18 | bots/rl6/myAI_rl6_self_play | 1105.6 | 274.0 | 1 | 24.25 | 6 | 0 |
| 19 | examples/go_all_in_on_ace | 1082.3 | 564.0 | 0 | 19.92 | 5 | 0 |
| 20 | myAIrun2 | 1064.0 | 307.5 | 0 | 29.75 | 2 | 0 |
| 21 | bots/rl6/myAI_rl6_self_play2k | 1018.9 | 337.5 | 1 | 25.12 | 3 | 0 |
| 22 | myAI03 | 990.6 | 283.5 | 1 | 29.42 | 2 | 0 |
| 23 | myAI2 | 959.4 | 340.0 | 1 | 29.62 | 2 | 0 |
| 24 | myAI02 | 956.5 | 211.0 | 1 | 37.17 | 1 | 0 |
| 25 | myAI9_distilled | 800.6 | 309.0 | 0 | 27.62 | 2 | 0 |
| 26 | bots/rl6/myAI_rl6_human_first_e12 | 735.5 | 216.0 | 0 | 37.67 | 1 | 0 |
| 27 | myAI8 | 706.6 | 399.5 | 0 | 31.08 | 4 | 0 |
| 28 | myAI1 | 683.8 | 441.0 | 0 | 26.25 | 3 | 0 |
| 29 | bots/rl6/myAI_rl6_human_first_e16 | 670.5 | 255.0 | 0 | 37.88 | 0 | 0 |
| 30 | examples/real_play_statistics | 661.9 | 396.5 | 0 | 19.75 | 6 | 0 |
| 31 | examples/raise_by_pot | 646.0 | 200.0 | 0 | 50.62 | 1 | 0 |
| 32 | bots/rl6/myAI_rl6_human_first_e04 | 644.3 | 424.0 | 0 | 35.67 | 1 | 0 |
| 33 | examples/raise_by_half_of_stack | 642.0 | 203.5 | 0 | 47.12 | 0 | 0 |
| 34 | myAI03_examples80 | 613.7 | 328.0 | 0 | 28.29 | 2 | 0 |
| 35 | examples/go_all_in_on_pair | 603.2 | 205.5 | 0 | 19.58 | 7 | 0 |
| 36 | myAIrlmps | 600.8 | 279.0 | 0 | 37.08 | 1 | 0 |
| 37 | bots/rl6/myAI_rl6_wai_self_play1k | 600.8 | 203.5 | 0 | 46.83 | 0 | 0 |
| 38 | bots/rl6/myAI_rl6_human_balanced_e04 | 586.2 | 343.0 | 0 | 39.67 | 0 | 0 |
| 39 | myAIold | 550.7 | 234.0 | 0 | 33.38 | 0 | 0 |
| 40 | myAI03_generalize | 538.1 | 219.5 | 0 | 27.67 | 2 | 0 |
| 41 | examples/go_all_in | 534.8 | 200.0 | 0 | 48.71 | 1 | 0 |
| 42 | myAI01 | 531.2 | 262.5 | 0 | 28.46 | 1 | 0 |
| 43 | myAI03_selfplay80 | 516.4 | 354.5 | 0 | 25.29 | 1 | 0 |
| 44 | examples/call | 502.3 | 200.0 | 0 | 51.12 | 0 | 0 |
| 45 | myAI_rl6_human_all_known_mc | 477.2 | 222.5 | 0 | 48.96 | 0 | 0 |
| 46 | bots/rl6/myAI_rl6_human_first_e09 | 468.4 | 237.0 | 0 | 41.08 | 0 | 0 |
| 47 | bots/rl6/myAI_rl6_native | 461.4 | 209.5 | 0 | 35.58 | 1 | 0 |
| 48 | bots/rl6/myAI_rl6_wai_self_play | 450.4 | 200.0 | 0 | 47.17 | 0 | 0 |
| 49 | myAI_humanclone | 440.2 | 200.0 | 0 | 50.08 | 0 | 0 |
| 50 | bots/myAI_rl7_scratch_100_blocks | 438.8 | 200.0 | 0 | 50.29 | 0 | 0 |
| 51 | bots/rl6/myAI_rl6_human_first_e20 | 420.9 | 210.0 | 0 | 38.79 | 0 | 0 |
| 52 | bots/rl6/myAI_rl6_human_first_e08 | 391.5 | 200.0 | 0 | 43.83 | 0 | 0 |
| 53 | examples/call_when_big_blind | 378.7 | 231.5 | 0 | 28.62 | 0 | 0 |
| 54 | myAIold2 | 356.6 | 291.5 | 0 | 34.54 | 0 | 0 |
| 55 | bots/myAI_rl7_basic_100m | 345.2 | 200.0 | 0 | 51.12 | 0 | 0 |
| 56 | bots/rl6/myAI_rl6_human_balanced_pros | 341.2 | 226.0 | 0 | 17.62 | 1 | 0 |
| 57 | bots/rl6/myAI_rl6_human_all_known | 299.6 | 200.0 | 0 | 54.96 | 0 | 0 |
| 58 | examples/raise_by_pot_when_biggest_stack | 283.7 | 200.0 | 0 | 37.08 | 5 | 0 |
| 59 | examples/call_when_blind | 264.7 | 200.0 | 0 | 42.88 | 0 | 0 |
| 60 | examples/raise_by_big_blind_unless_raised | 218.4 | 200.0 | 0 | 16.96 | 1 | 0 |
| 61 | examples/call_preflop | 209.5 | 200.0 | 0 | 50.54 | 0 | 0 |
| 62 | examples/default | 200.0 | 200.0 | 0 | 8.04 | 13 | 0 |
