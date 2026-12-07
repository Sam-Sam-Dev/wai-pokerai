# Browser poker companion

This is a local website wrapper around `poker_terminal.py`'s manual hand tracker
and your current `myAI.py`. It does not run an engine, deal cards, or automate
opponents. Neither existing Python file needs to be edited.

## Start

From `wai-pokerai`, with your Python environment activated:

```sh
python poker_web_standard.py
```

Or use the existing environment explicitly:

```sh
../phh-dataset-main/myenv/bin/python poker_web_standard.py
```

Open **http://127.0.0.1:8766** in your browser. Keep the command running while you
play. Press Ctrl+C to stop.

The original app, `poker_web.py` on port 8765, uses the house rule where
action starts clockwise from the button on every street.

It loads `opponent_best.pth` beside `myAI.py`, or the existing
`POKER_OPPONENT_MODEL` environment setting. You can choose a checkpoint or port:

```sh
python poker_web_standard.py --model /absolute/path/to/opponent_best.pth --port 8767
```

The header explicitly distinguishes **Model connected** from **Heuristic mode**.
No extra web framework, Node build, cloud account or frontend install is needed.

## Open on your phone

Connect the Mac and phone to the same Wi-Fi or hotspot. Start the duplicate
with LAN access enabled:

```sh
../phh-dataset-main/myenv/bin/python poker_web_standard.py --lan
```

On the Mac, find the IPv4 address under **System Settings → Wi-Fi → Details →
TCP/IP**. On the phone, open `http://<Mac IPv4 address>:8766`. Use a trusted
network. Connected browsers can view and edit the same hand without a login.

## The linear flow

1. **Players:** enter names in clockwise physical order, starting stacks and your
   seat. Add up to eight players. Names retain fixed IDs throughout the session.
2. **Hand setup:** choose the button, blinds, ante per player, and your hole cards.
   Card format: `Ah Kd`; all amounts are whole chips or cents, consistently.
3. **Betting:** the website highlights who acts next. Record their actual action
   with Check, Call, Fold, All-in or the bet/raise form. It advances automatically
   after each logged action. The first player who can act clockwise from the big
   blind opens preflop. On the flop, turn, and river, start clockwise from the button.
4. **Community cards:** after betting completes, enter the three-card flop, then
   one new card for the turn and river. All-in runouts still require real cards.
5. **Showdown:** enter publicly revealed opponent cards; leave unknown/mucked
   cards blank. Indicate whether your cards were publicly shown. Calculate pots,
   then confirm settlement. With all eligible hands known, winners are calculated.
   Otherwise select the actual winner(s) for each pot, including all tied winners.
6. **Next hand:** stacks carry forward, the button advances, and the next-hand
   form appears. You can change blind levels and the button before starting.

`Bet 60` opens betting at 60. **Raise TO 60** makes the player's entire street bet
60, including what they already paid on this street. The form shows how many
additional units that action puts in. It is not an extra 60. Preflop the big blind
already counts as a bet, so the form uses Raise TO.

**Undo** reverses the latest action on the current street. It cannot undo a
community-card transition or a completed hand. Invalid cards, checks facing a
bet, insufficient raises, incorrect turn order and stale browser submissions
are rejected. Use **Refresh** to resynchronize a second tab; unsubmitted form
entries are not saved.

## Analysis

On your turn, the right panel shows the actual `myAI.py` suggestion. You still
log what you really did; suggestions never place bets. It displays:

- Monte Carlo sample count, pot-weighted equity and the calling threshold.
- Candidate action EVs and Monte Carlo standard errors (in chips/units).
- All ten hand categories for each live opponent, sorted by probability.
- **Used:** the actual range with prior blending and known-card removal.
- **Raw:** original classifier probabilities, if a fresh current-street prediction
  is available. Before the flop, or before an opponent acts on a new street, the
  interface clearly identifies a heuristic/carried range instead.
- Up to three earlier publicly revealed hands for that specific player ID.

A previously folded player's unknown cards are never requested for predictions.
Only cards recorded at showdown become public historical context. Candidate
values inherit the bot's assumptions, including all-call raise responses and no
future betting simulation. They are estimates, not solver results or guarantees.

## Local session and logs

The server listens on `127.0.0.1`, not the public network. It serves one shared
session: tabs opened at this address refer to the **same table**. Model inference
runs serially and is cached between refreshes of an unchanged state.

Live session state and player context remain in server memory. Browser reloads
retain the current game while the server stays running. **Stopping/restarting the
server starts a fresh session**; there is no resume/import feature yet.

Events are appended to `hand_logs/web_<date>_<time>.jsonl`. Use
`--log /path/to/session.jsonl` to select another file. Logs include your private
hole cards. They are JSONL event logs, not PHH collector input files.

Like the terminal tracker, this version supports a fixed 2–8 player roster,
no-limit Hold'em, per-player antes and one board. It does not support rake,
straddles, big-blind antes, rebuys or changing the seated roster mid-session.
