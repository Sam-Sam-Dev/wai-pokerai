# RL7 audit-50M full-field evaluation

24 complete native WAI tournaments with the same 67 bots in every field.
Starting seats and deals vary by seed. Rankings use average peak chips.
Paired gaps and confidence intervals in the CSV use tournaments as the sampling unit.
These results measure performance in this field and the exact ranks can move with repeated samples.
Bad actions include exceptions, invalid actions and timeouts handled by WAI fallback.

| Peak rank | Bot | Mean peak | Median peak | Wins | Avg finish | Top 8 | Bad actions |
| --: | --- | --: | --: | --: | --: | --: | --: |
| 1 | myAI03_beat_examples | 2607.5 | 587.5 | 3 | 24.04 | 6 | 0 |
| 2 | myAI1 | 2306.2 | 507.5 | 2 | 30.04 | 7 | 0 |
| 3 | myAI_ultimate_v2 | 1940.8 | 431.5 | 2 | 27.54 | 3 | 0 |
| 4 | myAI_ultimate | 1893.7 | 415.5 | 2 | 31.38 | 4 | 0 |
| 5 | examples/exploiter | 1798.6 | 554.5 | 2 | 16.88 | 9 | 0 |
| 6 | myAI9_distilled | 1784.6 | 591.5 | 1 | 28.92 | 4 | 0 |
| 7 | myAI10_league | 1662.0 | 675.5 | 0 | 19.88 | 6 | 0 |
| 8 | myAI03 | 1654.7 | 473.5 | 1 | 20.50 | 5 | 0 |
| 9 | bots/rl6/myAI_rl6_self_play2k | 1601.0 | 328.0 | 2 | 23.83 | 4 | 0 |
| 10 | myAI2 | 1426.9 | 604.5 | 1 | 29.08 | 3 | 0 |
| 11 | myAI03_selfplay80 | 1390.2 | 338.0 | 1 | 26.83 | 6 | 0 |
| 12 | bots/myAI_rl5_mps_smoke | 1387.4 | 323.0 | 1 | 28.75 | 3 | 0 |
| 13 | myAI03_mc | 1385.2 | 395.0 | 0 | 35.50 | 2 | 0 |
| 14 | examples/player_notes | 1352.1 | 524.5 | 0 | 29.08 | 5 | 0 |
| 15 | bots/s | 1283.3 | 346.5 | 0 | 20.08 | 6 | 14 |
| 16 | examples/sklansky_and_malmuth | 1269.6 | 241.0 | 0 | 20.96 | 6 | 0 |
| 17 | monte_carlo | 1245.8 | 383.5 | 1 | 40.21 | 1 | 0 |
| 18 | myAI2_no_mc | 1222.0 | 427.0 | 1 | 13.88 | 10 | 0 |
| 19 | myAI03_generalize | 1179.7 | 432.5 | 1 | 28.62 | 3 | 0 |
| 20 | bots/rl6/myAI_rl6_self_play | 1096.8 | 281.0 | 0 | 25.38 | 4 | 0 |
| 21 | myAI8 | 1096.5 | 204.0 | 1 | 33.58 | 4 | 0 |
| 22 | myAI | 1058.6 | 370.5 | 0 | 33.33 | 3 | 0 |
| 23 | examples/go_all_in_on_ace | 994.2 | 411.0 | 0 | 25.46 | 4 | 0 |
| 24 | examples/phil_hellmuth | 946.5 | 407.0 | 0 | 22.58 | 8 | 0 |
| 25 | bots/rl6/myAI_rl6_self_play5k | 935.8 | 298.0 | 1 | 29.71 | 1 | 0 |
| 26 | myAI03_examples80 | 913.2 | 291.5 | 0 | 32.67 | 2 | 0 |
| 27 | bots/ss | 911.9 | 242.5 | 0 | 25.54 | 4 | 10 |
| 28 | bots/myAI_rl7_selfplay_500m | 854.5 | 263.0 | 0 | 24.33 | 2 | 0 |
| 29 | bots/rl6/myAI_rl6_wai_self_play | 840.2 | 200.0 | 1 | 52.38 | 1 | 0 |
| 30 | bots/rl6/myAI_rl6_human_balanced_pros | 826.4 | 208.0 | 0 | 16.75 | 4 | 0 |
| 31 | examples/real_play_statistics | 809.8 | 406.0 | 0 | 19.29 | 6 | 0 |
| 32 | myAIrlmps | 794.8 | 210.5 | 0 | 44.33 | 1 | 0 |
| 33 | myAIkag | 775.8 | 321.5 | 0 | 21.96 | 4 | 0 |
| 34 | bots/rl6/myAI_rl6_native | 718.5 | 252.5 | 0 | 35.33 | 2 | 0 |
| 35 | bots/rl6/myAI_rl6_human_balanced_e04 | 716.2 | 453.5 | 0 | 43.42 | 0 | 0 |
| 36 | examples/bill_chen | 690.5 | 206.0 | 0 | 22.29 | 7 | 0 |
| 37 | bots/rl6/myAI_rl6_human_first_e16 | 678.1 | 366.5 | 0 | 41.00 | 2 | 0 |
| 38 | myAI02 | 632.4 | 303.5 | 0 | 41.58 | 0 | 0 |
| 39 | myAIold2 | 618.9 | 201.5 | 0 | 36.62 | 1 | 0 |
| 40 | bots/rl6/myAI_rl6_human_first_e20 | 611.4 | 221.0 | 0 | 42.75 | 0 | 0 |
| 41 | bots/myAI_rl7_pre_audit | 610.3 | 340.5 | 0 | 28.88 | 1 | 0 |
| 42 | bots/rl6/myAI_rl6_human_first_e12 | 604.4 | 332.0 | 0 | 39.62 | 0 | 0 |
| 43 | examples/raise_by_half_of_stack | 590.9 | 400.5 | 0 | 52.54 | 0 | 0 |
| 44 | bots/rl6/myAI_rl6_human_first_e04 | 586.1 | 211.0 | 0 | 45.21 | 0 | 0 |
| 45 | myAI_rl6_self_play5k_mc | 576.5 | 320.5 | 0 | 25.54 | 1 | 0 |
| 46 | myAI_rl6_human_all_known_mc | 572.1 | 200.0 | 0 | 51.46 | 0 | 0 |
| 47 | examples/raise_by_pot_when_biggest_stack | 539.1 | 200.0 | 0 | 30.21 | 7 | 0 |
| 48 | myAI01 | 508.4 | 203.0 | 0 | 38.33 | 1 | 0 |
| 49 | bots/rl6/myAI_rl6_wai_self_play1k | 497.1 | 230.0 | 0 | 49.96 | 1 | 0 |
| 50 | examples/go_all_in_on_pair | 494.8 | 367.5 | 0 | 20.21 | 11 | 0 |
| 51 | myAIrun2 | 483.6 | 399.5 | 0 | 38.12 | 1 | 0 |
| 52 | myAIold | 463.1 | 200.0 | 0 | 38.58 | 1 | 0 |
| 53 | bots/myAI_rl7_scratch_100_blocks | 460.9 | 255.0 | 0 | 51.38 | 0 | 0 |
| 54 | examples/call_when_blind | 442.6 | 200.5 | 0 | 37.92 | 2 | 0 |
| 55 | myAI_humanclone | 434.6 | 200.0 | 0 | 57.25 | 0 | 0 |
| 56 | examples/call | 424.5 | 200.0 | 0 | 53.96 | 0 | 0 |
| 57 | bots/rl6/myAI_rl6_human_first_e09 | 421.6 | 273.0 | 0 | 42.58 | 0 | 0 |
| 58 | examples/call_when_big_blind | 392.2 | 217.0 | 0 | 32.92 | 1 | 0 |
| 59 | examples/go_all_in | 382.8 | 200.0 | 0 | 55.17 | 0 | 0 |
| 60 | bots/myAI_rl7_basic_100m | 358.3 | 200.0 | 0 | 53.88 | 0 | 0 |
| 61 | bots/myAI_rl7_audit_50m | 354.8 | 241.0 | 0 | 21.12 | 1 | 0 |
| 62 | examples/raise_by_pot | 349.2 | 205.0 | 0 | 58.25 | 0 | 0 |
| 63 | bots/rl6/myAI_rl6_human_all_known | 341.8 | 200.0 | 0 | 56.75 | 0 | 0 |
| 64 | bots/rl6/myAI_rl6_human_first_e08 | 327.6 | 200.0 | 0 | 49.54 | 0 | 0 |
| 65 | examples/call_preflop | 280.1 | 200.0 | 0 | 55.71 | 0 | 0 |
| 66 | examples/raise_by_big_blind_unless_raised | 214.0 | 200.0 | 0 | 17.96 | 0 | 0 |
| 67 | examples/default | 200.0 | 200.0 | 0 | 8.67 | 11 | 0 |
