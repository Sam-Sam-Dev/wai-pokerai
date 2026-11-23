from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from poker_terminal import Hand, Seat, parse_cards
from poker.action import Action


class TerminalTests(unittest.TestCase):
    def hand(self, stacks=(100,100,100)):
        hand = Hand([Seat(i+1,n,s) for i,(n,s) in enumerate(zip(('Sam','Alex','Jamie'),stacks))],
                    1,1,1,2,0,parse_cards('AhKd',2),1)
        # Accounting scenarios below explicitly begin with Sam.
        hand.cursor = 0
        return hand

    def test_cards_and_duplicate_detection(self):
        self.assertEqual(parse_cards('10S, ah',2),parse_cards('TsAh',2))
        with self.assertRaises(ValueError): parse_cards('Ah Ah',2)
        with self.assertRaises(ValueError): parse_cards('Ah',1,parse_cards('AhKd',2))

    def test_turns_posts_and_raise_to(self):
        h=self.hand()
        self.assertEqual(h.pot,3)
        self.assertEqual(h.next_actor().name,'Sam')
        h.apply('raise to 8')
        self.assertEqual(h.seats[0].stack,92)
        self.assertEqual(h.min_raise,6)
        h.apply('call'); h.apply('call')
        self.assertIsNone(h.next_actor())
        self.assertEqual(h.pot,24)
        h.advance(parse_cards('2s7hJd',3))
        self.assertEqual(h.next_actor().name,'Alex')
        self.assertEqual(h.min_raise,2)

    def test_invalid_action_does_not_mutate(self):
        h=self.hand()
        with self.assertRaises(ValueError): h.apply('check')
        self.assertEqual(h.pot,3)
        self.assertFalse(h.actions)
        with self.assertRaises(ValueError): h.apply('raise to 3')
        self.assertEqual(h.pot,3)

    def test_raise_by_and_undo(self):
        h=self.hand()
        h.apply('raise by 4')
        self.assertEqual(h.seats[0].bet,6)
        h.undo()
        self.assertEqual(h.pot,3)
        self.assertEqual(h.next_actor().id,1)
        self.assertFalse(h.actions)

    def test_unmatched_refund_when_everyone_folds(self):
        h=self.hand(); h.apply('raise to 20'); h.apply('fold'); h.apply('fold')
        h.refund()
        self.assertEqual(h.pot,5)
        won=h.settle([[1]])
        self.assertEqual(won,{1:5})
        self.assertEqual([s.stack for s in h.seats],[103,99,98])

    def test_side_pots_short_calls_and_conservation(self):
        h=self.hand((10,30,100))
        h.apply('allin');h.apply('allin');h.apply('call')
        self.assertIsNone(h.next_actor())
        self.assertEqual([a for a,_ in h.pots()],[30,40])
        self.assertEqual([[s.id for s in eligible] for _,eligible in h.pots()],[[1,2,3],[2,3]])
        h.settle([[1],[3]])
        self.assertEqual(sum(s.stack for s in h.seats),140)
        self.assertEqual([s.stack for s in h.seats],[30,0,110])

    def test_short_raise_does_not_reopen(self):
        h=self.hand((100,100,9))
        h.apply('raise to 8');h.apply('call');h.apply('allin')
        self.assertEqual(h.next_actor().id,1)
        self.assertFalse(h.can_raise(h.next_actor()))
        with self.assertRaises(ValueError):h.apply('raise to 20')
        h.apply('call');h.apply('call')
        self.assertIsNone(h.next_actor())

    def test_headsup_player_after_button_acts_first(self):
        h=Hand([Seat(1,'Sam',100),Seat(2,'Alex',100)],1,1,1,2,0,parse_cards('AhKd',2),1)
        self.assertEqual(h.next_actor().id,2)
        h.apply('check');h.apply('call')
        h.advance(parse_cards('2s7hJd',3))
        self.assertEqual(h.next_actor().id,2)

    def test_first_player_after_button_and_wraparound(self):
        seats=[Seat(i+1,name,100) for i,name in enumerate(('Sam','Deep','Reya','Osk'))]
        for button, first in ((1,'Deep'), (2,'Reya'), (3,'Osk'), (4,'Sam')):
            h=Hand(seats,1,button,1,2,0,parse_cards('AhKd',2),1)
            self.assertEqual(h.next_actor().name,first)

    def test_ante_and_state_never_expose_opponent_cards(self):
        h=Hand([Seat(1,'Sam',100),Seat(2,'Alex',100)],1,1,1,2,1,parse_cards('AhKd',2),1)
        self.assertEqual(h.pot,5)
        s=h.state()
        self.assertEqual(s.ante,1)
        self.assertFalse(hasattr(s.players[1],'hole_cards'))
        self.assertEqual(s.my_player.hole_cards,set(parse_cards('AhKd',2)))

    def test_cumulative_short_raises_can_reopen_betting(self):
        h=Hand([Seat(1,'A',100),Seat(2,'B',17),Seat(3,'C',24),Seat(4,'D',100)],
               1,4,1,2,0,parse_cards('AhKd',2),1)
        h.cursor = 2  # Arrange this accounting scenario to start with C.
        h.apply('call');h.apply('call');h.apply('call');h.apply('check')
        h.advance(parse_cards('2s7hJd',3))
        h.apply('bet 10');h.apply('allin');h.apply('allin');h.apply('call')
        self.assertEqual(h.next_actor().id,1)
        self.assertEqual(h.current_bet,22)
        self.assertTrue(h.can_raise(h.next_actor()))
        h.apply('raise to 32')

    def test_settlement_rejects_ineligible_winner_before_paying(self):
        h=self.hand((10,30,100))
        h.apply('allin');h.apply('allin');h.apply('call')
        before=[s.stack for s in h.seats]
        with self.assertRaises(ValueError):h.settle([[1],[1]])
        self.assertEqual([s.stack for s in h.seats],before)


if __name__=='__main__':unittest.main()
