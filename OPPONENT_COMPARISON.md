# V2.1 and V3: pilot classifiers and decision policies

The four new entry points leave `myAI.py`, `myAI2.py` and their checkpoints alone.
Use them locally from this directory with the existing engine:

```sh
.venv/bin/poker test 10 myAI_v2_1_mc.py myAI_v2_1_no_mc.py examples/call.py --hands 50 --seed 42
.venv/bin/poker test 10 myAI_v3_mc.py myAI_v3_no_mc.py examples/call.py --hands 50 --seed 42
```

These are local experiment modules with supporting files and checkpoints. The
README's competition submission accepts only `myAI.py`; these modules are not
packaged as a competition submission.

## Classifiers

| | V2.1 | V3 |
|---|---|---|
| Inputs | 1,800 | 7,192 |
| Betting representation | Four street blocks of each seat's check/call/raise/fold counts and chips added | Latest 64 individual actions, in order, with actor, street, action, raise-to, chips added, call owed, pot, remaining stack and all-in flag |
| Labels | 15 poker-relative classes: high cards, pocket/over/top/middle/bottom/board pairs, two pair, trips, low/top straights, flush, full house, quads+ | 19 labels: weak/strong splits of the standard categories, royal flush separate |

V3 flattens the ordered action slots into an MLP. It is **not** an RNN or
Transformer. Both include public stacks, bets, board, board-only category
priors, and up to three previously shown hands belonging to that opponent's ID.
Missing context slots are zeros with a missing flag; another player's hands
are never substituted. Amounts are measured in big blinds.

There are two trained classifiers, not four. Monte Carlo is a decision policy
after prediction, so each version's MC/non-MC bots share exactly the same model.

## Prediction → possible opponent hole cards

The bot predicts after an opponent's last nonfold action on the current street,
matching the training sample timing. It carries that opponent's inferred range
forward if they have not acted yet. When no prediction exists it uses uniform
legal holdings; it does not pretend to have seen an action.

Each class probability is distributed uniformly over the public-board-legal
hole-card pairs in that class. Impossible classes are masked out, and holdings
blocked by our own cards are removed before normalization. This within-class
uniformity is an assumption: the classifier does not predict exact hole cards.
The same ranges feed both policies. The current opponent's private cards are
never inputs.

The live engine exposes the board as a set. The bot remembers flop/turn/river
prefixes as they appear. If first attached on the turn or river without knowing
the earlier streets, it uses carried/uniform ranges rather than fabricating
board prefixes for the classifier.

## Non-Monte Carlo: the requested simple baseline

For each opponent, deterministically sum the probability of holdings whose
**current** poker rank is no better than ours. Exact postflop ranks include
kickers; the numeric class indices are never used as a strength ordering.
This enumeration does not deal any future cards or use random sampling.

* Nothing to call: check.
* Facing a bet: call if this probability is at least 50% against **every** active
  opponent; otherwise fold.

Ties count as not behind. This bot never raises, and has no bluffing, bet-size,
pot-odds or aggression rules. Before the flop it compares made pairs and then
high-card ranks; suitedness and future draws do not increase its score. This
deliberately follows the simple current-hand idea rather than equity strategy.
Being ahead of each opponent individually does not guarantee being favored
against all of them jointly. It also ignores price: it can fold a profitable
cheap draw or call an expensive bet while only slightly ahead.

## Monte Carlo: equity and pot odds

1. Draw possible hands from each opponent's predicted range. Reject the whole
   joint draw if any cards collide, so no two players can share a card.
2. Deal the remaining community cards from the unused deck and evaluate the
   complete hands, including kickers and ties.
3. Evaluate check/call and raises of roughly half-pot and pot, capped by stacks
   and legal minimums. Account for side pots and short all-in calls. Raise
   scenarios assume opponents call with their current ranges; there is no
   learned fold-response model or invented fold equity.
4. Average the incremental chip return minus the action's cost over up to 320
   accepted trials, bounded by a 0.65-second decision budget.
5. Raise only when its estimated value exceeds both folding and calling by a
   margin for size/sampling noise. Otherwise check when free, call when call EV
   exceeds half its sampling standard error, and fold otherwise.

Call EV naturally incorporates pot odds. The raises are value-oriented; this
does not infer a bluffing strategy from the hand classifier. Simulations use a
state-derived seed for reproducibility, although the time limit can change the
number completed. An exhausted budget falls back to check/fold.

## Files and model selection

| Entry point | Required checkpoint beside it |
|---|---|
| `myAI_v2_1_mc.py`, `myAI_v2_1_no_mc.py` | `opponent_v2_1_pilot_20261202.pth` |
| `myAI_v3_mc.py`, `myAI_v3_no_mc.py` | `opponent_v3_pilot_20261202.pth` |

Override with `POKER_OPPONENT_MODEL_V2_1` or `POKER_OPPONENT_MODEL_V3`.
Missing/incompatible checkpoints produce explicit load errors. Each wrapper's
`bot.memories[player_id].last_decision` exposes predictions and decision data.

Feature definitions are copied into `opponent_comparison_features/` from the
matching collectors; `opponent_comparison_engine.py` contains neutral engine
helpers. No old bot module is imported or its model/logging initialized.

## Training experiment

The 2026-12-02 run is a matched **pilot**, capped at 100,000 source records each
from ONG, PS and myAI2, plus all available myAI records (fewer than 100,000).
Both versions use the same source selection, group split, seed 42, batch size
512, Adam learning rate 0.001 and ten epochs. Normalization uses training data
only; best validation cross-entropy selects the checkpoint; held-out test is
evaluated only at the end. These runs use ordinary unweighted cross-entropy
because their softmax probabilities drive ranges. Rare-class recall still
needs separate inspection; a majority-heavy accuracy is not sufficient.

Data, collection/training logs, held-out metrics and the final result summary
are under `../phh-dataset-main/datasets/opponent_*_pilot_20261202/`,
`../phh-dataset-main/reports/training_comparison_20261202/`, and
`../phh-dataset-main/checkpoints/`. V2.1 and V3 accuracy numbers describe different
label tasks and are not a direct architecture comparison or a win-rate test.
