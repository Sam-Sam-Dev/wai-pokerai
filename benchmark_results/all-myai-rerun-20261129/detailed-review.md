# WAI Poker benchmark rerun

The rerun used the same 17 active myAI scripts and benchmark settings as the first run, with fresh deal and lineup seeds. myAI is the submitted former myAI3 with the large opponent-v2 classifier. myAI03 is a separate reinforcement-learning policy. The benchmark compares complete bots, including their action logic and default checkpoints.

All 688 matches completed to elimination under default WAI rules. Bots started with 200 chips, opening blinds were 1/2, and the engine allowed one second per action. The rerun recorded 0 bad actions.

The submitted myAI won the most full-field tournaments in both runs, with 10 wins in 48 combined. myAI2 won eight and had the higher combined mean full-field WAI score, 1219.15 versus 1179.75. The submission also beat myAI03 on full-field wins and mean score in both runs. Rotating-table results flipped between runs, and their direct heads-up record is 4–4 after the seat-swapped rerun.

## Format results

| Format | Matches | Appearances per bot | Leaders by wins | Leader by mean WAI score | Median hands per match | Bad actions |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| rotating | 120 | 40 | myAI1 (12) | myAI03_mc (641.27) | 58 | 0 |
| full-field | 24 | 24 | myAI (4) | myAI03_beat_examples (1068.50) | 116.5 | 0 |
| heads-up | 544 | 64 | myAI, myAI2 (42) | myAI2 (362.48) | 21 | 0 |

WAI score is the highest stack a bot held at the end of a hand plus a placement bonus, from 10 for last to 10 × entrants for first. At elimination, the winner holds all chips, so full-field net chips follow tournament win counts. Mean WAI score also rewards stack building and placement in losses. The engine counts hands across all tables in a full-field match.

## Round 1 — Rotating tables

Eight batches each divided the 17 bots into tables of six, six and five. Each table lineup played five elimination games. The scheduler favored pairings that had met less often, shuffled seats for each game and drew a fresh deal seed. Each bot entered 40 games. This format measures performance across different small groups.

| Batch | Most wins across all three tables | myAI wins / 5 | myAI mean WAI | myAI03 wins / 5 | myAI03 mean WAI |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | myAI, myAI03_examples80, myAI03_mc (2) | 2 | 556.20 | 1 | 638.60 |
| 2 | myAI03_beat_examples (3) | 0 | 461.60 | 1 | 628.80 |
| 3 | myAI03_selfplay80, myAI1, myAIkag (2) | 1 | 554.20 | 1 | 693.20 |
| 4 | myAI02, myAI03_mc, myAI03_selfplay80, myAI1, myAI2 (2) | 1 | 671.60 | 0 | 405.20 |
| 5 | myAI03_mc (3) | 2 | 718.40 | 0 | 274.40 |
| 6 | myAI, myAI03, myAI03_generalize, myAI1 (2) | 2 | 664.00 | 2 | 666.40 |
| 7 | myAI03_mc (3) | 0 | 303.20 | 0 | 437.80 |
| 8 | myAI02 (3) | 1 | 629.20 | 0 | 405.20 |

## Round 2 — Full-field tournaments

All 17 bots entered each of 24 tournaments. WAI split them across three tables, shared blind levels, and moved players as tables shrank. The scheduler shuffled each opening lineup and assigned a deal seed. This format most closely matches a multi-table submission. The field consists entirely of your own variants.

| Tournament | Seed | Winner | Runner-up | myAI place | myAI03 place |
| ---: | ---: | --- | --- | ---: | ---: |
| 1 | 3209103638998700024 | myAI | myAI2_no_mc | 1 | 9 |
| 2 | 7402511600147765270 | myAI03_mc | myAIkag | 6 | 15 |
| 3 | 367109495050411019 | myAI01 | myAI1 | 11 | 4 |
| 4 | 8659956720045911016 | myAIrlmps | myAIkag | 11 | 6 |
| 5 | 7883107834439101398 | myAIrun2 | myAI2_no_mc | 3 | 15 |
| 6 | 8712685131514870463 | myAI03_beat_examples | myAI1 | 16 | 11 |
| 7 | 3452146042501148951 | myAI | myAI2_no_mc | 1 | 16 |
| 8 | 7030617209671117493 | myAI03 | myAI01 | 16 | 1 |
| 9 | 1050451793229619471 | myAI03_examples80 | myAI03_mc | 4 | 16 |
| 10 | 9151929262230115921 | myAI03 | myAIold2 | 11 | 1 |
| 11 | 6355024890543588083 | myAI | myAI1 | 1 | 10 |
| 12 | 3698630444802051076 | myAI1 | myAIkag | 16 | 4 |
| 13 | 8493655410429780489 | myAI03_generalize | myAI2_no_mc | 14 | 6 |
| 14 | 5575189756018904043 | myAI03_mc | myAI03_selfplay80 | 10 | 7 |
| 15 | 4719702905758619069 | myAI2 | myAIkag | 4 | 6 |
| 16 | 6504941590939784727 | myAIrun2 | myAIkag | 17 | 6 |
| 17 | 2363812427172474381 | myAI | myAI03_mc | 1 | 5 |
| 18 | 4373789730522112415 | myAI03_mc | myAI03_examples80 | 5 | 6 |
| 19 | 3564336313668645198 | myAIkag | myAI2_no_mc | 17 | 5 |
| 20 | 6464073544065315777 | myAI03_beat_examples | myAI1 | 4 | 8 |
| 21 | 1288794812478953776 | myAI03_beat_examples | myAI03_mc | 14 | 7 |
| 22 | 8890968793660576940 | myAI2 | myAI1 | 10 | 14 |
| 23 | 7243019647199592197 | myAI2 | myAIkag | 8 | 7 |
| 24 | 5753616784513279668 | myAI03_selfplay80 | myAIkag | 12 | 8 |

## Round 3 — Heads-up round robin

Every unordered pair of bots played on two independent deal seeds. Each seed was replayed with seats reversed, giving four games per pairing, 136 distinct pairings and 64 games per bot. Heads-up measures dueling strength with reduced seat bias. Four games against a particular opponent still produce a noisy direct result.

| Opponent | myAI head-to-head wins / 4 | myAI03 head-to-head wins / 4 |
| --- | ---: | ---: |
| myAI | — | 1 |
| myAI01 | 2 | 3 |
| myAI02 | 3 | 3 |
| myAI03 | 3 | — |
| myAI03_beat_examples | 2 | 2 |
| myAI03_examples80 | 4 | 2 |
| myAI03_generalize | 3 | 2 |
| myAI03_mc | 2 | 3 |
| myAI03_selfplay80 | 3 | 3 |
| myAI1 | 2 | 3 |
| myAI2 | 1 | 1 |
| myAI2_no_mc | 3 | 1 |
| myAIkag | 3 | 3 |
| myAIold | 3 | 3 |
| myAIold2 | 3 | 3 |
| myAIrlmps | 3 | 4 |
| myAIrun2 | 2 | 2 |

## All 17 bots

Cells show wins per appearance and mean WAI score. The table is sorted by full-field wins, then full-field mean WAI score.

| Bot | Full-field | Rotating tables | Heads-up |
| --- | ---: | ---: | ---: |
| myAI | 4/24 · 1060.00 | 9/40 · 569.80 | 42/64 · 356.94 |
| myAI03_beat_examples | 3/24 · 1068.50 | 10/40 · 602.15 | 28/64 · 326.92 |
| myAI2 | 3/24 · 1066.50 | 9/40 · 551.38 | 42/64 · 362.48 |
| myAI03_mc | 3/24 · 999.21 | 11/40 · 641.27 | 33/64 · 326.08 |
| myAI03 | 2/24 · 705.75 | 5/40 · 518.70 | 39/64 · 347.36 |
| myAIrun2 | 2/24 · 699.75 | 7/40 · 519.75 | 30/64 · 325.20 |
| myAIkag | 1/24 · 1018.96 | 5/40 · 444.50 | 30/64 · 326.48 |
| myAI1 | 1/24 · 902.67 | 12/40 · 605.02 | 41/64 · 358.02 |
| myAI01 | 1/24 · 822.42 | 7/40 · 489.00 | 32/64 · 332.44 |
| myAIrlmps | 1/24 · 669.62 | 4/40 · 400.85 | 21/64 · 295.34 |
| myAI03_generalize | 1/24 · 640.25 | 7/40 · 547.38 | 35/64 · 336.81 |
| myAI03_examples80 | 1/24 · 613.00 | 7/40 · 555.65 | 35/64 · 338.72 |
| myAI03_selfplay80 | 1/24 · 598.96 | 9/40 · 568.65 | 34/64 · 337.47 |
| myAI2_no_mc | 0/24 · 508.25 | 4/40 · 458.20 | 28/64 · 312.00 |
| myAI02 | 0/24 · 422.50 | 9/40 · 537.35 | 34/64 · 330.81 |
| myAIold | 0/24 · 382.75 | 2/40 · 366.45 | 16/64 · 285.69 |
| myAIold2 | 0/24 · 361.79 | 3/40 · 408.07 | 24/64 · 313.91 |

## Submission versus myAI03 across both runs

| Format | First run myAI | First run myAI03 | Rerun myAI | Rerun myAI03 | Combined myAI | Combined myAI03 | Rerun shared finishes ahead, myAI–myAI03 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| rotating | 4/40 · 415.73 | 13/40 · 649.48 | 9/40 · 569.80 | 5/40 · 518.70 | 13/80 · 492.76 | 18/80 · 584.09 | 8–7 |
| full-field | 6/24 · 1299.50 | 4/24 · 1150.67 | 4/24 · 1060.00 | 2/24 · 705.75 | 10/48 · 1179.75 | 6/48 · 928.21 | 11–13 |
| heads-up | 44/64 · 363.84 | 38/64 · 351.55 | 42/64 · 356.94 | 39/64 · 347.36 | 86/128 · 360.39 | 77/128 · 349.45 | 3–1 |

Compare WAI scores within a format. The rerun changes the card and lineup draws and reuses the same bot population.

[Multiway raw matches](matches.jsonl) · [Multiway configuration](config.json) · [Heads-up raw matches](../all-myai-heads-up-rerun-20261129/matches.jsonl) · [Heads-up configuration](../all-myai-heads-up-rerun-20261129/config.json)
