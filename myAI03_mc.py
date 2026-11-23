"""myAI03 with myAI2's classifier-weighted Monte Carlo over the RL action menu."""
from collections import OrderedDict
from time import perf_counter

import numpy as np

import myAI2 as search
from myAI03 import encode, network
from poker.action import Action

RNG = np.random.default_rng()
MEMORIES = OrderedDict()
MIN_SAMPLES = 64


def policy_action(state):
    layers = network()
    seats = (layers[0][0].shape[0]-111)//4
    x, mask, sizes, cost = encode(state, seats)
    for weights, bias in layers[:-1]:
        x = np.maximum(0, x @ weights + bias)
    weights, bias = layers[-1]
    logits = np.where(mask, (x @ weights + bias)[:6], -np.inf)
    probabilities = np.exp(logits-logits.max())
    choice = RNG.choice(6, p=probabilities/probabilities.sum())
    actions = [Action.call() if cost else Action.check(), Action.fold()]
    actions.extend(Action.raise_by(size) if legal else None
                   for size, legal in zip(sizes, mask[2:]))
    return actions[choice], {size: action for size, action in zip((0, -1, *sizes), actions)
                             if action is not None and (action.kind is not Action.Kind.FOLD or cost)}


def myAI(state):
    deadline = perf_counter()+search.DECISION_SECONDS
    baseline, actions = policy_action(state)
    if len(actions) < 2:
        return baseline
    hero = state.my_player
    memory = MEMORIES.setdefault(hero.id, search.Memory())
    MEMORIES.move_to_end(hero.id)
    if len(MEMORIES) > 32:
        MEMORIES.popitem(last=False)
    search._learn(state, memory, deadline)
    if state.previous_hands:
        memory.latest_hand = max(record.number for record in state.previous_hands)
    key = (memory.latest_hand, frozenset(p.id for p in state.players), frozenset(hero.hole_cards))
    history = tuple(state.history)
    previous = memory.hand_key
    if previous is None or previous[0] != key or history[:len(previous[1])] != previous[1]:
        memory.ranges.clear()
        memory.ordered_board = ()
    memory.hand_key = (key, history)
    search._observe_board(memory, state.community_cards)
    baseline_size = baseline.amount if baseline.kind is Action.Kind.RAISE else (
        -1 if baseline.kind is Action.Kind.FOLD else 0)
    estimates, count = search.estimate_actions(
        state, memory, deadline, raise_sizes=[size for size in actions if size > 0],
        baseline_size=baseline_size)
    if count < MIN_SAMPLES:
        return baseline
    # Compare each alternative to the sampled RL action on the same deals.
    # Keep the RL action when the advantage is within sampling noise.
    margin = max(state.big_blind, .03*state.chips_in_pot)
    alternatives = [item for item in estimates if item['raise_by'] in actions
                    and item['delta'] > max(margin, 2*item['delta_stderr'])]
    if not alternatives:
        return baseline
    return actions[max(alternatives, key=lambda item: item['ev'])['raise_by']]
