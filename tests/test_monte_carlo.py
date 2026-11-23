from pathlib import Path
import random
import sys
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import monte_carlo as bot
from poker.action import Action
from poker.card import Card, Rank, Suit
from poker.game_state import GameState
from poker.player import Blind, MyPlayer, Player
from poker.internals.engine import Match
from poker.internals.rules import Rules


def card(text):
    return Card(list(Rank)['23456789TJQKA'.index(text[0])],list(Suit)['shdc'.index(text[1])])


def state(hole=('2h','3d'), board=('As','Ks','Qs','Js','Ts'), bet=0, stack=100, others=1):
    me=MyPlayer(id=1,blind=Blind.SMALL,chips_in_stack=stack,chips_bet=0,hole_cards=set(map(card,hole)))
    return GameState(my_player=me,players=[me]+[Player(id=i+2,blind=Blind.BIG if i==0 else None,
        chips_in_stack=100,chips_bet=bet) for i in range(others)],
        community_cards=set(map(card,board)),chips_in_pot=30+bet*others,small_blind=1,big_blind=2)


class MonteCarloTests(unittest.TestCase):
    def test_uniform_deal_and_no_collisions(self):
        # Small deck allows a meaningful distribution check of all possible pairs.
        rng=random.Random(42);counts={}
        for _ in range(12000):
            hands,runout=bot._draw(rng,tuple(range(6)),2,2)
            flattened=[c for h in hands for c in h]+runout
            self.assertEqual(set(flattened),set(range(6)))
            pair=tuple(sorted(hands[0]));counts[pair]=counts.get(pair,0)+1
        self.assertEqual(len(counts),15)
        self.assertTrue(all(650 < n < 950 for n in counts.values()))

    def test_royal_board_ties_multiway(self):
        s=state(others=2)
        estimates,count=bot.estimate_actions(s,time.perf_counter()+2)
        self.assertEqual(count,320)
        self.assertAlmostEqual(estimates[0]['equity'],1/3)
        self.assertEqual(bot.myAI(s),Action.check())

    def test_nuts_raises_legally(self):
        s=state(hole=('As','Ks'),board=('Qs','Js','Ts','2h','3d'),bet=10,stack=60)
        action=bot.myAI(s)
        self.assertIs(action.kind,Action.Kind.RAISE)
        self.assertIs(type(action.amount),int)
        self.assertGreaterEqual(action.amount,s.min_raise)
        self.assertLessEqual(action.amount,50)

    def test_short_all_in_and_side_pots(self):
        s=state(hole=('As','Ks'),board=('Qs','Js','Ts','2h','3d'),bet=100,stack=5,others=2)
        self.assertEqual(bot.myAI(s),Action.call())
        self.assertEqual(bot._pots([40,10],[False,False],0),[(20,(0,1)),(30,(0,))])
        s=state();s.players[1].chips_in_stack=0
        self.assertIsNot(bot.myAI(s).kind,Action.Kind.RAISE)

    def test_expired_budget_fallback(self):
        with patch.object(bot,'DECISION_SECONDS',0):
            self.assertEqual(bot.myAI(state(bet=10)),Action.fold())
            self.assertEqual(bot.myAI(state()),Action.check())

    def test_real_engine_preflop_and_postflop(self):
        rules=Rules();rules.hands=15
        streets=set();match=None
        def observed(s):
            streets.add(len(s.community_cards))
            players=bot._ordered(s.players)
            stacks,_=bot._starting_stacks(s,players)
            for p,stack in zip(players,stacks):
                seat=next(x for x in match.seats if x.id==p.id)
                self.assertEqual(stack,seat.stack+seat.total_bet)
            return bot.myAI(s)
        match=Match(ais=[('mc',observed),('caller',lambda s:Action.call()),
                         ('caller2',lambda s:Action.call())],rules=rules,seed=7)
        for i,seat in enumerate(match.seats):seat.id=i+1
        match.play()
        self.assertEqual([s.errors for s in match.seats],[0,0,0])
        self.assertIn(0,streets)
        self.assertTrue(streets & {3,4,5})


if __name__=='__main__':unittest.main()
