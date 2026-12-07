"""Manual in-person no-limit Hold'em logger and myAI advisor. No game engine runs.

Run: python poker_terminal.py [--model opponent_best.pth] [--log session.jsonl]
See TERMINAL_GUIDE.md. Enter whole chips, or cents when playing for money.
"""
from __future__ import annotations
import argparse
import copy
from dataclasses import dataclass
from datetime import datetime
import importlib.util
import json
from pathlib import Path
import os
import time

# These are input/output data containers for myAI, not an engine or opponent AI.
from poker.action import Action
from poker.card import Card, Rank, Suit
from poker.game_state import GameState, HandAction, HandRecord
from poker.player import Player, MyPlayer, Blind

RANKS, SUITS = '23456789TJQKA', 'shdc'


def parse_cards(text, count, excluded=()):
    text = text.replace('10', 'T').replace(',', '').replace(' ', '')
    if len(text) != 2*count:
        raise ValueError(f'Enter exactly {count} cards, e.g. Ah Kd.')
    result = []
    for i in range(0, len(text), 2):
        rank, suit = text[i].upper(), text[i+1].lower()
        if rank not in RANKS or suit not in SUITS:
            raise ValueError('Ranks: 2–9,T,J,Q,K,A. Suits: s,h,d,c.')
        result.append(Card(list(Rank)[RANKS.index(rank)], list(Suit)[SUITS.index(suit)]))
    if len(set(result)) != count or set(result).intersection(excluded):
        raise ValueError('A card is duplicated or was already entered.')
    return result


def card_text(card):
    return RANKS[list(Rank).index(card.rank)] + SUITS[list(Suit).index(card.suit)]


def ask(text, default=None):
    result = input(text + (f' [{default}]' if default is not None else '') + ': ').strip()
    if result.lower() in ('quit', 'exit'):
        raise EOFError
    return result if result else str(default) if default is not None else ''


def integer(text, minimum=0, default=None):
    while True:
        try:
            value = int(ask(text, default))
            if value < minimum:
                raise ValueError
            return value
        except ValueError:
            print(f'Enter a whole number >= {minimum}.')


def choose(text, names, default=None):
    while True:
        answer = ask(text, default)
        for name in names:
            if name.casefold() == answer.casefold():
                return name
        print('Choose: ' + ', '.join(names))


def input_cards(text, count, excluded=()):
    while True:
        try:
            return parse_cards(ask(text), count, excluded)
        except ValueError as error:
            print(error)


@dataclass
class Seat:
    id: int
    name: str
    stack: int
    bet: int = 0
    total: int = 0
    folded: bool = False
    blind: Blind | None = None


class Hand:
    def __init__(self, seats, hero_id, button_id, small, big, ante, hole, number):
        self.seats = copy.deepcopy(seats)
        self.hero_id, self.number = hero_id, number
        self.small, self.big, self.ante = small, big, ante
        self.hole, self.board, self.actions = list(hole), [], []
        self.pot, self.current_bet, self.min_raise, self.street = 0, 0, big, 0
        self.acted, self.since_full_raise = set(), set()
        self.last_acted_at = {}
        self.undo_stack = []
        button = next(i for i, s in enumerate(self.seats) if s.id == button_id)
        self.button = button
        small_seat = button if len(seats) == 2 else (button+1) % len(seats)
        big_seat = (small_seat+1) % len(seats)
        for seat in self.seats:
            seat.bet = seat.total = 0
            seat.folded, seat.blind = False, None
            self.pay(seat, ante)
            seat.bet = 0
        self.seats[small_seat].blind, self.seats[big_seat].blind = Blind.SMALL, Blind.BIG
        self.pay(self.seats[small_seat], small)
        self.pay(self.seats[big_seat], big)
        self.current_bet = max(s.bet for s in self.seats)
        # House rule: first action is clockwise after the button on every street.
        self.cursor = (button+1) % len(seats)

    def pay(self, seat, amount):
        amount = min(amount, seat.stack)
        seat.stack -= amount
        seat.bet += amount
        seat.total += amount
        self.pot += amount

    def live(self):
        return [s for s in self.seats if not s.folded]

    def next_actor(self):
        live = self.live()
        if len(live) < 2:
            return None
        with_chips = sum(s.stack > 0 for s in live)
        for offset in range(len(self.seats)):
            index = (self.cursor+offset) % len(self.seats)
            seat = self.seats[index]
            if not seat.folded and seat.stack and (seat.bet < self.current_bet or
                    (seat.id not in self.acted and with_chips > 1)):
                return seat
        return None

    @property
    def minimum_raise_increment(self):
        return self.min_raise

    def can_raise(self, seat):
        reopened = (seat.id not in self.since_full_raise or
                    self.current_bet-self.last_acted_at.get(seat.id, self.current_bet) >= self.minimum_raise_increment)
        return (reopened and
                seat.stack > self.current_bet-seat.bet and
                any(other.id != seat.id and not other.folded and other.stack for other in self.seats))

    def apply(self, command):
        seat = self.next_actor()
        if seat is None:
            raise ValueError('Betting is complete.')
        parts = command.lower().split()
        if not parts:
            raise ValueError('Enter check, call, fold, bet N, raise to N, raise by N, or allin.')
        call = max(0, self.current_bet-seat.bet)
        kind, target = parts[0], None
        if kind in ('all-in', 'allin', 'shove') and len(parts) == 1:
            target = seat.bet+seat.stack
            kind = 'raise' if target > self.current_bet else 'call'
        elif kind == 'bet' and len(parts) == 2:
            if self.current_bet:
                raise ValueError('A bet exists: use raise to N or raise by N.')
            target, kind = int(parts[1]), 'raise'
        elif kind == 'raise' and len(parts) == 3 and parts[1] in ('to', 'by'):
            target = int(parts[2]) + (self.current_bet if parts[1] == 'by' else 0)
        elif kind not in ('check', 'call', 'fold') or len(parts) != 1:
            raise ValueError('Use check, call, fold, bet N, raise to N, raise by N, or allin.')
        if kind == 'check' and call:
            raise ValueError(f'Cannot check: {min(call, seat.stack)} to call.')
        if kind == 'raise':
            if not self.can_raise(seat):
                raise ValueError('Raising is unavailable (all-in opponent or betting has not reopened).')
            if target <= self.current_bet or target > seat.bet+seat.stack:
                raise ValueError(f'Raise total must exceed {self.current_bet} and be <= {seat.bet+seat.stack}.')
            increment = target-self.current_bet
            if increment < self.minimum_raise_increment and target != seat.bet+seat.stack:
                raise ValueError(f'Minimum raise-to is {self.current_bet+self.minimum_raise_increment}; a short all-in is allowed.')
        self.undo_stack.append(copy.deepcopy((self.seats, self.actions, self.acted,
                             self.since_full_raise, self.last_acted_at, self.pot, self.current_bet, self.min_raise, self.cursor)))
        if kind == 'fold':
            seat.folded, action_kind = True, Action.Kind.FOLD
        elif kind in ('check', 'call'):
            self.pay(seat, call)
            action_kind = Action.Kind.CALL if call else Action.Kind.CHECK
        else:
            increment = target-self.current_bet
            self.pay(seat, target-seat.bet)
            self.current_bet = target
            if increment >= self.minimum_raise_increment:
                self.min_raise = increment
                self.since_full_raise.clear()
            action_kind = Action.Kind.RAISE
        self.actions.append(HandAction(id=seat.id, street=self.street, kind=action_kind,
                                       chips_bet=seat.bet, all_in=seat.stack == 0))
        self.acted.add(seat.id)
        self.since_full_raise.add(seat.id)
        self.last_acted_at[seat.id] = self.current_bet
        self.cursor = (self.seats.index(seat)+1) % len(self.seats)
        return seat.name, repr(self.actions[-1])

    def undo(self):
        if not self.undo_stack:
            raise ValueError('No action to undo on this street.')
        (self.seats, self.actions, self.acted, self.since_full_raise, self.last_acted_at, self.pot,
         self.current_bet, self.min_raise, self.cursor) = self.undo_stack.pop()

    def refund(self):
        top = max(self.seats, key=lambda s: s.total)
        excess = top.total-max(s.total for s in self.seats if s is not top)
        if excess > 0 and not top.folded:
            top.stack += excess
            top.total -= excess
            top.bet -= min(top.bet, excess)
            self.pot -= excess
            return f'{top.name} receives {excess} uncalled units back.'
        return ''

    def advance(self, new_cards):
        if self.next_actor() is not None:
            raise ValueError('Finish betting first.')
        expected = 3 if self.street == 0 else 1
        if self.street == 3 or len(new_cards) != expected:
            raise ValueError('Wrong number of community cards.')
        if set(new_cards).intersection((*self.hole, *self.board)) or len(set(new_cards)) != expected:
            raise ValueError('Duplicate card.')
        self.refund()
        self.board.extend(new_cards)
        self.street += 1
        self.current_bet, self.min_raise = 0, self.big
        self.acted.clear()
        self.since_full_raise.clear()
        self.last_acted_at.clear()
        self.undo_stack.clear()
        for seat in self.seats:
            seat.bet = 0
        self.cursor = (self.button+1) % len(self.seats)

    def state(self):
        players = []
        for seat in self.seats:
            kwargs = dict(id=seat.id, blind=seat.blind, chips_in_stack=seat.stack, chips_bet=seat.bet)
            players.append(MyPlayer(**kwargs, hole_cards=set(self.hole)) if seat.id == self.hero_id
                           else Player(**kwargs, has_folded=seat.folded))
        hero = next(p for p in players if p.id == self.hero_id)
        return GameState(my_player=hero, players=players, chips_in_pot=self.pot,
                         community_cards=set(self.board), small_blind=self.small,
                         big_blind=self.big, ante=self.ante, min_raise=self.minimum_raise_increment,
                         history=copy.deepcopy(self.actions))

    def pots(self):
        pots, previous = [], 0
        for level in sorted({s.total for s in self.seats if s.total}):
            amount = sum(min(s.total, level)-min(s.total, previous) for s in self.seats)
            eligible = [s for s in self.seats if not s.folded and s.total >= level]
            if pots and (not eligible or eligible == pots[-1][1]):
                pots[-1] = (pots[-1][0]+amount, pots[-1][1])
            else:
                pots.append((amount, eligible))
            previous = level
        return pots

    def settle(self, winners):
        pots = self.pots()
        if len(winners) != len(pots):
            raise ValueError('Supply winners for each pot.')
        for (_, eligible), chosen in zip(pots, winners):
            if not chosen or len(set(chosen)) != len(chosen) or any(i not in [s.id for s in eligible] for i in chosen):
                raise ValueError('Winner must be eligible for that pot.')
        won = {}
        order = self.seats[self.button+1:]+self.seats[:self.button+1]
        for (amount, _), chosen in zip(pots, winners):
            recipients = [s for s in order if s.id in chosen]
            share, extra = divmod(amount, len(recipients))
            for i, seat in enumerate(recipients):
                award = share+int(i < extra)
                seat.stack += award
                won[seat.id] = won.get(seat.id, 0)+award
        self.pot = 0
        return won


def table(hand):
    print(f'\nHand {hand.number} | {("Preflop", "Flop", "Turn", "River")[hand.street]} | '
          f'pot {hand.pot} | blinds {hand.small}/{hand.big}, ante {hand.ante}')
    print('Board:', ' '.join(map(card_text, hand.board)) or '(not dealt)', '| Your cards:', ' '.join(map(card_text, hand.hole)))
    print(f'{"Player":18} {"Stack":>8} {"Street bet":>11} {"Total paid":>11}  Status')
    for seat in hand.seats:
        status = 'folded' if seat.folded else 'all-in' if not seat.stack else 'playing'
        if seat.blind:
            status += ', '+seat.blind.value+' blind'
        print(f'{seat.name:18} {seat.stack:8} {seat.bet:11} {seat.total:11}  {status}')


def advice(hand, bot):
    state = hand.state()
    action = bot.myAI(state)
    memory = bot._MEMORIES[hand.hero_id]
    print('\n--- AI analysis (estimates, not certainty) ---')
    print(bot.MODEL_STATUS)
    to_call = min(state.my_player.chips_in_stack, max(p.chips_bet for p in state.players)-state.my_player.chips_bet)
    print(f'Call cost: {to_call}; minimum raise increment: {hand.min_raise}')
    opponents = [p for p in state.players if p.id != hand.hero_id and not p.has_folded]
    board = tuple(sorted(bot.CARD_INDEX[card_text(c)] for c in hand.board))
    hole = tuple(sorted(bot.CARD_INDEX[card_text(c)] for c in hand.hole))
    ranges = bot.opponent_ranges(state, opponents, memory, board, hole)
    ordered = bot._ordered(state.players)
    seats = {p.id: i for i, p in enumerate(ordered)}
    starts, _ = bot._starting_stacks(state, ordered)
    blinds = bot._blinds(ordered, state.small_blind, state.big_blind)
    for opponent, (holdings, cumulative) in zip(opponents, ranges):
        name = next(s.name for s in hand.seats if s.id == opponent.id)
        print(f'\n{name} | usable previous revealed hands: {len(memory.history.get(opponent.id, []))}/3')
        weights = [v-(cumulative[i-1] if i else 0.) for i, v in enumerate(cumulative)]
        if not board:
            total = cumulative[-1]
            paired = sum(w for pair, w in zip(holdings, weights) if pair[0]//4 == pair[1]//4)/total
            print(f'  Preflop: heuristic starting range; pocket-pair probability {paired:.1%}.')
            print('  Ten-class postflop classifier is unavailable before the flop.')
            continue
        probabilities = [0.]*10
        for pair, weight in zip(holdings, weights):
            probabilities[bot._category((*board, *pair))] += weight/cumulative[-1]
        raw = None
        last = next((i for i in range(len(state.history)-1, -1, -1) if state.history[i].id == opponent.id), None)
        if bot._MODEL is not None and last is not None and state.history[last].street == hand.street:
            public = bot._public(ordered, starts, blinds, hand.ante, state.history[:last+1],
                                 hand.street, board, seats[opponent.id], hand.big)
            features = bot._context(public, memory.history.get(opponent.id, []))
            with bot.torch.inference_mode():
                tensor = bot.torch.tensor(features, dtype=bot.torch.float32)
                raw = bot._MODEL(((tensor-bot._MEAN)/bot._STD).unsqueeze(0)).softmax(-1)[0].tolist()
        print('  Effective range includes known-card removal and the bot\'s prior blending.')
        if raw is None:
            print('  No fresh current-street model prediction; using the carried range or heuristic prior.')
        print(f'  {"Category":20} {"Used range":>11}' + (f' {"Raw model":>11}' if raw else ''))
        for i in sorted(range(10), key=lambda i: -probabilities[i]):
            print(f'  {bot.CLASSES[i].replace("_", " "):20} {probabilities[i]:10.2%}' + (f' {raw[i]:10.2%}' if raw else ''))
    stats = memory.last_decision
    print(f'\nMonte Carlo samples: {stats.get("simulations", 0)}')
    print(f'{"Candidate":20} {"Chip EV":>10} {"EV error":>10} {"Pot equity":>11} {"Break-even":>11}')
    print(f'{"Fold":20} {0:10.2f}')
    for candidate in stats.get('actions', []):
        label = ('Check' if not to_call else 'Call') if not candidate['raise_by'] else f'Raise by {candidate["raise_by"]}'
        print(f'{label:20} {candidate["ev"]:10.2f} {candidate["stderr"]:10.2f} '
              f'{candidate["equity"]:10.1%} {candidate["pot_odds"]:10.1%}')
    hero = next(s for s in hand.seats if s.id == hand.hero_id)
    if action.kind is Action.Kind.RAISE and not hand.can_raise(hero):
        print('Raw bot recommendation:', repr(action), '(raising has not reopened under live rules).')
        action = Action.call() if to_call else Action.check()
    if action.kind is Action.Kind.RAISE:
        print(f'\nSUGGESTION: raise by {action.amount}; log "raise to {hand.current_bet+action.amount}" '
              f'(you add {to_call+action.amount} units).')
    else:
        print('\nSUGGESTION:', action.kind.value.upper())
    print('Log your ACTUAL action next; the suggestion is not applied automatically.')


class Logger:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.stream = path.open('a', encoding='utf-8')

    def write(self, event, **data):
        self.stream.write(json.dumps(dict(time=datetime.now().isoformat(), event=event, **data))+'\n')
        self.stream.flush()

    def close(self):
        self.stream.close()


def finish(hand, bot, logger):
    message = hand.refund()
    if message:
        print(message)
    shown, known = {}, {hand.hero_id: set(hand.hole)}
    used = set((*hand.hole, *hand.board))
    if len(hand.live()) > 1:
        print('\nShowdown: enter only cards actually shown; ? means unknown/mucked.')
        for seat in hand.live():
            if seat.id == hand.hero_id:
                if ask('Were YOUR cards publicly shown? yes/no', 'yes').lower() in ('yes', 'y'):
                    shown[seat.id] = set(hand.hole)
                continue
            while True:
                answer = ask(f'{seat.name} shown cards (two cards or ?)', '?')
                if answer == '?':
                    break
                try:
                    entered = parse_cards(answer, 2, used)
                    shown[seat.id] = known[seat.id] = set(entered)
                    used.update(entered)
                    break
                except ValueError as error:
                    print(error)
    winners = []
    for number, (amount, eligible) in enumerate(hand.pots(), 1):
        names = [s.name for s in eligible]
        if len(eligible) == 1:
            selected = eligible
        elif len(hand.board) == 5 and all(s.id in known for s in eligible):
            board = [bot.TREYS[bot.CARD_INDEX[card_text(c)]] for c in hand.board]
            scores = {s.id: bot.EVALUATOR.evaluate(board, [bot.TREYS[bot.CARD_INDEX[card_text(c)]] for c in known[s.id]]) for s in eligible}
            best = min(scores.values())
            selected = [s for s in eligible if scores[s.id] == best]
        else:
            while True:
                answer = ask(f'Pot {number}: {amount}. Winner(s), comma-separated; eligible: '+', '.join(names))
                requested = [v.strip().casefold() for v in answer.split(',')]
                selected = [s for s in eligible if s.name.casefold() in requested]
                if selected and len(requested) == len(selected):
                    break
                print('Enter eligible names; include each tied winner once.')
        print(f'Pot {number}: {amount} -> '+', '.join(s.name for s in selected))
        winners.append([s.id for s in selected])
    won = hand.settle(winners)
    record = HandRecord(number=hand.number, small_blind=hand.small, big_blind=hand.big, ante=hand.ante,
                        players=[Player(id=s.id, blind=s.blind, has_folded=s.folded, chips_in_stack=s.stack, chips_bet=s.total) for s in hand.seats],
                        board=list(hand.board), actions=list(hand.actions), shown=shown, won=won)
    memory = bot._MEMORIES.setdefault(hand.hero_id, bot.Memory())
    bot._learn(type('DeliveredRecords', (), {'previous_hands': [record]})(), memory, time.perf_counter()+60)
    memory.latest_hand = hand.number
    logger.write('hand_end', hand=hand.number, shown={str(i): sorted(map(card_text, cs)) for i, cs in shown.items()},
                 won=won, stacks={s.name:s.stack for s in hand.seats})
    print('Ending stacks:', ', '.join(f'{s.name}={s.stack}' for s in hand.seats))


HELP = 'check | call | fold | bet 20 | raise to 60 | raise by 20 | allin | state | advice | undo | help | quit'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, help='Opponent-v1 checkpoint; defaults to the bot\'s normal path')
    parser.add_argument('--bot', type=Path, default=Path(__file__).with_name('myAI.py'))
    parser.add_argument('--log', type=Path, default=Path(__file__).parent/'hand_logs'/f'terminal_{datetime.now():%Y%m%d_%H%M%S}.jsonl')
    args = parser.parse_args()
    if args.model:
        if not args.model.is_file():
            parser.error(f'Model not found: {args.model}')
        os.environ['POKER_OPPONENT_MODEL'] = str(args.model.resolve())
    spec = importlib.util.spec_from_file_location('terminal_advisor_bot', args.bot)
    if spec is None or spec.loader is None:
        parser.error('Cannot load --bot file')
    bot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bot)
    required = ('myAI', 'opponent_ranges', '_public', '_context', '_MEMORIES', '_learn')
    if any(not hasattr(bot, name) for name in required):
        parser.error('--bot must be the opponent-prediction version of myAI.py')
    logger = Logger(args.log)
    try:
        print('Manual Hold\'em assistant: enter what happened at your real table. No engine or opponents run.')
        print(bot.MODEL_STATUS)
        print('Amounts: whole chips or cents, consistently. Cards: Ah Kd; suits s/h/d/c.')
        print('Commands:', HELP)
        print('Session log:', args.log)
        while True:
            names = [n.strip() for n in ask('Player names in CLOCKWISE seat order, separated by commas').split(',')]
            if 2 <= len(names) <= 8 and all(names) and len({n.casefold() for n in names}) == len(names):
                break
            print('Enter 2–8 unique names.')
        hero_name = choose('Which player are you?', names)
        seats = [Seat(i+1, name, integer(f'{name} starting stack', 1)) for i, name in enumerate(names)]
        hero_id = next(s.id for s in seats if s.name == hero_name)
        logger.write('players', players=[vars(s) for s in seats], hero=hero_id)
        number, small, big, ante, default_button = 0, 1, 2, 0, names[0]
        while True:
            active = [s for s in seats if s.stack > 0]
            if len(active) < 2 or not any(s.id == hero_id for s in active):
                print('Session finished (fewer than two players remain, or you are out).')
                break
            number += 1
            print(f'\n=== Set up hand {number} ===')
            button = choose('Dealer/button', [s.name for s in active], default_button if default_button in [s.name for s in active] else active[0].name)
            small = integer('Small blind', 1, small)
            big = integer('Big blind', small, max(big, small))
            ante = integer('Ante PER PLAYER (not big-blind ante)', 0, ante)
            hole = input_cards('Your TWO hole cards', 2)
            button_id = next(s.id for s in active if s.name == button)
            hand = Hand(active, hero_id, button_id, small, big, ante, hole, number)
            logger.write('hand_start', hand=number, button=button, small=small, big=big, ante=ante,
                         hole=list(map(card_text, hole)), stacks={s.name:s.stack for s in active})
            while True:
                actor = hand.next_actor()
                if actor is None:
                    if len(hand.live()) == 1 or hand.street == 3:
                        break
                    stage = ('FLOP (three cards)', 'TURN (one card)', 'RIVER (one card)')[hand.street]
                    new_cards = input_cards(stage, 3 if hand.street == 0 else 1, (*hand.hole, *hand.board))
                    hand.advance(new_cards)
                    logger.write('board', hand=number, cards=list(map(card_text, new_cards)))
                    continue
                table(hand)
                if actor.id == hero_id:
                    advice(hand, bot)
                call = min(actor.stack, hand.current_bet-actor.bet)
                command = ask(f'{actor.name} ACTUAL action ({call} to call)')
                try:
                    if command.lower() == 'help':
                        print(HELP)
                    elif command.lower() == 'state':
                        table(hand)
                    elif command.lower() == 'advice':
                        if actor.id == hero_id:
                            advice(hand, bot)
                        else:
                            print('Advice is available when it is your turn.')
                    elif command.lower() == 'undo':
                        hand.undo()
                        logger.write('undo', hand=number)
                    else:
                        name, result = hand.apply(command)
                        logger.write('action', hand=number, player=name, entered=command, recorded=result)
                except ValueError as error:
                    print('Not recorded:', error)
            finish(hand, bot, logger)
            for seat in hand.seats:
                original = next(s for s in seats if s.id == seat.id)
                original.stack = seat.stack
            button_index = next(i for i, s in enumerate(seats) if s.id == button_id)
            default_button = next(seats[(button_index+i) % len(seats)].name for i in range(1,len(seats)+1) if seats[(button_index+i) % len(seats)].stack > 0)
            if ask('Log another hand? yes/no', 'yes').lower() not in ('y','yes'):
                break
    except (EOFError, KeyboardInterrupt):
        print('\nStopped. Completed entries are in the session log; unfinished hands are not settled.')
    finally:
        logger.close()


if __name__ == '__main__':
    main()
