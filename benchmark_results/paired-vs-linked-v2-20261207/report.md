# Paired-raise V2 against the original V2

Linked V2 is the exact `myAI_ultimate_v2.py` entry point recommended in the linked Codex chat. Paired V2 is the separate `exports/ultimate-v2-paired/myAI.py` file.

- The direct heads-up test uses the linked chat's 200 starting chips and 1/2 blinds. Each of 64 seeds was played twice with the seats swapped.
- The Final test uses 17 entrants, 1,800 starting chips, 3/6 blinds and a 30-point placement bonus. Each of 24 seeds was played twice with the two V2 variants swapping seats at the same opening table. Both bots were in every game. Two opponent lineups were used, seeded consistently alongside the two candidates.

## Direct heads-up

| Bot | Wins | Finished ahead of other bot | Busts by hand 30 | Mean WAI | Median WAI | Mean peak chips | Action errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Linked V2 | 64 | 64 | 30 | 330.9 | 401.0 | 315.9 | 0 |
| Paired V2 | 64 | 64 | 30 | 330.9 | 401.0 | 315.9 | 0 |

Every observed deal pair split the wins evenly. The exact tie in mean score comes from the observed deals, and both bots had zero action errors.

## Shared Final-format fields

| Bot | Wins | Finished ahead of other bot | Busts by hand 30 | Mean WAI | Median WAI | Mean peak chips | Action errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Linked V2 | 3 | 24 | 17 | 8,286.9 | 4,264.5 | 8,002.5 | 0 |
| Paired V2 | 1 | 24 | 21 | 6,723.1 | 4,303.5 | 6,463.8 | 0 |

The paired 95% interval for the linked V2 score advantage is -1,066 to +4,487 WAI points. The bootstrap resamples complete seat-swapped deal pairs within each field. The whole field had 0 action errors.

[Per-tournament data](matches.jsonl)
