import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT.parent/'phh-dataset-main'))
def make_model(size, num_classes):
    # Legacy larger checkpoint fixture: the default trainer has returned to myAI2.
    nn=torch.nn
    return nn.Sequential(nn.Linear(size,512),nn.ReLU(),nn.Dropout(.15),
        nn.Linear(512,256),nn.ReLU(),nn.Dropout(.15),
        nn.Linear(256,128),nn.ReLU(),nn.Dropout(.15),nn.Linear(128,num_classes))
from opponent_features_v2 import INPUT_SIZE,CLASSES,public_features
from poker.action import Action
from poker.game_state import HandAction
from test_myAI2 import state


def load(path):
    with patch.dict(os.environ,POKER_OPPONENT_MODEL=str(path)):
        spec=importlib.util.spec_from_file_location('large_opponent_bot_test', ROOT/'myAI.py')
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class LargerBotTests(unittest.TestCase):
    def test_training_checkpoint_inference_and_action(self):
        torch.manual_seed(3)
        model=make_model(INPUT_SIZE,len(CLASSES))
        self.assertEqual([m.out_features for m in model if isinstance(m,torch.nn.Linear)],[512,256,128,19])
        optimizer=torch.optim.Adam(model.parameters())
        loss=torch.nn.functional.cross_entropy(model(torch.zeros(2,INPUT_SIZE)),torch.tensor([0,3]))
        loss.backward();optimizer.step();model.eval()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'model.pth'
            torch.save(dict(schema='opponent-v2',classes=list(CLASSES),input_features=INPUT_SIZE,
                hidden_sizes=[512,256,128],model_state_dict=model.state_dict(),
                mean=torch.zeros(INPUT_SIZE),std=torch.ones(INPUT_SIZE)),path)
            bot=load(path)
            tensor=torch.randn(2,INPUT_SIZE)
            with torch.inference_mode():
                torch.testing.assert_close(bot._MODEL(tensor),model(tensor))
            s=state(board=('2c','7h','Jd'),bet=10)
            s.history=[HandAction(id=2,street=1,kind=Action.Kind.RAISE,chips_bet=10)]
            with patch.object(bot,'log_completed_hands'):
                action=bot.myAI(s)
            self.assertIsInstance(action,Action)
            self.assertIn(2,bot._MEMORIES[1].ranges)
            players=bot._ordered(s.players)
            stacks,_=bot._starting_stacks(s,players)
            blinds=bot._blinds(players,s.small_blind,s.big_blind)
            board=bot._MEMORIES[1].ordered_board
            actual=bot._public(players,stacks,blinds,0,s.history,1,board,0,2)
            remaining,bets,folded,paid,summaries=bot._replay(players,stacks,blinds,0,s.history,1,2)
            expected=public_features(1,0,stacks,remaining,bets,folded,blinds,sum(paid),
                ''.join(bot.DECK[i] for i in board),summaries,2)
            np.testing.assert_array_equal(actual,expected)

    def test_old_model_rejected(self):
        old=ROOT/'opponent_best_2_w.pth'
        with self.assertRaisesRegex(ValueError,'512/256/128'):
            load(old)

    def test_no_checkpoint_uses_fallback(self):
        bot=load('/nonexistent/myai3-checkpoint.pth')
        self.assertIsNone(bot._MODEL)
        with patch.object(bot,'log_completed_hands'):
            self.assertIsInstance(bot.myAI(state()),Action)


if __name__=='__main__':unittest.main()
