import unittest

from myAI_ultimate_v2 import refine
from poker.action import Action
from poker.card import Card, Rank, Suit
from poker.game_state import GameState, HandAction
from poker.player import MyPlayer, Player


def state(*, stack=100, opponent_stack=100, bet=0, history=()):
    hero = MyPlayer(id=1, chips_in_stack=stack,
                    hole_cards={Card(Rank.ACE, Suit.SPADE), Card(Rank.KING, Suit.HEART)})
    opponent = Player(id=2, chips_in_stack=opponent_stack, chips_bet=bet)
    return GameState(my_player=hero, players=[hero, opponent], big_blind=2,
                     history=list(history))


def estimate(ev, *, simulations=320):
    return {'simulations': simulations, 'actions': [{'cost': 30, 'ev': ev, 'stderr': 2}]}


class UltimateV2Tests(unittest.TestCase):
    def test_large_marginal_call_is_folded(self):
        decision = state(bet=30)
        self.assertEqual(refine(decision, Action.call(), estimate(2)), Action.fold())
        self.assertEqual(refine(decision, Action.call(), estimate(10)), Action.call())
        self.assertEqual(refine(decision, Action.call(), estimate(2, simulations=64)), Action.call())

    def test_short_stack_specialist_can_shove_an_unraised_pot(self):
        decision = state(stack=18, bet=2)
        self.assertEqual(refine(decision, Action.call(), {}), Action.raise_by(16))

    def test_short_stack_gate_uses_covering_opponent(self):
        decision = state(opponent_stack=18, bet=2)
        decision.players.append(Player(id=3, chips_in_stack=100))
        self.assertEqual(refine(decision, Action.call(), {}), Action.call())

    def test_short_stack_specialist_does_not_override_response_to_raise(self):
        raised = HandAction(id=2, street=0, kind=Action.Kind.RAISE, chips_bet=8)
        decision = state(stack=18, bet=8, history=[raised])
        self.assertEqual(refine(decision, Action.call(), {}), Action.call())
