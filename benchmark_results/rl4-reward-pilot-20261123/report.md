# RL4 reward pilot on Apple M5 Max

**Keep plain myAI03 as the baseline and leave the tournament objective opt-in.** The terminal-reward arm won four of 48 mixed-field tournaments, compared with six for the chip control and eight for plain myAI03. The paired tournament-minus-chip win-rate estimate was −4.2 percentage points, with a 95% bootstrap interval of −14.6 to +6.2 points. The primary result gives insufficient evidence to scale training after this pilot.

| WAI field | Plain myAI03 wins · mean score | Chip wins · mean score | Tournament wins · mean score |
|---|---:|---:|---:|
| Eight-seat mixed | 8/48 · 669.31 | 6/48 · 544.65 | 4/48 · 513.10 |
| Four-seat held-out | 7/24 · 465.83 | 9/24 · 484.29 | 8/24 · 490.75 |
| Heads-up vs myAI | 6/12 · 324.50 | 3/12 · 287.08 | 5/12 · 324.83 |
| Heads-up vs myAI2 | 3/12 · 296.67 | 4/12 · 311.33 | 3/12 · 284.42 |

The benchmark completed 288 tournaments with zero bad actions across all bots. Each of the 96 trials matched the hero's seat, deal seed and opponents across the three arms. The mixed and held-out fields each visited every hero seat six times. Heads-up trials swapped seats on the same deal and the bootstrap resampled those two games together. The mixed-field opponents were the seven other bots from the earlier curriculum comparison. The held-out field used go-all-in-on-pair, raise-by-pot and call-when-blind.

Each arm took 24 Adam updates on complete batches of 128 eight-seat tournaments, alternating five scripted WAI profiles with the frozen starting policy. They used the same starting checkpoint, per-batch seeds, optimizer settings and collection schedule. Their first collection was identical. The chip arm collected 266,595 hands and the tournament arm collected 266,429. Each accounted for 21,504 busts with zero unattributed busts, zero illegal policy actions and zero truncated tournaments. The terminal-return arm's mean positive target fraction across batches was 52.9% against examples and 20.4% against the snapshot. The pilot therefore used the unshaped tournament return. Knockout credit remained diagnostic.

The deterministic fixtures passed on CPU and MPS, including split pots, separate main- and side-pot winners, simultaneous busts and terminal returns indexed by seat. The CPU differential engine check passed 151 hands, 1,029 decisions and 20,000 seven-card ranks against WAI. The bounded MPS smoke completed 16 tournaments and a forced one-hand cap aborted before updating.

## Provenance

Plain myAI03's embedded weight arrays exactly matched the requested overnight policy. The benchmark configuration identifies and hashes every bot. The training configurations record the source hashes, starting policy hash, seed, and optimizer settings. Final NPZ SHA-256 hashes are shown below.

| Policy | SHA-256 |
|---|---|
| Starting overnight checkpoint | `7ede565db7393806630927ea5e129c336f9a11f60775f71d7dc986e36df67fce` |
| Chip control | `2f17d0960aea396788c2e868275d4285d5a7633492520d8b5b68b49db9d9e94e` |
| Tournament return | `2866b87ed95aea6d07fa46fc60efac2a3f6b67aa5c3128b1579fc14402f7afc8` |

- [Benchmark summary](summary.csv), [paired match records](matches.jsonl), [bot provenance](config.json)
- [Chip config](../../../rl4/runs/reward-pilot-20261123/chip/config.json), [chip training metrics](../../../rl4/runs/reward-pilot-20261123/chip/metrics.jsonl)
- [Tournament config](../../../rl4/runs/reward-pilot-20261123/tournament/config.json), [tournament training metrics](../../../rl4/runs/reward-pilot-20261123/tournament/metrics.jsonl)
