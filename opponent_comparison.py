"""Versioned opponent classifiers with MC and simple made-hand policies.

These bots require their matching checkpoint; they never silently substitute
another classifier. No existing myAI module is imported or modified.
"""
from collections import OrderedDict
from functools import lru_cache
from importlib import import_module
from itertools import combinations
from pathlib import Path
import hashlib
import math
import os
import random
import time

import numpy as np
import torch
from torch import nn
import treys

from poker.action import Action
from opponent_comparison_engine import (
    DECK, CARD_INDEX, Memory, card_text, _ordered, _blinds, _starting_stacks,
    _scenarios, _observe_board, outstanding_call, defaultAI,
)

TREYS = tuple(treys.Card.new(c) for c in DECK)
EVALUATOR = treys.Evaluator()


def current_rank(pair, board):
    """Larger tuples are stronger; preflop compares made pairs/high cards only."""
    if board:
        return (-EVALUATOR.evaluate([TREYS[i] for i in board], [TREYS[i] for i in pair]),)
    high, low = sorted((i//4 for i in pair), reverse=True)
    return (int(high == low), high, low)


def simple_action(state, ahead):
    """No betting, bluffing, pot-odds or sizing rules in this baseline."""
    if outstanding_call(state) <= 0:
        return Action.check()
    return Action.call() if all(p >= .5 for p in ahead.values()) else Action.fold()


class OpponentBot:
    def __init__(self, version, monte_carlo, model_path=None):
        if version not in ('v2_1', 'v3'):
            raise ValueError('Expected v2_1 or v3')
        self.version, self.monte_carlo = version, monte_carlo
        self.features = import_module('opponent_comparison_features.opponent_features_'+version)
        self.memories = OrderedDict()
        self.model_path = Path(model_path or os.environ.get(
            'POKER_OPPONENT_MODEL_'+version.upper(),
            str(Path(__file__).with_name(f'opponent_{version}_pilot_20261202.pth'))))
        self.model = None

    def load(self):
        if self.model is not None:
            return
        torch.set_num_threads(1)
        ckpt = torch.load(self.model_path, map_location='cpu', weights_only=True)
        f = self.features
        if (ckpt.get('schema') != f.SCHEMA or ckpt.get('input_features') != f.INPUT_SIZE
                or tuple(ckpt.get('classes', ())) != tuple(f.CLASSES)):
            raise ValueError(f'Expected {f.SCHEMA} / {f.INPUT_SIZE} features / {len(f.CLASSES)} classes')
        layers, size = [], f.INPUT_SIZE
        for width in ckpt['hidden_sizes']:
            layers.extend((nn.Linear(size,width),nn.ReLU(),nn.Dropout(ckpt.get('dropout',.15))))
            size = width
        model = nn.Sequential(*layers,nn.Linear(size,len(f.CLASSES)))
        model.load_state_dict(ckpt['model_state_dict'])
        mean, std = ckpt['mean'].float(), ckpt['std'].float()
        if (mean.shape != (f.INPUT_SIZE,) or std.shape != (f.INPUT_SIZE,)
                or not torch.isfinite(mean).all() or not torch.isfinite(std).all()
                or not (std > 0).all()):
            raise ValueError('Invalid checkpoint normalization')
        self.model, self.mean, self.std = model.eval(), mean, std

    @lru_cache(maxsize=64)
    def board_holdings(self, board):
        pairs = tuple(combinations((i for i in range(52) if i not in board),2))
        text = ''.join(DECK[i] for i in board)
        labels = tuple(self.features.category(''.join(DECK[i] for i in p),text) for p in pairs)
        counts = np.bincount(labels,minlength=len(self.features.CLASSES))
        return pairs, labels, counts, counts/counts.sum()

    def public(self, players, stacks, blinds, ante, actions, street, board, target, bb, finish=False):
        """Replay raise-to history exactly like collection, with both encodings."""
        bb = max(float(bb),1.)
        n, seats = len(players), {p.id:i for i,p in enumerate(players)}
        bets = [min(b,max(0.,s-ante)) for s,b in zip(stacks,blinds)]
        remaining = [s-min(s,ante)-b for s,b in zip(stacks,bets)]
        paid = [s-r for s,r in zip(stacks,remaining)]
        folded, summaries, events = [False]*n, np.zeros((4,8,5),dtype=np.float32), []
        current = 0

        def refund():
            top = max(range(n),key=bets.__getitem__)
            excess = max(0.,bets[top]-max(b for i,b in enumerate(bets) if i != top))
            bets[top] -= excess
            remaining[top] += excess
            paid[top] -= excess

        for action in actions:
            while current < action.street:
                refund()
                bets = [0.]*n
                current += 1
            seat = seats[action.id]
            call = max(0.,max(bets)-bets[seat])
            amount = 0.
            if action.kind is Action.Kind.FOLD:
                folded[seat], kind = True, 3
            else:
                amount = min(remaining[seat],max(0.,action.chips_bet-bets[seat]))
                kind = 2 if action.kind is Action.Kind.RAISE else int(call > 0)
                bets[seat] += amount
                remaining[seat] -= amount
                paid[seat] += amount
            summaries[current,seat,kind] += 1
            summaries[current,seat,4] += amount/bb
            events.append([1.]+[float(i == seat) for i in range(8)]
                +[float(i == current) for i in range(4)]
                +[float(i == kind) for i in range(4)]
                +[bets[seat]/bb,amount/bb,call/bb,sum(paid)/bb,remaining[seat]/bb,
                  float(remaining[seat] == 0 and kind in (1,2))])
        while current < street:
            refund()
            bets = [0.]*n
            current += 1
        if finish:
            refund()
        return self.features.public_features(street,target,stacks,remaining,bets,folded,
            blinds,sum(paid),''.join(DECK[i] for i in board),
            events if self.version == 'v3' else summaries,bb)

    def learn(self, state, memory, deadline):
        for record in state.previous_hands:
            signature = (record.number,tuple(p.id for p in record.players),tuple(record.actions),
                         tuple(card_text(c) for c in record.board))
            if signature in memory.seen:
                continue
            if time.perf_counter() > deadline-.15:
                break
            players = _ordered(record.players)
            board = tuple(CARD_INDEX[card_text(c)] for c in record.board)
            # Collection records shown context only after a postflop hand.
            if 2 <= len(players) <= 8 and len(board) in (3,4,5):
                stacks = [p.chips_in_stack+p.chips_bet-record.won.get(p.id,0) for p in players]
                blinds = _blinds(players,record.small_blind,record.big_blind)
                for target,player in enumerate(players):
                    if player.id is None or player.id not in record.shown:
                        continue
                    hole = ''.join(sorted(card_text(c) for c in record.shown[player.id]))
                    public = self.public(players,stacks,blinds,record.ante,record.actions,
                        len(board)-2,board,target,record.big_blind,finish=True)
                    label = self.features.category(hole,''.join(DECK[i] for i in board))
                    previous = self.features.historical_record(public,hole,label)
                    memory.history[player.id] = (memory.history.get(player.id,[])+[previous])[-3:]
            memory.seen[signature] = None
            if len(memory.seen) > 256:
                memory.seen.popitem(last=False)

    def ranges(self, state, memory, board, hole):
        pairs, labels, counts, prior = self.board_holdings(board)
        players = _ordered(state.players)
        stacks, _ = _starting_stacks(state,players)
        blinds = _blinds(players,state.small_blind,state.big_blind)
        street = max(0,len(board)-2)
        result, diagnostics = [], {}
        for seat,player in enumerate(players):
            if player.id == state.my_player.id or player.has_folded:
                continue
            last = next((i for i in range(len(state.history)-1,-1,-1)
                         if state.history[i].id == player.id),None)
            saved = memory.ranges.get(player.id)
            action_key = tuple(state.history[:last+1]) if last is not None else ()
            if (last is not None and state.history[last].street == street
                    and memory.ordered_board is not None
                    and (saved is None or saved[0] != (board,action_key))):
                public = self.public(players,stacks,blinds,state.ante,state.history[:last+1],
                    street,memory.ordered_board,seat,state.big_blind)
                features = self.features.with_context(public,memory.history.get(player.id,[]))
                with torch.inference_mode():
                    x = torch.tensor(features,dtype=torch.float32)
                    logits = self.model(((x-self.mean)/self.std).unsqueeze(0))[0]
                    logits = logits.masked_fill(torch.from_numpy(counts == 0),float('-inf'))
                    predicted = logits.softmax(-1).numpy()
                # Condition impossible classes out. Uniform legal hands inside
                # each class express the information this classifier supplies.
                weights = tuple(float(predicted[label]/counts[label]) for label in labels)
                saved = ((board,action_key),tuple(zip(pairs,weights)),predicted.tolist())
                memory.ranges[player.id] = saved
            # No current-street action => carry the last inferred range. If
            # never observed, use uniform legal hands, not fabricated actions.
            weighted = saved[1] if saved else tuple((pair,1.) for pair in pairs)
            dead = set((*board,*hole))
            weighted = [(pair,w) for pair,w in weighted if w > 0 and not dead.intersection(pair)]
            if not weighted:
                weighted = [(pair,1.) for pair in pairs if not dead.intersection(pair)]
            holdings, cumulative, total = [], [], 0.
            for pair,weight in weighted:
                holdings.append(pair)
                total += weight
                cumulative.append(total)
            result.append((seat,holdings,cumulative))
            diagnostics[player.id] = dict(classes=dict(zip(self.features.CLASSES,saved[2])) if saved else None,
                source='classifier/carried' if saved else 'uniform: no observed action',
                previous_hands=len(memory.history.get(player.id,[])))
        memory.last_decision['opponents'] = diagnostics
        return result

    def made_hand_probabilities(self, ranges, hole, board):
        ours = current_rank(hole,board)
        ahead = {}
        for seat,holdings,cumulative in ranges:
            previous, mass = 0., 0.
            for pair,total in zip(holdings,cumulative):
                # "Has them beat" includes a tied best hand: do not fold
                # solely because the public board forces a tie.
                if ours >= current_rank(pair,board):
                    mass += total-previous
                previous = total
            ahead[seat] = mass/previous
        return ahead

    def simulate(self, state, ranges, hole, board, deadline):
        players = _ordered(state.players)
        hero = next(i for i,p in enumerate(players) if p.id == state.my_player.id)
        _, paid = _starting_stacks(state,players)
        scenarios = _scenarios(state,players,hero,paid)
        extra = max(0.,state.chips_in_pot-sum(paid))
        if extra:
            for _,_,pots in scenarios:
                pots.append((extra,(hero,*(s for s,_,_ in ranges))))
        seed = hashlib.sha256(repr((hole,board,tuple(state.history),
            tuple((p.id,p.chips_bet,p.chips_in_stack) for p in players))).encode()).digest()
        rng = random.Random(int.from_bytes(seed[:8],'big'))
        sums, squares, count = np.zeros(len(scenarios)), np.zeros(len(scenarios)), 0
        while count < 320 and time.perf_counter() < deadline:
            accepted = False
            for _ in range(64):
                if time.perf_counter() >= deadline:
                    break
                dead, hands = set((*hole,*board)), []
                for seat,holdings,cumulative in ranges:
                    pair = rng.choices(holdings,cum_weights=cumulative,k=1)[0]
                    if dead.intersection(pair):
                        break
                    dead.update(pair)
                    hands.append((seat,pair))
                else:
                    accepted = True
                    break
            if not accepted:
                continue
            full = (*board,*rng.sample([i for i in range(52) if i not in dead],5-len(board)))
            scores = {hero:current_rank(hole,full)}
            scores.update((seat,current_rank(pair,full)) for seat,pair in hands)
            profits = []
            for size,cost,pots in scenarios:
                payout = 0.
                for amount,eligible in pots:
                    best = max(scores[i] for i in eligible)
                    winners = [i for i in eligible if scores[i] == best]
                    if hero in winners:
                        payout += amount/len(winners)
                profits.append(payout-cost)
            sums += profits
            squares += np.square(profits)
            count += 1
        if not count:
            return [],0
        means = sums/count
        errors = np.sqrt(np.maximum(0.,squares/count-means*means)/count)
        return [dict(raise_by=size,cost=cost,ev=float(ev),stderr=float(error))
            for (size,cost,_),ev,error in zip(scenarios,means,errors)],count

    def myAI(self, state):
        self.load()
        deadline = time.perf_counter()+.65
        if not 2 <= len(state.players) <= 8 or len(state.community_cards) not in (0,3,4,5):
            return defaultAI(state)
        memory = self.memories.setdefault(state.my_player.id,Memory())
        self.memories.move_to_end(state.my_player.id)
        if len(self.memories) > 32:
            self.memories.popitem(last=False)
        self.learn(state,memory,deadline)
        if state.previous_hands:
            memory.latest_hand = max(r.number for r in state.previous_hands)
        key = (memory.latest_hand,frozenset(p.id for p in state.players),
               frozenset(card_text(c) for c in state.my_player.hole_cards))
        history, old = tuple(state.history), memory.hand_key
        if old is None or old[0] != key or history[:len(old[1])] != old[1]:
            memory.ranges.clear()
            memory.ordered_board = ()
        memory.hand_key = (key,history)
        memory.last_decision = dict(version=self.version,policy='mc' if self.monte_carlo else 'simple')
        _observe_board(memory,state.community_cards)
        hole = tuple(sorted(CARD_INDEX[card_text(c)] for c in state.my_player.hole_cards))
        board = tuple(sorted(CARD_INDEX[card_text(c)] for c in state.community_cards))
        ranges = self.ranges(state,memory,board,hole)
        if not self.monte_carlo:
            ahead = self.made_hand_probabilities(ranges,hole,board)
            memory.last_decision.update(not_behind_each=ahead,simulations=0)
            return simple_action(state,ahead)
        estimates,count = self.simulate(state,ranges,hole,board,deadline)
        memory.last_decision.update(actions=estimates,simulations=count)
        if not estimates:
            return defaultAI(state)
        calling, best = estimates[0], max(estimates,key=lambda x:x['ev'])
        margin = max(state.big_blind,.03*state.chips_in_pot,best['stderr'])
        if best['raise_by'] and best['ev'] > max(0.,calling['ev'])+margin:
            return Action.raise_by(int(best['raise_by']))
        if outstanding_call(state) <= 0:
            return Action.check()
        return Action.call() if calling['ev'] > .5*calling['stderr'] else Action.fold()
