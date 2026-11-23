# Uniform Monte Carlo baseline

`monte_carlo.py` is a standalone WAI-engine bot. It samples every legal joint
opponent deal uniformly, excluding your cards and the board, then deals the
remaining community cards uniformly. It uses Treys to evaluate hands. It does
not load Torch, checkpoints, hand features, Chen weights or opponent histories.
It writes no hand logs.

It shares the assisted bots' 320-simulation / 0.65-second limit, half-pot/pot
raise candidates, chip-profit calculation, uncertainty margins and side-pot
accounting. Actions still determine contributions and legal prices, but never
weight the sampled cards. One uniform draw without replacement prevents card
collisions directly. The engine requires a function named `myAI`; the file and
bot can have any name.

From `wai-pokerai`, with the existing environment activated:

```sh
poker test 5 monte_carlo.py myAI2.py --hands 50
```

Compare against the old assisted model:

```sh
poker test 5 monte_carlo.py myAI.py --hands 50
```

For a mixed table:

```sh
poker test 5 monte_carlo.py myAI2.py examples/call.py --hands 50
```

These are small smoke comparisons, not reliable performance estimates; repeat
across enough deals and seating orders. Like the assisted bots, the baseline
assumes opponents call each proposed raise up to their stacks and simulates no
subsequent betting. `LAST_DECISION` exposes the most recent simulation count and
candidate EVs for inspection. This file can be used without either assisted bot.

Validation: six tests cover uniform joint deals, collision exclusion, multiway
ties, legal raises, short all-ins/side pots, deadline fallback and real engine
play with correct starting-stack reconstruction and no action errors.
