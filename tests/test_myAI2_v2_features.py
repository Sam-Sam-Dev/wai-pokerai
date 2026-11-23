import importlib.util
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import myAI2 as bot
from poker.action import Action
from poker.game_state import GameState, HandAction, HandRecord
from poker.player import Blind, Player
from test_myAI2 import card, state
spec=importlib.util.spec_from_file_location('collector_features',ROOT.parent/'phh-dataset-main'/'opponent_features_v2.py')
collector=importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class V2FeatureTests(unittest.TestCase):
    def test_feature_and_history_parity_with_collector(self):
        hand=dict(variant='NT',players=['alice','bob'],starting_stacks=[100,100],
                  blinds_or_straddles=[1,2],antes=[0,0],actions=[
            'd dh p1 AhKd','d dh p2 QhQc','p2 cc','p1 cc','d db 2s7hJd',
            'p1 cbr 4','p2 cc','d db Ts','p1 cc','p2 cc',
            'd db 9s','p1 cc','p2 cc','p1 sm AhKd','p2 sm QhQc'])
        expected_history={}
        expected=list(collector.hand_samples(hand,expected_history))
        players=[Player(id=1,blind=Blind.BIG),Player(id=2,blind=Blind.SMALL)]
        actions=[];board=[];street=0;actual=[];memory=bot.Memory()
        for line in hand['actions']:
            parts=line.split()
            if parts[:2]==['d','db']:
                board += [bot.CARD_INDEX[c] for c in collector.cards(parts[2])]
                street+=1
                bot._observe_board(memory,[card(bot.DECK[i]) for i in board])
            elif parts[0].startswith('p') and parts[1] in ('cc','cbr','f'):
                target=int(parts[0][1:])-1
                _,bets,_,_,_=bot._replay(players,[100,100],[2,1],0,actions,street,2)
                kind={'cc':Action.Kind.CALL,'cbr':Action.Kind.RAISE,'f':Action.Kind.FOLD}[parts[1]]
                amount=float(parts[2]) if kind is Action.Kind.RAISE else max(bets)
                actions.append(HandAction(id=target+1,street=street,kind=kind,chips_bet=amount))
                actual.append(bot._context(bot._public(players,[100,100],[2,1],0,actions,
                    street,memory.ordered_board,target,2),[]))
        np.testing.assert_array_equal(actual,[r[0] for r in expected])
        remaining,_,folded,paid,_=bot._replay(players,[100,100],[2,1],0,actions,street,2,True)
        for i,p in enumerate(players):
            p.chips_in_stack=remaining[i];p.chips_bet=paid[i]
        record=HandRecord(number=1,small_blind=1,big_blind=2,ante=0,players=players,
            board=[card(bot.DECK[i]) for i in board],actions=actions,
            shown={1:{card('Ah'),card('Kd')},2:{card('Qh'),card('Qc')}},won={})
        s=state();s.previous_hands=[record]
        bot._learn(s,memory,time.perf_counter()+5)
        for pid,name in ((1,'alice'),(2,'bob')):
            np.testing.assert_array_equal(memory.history[pid],expected_history[name])
        bot._learn(s,memory,time.perf_counter()+5)
        self.assertEqual(len(memory.history[1]),1)

    def test_street_order_and_missing_prefix(self):
        m=bot.Memory()
        for texts in [('Qs','Js','Ts'),('Qs','Js','Ts','2h'),('Qs','Js','Ts','2h','3d')]:
            bot._observe_board(m,list(map(card,texts)))
        self.assertEqual(set(m.ordered_board[:3]),{bot.CARD_INDEX[c] for c in ('Qs','Js','Ts')})
        self.assertEqual(m.ordered_board[3:],tuple(bot.CARD_INDEX[c] for c in ('2h','3d')))
        fresh=bot.Memory()
        bot._observe_board(fresh,list(map(card,('Qs','Js','Ts','2h'))))
        self.assertIsNone(fresh.ordered_board)

    def test_predictions_drive_preflop_and_postflop_ranges(self):
        for board in ((),('2c','7h','Jd')):
            s=state(hole=('As','Kd'),board=board,bet=10)
            street=max(0,len(board)-2)
            s.history=[HandAction(id=2,street=street,kind=Action.Kind.RAISE,chips_bet=10)]
            m=bot.Memory();bot._observe_board(m,s.community_cards)
            b=tuple(sorted(bot.CARD_INDEX[bot.card_text(c)] for c in s.community_cards))
            h=tuple(bot.CARD_INDEX[bot.card_text(c)] for c in s.my_player.hole_cards)
            class Predictor:
                def __call__(self,x):
                    self.seen=x
                    logits=torch.full((1,19),-20.)
                    logits[0,3]=20  # Strong pairs.
                    return logits
            model=Predictor()
            with patch.object(bot,'_MODEL',model),patch.object(bot,'_MEAN',torch.zeros(1940)),patch.object(bot,'_STD',torch.ones(1940)):
                bot.opponent_ranges(s,[s.players[1]],m,b,h)
            self.assertEqual(model.seen.shape,(1,1940))
            self.assertIn(2,m.ranges)
            mass=np.zeros(19)
            for pair,weight in m.ranges[2][1]:
                self.assertFalse(set(pair)&set(h+b))
                mass[bot._category(b+pair)]+=weight
            mass/=mass.sum()
            self.assertGreater(mass[3],.8)

    def test_real_engine_with_v2_model(self):
        from poker.internals.engine import Match
        from poker.internals.rules import Rules
        bot._MEMORIES.clear()
        rules=Rules();rules.hands=16
        predictions=[]
        def observed(s):
            result=bot.myAI(s)
            memory=bot._MEMORIES[s.my_player.id]
            predictions.append(bool(memory.ranges))
            return result
        match=Match(ais=[('v2',observed),('caller',lambda s:Action.call()),
                         ('caller2',lambda s:Action.call())],rules=rules,seed=7)
        for i,seat in enumerate(match.seats):seat.id=i+1
        with patch.object(bot,'log_completed_hands'):
            match.play()
        self.assertEqual([seat.errors for seat in match.seats],[0,0,0])
        self.assertTrue(any(predictions))

    def test_live_trained_checkpoint(self):
        self.assertIsNotNone(bot._MODEL)
        self.assertEqual(bot._MODEL[-1].out_features,19)
        self.assertEqual(bot._MEAN.shape,(1940,))
        s=state(board=('2c','7h','Jd'),bet=10)
        s.history=[HandAction(id=2,street=1,kind=Action.Kind.RAISE,chips_bet=10)]
        with patch.object(bot,'log_completed_hands'):
            action=bot.myAI(s)
        self.assertIsInstance(action,Action)
        self.assertIn(2,bot._MEMORIES[1].ranges)


if __name__=='__main__':unittest.main()
