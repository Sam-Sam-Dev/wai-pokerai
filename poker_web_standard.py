"""Local browser wrapper for poker_terminal.py; myAI.py is imported, never edited.

Run: python poker_web_standard.py [--lan] [--port 8766] [--model /path/to/opponent_best.pth]
Open http://127.0.0.1:8766 . One game session shared by connected browsers.
"""
from __future__ import annotations
import argparse
import copy
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import math
import os
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit

from poker_terminal import Hand, Seat, Logger, card_text, parse_cards
from poker.action import Action
from poker.game_state import HandRecord
from poker.player import Player
from poker_terminal import Blind

ROOT = Path(__file__).resolve().parent


def load_bot(path, model=None):
    if model:
        if not Path(model).is_file():
            raise ValueError(f'Model not found: {model}')
        os.environ['POKER_OPPONENT_MODEL'] = str(Path(model).resolve())
    spec = importlib.util.spec_from_file_location('browser_advisor_bot', path)
    if spec is None or spec.loader is None:
        raise ValueError('Cannot load bot')
    bot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bot)
    if any(not hasattr(bot, n) for n in ('myAI', 'opponent_ranges', '_MEMORIES', '_learn')):
        raise ValueError('Use the opponent-prediction version of myAI.py')
    return bot


def whole(value, label, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f'{label} must be a whole number >= {minimum}.')
    return value


class StandardHand(Hand):
    def __init__(self, seats, hero_id, button_id, small, big, ante, hole, number):
        super().__init__(seats, hero_id, button_id, small, big, ante, hole, number)
        big_blind = next(i for i, seat in enumerate(self.seats) if seat.blind == Blind.BIG)
        self.cursor = (big_blind + 1) % len(self.seats)

    @property
    def minimum_raise_increment(self):
        return 1


class Session:
    def __init__(self, bot, logger):
        self.bot, self.logger = bot, logger
        self.seats, self.hero_id, self.hand = [], None, None
        self.version, self.number = 0, 0
        self.completed = False
        self.analysis = None
        self.analysis_version = -1
        self.defaults = dict(small=1, big=2, ante=0, button=None)
        self.last_result = None
        self.lock = threading.RLock()

    def change(self):
        self.version += 1
        self.analysis = None
        self.analysis_version = -1

    def phase(self):
        if not self.seats:
            return 'setup'
        active = [s for s in self.seats if s.stack]
        if self.completed or self.hand is None:
            if len(active) < 2 or not any(s.id == self.hero_id for s in active):
                return 'session_over'
            return 'new_hand'
        if self.hand.next_actor():
            return 'action'
        return 'showdown' if len(self.hand.live()) == 1 or self.hand.street == 3 else 'board'

    def command(self, operation, data):
        if data.get('version') != self.version:
            raise ValueError('The table changed. Refresh and try again.')
        if operation == 'setup':
            rows = data.get('players')
            if not isinstance(rows, list) or not 2 <= len(rows) <= 8:
                raise ValueError('Enter 2–8 players in clockwise seat order.')
            seats, names = [], set()
            for i, row in enumerate(rows):
                name = str(row.get('name', '')).strip()
                if not name or len(name) > 40 or name.casefold() in names:
                    raise ValueError('Player names must be unique and 1–40 characters.')
                names.add(name.casefold())
                seats.append(Seat(i+1, name, whole(row.get('stack'), 'Starting stack', 1)))
            hero = whole(data.get('hero'), 'Your seat', 1)
            if hero > len(seats):
                raise ValueError('Choose your seat.')
            self.seats, self.hero_id, self.hand = seats, hero, None
            self.number, self.completed, self.last_result = 0, False, None
            self.defaults = dict(small=1, big=2, ante=0, button=seats[0].id)
            self.bot._MEMORIES.clear()
            self.logger.write('players', players=[vars(s) for s in seats], hero=hero)
        elif operation == 'hand':
            if self.phase() != 'new_hand':
                raise ValueError('Finish the current hand before starting another.')
            active = [s for s in self.seats if s.stack]
            button = whole(data.get('button'), 'Button', 1)
            if button not in [s.id for s in active]:
                raise ValueError('Choose an active button player.')
            small = whole(data.get('small'), 'Small blind', 1)
            big = whole(data.get('big'), 'Big blind', small)
            ante = whole(data.get('ante'), 'Per-player ante')
            hole = parse_cards(str(data.get('cards', '')), 2)
            hand = StandardHand(active, self.hero_id, button, small, big, ante, hole, self.number+1)
            self.hand, self.number, self.completed = hand, self.number+1, False
            self.defaults = dict(small=small, big=big, ante=ante, button=button)
            self.logger.write('hand_start', hand=self.number, button=button, small=small, big=big,
                              ante=ante, hole=list(map(card_text, hole)), stacks={s.name:s.stack for s in active})
        elif operation == 'action':
            if self.phase() != 'action':
                raise ValueError('There is no action pending.')
            actor = self.hand.next_actor()
            if data.get('actor') != actor.id:
                raise ValueError('That player is not next to act.')
            name, recorded = self.hand.apply(str(data.get('action', '')))
            self.logger.write('action', hand=self.number, player=name, entered=data['action'], recorded=recorded)
        elif operation == 'undo':
            if self.hand is None or self.completed:
                raise ValueError('No current action to undo.')
            self.hand.undo()
            self.logger.write('undo', hand=self.number)
        elif operation == 'board':
            if self.phase() != 'board':
                raise ValueError('Finish betting before entering community cards.')
            hand = self.hand
            cards = parse_cards(str(data.get('cards', '')), 3 if hand.street == 0 else 1, (*hand.hole, *hand.board))
            hand.advance(cards)
            self.logger.write('board', hand=self.number, cards=list(map(card_text, cards)))
        elif operation == 'showdown':
            return self.finish(data)
        else:
            raise ValueError('Unknown operation.')
        self.change()
        return self.state()

    def showdown_data(self, data):
        if self.phase() != 'showdown':
            raise ValueError('Showdown is not ready.')
        hand = copy.deepcopy(self.hand)
        hand.refund()
        shown, known = {}, {hand.hero_id:set(hand.hole)}
        used = set((*hand.hole, *hand.board))
        entered = data.get('reveals', {})
        if not isinstance(entered, dict):
            raise ValueError('Invalid reveals.')
        if len(hand.live()) > 1:
            for seat in hand.live():
                if seat.id == hand.hero_id:
                    if data.get('hero_shown', True):
                        shown[seat.id] = set(hand.hole)
                    continue
                text = str(entered.get(str(seat.id), '')).strip()
                if text and text != '?':
                    values = set(parse_cards(text, 2, used))
                    shown[seat.id] = known[seat.id] = values
                    used.update(values)
        pots = []
        for amount, eligible in hand.pots():
            automatic = None
            if len(eligible) == 1:
                automatic = [eligible[0].id]
            elif len(hand.board) == 5 and all(s.id in known for s in eligible):
                board = [self.bot.TREYS[self.bot.CARD_INDEX[card_text(c)]] for c in hand.board]
                scores = {s.id:self.bot.EVALUATOR.evaluate(board, [self.bot.TREYS[self.bot.CARD_INDEX[card_text(c)]] for c in known[s.id]]) for s in eligible}
                best = min(scores.values())
                automatic = [i for i, score in scores.items() if score == best]
            pots.append(dict(amount=amount, eligible=[dict(id=s.id,name=s.name) for s in eligible], automatic=automatic))
        return hand, shown, pots

    def preview(self, data):
        if data.get('version') != self.version:
            raise ValueError('The table changed. Refresh and try again.')
        _, _, pots = self.showdown_data(data)
        return dict(pots=pots, version=self.version)

    def finish(self, data):
        hand, shown, pots = self.showdown_data(data)
        entered = data.get('winners', [])
        winners = []
        for i, pot in enumerate(pots):
            selected = pot['automatic']
            if selected is None:
                selected = entered[i] if i < len(entered) else []
            if not isinstance(selected, list) or any(type(n) is not int for n in selected):
                raise ValueError('Select eligible winners for every pot.')
            winners.append(selected)
        won = hand.settle(winners)
        record = HandRecord(number=hand.number, small_blind=hand.small, big_blind=hand.big, ante=hand.ante,
            players=[Player(id=s.id, blind=s.blind, has_folded=s.folded, chips_in_stack=s.stack, chips_bet=s.total) for s in hand.seats],
            board=list(hand.board), actions=list(hand.actions), shown=shown, won=won)
        memory = self.bot._MEMORIES.setdefault(hand.hero_id, self.bot.Memory())
        self.bot._learn(type('Records', (), {'previous_hands':[record]})(), memory, time.perf_counter()+60)
        memory.latest_hand = hand.number
        for seat in hand.seats:
            next(s for s in self.seats if s.id == seat.id).stack = seat.stack
        self.hand, self.completed = hand, True
        self.last_result = [dict(name=s.name, won=won.get(s.id,0), stack=s.stack) for s in hand.seats]
        button_id = hand.seats[hand.button].id
        index = next(i for i,s in enumerate(self.seats) if s.id == button_id)
        self.defaults['button'] = next(self.seats[(index+i)%len(self.seats)].id for i in range(1,len(self.seats)+1) if self.seats[(index+i)%len(self.seats)].stack)
        self.logger.write('hand_end', hand=self.number,
            shown={str(i):sorted(map(card_text,cards)) for i,cards in shown.items()}, won=won,
            stacks={s.name:s.stack for s in hand.seats})
        self.change()
        return self.state()

    def analyze(self):
        hand, bot = self.hand, self.bot
        if self.analysis_version == self.version:
            return self.analysis
        state = hand.state()
        action = bot.myAI(state)
        memory = bot._MEMORIES[hand.hero_id]
        raw_action = repr(action)
        hero = next(s for s in hand.seats if s.id == hand.hero_id)
        to_call = min(hero.stack, max(0, hand.current_bet-hero.bet))
        corrected = action.kind is Action.Kind.RAISE and not hand.can_raise(hero)
        if corrected:
            action = Action.call() if to_call else Action.check()
        opponents = [p for p in state.players if p.id != hand.hero_id and not p.has_folded]
        board = tuple(sorted(bot.CARD_INDEX[card_text(c)] for c in hand.board))
        hole = tuple(sorted(bot.CARD_INDEX[card_text(c)] for c in hand.hole))
        ranges = bot.opponent_ranges(state, opponents, memory, board, hole)
        players = bot._ordered(state.players)
        seats = {p.id:i for i,p in enumerate(players)}
        starts, _ = bot._starting_stacks(state, players)
        blinds = bot._blinds(players, hand.small, hand.big)
        reports = []
        for opponent, (holdings, cumulative) in zip(opponents, ranges):
            weights = [v-(cumulative[i-1] if i else 0) for i,v in enumerate(cumulative)]
            effective, raw = None, None
            last = next((i for i in range(len(state.history)-1,-1,-1) if state.history[i].id == opponent.id), None)
            fresh = bool(board and bot._MODEL is not None and last is not None and state.history[last].street == hand.street)
            if board:
                effective = [0.]*10
                for pair, weight in zip(holdings,weights):
                    effective[bot._category((*board,*pair))] += weight/cumulative[-1]
                if fresh:
                    public = bot._public(players,starts,blinds,hand.ante,state.history[:last+1],hand.street,board,seats[opponent.id],hand.big)
                    features = bot._context(public,memory.history.get(opponent.id,[]))
                    with bot.torch.inference_mode():
                        tensor = bot.torch.tensor(features,dtype=bot.torch.float32)
                        raw = bot._MODEL(((tensor-bot._MEAN)/bot._STD).unsqueeze(0)).softmax(-1)[0].tolist()
            paired = sum(w for pair,w in zip(holdings,weights) if pair[0]//4 == pair[1]//4)/cumulative[-1]
            reports.append(dict(id=opponent.id,name=next(s.name for s in hand.seats if s.id == opponent.id),
                context=len(memory.history.get(opponent.id,[])),effective=effective,raw=raw,fresh=fresh,pocket_pair=paired))
        stats = memory.last_decision
        command = f'raise to {hand.current_bet+action.amount}' if action.kind is Action.Kind.RAISE else action.kind.value
        self.analysis = dict(suggestion=command, raw_action=raw_action, corrected=corrected,
            raise_by=action.amount, to_call=to_call, simulations=stats.get('simulations',0),
            candidates=stats.get('actions',[]), opponents=reports, classes=list(bot.CLASSES))
        self.analysis_version = self.version
        return self.analysis

    def state(self):
        phase = self.phase()
        result = dict(version=self.version,phase=phase,hero=self.hero_id,number=self.number,
            model=self.bot.MODEL_STATUS,model_loaded=self.bot._MODEL is not None,
            players=[dict(id=s.id,name=s.name,stack=s.stack) for s in self.seats],
            defaults=self.defaults,last_result=self.last_result,hand=None,analysis=None)
        if self.hand:
            hand = self.hand
            actor = hand.next_actor() if not self.completed else None
            result['hand'] = dict(number=hand.number,street=hand.street,pot=hand.pot,small=hand.small,big=hand.big,ante=hand.ante,
                board=list(map(card_text,hand.board)),hole=list(map(card_text,hand.hole)),
                button=hand.seats[hand.button].id,current_bet=hand.current_bet,min_raise=hand.minimum_raise_increment,
                actor=actor.id if actor else None,can_raise=hand.can_raise(actor) if actor else False,
                to_call=min(actor.stack,max(0,hand.current_bet-actor.bet)) if actor else 0,
                can_undo=bool(hand.undo_stack) and not self.completed,
                players=[dict(id=s.id,name=s.name,stack=s.stack,bet=s.bet,total=s.total,folded=s.folded,
                    blind=s.blind.value if s.blind else None) for s in hand.seats],
                actions=[dict(player=next(s.name for s in hand.seats if s.id==a.id),street=a.street,
                    kind=a.kind.value,total=a.chips_bet,all_in=a.all_in) for a in hand.actions])
            if phase == 'action' and actor.id == self.hero_id:
                result['analysis'] = self.analyze()
        return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def respond(self, status, body, content_type='application/json; charset=utf-8'):
        payload = json.dumps(body,allow_nan=False).encode() if content_type.startswith('application/json') else body
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def allowed_request(self):
        allowed = {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
        if self.server.server_address[0] == '0.0.0.0':
            local_ip, port = self.connection.getsockname()
            allowed.add(f'{local_ip}:{port}')
        host = self.headers.get('Host')
        origin = self.headers.get('Origin')
        return host in allowed and (origin is None or origin == f'http://{host}')

    def do_GET(self):
        if not self.allowed_request():
            return self.respond(403,dict(error='Open the app using the host IP address and port.'))
        path = urlsplit(self.path).path
        if path == '/api/state':
            try:
                with self.server.session.lock:
                    return self.respond(200,self.server.session.state())
            except Exception as error:
                return self.respond(500,dict(error=f'Analysis failed: {error}'))
        files = {'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
        if path not in files:
            return self.respond(404,dict(error='Not found.'))
        name, content_type = files[path]
        self.respond(200,(ROOT/'poker_web_standard_assets'/name).read_bytes(),content_type)

    def do_POST(self):
        if not self.allowed_request():
            return self.respond(403,dict(error='Open the app using the host IP address and port.'))
        try:
            if self.headers.get('Content-Type','').split(';')[0] != 'application/json':
                raise ValueError('Use application/json.')
            length = int(self.headers.get('Content-Length','0'))
            if not 0 < length <= 65536:
                raise ValueError('Invalid request size.')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data,dict):
                raise ValueError('Expected a JSON object.')
            operation = urlsplit(self.path).path.removeprefix('/api/')
            with self.server.session.lock:
                result = self.server.session.preview(data) if operation == 'preview' else self.server.session.command(operation,data)
            self.respond(200,result)
        except (ValueError,KeyError,TypeError) as error:
            self.respond(400,dict(error=str(error)))
        except Exception as error:
            self.respond(500,dict(error=str(error)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8766)
    parser.add_argument('--lan',action='store_true',help='Allow devices on the local network to connect')
    parser.add_argument('--model',type=Path)
    parser.add_argument('--bot',type=Path,default=ROOT/'myAI.py')
    parser.add_argument('--log',type=Path,default=ROOT/'hand_logs'/f'web_standard_{datetime.now():%Y%m%d_%H%M%S}.jsonl')
    args=parser.parse_args()
    bot=load_bot(args.bot,args.model)
    logger=Logger(args.log)
    server=ThreadingHTTPServer(('0.0.0.0' if args.lan else '127.0.0.1',args.port),Handler)
    server.session=Session(bot,logger)
    print(f'Poker companion: http://127.0.0.1:{server.server_port}',flush=True)
    if args.lan:
        print(f'On your phone, open http://<host LAN IP>:{server.server_port}',flush=True)
    print(bot.MODEL_STATUS,flush=True)
    print(f'Log: {args.log}\nPress Ctrl+C to stop. Session state stays in memory until stopped.',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        logger.close()


if __name__ == '__main__':
    main()
