import json
from pathlib import Path
import sys
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from poker_web import Session,Handler,ThreadingHTTPServer,load_bot,ROOT


class Log:
    def __init__(self):self.events=[]
    def write(self,event,**data):self.events.append(dict(event=event,**data))


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bot=load_bot(ROOT/'myAI.py')

    def setUp(self):
        self.bot._MEMORIES.clear()
        self.log=Log()
        self.session=Session(self.bot,self.log)

    def send(self,op,**data):
        return self.session.command(op,dict(version=self.session.version,**data))

    def setup_hand(self):
        self.send('setup',players=[dict(name='Sam',stack=100),dict(name='Alex',stack=100)],hero=1)
        return self.send('hand',button=1,small=1,big=2,ante=0,cards='Ah Kd')

    def test_full_hand_context_and_next_hand(self):
        s=self.setup_hand()
        self.assertEqual(s['hand']['actor'],2)
        s=self.send('action',actor=2,action='check')
        self.assertEqual(s['analysis']['suggestion'] is not None,True)
        self.send('action',actor=1,action='call')
        for cards in ('As 7h 2d','3c','9s'):
            s=self.send('board',cards=cards)
            self.assertEqual(s['phase'],'action')
            self.send('action',actor=2,action='check')
            self.send('action',actor=1,action='check')
        self.assertEqual(self.session.phase(),'showdown')
        data=dict(version=self.session.version,reveals={'2':'Qh Qc'},hero_shown=True)
        preview=self.session.preview(data)
        self.assertEqual(preview['pots'][0]['automatic'],[1])
        s=self.send('showdown',reveals={'2':'Qh Qc'},hero_shown=True)
        self.assertEqual(s['phase'],'new_hand')
        self.assertEqual([p['stack'] for p in s['players']],[102,98])
        self.assertEqual(sum(p['stack'] for p in s['players']),200)
        self.assertEqual(s['defaults']['button'],2)
        if self.bot._MODEL is not None:
            self.assertEqual(len(self.bot._MEMORIES[1].history[2]),1)
        s=self.send('hand',button=2,small=2,big=4,ante=0,cards='4h 4d')
        self.assertEqual(s['hand']['number'],2)
        self.assertEqual(s['hand']['actor'],1)
        self.assertEqual(s['hand']['big'],4)

    def test_stale_command_and_wrong_actor_rejected(self):
        self.setup_hand()
        version=self.session.version
        with self.assertRaises(ValueError):self.send('action',actor=1,action='call')
        self.assertEqual(self.session.version,version)
        with self.assertRaises(ValueError):self.session.command('action',dict(version=version-1,actor=2,action='check'))
        self.assertFalse(self.session.hand.actions)

    def test_duplicate_board_and_out_of_order_transition(self):
        self.setup_hand()
        with self.assertRaises(ValueError):self.send('board',cards='As 7h 2d')
        self.send('action',actor=2,action='check');self.send('action',actor=1,action='call')
        with self.assertRaises(ValueError):self.send('board',cards='Ah 7h 2d')
        self.assertEqual(self.session.hand.street,0)

    def test_invalid_showdown_does_not_change_chips(self):
        self.setup_hand()
        self.send('action',actor=2,action='raise to 10');self.send('action',actor=1,action='call')
        for cards in ('As 7h 2d','3c','9s'):
            self.send('board',cards=cards)
            self.send('action',actor=2,action='check');self.send('action',actor=1,action='check')
        before=[s.stack for s in self.session.hand.seats]
        with self.assertRaises(ValueError):self.send('showdown',reveals={'2':'Ah Qc'},winners=[[1]])
        self.assertEqual([s.stack for s in self.session.hand.seats],before)
        with self.assertRaises(ValueError):self.send('showdown',reveals={},winners=[[99]])
        self.assertEqual([s.stack for s in self.session.hand.seats],before)

    def test_fold_settlement_and_undo(self):
        self.setup_hand()
        self.send('action',actor=2,action='raise to 10')
        self.send('undo')
        self.assertEqual(self.session.hand.pot,3)
        self.send('action',actor=2,action='raise to 10')
        s=self.send('action',actor=1,action='fold')
        self.assertEqual(s['phase'],'showdown')
        s=self.send('showdown')
        self.assertEqual([p['stack'] for p in s['players']],[99,101])

    def test_analysis_is_cached_between_refreshes(self):
        self.setup_hand()
        with patch.object(self.bot,'myAI',wraps=self.bot.myAI) as spy:
            self.send('action',actor=2,action='check')
            self.session.state();self.session.state()
            self.assertEqual(spy.call_count,1)

    def test_http_assets_api_and_origin_checks(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        server.session=self.session
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{server.server_port}'
        try:
            for path in ('/','/app.js','/style.css'):
                with urlopen(base+path) as response:self.assertEqual(response.status,200)
            with urlopen(base+'/api/state') as response:self.assertEqual(json.load(response)['phase'],'setup')
            req=Request(base+'/api/setup',method='POST',headers={'Content-Type':'application/json','Origin':'https://unrelated.example'},data=b'{}')
            with self.assertRaises(HTTPError) as raised:urlopen(req)
            self.assertEqual(raised.exception.code,403)
        finally:server.shutdown();server.server_close();thread.join()


if __name__=='__main__':unittest.main()
