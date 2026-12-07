from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent/'phh-dataset-main'))
import myAIold2 as bot
import scwipt
from poker.action import Action
from poker.game_state import GameState, HandAction
from poker.player import Blind, MyPlayer, Player
from test_myAI2 import card


class SR4ChipScaleTests(unittest.TestCase):
    def test_collector_and_runtime_match_for_both_denominators(self):
        hand = dict(variant='NT', starting_stacks=[100, 120], finishing_stacks=[108, 112],
                    blinds_or_straddles=[1, 2], min_bet=2, actions=[
                        'd dh p1 ????', 'd dh p2 ????', 'p2 cbr 8', 'p1 cc',
                        'd db 2s7hJd', 'p1 cc', 'p2 cc', 'p1 sm AhKd', 'p2 sm QhQc'])
        hero = MyPlayer(id=1, blind=Blind.BIG, chips_in_stack=92, hole_cards={card('Ah'), card('Kd')})
        other = Player(id=2, blind=Blind.SMALL, chips_in_stack=112)
        state = GameState(my_player=hero, players=[hero, other], chips_in_pot=16,
                          small_blind=1, big_blind=2, community_cards=set(map(card, ('2s','7h','Jd'))),
                          history=[HandAction(id=2, street=0, kind=Action.Kind.RAISE, chips_bet=8),
                                   HandAction(id=1, street=0, kind=Action.Kind.CALL, chips_bet=8)])
        for scale in scwipt.CHIP_SCALES:
            row = scwipt.fast_records(hand, chip_scale=scale)[0]
            features = bot.generate_features(state, chip_scale=scale)
            np.testing.assert_array_equal(features, row[1:])
            denominator = 2 if scale == 'big-blind' else 220
            self.assertEqual(features[11], 16/denominator)
            self.assertEqual(features[30], 100/denominator)


if __name__ == '__main__':
    unittest.main()
