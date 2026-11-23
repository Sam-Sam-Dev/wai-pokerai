# V2 opponent-prediction bot

`myAI2.py` uses the 19-class, 1,940-feature opponent-v2 checkpoint. It keeps
`myAI.py`'s Monte Carlo equity, side-pot handling, raise candidates and action
rules. `myAI.py` itself is unchanged by this addition.

## Model and execution

The default model is `opponent_best_2_w.pth` beside `myAI2.py`. A copy of the
trained checkpoint from `phh-dataset-main` is included there. Select another
v2 checkpoint using `POKER_OPPONENT_MODEL`. V1 and SR4/SR5 checkpoints are rejected.
Without a checkpoint it uses the original Chen heuristic ranges and reports
that through `MODEL_STATUS`.

From `wai-pokerai`, with the existing Python environment activated:

```sh
poker test 5 myAI2.py examples/call.py --hands 50
```

The bot entry point is named `myAI`, as required by the engine. If deploying to
another directory, put the checkpoint beside the Python file or set its absolute
path in `POKER_OPPONENT_MODEL`. It needs NumPy, Treys and Torch, but does not import
`myAI.py` or the collection/training scripts.

## Matching the training data

- All 19 weak/strong categories use the collector's exact rank thresholds.
- Public features include all reached street probability blocks, including preflop.
- Three previous publicly revealed hands per player ID are supplied newest first;
  missing contexts are zero-filled. Runtime history never changes model weights.
- The engine exposes the live board as a set. Observing successive streets
  reconstructs board prefixes without guessing which card was the turn/river.
  When first attached mid-hand with unknown earlier prefixes, it carries existing
  ranges or uses heuristics until it can build valid model inputs. Historical
  HandRecords already contain an ordered board.
- The full binary counts are read via memory mapping from the sibling
  `phh-dataset-main/datasets/board_cache_v2_full` when present. Override this with
  `POKER_BOARD_CACHE`. Without the cache, exact probabilities are generated in
  memory on demand.
- Model class probabilities are blended 85/15 with the natural board-only prior,
  distributed over matching hole-card combinations, and conditioned on known
  cards. Monte Carlo samples those ranges and deals future board cards uniformly.
  As in `myAI.py`, raises assume opponents call what they can and no future
  betting is simulated. Class-weighted checkpoint outputs receive no additional
  calibration correction.

## PHH logging

Completed hands are appended to `hand_logs/myAI2.phhs` beside the bot when the
engine delivers them on a subsequent turn. Set `POKER_HAND_LOG` to change the
location. To send new games directly to the collector's default myAI2 source:

```sh
export POKER_HAND_LOG="$(pwd)/../phh-dataset-main/hand_logs/myAI2.phhs"
```

Logging includes publicly revealed cards and the bot's own observed cards, with
duplicate suppression and locked appends, matching `myAI.py`'s logger.

Validation: 15 bot tests, including exact collector/runtime feature and context
parity, preflop/postflop prediction-to-range mapping, the actual trained checkpoint,
and engine play with no action errors. All 16 opponent collection/model tests pass.
