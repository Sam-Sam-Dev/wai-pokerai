# Manual poker terminal assistant

This is for logging a real, in-person **no-limit Texas Hold'em** game. It does
not run a WAI match, invent community cards, or play the opponents. It uses your
current `myAI.py` as an advisor and its data containers as an adapter.
Your actual logged action can differ from its recommendation.

## Start

From `wai-pokerai`, using the Python environment with Torch, NumPy and Treys:

```sh
python poker_terminal.py
```

The default bot is `myAI.py` beside the interface. Its default checkpoint is
`opponent_best.pth` beside the bot. You can select another checkpoint explicitly:

```sh
python poker_terminal.py --model /absolute/path/to/opponent_best.pth
```

If that environment is the `myenv` in the dataset folder, from `wai-pokerai` run:

```sh
../phh-dataset-main/myenv/bin/python poker_terminal.py
```

The header tells you whether the classifier loaded. Without a checkpoint, the
bot uses Chen-weighted ranges; it does not invent model confidences.
A session event log is saved under `hand_logs/terminal_<date>_<time>.jsonl`.
Choose another location with `--log session.jsonl`. Logs contain your private
cards and anything else you enter. They are JSONL event logs, not PHH training
files, and are not currently a resumable session format.

## Setup formatting

Enter **2–8 unique player names in clockwise physical seat order**:

```text
Player names: Sam, Alex, Jamie
Which player are you?: Sam
Sam starting stack: 200
Alex starting stack: 200
Jamie starting stack: 200
```

Then enter the dealer/button name, small blind, big blind, ante per player and
your two cards. The first player to act on every street is clockwise after the
button (your house rule, including preflop). For example, `Sam, Deep, Reya, Osk`
with Sam on the button starts with Deep. Folded/all-in players are skipped.
The assistant posts forced bets, works out turn order, and asks
for the action of each player who must act. Do not log blinds as normal actions.

Amounts must be **whole units**, used consistently throughout the session:

- Chips: `200` means 200 chips.
- Money: use cents/pence; a $1/$2 game is `100` / `200`.
- Do not enter `$`, decimal points, `k`, or commas in amounts.

Card format is **rank followed by suit**:

- Ranks: `2 3 4 5 6 7 8 9 T J Q K A` (`10` is also accepted).
- Suits: `s` spades, `h` hearts, `d` diamonds, `c` clubs.
- Two cards: `Ah Kd`, `AhKd`, or `Ah,Kd`.
- Flop: `2s 7h Jd`.
- Turn/river: enter **only the new card**, e.g. `Ts`.

The interface rejects duplicate cards. Only enter opponents' cards if they are
actually revealed at showdown.

## Actions

At the named player's prompt, log the action that actually happened:

| Input | Meaning |
|---|---|
| `check` | No additional bet; only allowed when nothing is owed |
| `call` | Match the current bet, capped at the player's remaining stack |
| `fold` | Fold the hand |
| `bet 20` | Open betting to a total of 20 this street |
| `raise to 60` | Make this player's total contribution **this street** 60 |
| `raise by 20` | Raise the current highest street bet by an additional 20 |
| `allin` | Commit all of this player's remaining chips |
| `state` | Show the pot, stacks, bets and cards |
| `advice` | Show advice again, on your turn |
| `undo` | Undo the latest action on the current street |
| `help` | Show commands |
| `quit` | End the session |

**Example:** the current bet is 20 and you already contributed 5:

- `raise to 60` means you put in 55 more units.
- `raise by 20` makes the total bet 40, so you put in 35 more units.
- A bot suggestion of `raise_by(20)` corresponds to `raise by 20` here.

Use `raise to N` when copying the total announced at a real table. A short
all-in below the minimum raise is allowed; a single such raise does not reopen
raising for someone who already acted. Cumulative short raises can reopen it.
The interface checks standard no-limit action validity rather than silently
rounding an entered illegal raise. House rules may differ.

You can undo actions only before leaving that betting street. A displayed
suggestion has no effect until you enter your actual action.

## Your turn

The assistant shows:

- Current pot, call cost, stacks, board and hole cards.
- All ten opponent category probabilities, sorted strongest confidence first.
- **Used range:** actual range after the bot's prior blending, known-card removal,
  or carrying a previously inferred range forward to a new street.
- **Raw model:** original classifier outputs, when that opponent has acted on
  the current street. These can differ from the probabilities used for equity.
- Number of previous revealed hands available for each player (up to three).
- Monte Carlo sample count, candidate chip EVs, estimated EV standard errors,
  pot-weighted equity and break-even thresholds.
- The action recommended by your current `myAI.py`.

Before the flop, the ten-class classifier is not applicable. The display instead
identifies the heuristic range and its pocket-pair probability. If an opponent
has not acted on the new street, the bot uses its carried range or a heuristic
prior; the display does not pretend that a fresh model prediction exists.

If the WAI bot proposes a raise when standard live rules have not reopened
raising, the interface labels that raw recommendation and offers the legal
call/check instead. Candidate EV rows still describe the bot's simulation.

## End of betting and showdown

Once everyone has acted and matched bets, the interface asks for the next board
cards. All-in runouts still ask you to enter each new street. Unmatched bets are
refunded automatically.

At showdown:

1. Enter each live opponent's two publicly shown cards, or `?` for unknown/mucked.
2. Say whether your own cards were publicly shown.
3. When all eligible cards are known on a complete board, winners are calculated.
   Otherwise, enter the actual winner's name for each pot; for ties use
   `Sam, Alex`.
4. Main/side pots are settled, stacks carry forward, and public reveals become
   player-ID-specific context for subsequent hands.

When everybody else folds, the pot is awarded without asking for hidden cards.
Player IDs remain attached to names across hands; dealer and blind changes do
not mix histories. The default button advances clockwise. You can override it
and enter new blinds/antes at the start of each hand.

This version assumes a fixed seated group until players bust. It supports a
**per-player ante**, not big-blind ante, rake, straddles, multiple runouts, or
rebuys/table changes within a session. Start a new session if the roster changes.
The advice inherits the current bot's modeling assumptions; it is not a solver
and it does not guarantee profitable decisions.
