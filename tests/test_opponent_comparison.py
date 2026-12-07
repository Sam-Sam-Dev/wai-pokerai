"""Parity, player identity and policy checks for the new versioned bots."""
from pathlib import Path
import random
import sys
import time
import unittest
from unittest.mock import patch

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from opponent_comparison import OpponentBot, current_rank, simple_action
from opponent_comparison_engine import CARD_INDEX, DECK, Memory, _observe_board
from poker.action import Action
from poker.card import Card, Rank, Suit
from poker.game_state import GameState, HandAction, HandRecord
from poker.player import Blind, MyPlayer, Player


def card(text):
    return Card(list(Rank)['23456789TJQKA'.index(text[0])],list(Suit)['shdc'.index(text[1])])


def state(hole=('As','Ks'),board=('Qs','Js','Ts','2h','3d'),bet=10):
    hero = MyPlayer(id=1,blind=Blind.SMALL,chips_in_stack=100,hole_cards=set(map(card,hole)))
    rival = Player(id=2,blind=Blind.BIG,chips_in_stack=100,chips_bet=bet)
    return GameState(my_player=hero,players=[hero,rival],chips_in_pot=30+bet,
        community_cards=set(map(card,board)),small_blind=1,big_blind=2)


class ComparisonTests(unittest.TestCase):
    def test_simple_has_only_comparison_rule(self):
        s = state()
        self.assertEqual(simple_action(s,{2:.51,3:.5}),Action.call())
        self.assertEqual(simple_action(s,{2:.9,3:.49}),Action.fold())
        s.players[1].chips_bet = 0
        self.assertEqual(simple_action(s,{2:0.}),Action.check())

    def test_current_rank_handles_kickers_and_preflop_pairs(self):
        pair = lambda *cs:tuple(CARD_INDEX[c] for c in cs)
        board = pair('2c','3d','5h','7s','9c')
        self.assertGreater(current_rank(pair('Ah','Ad'),board),current_rank(pair('Kh','Kd'),board))
        self.assertGreater(current_rank(pair('2h','2d'),()),current_rank(pair('Ah','Kd'),()))

    def test_live_features_and_shown_context_match_collection(self):
        hand = dict(variant='NT',players=['alice','bob'],starting_stacks=[100,100],
            blinds_or_straddles=[1,2],antes=[0,0],actions=[
                'd dh p1 AhKd','d dh p2 QhQc','p2 cc','p1 cc','d db 2s7hJd',
                'p1 cbr 4','p2 cc','d db Ts','p1 cc','p2 cc','d db 9s',
                'p1 cc','p2 cc','p1 sm AhKd','p2 sm QhQc'])
        for version in ('v2_1','v3'):
            bot = OpponentBot(version,False)
            expected_history = {}
            expected = list(bot.features.hand_samples(hand,expected_history))
            players = [Player(id=1,blind=Blind.BIG),Player(id=2,blind=Blind.SMALL)]
            actions,board,actual,street = [],[],[],0
            bets = [2,1]
            for line in hand['actions']:
                parts = line.split()
                if parts[:2] == ['d','db']:
                    board += [CARD_INDEX[c] for c in bot.features.cards(parts[2])]
                    street += 1
                    bets = [0,0]
                elif parts[0].startswith('p') and parts[1] in ('cc','cbr','f'):
                    target = int(parts[0][1:])-1
                    amount = float(parts[2]) if parts[1] == 'cbr' else max(bets)
                    kind = {'cc':Action.Kind.CALL,'cbr':Action.Kind.RAISE,'f':Action.Kind.FOLD}[parts[1]]
                    actions.append(HandAction(id=target+1,street=street,kind=kind,chips_bet=amount))
                    bets[target] = amount
                    public = bot.public(players,[100,100],[2,1],0,actions,street,board,target,2)
                    actual.append(bot.features.with_context(public,[]))
            np.testing.assert_array_equal(actual,[row[0] for row in expected])
            # Total public contribution=2 preflop+4 flop for both players.
            for p in players:
                p.chips_in_stack,p.chips_bet = 94,6
            record = HandRecord(number=1,small_blind=1,big_blind=2,ante=0,players=players,
                board=[card(DECK[i]) for i in board],actions=actions,
                shown={1:{card('Ah'),card('Kd')},2:{card('Qh'),card('Qc')}},won={})
            s,memory = state(),Memory()
            s.previous_hands = [record]
            bot.learn(s,memory,time.perf_counter()+5)
            for pid,name in ((1,'alice'),(2,'bob')):
                np.testing.assert_array_equal(memory.history[pid],expected_history[name])
            bot.learn(s,memory,time.perf_counter()+5)
            self.assertEqual(len(memory.history[1]),1)
            self.assertNotIn(777,memory.history)

    def test_predictions_and_context_follow_ids_after_seat_rotation(self):
        for version in ('v2_1','v3'):
            bot = OpponentBot(version,False)
            class Predictor:
                def __call__(self,x):
                    self.seen=x
                    return torch.zeros((1,len(bot.features.CLASSES)))
            model = Predictor()
            bot.model,bot.mean,bot.std = model,torch.zeros(bot.features.INPUT_SIZE),torch.ones(bot.features.INPUT_SIZE)
            s = state(board=('2c','7h','Jd'))
            s.players = s.players[::-1]
            s.history = [HandAction(id=2,street=1,kind=Action.Kind.RAISE,chips_bet=10)]
            memory = Memory()
            record = [0.]*(bot.features.CONTEXT_SIZE-1)
            record[-1] = 1.
            memory.history = {2:[record],999:[[9.]*(bot.features.CONTEXT_SIZE-1)]}
            _observe_board(memory,s.community_cards)
            board = tuple(sorted(CARD_INDEX[c] for c in ('2c','7h','Jd')))
            hole = tuple(CARD_INDEX[c] for c in ('As','Ks'))
            ranges = bot.ranges(s,memory,board,hole)
            self.assertEqual(model.seen.shape,(1,bot.features.INPUT_SIZE))
            start = bot.features.BASE_SIZE
            np.testing.assert_array_equal(model.seen[0,start:start+bot.features.CONTEXT_SIZE],[1.]+record)
            self.assertTrue(all(not set(pair).intersection((*board,*hole)) for _,hands,_ in ranges for pair in hands))
            self.assertEqual(memory.last_decision['opponents'][2]['previous_hands'],1)

    def test_simple_same_pair_category_uses_actual_strength(self):
        bot = OpponentBot('v2_1',False)
        hole = tuple(CARD_INDEX[c] for c in ('Kh','Kd'))
        board = tuple(CARD_INDEX[c] for c in ('2c','3d','5h','7s','9c'))
        aces = tuple(CARD_INDEX[c] for c in ('Ah','Ad'))
        self.assertEqual(bot.made_hand_probabilities([(1,[aces],[1.])],hole,board),{1:0.})

    def test_fold_short_all_in_and_uncalled_refund_parity(self):
        hand = dict(variant='NT',players=['a','b','c'],starting_stacks=[100,18,40],
            blinds_or_straddles=[1,2,0],antes=[0,0,0],actions=[
                'd dh p1 AhKd','d dh p2 QhQc','d dh p3 9h9c',
                'p3 cbr 30','p1 f','p2 cc','d db 2s7hJd','d db Ts','d db 9s',
                'p2 sm QhQc','p3 sm 9h9c'])
        players = [Player(id=1,blind=Blind.SMALL),Player(id=2,blind=Blind.BIG),Player(id=3)]
        actions = [HandAction(id=3,street=0,kind=Action.Kind.RAISE,chips_bet=30),
                   HandAction(id=1,street=0,kind=Action.Kind.FOLD,chips_bet=1),
                   HandAction(id=2,street=0,kind=Action.Kind.CALL,chips_bet=18,all_in=True)]
        for version in ('v2_1','v3'):
            bot,history = OpponentBot(version,False),{}
            expected = list(bot.features.hand_samples(hand,history))
            for count,target,row in ((1,2,expected[0]),(3,1,expected[1])):
                public = bot.public(players,[100,18,40],[1,2,0],0,actions[:count],0,(),target,2)
                np.testing.assert_array_equal(bot.features.with_context(public,[]),row[0])
            board = tuple(CARD_INDEX[c] for c in ('2s','7h','Jd','Ts','9s'))
            public = bot.public(players,[100,18,40],[1,2,0],0,actions,3,board,1,2,finish=True)
            np.testing.assert_array_equal(public,history['b'][0][:bot.features.BASE_SIZE])

    def test_mc_tied_royal_board_and_short_call(self):
        bot = OpponentBot('v3',True)
        s = state(hole=('2h','3d'),board=('As','Ks','Qs','Js','Ts'),bet=10)
        s.my_player.chips_in_stack=5
        hole = tuple(CARD_INDEX[c] for c in ('2h','3d'))
        board = tuple(CARD_INDEX[c] for c in ('As','Ks','Qs','Js','Ts'))
        rival = tuple(CARD_INDEX[c] for c in ('4h','5d'))
        # Heads-up ordering starts at the big blind, hence rival seat zero.
        estimates,count = bot.simulate(s,[(0,[rival],[1.])],hole,board,time.perf_counter()+2)
        self.assertEqual(count,320)
        self.assertEqual(len(estimates),1)
        self.assertEqual(estimates[0]['cost'],5)
        self.assertEqual(estimates[0]['stderr'],0.)


if __name__ == '__main__':
    unittest.main()
