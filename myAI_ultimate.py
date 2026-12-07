"""Route WAI tournament decisions between the two opponent-range policies."""

from collections import OrderedDict

import myAI as multiway
import myAI2 as heads_up
from poker.action import Action
from poker.game_state import GameState


_MEMORIES: OrderedDict[int | None, heads_up.Memory] = OrderedDict()


def route(
    state: GameState, memories: OrderedDict[int | None, heads_up.Memory],
) -> tuple[Action, heads_up.Memory]:
    hero = state.my_player.id
    if hero not in memories:
        memories[hero] = heads_up.Memory()
    memories.move_to_end(hero)
    if len(memories) > 32:
        memories.popitem(last=False)

    # Players remain listed after folding. Keep one classifier for the whole
    # hand so its estimated ranges can carry forward between streets.
    policy = heads_up if len(state.players) == 2 else multiway
    memory = memories[hero]
    memory.last_decision.clear()
    return policy.myAI(state, memory=memory), memory


def myAI(state: GameState) -> Action:
    action, _ = route(state, _MEMORIES)
    return action
