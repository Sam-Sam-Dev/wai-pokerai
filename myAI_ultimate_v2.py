"""Ultimate with reviewed large calls and a short-stack preflop specialist."""

from collections import OrderedDict

from examples import bill_chen
from myAI_ultimate import route
from poker.action import Action
from poker.game_state import GameState


_MEMORIES = OrderedDict()


def refine(state: GameState, action: Action, decision: dict) -> Action:
    hero = state.my_player
    bb = state.big_blind
    if bb <= 0:
        return action

    kind = Action.Kind
    to_call = max(player.chips_bet for player in state.players) - hero.chips_bet
    cost = min(to_call, hero.chips_in_stack)
    estimates = decision.get('actions', ())
    if (action.kind is kind.CALL and cost >= max(6 * bb, .2 * hero.chips_in_stack)
            and decision.get('simulations', 0) >= 128 and estimates):
        call = estimates[0]
        # Allow for range-model error as well as Monte Carlo sampling error.
        returned = call['ev'] + call['cost']
        if call['ev'] < .08 * returned + call['stderr']:
            return Action.fold()

    if (state.community_cards or action.kind not in (kind.CHECK, kind.CALL)
            or any(record.kind is kind.RAISE for record in state.history)):
        return action
    opposing_stack = max((player.chips_in_stack for player in state.players
                          if player.id != hero.id and not player.has_folded), default=0)
    effective = min(hero.chips_in_stack, opposing_stack)
    if 0 < effective <= 10 * bb:
        proposed = bill_chen.myAI(state)
        if proposed.kind is kind.RAISE:
            return proposed
    return action


def myAI(state: GameState) -> Action:
    action, memory = route(state, _MEMORIES)
    return refine(state, action, memory.last_decision)
