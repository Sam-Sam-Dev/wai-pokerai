import unittest
from unittest.mock import patch

import myAI_ultimate as bot
from poker.action import Action
from poker.game_state import GameState
from poker.player import MyPlayer, Player


class UltimateBotTests(unittest.TestCase):
    def setUp(self):
        bot._MEMORIES.clear()
        self.addCleanup(bot._MEMORIES.clear)

    def test_folded_seat_keeps_multiway_policy_and_next_hand_shares_memory(self):
        hero = MyPlayer(id=1, chips_in_stack=100, hole_cards=set())
        opponent = Player(id=2, chips_in_stack=100)
        folded = Player(id=3, has_folded=True)
        multiway = GameState(my_player=hero, players=[hero, opponent, folded])
        heads_up = GameState(my_player=hero, players=[hero, opponent])

        with (patch.object(bot.multiway, 'myAI', return_value=Action.check()) as large,
              patch.object(bot.heads_up, 'myAI', return_value=Action.call()) as small):
            self.assertEqual(bot.myAI(multiway), Action.check())
            self.assertEqual(bot.myAI(heads_up), Action.call())
        self.assertIs(large.call_args.kwargs['memory'], small.call_args.kwargs['memory'])
        large.assert_called_once_with(multiway, memory=bot._MEMORIES[hero.id])
        small.assert_called_once_with(heads_up, memory=bot._MEMORIES[hero.id])
