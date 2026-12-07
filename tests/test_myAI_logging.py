import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import myAI as bot
from poker.action import Action
from poker.card import Card, Rank, Suit
from poker.game_state import GameState, HandRecord, HandAction
from poker.player import Blind, MyPlayer, Player


def card(text):
    return Card(list(Rank)['23456789TJQKA'.index(text[0])], list(Suit)['shdc'.index(text[1])])


class LoggingTests(unittest.TestCase):
    def test_phh_private_cards_runout_and_deduplication(self):
        bot._logged_hands.clear()
        bot._observed_hands.clear()
        me = MyPlayer(id=1, blind=Blind.SMALL, chips_in_stack=98, chips_bet=2,
                      hole_cards={card('Ah'), card('Kd')})
        other = Player(id=2, blind=Blind.BIG, chips_in_stack=98, chips_bet=2)
        state = GameState(my_player=me, players=[me, other], small_blind=1, big_blind=2)
        with tempfile.TemporaryDirectory() as directory, patch.object(bot, '_HAND_LOG', Path(directory)/'hands.phhs'):
            bot.log_completed_hands(state)
            self.assertFalse(bot._HAND_LOG.exists())
            finished = [Player(id=1, blind=Blind.SMALL, chips_in_stack=96, chips_bet=4),
                        Player(id=2, blind=Blind.BIG, chips_in_stack=104, chips_bet=4)]
            state.previous_hands = [HandRecord(number=1, small_blind=1, big_blind=2, ante=0,
                players=finished, board=list(map(card, ['2s','7h','Jd','Ts','9s'])),
                actions=[HandAction(id=1, street=0, kind=Action.Kind.CALL, chips_bet=2)],
                shown={2: {card('Qh'), card('Qc')}}, won={2:8})]
            bot.log_completed_hands(state)
            bot.log_completed_hands(state)
            records = list(tomllib.loads(bot._HAND_LOG.read_text()).values())
            self.assertEqual(len(records), 1)
            record = records[0]
            self.assertEqual(record['players'], ['2', '1'])
            self.assertEqual(record['starting_stacks'], [100,100])
            self.assertIn('d dh p2 AhKd', record['actions'])
            self.assertIn('p1 sm QcQh', record['actions'])
            self.assertFalse(any(a.startswith('p2 sm') for a in record['actions']))
            self.assertEqual([a for a in record['actions'] if a.startswith('d db')],
                             ['d db 2s7hJd', 'd db Ts', 'd db 9s'])

    def test_competition_entrypoint_does_not_log(self):
        me = MyPlayer(id=1, blind=Blind.SMALL, chips_in_stack=100, hole_cards={card('Ah'),card('Kd')})
        state = GameState(my_player=me, players=[me])
        with patch.object(bot, 'log_completed_hands') as logger, patch.object(bot, '_learn'):
            bot.myAI(state)
            logger.assert_not_called()


if __name__ == '__main__':
    unittest.main()
