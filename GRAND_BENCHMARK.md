# Grand benchmark

From the workspace root, run:

```sh
./wai-pokerai/grand_benchmark.sh
```

The script discovers Python bots with a top-level `myAI` function in the WAI root, `examples/` and `bots/`. This includes `myAI01`, `myAI02`, `myAI03`, the previous exports, and the original WAI examples. Use `--list` for the roster. Imports are checked before matches start. A benchmark-only alias lets the older `bots/s` and `bots/ss` scripts find the relocated hand evaluator.

## Match formats

- **Rotating tables.** Every bot enters one lineup per batch. Lineup construction favors pairings seen less often in previous batches. Seats are shuffled per match.
- **Full field.** Every bot enters each tournament. The original WAI engine handles multiple tables, eliminations, shared blinds, and reseating.
- **Heads-up.** Use `--duels N` to play N seat-swapped deal pairs for each pair of bots. This is optional. With 32 bots, even `--duels 1` adds 992 matches.

The defaults are 12 batches with 8 matches per lineup, 12 full-field tournaments, and up to 6 parallel workers. Matches use default WAI play-to-elimination rules and the one-second action timeout. For a quick check, use `--batches 1 --matches 1 --full-field 1 --hands 5`. For a longer all-bot comparison, increase `--batches`, `--matches`, and `--full-field`. Use `--seed` to change lineups and deals. Time-limited bots can vary with CPU load.

To run a focused heads-up test of the three training stages and Kaggle baseline:

```sh
./wai-pokerai/grand_benchmark.sh \
  --include myAI01 myAI02 myAI03 myAIkag \
  --batches 0 --full-field 0 --duels 50
```

## Results

Each run writes a folder under `benchmark_results/grand-*`, or to the fresh directory selected with `--out`.

- `report.md` and `leaderboard.csv` show wins, finish percentile, mean WAI score and bad actions by format.
- `matchups.csv` reports who finished ahead in shared matches, with the number of shared appearances. Filter to heads-up for direct duels.
- `batches.csv` shows whether the ranking holds across lineups.
- `matches.jsonl` records each lineup, seed and final standings. `config.json` records the roster and settings.

Compare the rotating-table and full-field leaders, then check how often they beat each other and the strongest challengers. Use WAI score when ranking for the competition's scoring formula. Check bad actions for timeouts, exceptions and illegal moves grouped together. Give close results more matches on fresh seeds before choosing a winner.

## Starting stacks, blinds and antes

Both `poker test` and the grand benchmark accept `--stack`, `--blinds SMALL/BIG`, and `--rules FILE`. Stack and blind flags override any values from the rules file. The benchmark records the effective settings in `config.json`.

For example, save the following as `ante-rules.yaml` to post a three-chip ante per player from the first hand.

```yaml
ante:
  chips: 3
  from_level: 1
  from_orbit: 0
```

```sh
./wai-pokerai/grand_benchmark.sh --include myAI myAI2 \
  --batches 0 --full-field 0 --duels 12 \
  --stack 700 --blinds 7/14 --rules ante-rules.yaml
```

The WAI engine posts antes into the pot before the blinds. It scales the ante as the big blind rises and rounds to whole chips. Set `ante.chips` to zero for an ante-free match. Without overrides, WAI opens at 200 chips per bot and 1/2 blinds, with antes enabled from blind level 4.
