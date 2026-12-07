"""Shared engine helpers for the v2.1/v3 comparison bots.

Copied from myAI2 without loading its model or enabling PHH logging.
"""
from collections import OrderedDict
from poker.action import Action
from poker.card import Rank, Suit
from poker.game_state import GameState
from poker.player import Blind
DECK = tuple(r+s for r in '23456789TJQKA' for s in 'shdc')
CARD_INDEX = {card:i for i,card in enumerate(DECK)}
RANK_TEXT = dict(zip(Rank, '23456789TJQKA'))
SUIT_TEXT = dict(zip(Suit, 'shdc'))


def card_text(card):
    return RANK_TEXT[card.rank] + SUIT_TEXT[card.suit]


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


class Memory:
    def __init__(self):
        self.history = {}
        self.seen = OrderedDict()
        self.hand_key = None
        self.latest_hand = 0
        self.ranges = {}
        self.ordered_board = ()
        self.last_decision = {}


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


def _scenarios(state, players, hero, paid, raise_sizes=None):
    me = state.my_player
    outstanding = max(p.chips_bet for p in players)-me.chips_bet
    call = min(me.chips_in_stack, max(0, outstanding))
    left = me.chips_in_stack-outstanding
    sizes = [0]
    if left > 0 and any(p.id != me.id and not p.has_folded and p.chips_in_stack > 0 for p in players):
        requested = (int(fraction*(state.chips_in_pot+call)) for fraction in (.5, 1.)) if raise_sizes is None else raise_sizes
        sizes.extend(min(left, max(state.min_raise, size)) for size in requested)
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


def _observe_board(memory, current_cards):
    """GameState exposes a set: recover street prefixes from successive turns.

    Sorting a whole river board would fabricate its flop/turn. If first attached
    mid-hand without those observations, use carried/heuristic ranges until a
    fresh hand instead of feeding invented prefixes to the classifier.
    """
    current = {CARD_INDEX[card_text(c)] for c in current_cards}
    previous = memory.ordered_board
    if not current:
        memory.ordered_board = ()
    elif len(current) == 3:
        memory.ordered_board = tuple(sorted(current))
    elif previous is not None and set(previous) == current:
        return
    elif (previous is not None and len(previous) >= 3
          and len(current) == len(previous)+1 and set(previous) < current):
        memory.ordered_board = previous + tuple(current-set(previous))
    else:
        memory.ordered_board = None


def outstanding_call(state):
    return max(p.chips_bet for p in state.players)-state.my_player.chips_bet


def defaultAI(state: GameState) -> Action:
    to_call = outstanding_call(state)
    return Action.check() if to_call <= 0 else Action.fold()
