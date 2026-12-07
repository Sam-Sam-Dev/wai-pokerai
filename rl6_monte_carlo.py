"""Check RL6's heads-up calls using the existing opponent-range simulator."""
from collections import OrderedDict
from time import perf_counter

from poker.action import Action

import myAI2 as search

DECISION_SECONDS = search.DECISION_SECONDS
MIN_SAMPLES = 64


class HeadsUpCallGuard:
    def __init__(self):
        self.memories = OrderedDict()

    def refine(self, state, action, deadline):
        hero = state.my_player
        if len(state.players) != 2:
            self.memories.pop(hero.id, None)
            return action
        if perf_counter() >= deadline:
            return action

        roster = frozenset(player.id for player in state.players)
        previous_roster, memory = self.memories.get(hero.id, (None, None))
        if roster != previous_roster:
            memory = search.Memory()
            self.memories[hero.id] = roster, memory
        self.memories.move_to_end(hero.id)
        if len(self.memories) > 32:
            self.memories.popitem(last=False)

        memory.latest_hand = max((record.number for record in state.previous_hands),
                                 default=memory.latest_hand)
        hand = memory.latest_hand, frozenset(hero.hole_cards)
        history = tuple(state.history)
        previous = memory.hand_key
        if previous is None or previous[0] != hand or history[:len(previous[1])] != previous[1]:
            memory.ranges.clear()
            memory.ordered_board = ()
        memory.hand_key = hand, history
        # Observe check and raise turns so the next call sees the actual board prefix.
        search._observe_board(memory, state.community_cards)
        search._learn(state, memory, deadline)
        if action.kind is not Action.Kind.CALL or perf_counter() >= deadline:
            return action

        estimates, count = search.estimate_actions(state, memory, deadline, raise_sizes=())
        if count < MIN_SAMPLES:
            return action
        call = estimates[0]
        margin = max(state.big_blind, .03 * state.chips_in_pot)
        if call['ev'] + 2 * call['stderr'] < -margin:
            return Action.fold()
        return action
