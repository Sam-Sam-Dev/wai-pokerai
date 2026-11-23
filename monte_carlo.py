"""Uniform-range Monte Carlo baseline for the WAI poker engine.

Run: poker test 5 monte_carlo.py myAI2.py --hands 50
No trained model, action-based card weighting, opponent memory or checkpoint.
Shares the assisted bot's 320-run/0.65-second budget and action/side-pot rules.
Assumes all live opponents call proposed raises; no future betting is simulated.
"""
import hashlib
import math
import random
import time
import treys
from poker.action import Action
from poker.card import Rank, Suit
from poker.game_state import GameState
from poker.player import Blind

DECK = tuple(r+s for r in '23456789TJQKA' for s in 'shdc')
CARD_INDEX = {c:i for i,c in enumerate(DECK)}
TREYS = tuple(treys.Card.new(c) for c in DECK)
RANK_TEXT = dict(zip(Rank,'23456789TJQKA'))
SUIT_TEXT = dict(zip(Suit,'shdc'))
EVALUATOR = treys.Evaluator()
SIMULATIONS = 320
DECISION_SECONDS = .65
LAST_DECISION = {}


def card_text(card):
    return RANK_TEXT[card.rank]+SUIT_TEXT[card.suit]


def _ordered(players):
    blind = Blind.BIG if len(players) == 2 else Blind.SMALL
    first = next((i for i, p in enumerate(players) if p.blind is blind), 0)
    return players[first:] + players[:first]


def _blinds(players, small, big):
    return [float(small if p.blind is Blind.SMALL else big if p.blind is Blind.BIG else 0)
            for p in players]


def _starting_stacks(state, players):
    """Recover contributions from public raise-to history, including refunds."""
    if not state.history:
        # On an actual first preflop turn, these are exactly the forced posts.
        # Synthetic postflop score states lack earlier contributions; keep that
        # unknown money in the shared main pot rather than invent side pots.
        paid = [float(state.ante+p.chips_bet) for p in players]
        return [p.chips_in_stack+c for p, c in zip(players, paid)], paid
    n = len(players)
    seats = {p.id: i for i, p in enumerate(players)}
    street = max(0, len(state.community_cards)-2)
    bets = _blinds(players, state.small_blind, state.big_blind)
    # Short blinds can be inferred directly on preflop score/test states.
    if street == 0:
        for i, player in enumerate(players):
            if player.chips_in_stack == 0:
                bets[i] = min(bets[i], player.chips_bet)
    paid = [state.ante+b for b in bets]
    current = 0
    for action in state.history:
        if action.street != current:
            top = max(range(n), key=bets.__getitem__)
            paid[top] -= max(0., bets[top]-max(b for i, b in enumerate(bets) if i != top))
            bets = [0.]*n
            current = action.street
        seat = seats[action.id]
        if action.kind is not Action.Kind.FOLD:
            paid[seat] += max(0., action.chips_bet-bets[seat])
            bets[seat] = action.chips_bet
    if current < street:
        top = max(range(n), key=bets.__getitem__)
        paid[top] -= max(0., bets[top]-max(b for i, b in enumerate(bets) if i != top))
        bets = [0.]*n
    # This also supports the engine's synthetic score states with no history.
    for i, player in enumerate(players):
        paid[i] += player.chips_bet-bets[i]
    # Correct inferable short blind/ante posts by inactive all-in players.
    surplus = max(0., sum(paid)-state.chips_in_pot)
    for i, player in enumerate(players):
        if surplus and not player.chips_in_stack and not any(a.id == player.id for a in state.history):
            reduction = min(surplus, max(0., paid[i]-player.chips_bet))
            paid[i] -= reduction
            surplus -= reduction
    return [p.chips_in_stack+max(0., paid[i]) for i, p in enumerate(players)], paid


def _draw(rng, available, opponents, runout_size):
    # One uniform draw without replacement gives a uniform joint legal deal.
    drawn = rng.sample(available, 2*opponents+runout_size)
    hands = [tuple(drawn[2*i:2*i+2]) for i in range(opponents)]
    return hands, drawn[2*opponents:]


def _pots(contributions, folded, hero):
    """Hero-eligible side pots; uncalled excess is a one-player refund pot."""
    result, previous = [], 0.
    for level in sorted({c for c in contributions if c > 0}):
        amount = sum(min(c, level)-min(c, previous) for c in contributions)
        eligible = tuple(i for i, c in enumerate(contributions) if c >= level and not folded[i])
        if result and (not eligible or eligible == result[-1][1]):
            result[-1] = (result[-1][0]+amount, result[-1][1])
        else:
            result.append((amount, eligible))
        previous = level
    return [(amount, eligible) for amount, eligible in result if hero in eligible]


def _scenarios(state, players, hero, paid):
    me = state.my_player
    outstanding = max(p.chips_bet for p in players)-me.chips_bet
    call = min(me.chips_in_stack, max(0, outstanding))
    left = me.chips_in_stack-outstanding
    sizes = [0]
    if left > 0 and any(p.id != me.id and not p.has_folded and p.chips_in_stack > 0 for p in players):
        for fraction in (.5, 1.):
            sizes.append(int(min(left, max(state.min_raise, int(fraction*(state.chips_in_pot+call))))))
    scenarios = []
    for size in sorted(set(sizes)):
        contributions = list(paid)
        cost = call+size
        contributions[hero] += cost
        if size:
            target = me.chips_bet+outstanding+size
            for i, p in enumerate(players):
                if i != hero and not p.has_folded:
                    contributions[i] += min(p.chips_in_stack, max(0, target-p.chips_bet))
        pots = _pots(contributions, [p.has_folded for p in players], hero)
        scenarios.append((size, cost, pots))
    return scenarios


def estimate_actions(state, deadline):
    """Monte Carlo chip EV against uniformly random legal opponent holdings."""
    players = _ordered(state.players)
    hero = next(i for i, p in enumerate(players) if p.id == state.my_player.id)
    opponent_seats = [i for i, p in enumerate(players) if p.id != state.my_player.id and not p.has_folded]
    hole = tuple(sorted(CARD_INDEX[card_text(c)] for c in state.my_player.hole_cards))
    board = tuple(sorted(CARD_INDEX[card_text(c)] for c in state.community_cards))
    available = tuple(i for i in range(52) if i not in (*hole,*board))
    _, paid = _starting_stacks(state, players)
    # Preserve unassigned dead money in synthetic states (real histories sum exactly).
    extra_pot = max(0., state.chips_in_pot-sum(paid))
    scenarios = _scenarios(state, players, hero, paid)
    if extra_pot:
        for _, _, pots in scenarios:
            pots.append((extra_pot, (hero, *opponent_seats)))
    seed = hashlib.sha256(repr((tuple((p.id, p.chips_bet, p.chips_in_stack) for p in players),
                                hole, board, tuple(state.history))).encode()).digest()
    rng = random.Random(int.from_bytes(seed[:8], 'big'))
    sums, squares = [0.]*len(scenarios), [0.]*len(scenarios)
    count = 0
    while count < SIMULATIONS and time.perf_counter() < deadline:
        hands, runout = _draw(rng, available, len(opponent_seats), 5-len(board))
        full = (*board, *runout)
        full_treys = [TREYS[i] for i in full]
        scores = {hero: EVALUATOR.evaluate(full_treys, [TREYS[i] for i in hole])}
        for seat, hand in zip(opponent_seats, hands):
            scores[seat] = EVALUATOR.evaluate(full_treys, [TREYS[i] for i in hand])
        for index, (_, cost, pots) in enumerate(scenarios):
            returned = 0.
            for amount, eligible in pots:
                best = min(scores[i] for i in eligible)
                winners = [i for i in eligible if scores[i] == best]
                if hero in winners:
                    returned += amount/len(winners)
            profit = returned-cost
            sums[index] += profit
            squares[index] += profit*profit
        count += 1
    if not count:
        return [], 0
    estimates = []
    for (size, cost, pots), total, square in zip(scenarios, sums, squares):
        ev = total/count
        error = math.sqrt(max(0., square/count-ev*ev)/count)
        eligible_pot = sum(amount for amount, _ in pots)
        estimates.append(dict(raise_by=size, cost=cost, ev=ev, stderr=error,
                              equity=(ev+cost)/eligible_pot if eligible_pot else 1.,
                              pot_odds=cost/eligible_pot if eligible_pot else 0.))
    return estimates, count


def defaultAI(state: GameState) -> Action:
    to_call = max(p.chips_bet for p in state.players)-state.my_player.chips_bet
    return Action.check() if to_call <= 0 else Action.fold()


def myAI(state: GameState) -> Action:
    """Engine-required entry point; the file/bot is named monte_carlo."""
    start = time.perf_counter()
    if not 2 <= len(state.players) <= 8 or len(state.community_cards) not in (0,3,4,5):
        return defaultAI(state)
    estimates, count = estimate_actions(state, start+DECISION_SECONDS)
    LAST_DECISION.clear()
    LAST_DECISION.update(simulations=count, actions=estimates, model='Uniform legal hands')
    if not estimates:
        return defaultAI(state)
    calling = estimates[0]
    to_call = max(p.chips_bet for p in state.players)-state.my_player.chips_bet
    best = max(estimates, key=lambda item: item['ev'])
    # Require a clear value advantage to raise; uncertainty discourages marginal
    # paid calls. Checking is always preferable to folding when it is free.
    raise_margin = max(state.big_blind, .03*state.chips_in_pot, best['stderr'])
    if best['raise_by'] and best['ev'] > max(0., calling['ev'])+raise_margin:
        return Action.raise_by(int(best['raise_by']))
    if to_call <= 0:
        return Action.check()
    return Action.call() if calling['ev'] > .5*calling['stderr'] else Action.fold()
