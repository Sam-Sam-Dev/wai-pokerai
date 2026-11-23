"""myAI2's classifier and sizing with deterministic made-hand EV."""
from collections import OrderedDict
from itertools import combinations
from time import perf_counter

import myAI2 as original
from poker.action import Action

_MEMORIES = OrderedDict()
PAIR_SCORES = {pair: original._chen(pair) for pair in combinations(range(52), 2)}
DEADLINE_SECONDS = .65


def estimate_actions(state, memory, deadline):
    players = original._ordered(state.players)
    hero = next(i for i, p in enumerate(players) if p.id == state.my_player.id)
    rivals = [i for i, p in enumerate(players) if i != hero and not p.has_folded]
    hole = tuple(sorted(original.CARD_INDEX[original.card_text(c)] for c in state.my_player.hole_cards))
    board = tuple(sorted(original.CARD_INDEX[original.card_text(c)] for c in state.community_cards))
    _, paid = original._starting_stacks(state, players)
    scenarios = original._scenarios(state, players, hero, paid)
    if perf_counter() >= deadline:
        return []
    if not board:
        # Exact range enumeration starts on the flop. Preflop uses a
        # deterministic starting-hand score and a conservative call rule.
        cost = scenarios[0][1]
        if not cost:
            return [(0, 0.)]
        threshold = 6 + 8*cost/max(1, state.chips_in_pot + cost)
        return [(0, PAIR_SCORES[hole] - threshold)]
    ranges = original.opponent_ranges(state, [players[i] for i in rivals], memory, board, hole)
    treys_board = [original.TREYS[i] for i in board]
    def rank(pair):
        return original.EVALUATOR.evaluate(treys_board, [original.TREYS[i] for i in pair])
    ours = rank(hole)
    mass = {}
    for seat, (holdings, cumulative) in zip(rivals, ranges):
        win = tie = previous = 0.
        for pair, weight in zip(holdings, cumulative):
            score = rank(pair)
            if score > ours:
                win += weight - previous
            elif score == ours:
                tie += weight - previous
            previous = weight
        if perf_counter() >= deadline:
            return []
        mass[seat] = (win/previous, tie/previous)

    def share(eligible):
        # Distribution of the number of opponents sharing first place,
        # conditional on nobody beating us. Opponent ranges factorize.
        tied = [1.]
        for seat in eligible:
            if seat == hero:
                continue
            win, tie = mass[seat]
            updated = [0.]*(len(tied)+1)
            for i, probability in enumerate(tied):
                updated[i] += probability*win
                updated[i+1] += probability*tie
            tied = updated
        return sum(probability/(i+1) for i, probability in enumerate(tied))

    extra = max(0., state.chips_in_pot-sum(paid))
    return [(size, sum(amount*share(eligible) for amount, eligible in pots)
             + extra*share((hero, *rivals)) - cost)
            for size, cost, pots in scenarios]


def myAI(state):
    deadline = perf_counter() + DEADLINE_SECONDS
    if not 2 <= len(state.players) <= 8 or len(state.community_cards) not in (0, 3, 4, 5):
        return original.defaultAI(state)
    hero = state.my_player
    memory = _MEMORIES.setdefault(hero.id, original.Memory())
    _MEMORIES.move_to_end(hero.id)
    if len(_MEMORIES) > 32:
        _MEMORIES.popitem(last=False)
    original._learn(state, memory, deadline)
    if state.previous_hands:
        memory.latest_hand = max(record.number for record in state.previous_hands)
    key = (memory.latest_hand, frozenset(p.id for p in state.players), frozenset(hero.hole_cards))
    history = tuple(state.history)
    prior = memory.hand_key
    if prior is None or prior[0] != key or history[:len(prior[1])] != prior[1]:
        memory.ranges.clear()
        memory.ordered_board = ()
    memory.hand_key = (key, history)
    original._observe_board(memory, state.community_cards)
    estimates = estimate_actions(state, memory, deadline)
    if not estimates or perf_counter() >= deadline:
        return original.defaultAI(state)
    _, call_ev = estimates[0]
    size, ev = max(estimates, key=lambda entry: entry[1])
    if size and ev > max(0., call_ev) + max(state.big_blind, .03*state.chips_in_pot):
        return Action.raise_by(size)
    cost = max(p.chips_bet for p in state.players) - hero.chips_bet
    if not cost:
        return Action.check()
    return Action.call() if call_ev > 0 else Action.fold()
