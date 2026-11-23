> Historical larger-model guide. The trainer now defaults to the smaller `myAI2.py` architecture again. Existing larger checkpoints remain usable with `myAI3.py`; the training command below no longer creates that architecture.

# Larger opponent-v2 model

`myAI3.py` copies `myAI2.py`'s features, histories, ranges, simulations and action
rules. Its model is 1,940 → 512 → 256 → 128 → 19 with ReLU and 0.15 dropout after
each hidden layer. PHH logs default to `hand_logs/myAI3.phhs`. The prior v2 bot
and its smaller checkpoint remain usable as `myAI2.py`.

The updated `train_opponent_model.py` trains this architecture, records hidden
sizes/dropout in its checkpoint, and defaults to `datasets/opponent_v2_2` and
`opponent_best_3.pth`. Existing v2 datasets need no regeneration.

From `phh-dataset-main`, train and save directly beside the new bot:

```sh
myenv/bin/python train_opponent_model.py \
  --data datasets/opponent_v2_2 \
  --class-weighted \
  --output ../wai-pokerai/opponent_best_3.pth
```

From `wai-pokerai`, with the environment activated:

```sh
poker test 5 myAI3.py myAI2.py --hands 50
```

`myAI3.py` defaults to `opponent_best_3.pth` beside itself. Override using
`POKER_OPPONENT_MODEL` for another path. Old smaller checkpoints are rejected;
weights cannot be copied into the larger network. Without a checkpoint it uses
Chen heuristic ranges, so train first for a model-assisted comparison.

No full training run was launched as part of this architecture change. Validation
includes a real optimizer step, saving/loading the larger checkpoint, identical
trainer/runtime logits, feature parity with the collector, predictions driving
ranges/actions, and rejection of the smaller checkpoint.
