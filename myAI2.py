"""V2 opponent-range equity bot. Entry points: myAI and defaultAI.

Standalone feature implementation matches the v2 collector: 19 classes,
1,940 inputs, four street probability blocks, three revealed-hand contexts.
Loads opponent_best_2_w.pth beside this file; override POKER_OPPONENT_MODEL.
Optional full board cache via POKER_BOARD_CACHE (folder containing metadata.json).
Preserves myAI.py's simulations, action rules, 85/15 range blend and PHH logging.
Absent checkpoint: Chen heuristic ranges. Incompatible checkpoints raise errors.
"""
from collections import Counter, OrderedDict
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import hashlib
import json
import math
import os
import random
import time

import numpy as np
import treys
from poker.action import Action
from poker.card import Rank, Suit
from poker.game_state import GameState
from poker.player import Blind

BASE_CLASSES = ('high_card', 'pair', 'two_pair', 'three_of_a_kind', 'straight',
                'flush', 'full_house', 'four_of_a_kind', 'straight_flush', 'royal_flush')
CLASSES = tuple(f'{name}_{strength}' for name in BASE_CLASSES[:-1]
                for strength in ('weak', 'strong')) + ('royal_flush',)
SCHEMA = 'opponent-v2'
DECK = tuple(r+s for r in '23456789TJQKA' for s in 'shdc')
EVALUATOR = treys.Evaluator()
# Inclusive Treys score ranges in ascending category order. Lower is stronger.
SCORE_RANGES = ((6186, 7462), (3326, 6185), (2468, 3325), (1610, 2467),
                (1600, 1609), (323, 1599), (167, 322), (11, 166), (2, 10))

DECK = tuple(r+s for r in '23456789TJQKA' for s in 'shdc')
CARD_INDEX = {card: i for i, card in enumerate(DECK)}
TREYS = tuple(treys.Card.new(card) for card in DECK)
RANK_TEXT = dict(zip(Rank, '23456789TJQKA'))
SUIT_TEXT = dict(zip(Suit, 'shdc'))
BASE_SIZE, SLOT_SIZE, INPUT_SIZE = 431, 503, 1940
SIMULATIONS = 320
DECISION_SECONDS = 0.65  # Leave room inside the engine's one-second alarm.
EVALUATOR = treys.Evaluator()


def card_text(card):
    return RANK_TEXT[card.rank] + SUIT_TEXT[card.suit]


# Completed hands are delivered on our next turn through previous_hands.
import fcntl
import hashlib
import json
import os
import uuid

_HAND_LOG = Path(os.environ.get('POKER_HAND_LOG',
                 str(Path(__file__).with_name('hand_logs') / 'myAI2.phhs')))
_log_session = uuid.uuid4().hex
_logged_hands = set()
_observed_hands = {}

def log_completed_hands(state: GameState) -> None:
    """Append delivered HandRecords as PHH, preserving unknown hole cards."""
    observer = state.my_player.id
    for hand in state.previous_hands:
        # Rotate physical seats to the PHH convention without changing ids.
        first_blind = Blind.BIG if len(hand.players) == 2 else Blind.SMALL
        first = next(i for i, player in enumerate(hand.players) if player.blind is first_blind)
        players = hand.players[first:] + hand.players[:first]
        seats = {player.id: i+1 for i, player in enumerate(players)}
        signature = (_log_session, hand.number, tuple(seats),
                     tuple(hand.actions), tuple(map(card_text, hand.board)))
        hand_id = hashlib.sha256(repr(signature).encode()).hexdigest()
        if hand_id in _logged_hands:
            continue
        known = {player_id: ''.join(sorted(map(card_text, cards)))
                 for player_id, cards in hand.shown.items()}
        # Save our own privately observed cards even when we folded or mucked.
        observed = _observed_hands.get(observer)
        if observed is not None:
            player_ids, actions, board, cards = observed
            if (player_ids == frozenset(seats)
                    and list(actions) == hand.actions[:len(actions)]
                    and board.issubset(hand.board)):
                known[observer] = cards
                del _observed_hands[observer]
        actions = [f'd dh p{seats[player.id]} {known.get(player.id, "????")}'
                   for player in players]
        board = ''.join(map(card_text, hand.board))
        dealt_street = 0
        for action in hand.actions:
            while dealt_street < action.street:
                dealt_street += 1
                cards = board[:6] if dealt_street == 1 else board[2*dealt_street+2:2*dealt_street+4]
                actions.append(f'd db {cards}')
            player = f'p{seats[action.id]}'
            if action.kind is Action.Kind.RAISE:
                actions.append(f'{player} cbr {action.chips_bet}')
            elif action.kind is Action.Kind.FOLD:
                actions.append(f'{player} f')
            else:
                actions.append(f'{player} cc')
        # All-in runouts may deal streets with no subsequent player actions.
        final_street = max(0, len(hand.board)-2)
        while dealt_street < final_street:
            dealt_street += 1
            cards = board[:6] if dealt_street == 1 else board[2*dealt_street+2:2*dealt_street+4]
            actions.append(f'd db {cards}')
        for player_id in hand.shown:
            actions.append(f'p{seats[player_id]} sm {known[player_id]}')
        winnings = [hand.won.get(player.id, 0) for player in players]
        finishing = [player.chips_in_stack for player in players]
        # chips_bet in a HandRecord includes every street and the ante,
        # with uncalled bets already returned by the engine.
        starting = [player.chips_in_stack + player.chips_bet - winnings[i]
                    for i, player in enumerate(players)]
        data = {
            'variant': 'NT',
            'ante_trimming_status': False,
            'antes': [hand.ante]*len(players),
            'blinds_or_straddles': [hand.small_blind, hand.big_blind]+[0]*(len(players)-2),
            'min_bet': hand.big_blind,
            'starting_stacks': starting,
            'actions': actions,
            'players': [str(player.id) for player in players],
            'finishing_stacks': finishing,
            'winnings': winnings,
            'venue': 'WarwickAI poker-comp',
            'hand': hand_id,
            '_log_session': _log_session,
            '_observer_id': str(observer),
        }
        # JSON scalar/list syntax here is also valid TOML. Each unique table
        # is one hand, as expected by HandHistory.load_all in scwipt.py.
        record = '\n[h_'+hand_id+']\n'
        record += '\n'.join(f'{key} = {json.dumps(value)}' for key, value in data.items())+'\n'
        _HAND_LOG.parent.mkdir(parents=True, exist_ok=True)
        with _HAND_LOG.open('a', encoding='utf-8') as output:
            # Multiple poker test processes can safely append to one file.
            fcntl.flock(output.fileno(), fcntl.LOCK_EX)
            output.write(record)
            output.flush()
        _logged_hands.add(hand_id)
    _observed_hands[observer] = (
        frozenset(player.id for player in state.players), tuple(state.history),
        frozenset(state.community_cards),
        ''.join(sorted(map(card_text, state.my_player.hole_cards))),
    )


def cards(text):
    result = [text[i:i+2] for i in range(0, len(text), 2)]
    if len(text) % 2 or len(set(result)) != len(result) or any(c not in DECK for c in result):
        raise ValueError('Invalid or concealed cards')
    return result


def _v2_category(hole, board):
    combined = cards(hole + board)
    if len(hole) != 4 or len(board) not in (0, 6, 8, 10):
        raise ValueError('Expected two hole cards and preflop/flop/turn/river')
    if not board:
        ranks = ['23456789TJQKA'.index(c[0]) + 2 for c in combined]
        # Preflop made hands: pairs 88+ and high cards J-high+ are strong.
        base = int(ranks[0] == ranks[1])
        return 2*base + int(max(ranks) >= (8 if base else 11))
    score = EVALUATOR.evaluate([treys.Card.new(c) for c in combined[2:]],
                               [treys.Card.new(c) for c in combined[:2]])
    if score == 1:
        return len(CLASSES)-1
    base = min(9-EVALUATOR.get_rank_class(score), 8)
    low, high = SCORE_RANGES[base]
    return 2*base + int(score <= (low+high)//2)


class FullBoardCache:
    """Memory-mapped exact counts; one row for every unordered board."""
    def __init__(self, folder):
        self.folder = Path(folder)
        metadata = json.loads((self.folder/'metadata.json').read_text())
        if (metadata.get('schema') != SCHEMA or metadata.get('classes') != list(CLASSES)
                or metadata.get('deck') != list(DECK)
                or metadata.get('score_ranges') != [list(r) for r in SCORE_RANGES]
                or metadata.get('format') != 'lexicographic-DECK-combinations-uint16-le-v1'):
            raise ValueError('Incompatible full board cache')
        self.tables = {}
        for k in metadata['completed']:
            path = self.folder/f'counts_{k}.bin'
            shape = (math.comb(52,k), len(CLASSES))
            if path.stat().st_size != math.prod(shape)*2:
                raise ValueError(f'Incomplete board cache: {path}')
            self.tables[k] = np.memmap(path, dtype='<u2', mode='r', shape=shape)
        self.preflop = tuple(metadata['preflop_probabilities'])
        if len(self.preflop) != len(CLASSES) or not math.isclose(sum(self.preflop), 1.):
            raise ValueError('Invalid preflop cache')

    def counts(self, board):
        parsed = cards(board)
        k = len(parsed)
        if k not in (3,4,5):
            raise ValueError('Expected flop/turn/river')
        if k not in self.tables:
            return None
        indices = sorted(DECK.index(c) for c in parsed)
        index, previous = 0, -1
        for i, current in enumerate(indices):
            index += math.comb(51-previous,k-i)-math.comb(52-current,k-i)
            previous = current
        return self.tables[k][index]

    def odds(self, board):
        if not board:
            return self.preflop
        counts = self.counts(board)
        if counts is None:
            return None
        total = math.comb(52-len(board)//2,2)
        return tuple(int(n)/total for n in counts)


# Optional precomputed counts; bot remains usable without this external table.
_CACHE_DEFAULT = Path(__file__).resolve().parent.parent/'phh-dataset-main'/'datasets'/'board_cache_v2_full'
BOARD_CACHE_PATH = Path(os.environ.get('POKER_BOARD_CACHE', str(_CACHE_DEFAULT)))
_FULL_BOARD_CACHE = FullBoardCache(BOARD_CACHE_PATH) if (BOARD_CACHE_PATH/'metadata.json').exists() else None


def _category(indices):
    return _v2_category(''.join(DECK[i] for i in indices[-2:]),
                        ''.join(DECK[i] for i in indices[:-2]))


@lru_cache(maxsize=8192)
def _board_odds(board):
    if _FULL_BOARD_CACHE is not None:
        odds = _FULL_BOARD_CACHE.odds(board)
        if odds is not None:
            return odds
    return board_holdings(tuple(sorted(CARD_INDEX[c] for c in cards(board))))[3]


def board_odds(board):
    return _board_odds(''.join(sorted(cards(board))))


ROUND_SIZE = 1 + 2*len(CLASSES)

def round_features(board):
    """Four [available, possible classes, class probabilities] blocks.

    Prefix boards preserve deal order. No future board cards are used for an
    earlier street, even when constructing a completed historical record.
    """
    cards(board)
    if len(board) not in (0, 6, 8, 10):
        raise ValueError('Expected preflop/flop/turn/river')
    result = []
    for length in (0, 6, 8, 10):
        if length <= len(board):
            odds = board_odds(board[:length])
            result += [1.] + [float(p > 0) for p in odds] + list(odds)
        else:
            result += [0.]*ROUND_SIZE
    return result

def _v2_public_features(street, target, stacks, remaining, bets, folded, blinds,
                    pot, board, summaries, bb):
    n = len(stacks)
    pad = lambda values: list(values) + [0.]*(8-n)
    visible = set(cards(board))
    features = ([float(i == street) for i in range(4)]
                + [float(i == target) for i in range(8)]
                + [float(i < n) for i in range(8)]
                + pad(s/bb for s in stacks) + pad(s/bb for s in remaining)
                + pad(s/bb for s in bets) + pad(map(float, folded))
                + pad(abs(b)/bb for b in blinds)
                + [pot/bb, max(0., max(bets)-bets[target])/bb, n/8]
                + [float(c in visible) for c in DECK]
                + round_features(board)
                + summaries.reshape(-1).tolist())
    if len(features) != BASE_SIZE or not all(math.isfinite(v) for v in features):
        raise ValueError('Invalid public features')
    return features


@lru_cache(maxsize=128)
def board_holdings(board):
    """All board-legal pairs, category counts, and board-only priors."""
    remaining = [i for i in range(52) if i not in board]
    pairs, labels, counts = [], [], [0]*len(CLASSES)
    for a, b in combinations(remaining, 2):
        label = _category((*board, a, b))
        pairs.append((a, b))
        labels.append(label)
        counts[label] += 1
    odds = tuple(n/len(pairs) for n in counts)
    return tuple(pairs), tuple(labels), tuple(counts), odds


def _ordered(players):
    blind = Blind.BIG if len(players) == 2 else Blind.SMALL
    first = next((i for i, p in enumerate(players) if p.blind is blind), 0)
    return players[first:] + players[:first]


def _blinds(players, small, big):
    return [float(small if p.blind is Blind.SMALL else big if p.blind is Blind.BIG else 0)
            for p in players]


def _replay(players, stacks, blinds, ante, actions, street, bb, finish=False):
    """Match the collector's incremental contributions and boundary refunds."""
    n = len(players)
    seats = {p.id: i for i, p in enumerate(players)}
    bets = [min(b, max(0., s-ante)) for s, b in zip(stacks, blinds)]
    remaining = [s-min(s, ante)-b for s, b in zip(stacks, bets)]
    paid = [s-r for s, r in zip(stacks, remaining)]
    folded = [False]*n
    summaries = np.zeros((4, 8, 5), dtype=np.float32)
    current = 0

    def refund():
        top = max(range(n), key=bets.__getitem__)
        excess = max(0., bets[top]-max(b for i, b in enumerate(bets) if i != top))
        bets[top] -= excess
        remaining[top] += excess
        paid[top] -= excess

    for action in actions:
        while current < action.street:
            refund()
            bets = [0.]*n
            current += 1
        seat = seats[action.id]
        if action.kind is Action.Kind.FOLD:
            folded[seat] = True
            summaries[current, seat, 3] += 1
            continue
        call = max(0., max(bets)-bets[seat])
        amount = min(remaining[seat], max(0., action.chips_bet-bets[seat]))
        # CHECK/CALL are identical in PHH, so classify by outstanding call.
        kind = 2 if action.kind is Action.Kind.RAISE else int(call > 0)
        summaries[current, seat, kind] += 1
        summaries[current, seat, 4] += amount/bb
        bets[seat] += amount
        remaining[seat] -= amount
        paid[seat] += amount
    while current < street:
        refund()
        bets = [0.]*n
        current += 1
    if finish:
        refund()
    return remaining, bets, folded, paid, summaries


def _starting_stacks(state, players):
    """Recover contributions from public raise-to history, including refunds."""
    if not state.history:
        # On an actual first preflop turn, these are exactly the forced posts.
        # Synthetic postflop score states lack earlier contributions; keep that
        # unknown money in the shared main pot rather than invent side pots.
        paid = [float(state.ante+p.chips_bet) for p in players]
        return [p.chips_in_stack+c for p, c in zip(players, paid)], paid
    n = len(players)
    seats = {p.id: i for i, p in enumerate(players)}
    street = max(0, len(state.community_cards)-2)
    bets = _blinds(players, state.small_blind, state.big_blind)
    # Short blinds can be inferred directly on preflop score/test states.
    if street == 0:
        for i, player in enumerate(players):
            if player.chips_in_stack == 0:
                bets[i] = min(bets[i], player.chips_bet)
    paid = [state.ante+b for b in bets]
    current = 0
    for action in state.history:
        if action.street != current:
            top = max(range(n), key=bets.__getitem__)
            paid[top] -= max(0., bets[top]-max(b for i, b in enumerate(bets) if i != top))
            bets = [0.]*n
            current = action.street
        seat = seats[action.id]
        if action.kind is not Action.Kind.FOLD:
            paid[seat] += max(0., action.chips_bet-bets[seat])
            bets[seat] = action.chips_bet
    if current < street:
        top = max(range(n), key=bets.__getitem__)
        paid[top] -= max(0., bets[top]-max(b for i, b in enumerate(bets) if i != top))
        bets = [0.]*n
    # This also supports the engine's synthetic score states with no history.
    for i, player in enumerate(players):
        paid[i] += player.chips_bet-bets[i]
    # Correct inferable short blind/ante posts by inactive all-in players.
    surplus = max(0., sum(paid)-state.chips_in_pot)
    for i, player in enumerate(players):
        if surplus and not player.chips_in_stack and not any(a.id == player.id for a in state.history):
            reduction = min(surplus, max(0., paid[i]-player.chips_bet))
            paid[i] -= reduction
            surplus -= reduction
    return [p.chips_in_stack+max(0., paid[i]) for i, p in enumerate(players)], paid


def _public(players, stacks, blinds, ante, actions, street, board, target, bb, finish=False):
    remaining, bets, folded, paid, summaries = _replay(
        players, stacks, blinds, ante, actions, street, bb, finish)
    return _v2_public_features(street, target, stacks, remaining, bets, folded,
                               blinds, sum(paid), ''.join(DECK[i] for i in board),
                               summaries, bb)


def _context(public, previous):
    features = list(public)
    for record in previous[-3:][::-1]:
        features += [1.] + list(record)
    return features + [0.]*(INPUT_SIZE-len(features))


_MODEL, _MEAN, _STD = None, None, None
MODEL_PATH = Path(os.environ.get('POKER_OPPONENT_MODEL',
                                str(Path(__file__).with_name('opponent_best_2_w.pth'))))
MODEL_STATUS = 'No checkpoint: using Chen-weighted legal ranges'
if MODEL_PATH.is_file():
    import torch
    from torch import nn
    torch.set_num_threads(1)
    checkpoint = torch.load(MODEL_PATH, map_location='cpu', weights_only=True)
    if (checkpoint.get('schema') != 'opponent-v2'
            or checkpoint.get('input_features') != INPUT_SIZE
            or tuple(checkpoint.get('classes', ())) != CLASSES):
        raise ValueError('Expected an opponent-v2 19-class / 1940-feature checkpoint')
    widths = checkpoint.get('hidden_sizes', [256, 128])
    layers, size = [], INPUT_SIZE
    for width in widths:
        layers.extend((nn.Linear(size, width), nn.ReLU(), nn.Dropout(checkpoint.get('dropout', .15))))
        size = width
    _MODEL = nn.Sequential(*layers, nn.Linear(size, len(CLASSES)))
    _MODEL.load_state_dict(checkpoint['model_state_dict'])
    _MODEL.eval()
    _MEAN, _STD = checkpoint['mean'].float(), checkpoint['std'].float()
    if (_MEAN.shape != (INPUT_SIZE,) or _STD.shape != (INPUT_SIZE,)
            or not torch.isfinite(_MEAN).all() or not torch.isfinite(_STD).all()
            or not (_STD > 0).all()):
        raise ValueError('Invalid opponent checkpoint normalization')
    MODEL_STATUS = f'Using opponent classifier: {MODEL_PATH.name}'


class Memory:
    def __init__(self):
        self.history = {}
        self.seen = OrderedDict()
        self.hand_key = None
        self.latest_hand = 0
        self.ranges = {}
        self.ordered_board = ()
        self.last_decision = {}


_MEMORIES = OrderedDict()


def _learn(state, memory, deadline):
    if _MODEL is None:
        return
    # Only public shown cards populate context. Re-delivered records are ignored.
    for record in state.previous_hands:
        signature = (record.number, tuple(p.id for p in record.players),
                     tuple(record.actions), tuple(sorted(card_text(c) for c in record.board)))
        if signature in memory.seen:
            continue
        if time.perf_counter() > deadline - .15:
            break
        players = _ordered(record.players)
        stacks = [p.chips_in_stack+p.chips_bet-record.won.get(p.id, 0) for p in players]
        blinds = _blinds(players, record.small_blind, record.big_blind)
        board = tuple(CARD_INDEX[card_text(c)] for c in record.board)
        if len(board) in (0,3,4,5) and 2 <= len(players) <= 8:
            street = max(0,len(board)-2)
            for target, player in enumerate(players):
                if player.id not in record.shown:
                    continue
                hole = {CARD_INDEX[card_text(c)] for c in record.shown[player.id]}
                public = _public(players, stacks, blinds, record.ante, record.actions,
                                 street, board, target, record.big_blind, finish=True)
                label = _category((*board, *hole))
                previous = public + [float(i in hole) for i in range(52)] + [float(i == label) for i in range(len(CLASSES))]
                memory.history.setdefault(player.id, []).append(previous)
                memory.history[player.id] = memory.history[player.id][-3:]
        memory.seen[signature] = None
        if len(memory.seen) > 256:
            memory.seen.popitem(last=False)


def _chen(pair):
    high, low = sorted((pair[0]//4+2, pair[1]//4+2), reverse=True)
    score = {14: 10, 13: 8, 12: 7, 11: 6}.get(high, high/2)
    gap = high-low-1
    if gap < 0:
        return max(2*score, 5)+(high == 5)
    return score-min(gap, 4)-(gap >= 3)+2*(pair[0] % 4 == pair[1] % 4)+(gap <= 1 and high < 12)


def opponent_ranges(state, opponents, memory, board, hole):
    pairs, labels, counts, prior = board_holdings(board)
    hero_dead = set(hole)
    players = _ordered(state.players)
    stacks, _ = _starting_stacks(state, players)
    blinds = _blinds(players, state.small_blind, state.big_blind)
    seats = {p.id: i for i, p in enumerate(players)}
    street = max(0, len(board)-2)
    result = []
    for opponent in opponents:
        last = next((i for i in range(len(state.history)-1, -1, -1)
                     if state.history[i].id == opponent.id), None)
        action_key = tuple(state.history[:last+1]) if last is not None else ()
        saved = memory.ranges.get(opponent.id)
        if (_MODEL is not None and memory.ordered_board is not None and last is not None
                and state.history[last].street == street
                and (saved is None or saved[0] != (board, action_key))):
            public = _public(players, stacks, blinds, state.ante, state.history[:last+1],
                             street, memory.ordered_board, seats[opponent.id], state.big_blind)
            features = _context(public, memory.history.get(opponent.id, []))
            with torch.inference_mode():
                tensor = torch.tensor(features, dtype=torch.float32)
                probabilities = _MODEL(((tensor-_MEAN)/_STD).unsqueeze(0)).softmax(-1)[0].tolist()
            probabilities = [.85*p+.15*q for p, q in zip(probabilities, prior)]
            weighted = [(pair, probabilities[label]/counts[label])
                        for pair, label in zip(pairs, labels) if not hero_dead.intersection(pair)]
            saved = ((board, action_key), weighted)
            memory.ranges[opponent.id] = saved
        if saved is not None:
            # Carry a hole-card distribution across streets, conditioning on new cards.
            weighted = [(pair, weight) for pair, weight in saved[1]
                        if not set(pair).intersection((*board, *hole))]
        else:
            preflop = [a.kind for a in state.history if a.id == opponent.id and a.street == 0]
            strength = .22 if Action.Kind.RAISE in preflop else .12 if Action.Kind.CALL in preflop else 0.
            weighted = [(pair, math.exp(strength*_chen(pair))) for pair in pairs
                        if not hero_dead.intersection(pair)]
        if not weighted:
            weighted = [(pair, 1.) for pair in pairs if not hero_dead.intersection(pair)]
        holdings = [pair for pair, _ in weighted]
        cumulative, total = [], 0.
        for _, weight in weighted:
            total += weight
            cumulative.append(total)
        result.append((holdings, cumulative))
    return result


def _pots(contributions, folded, hero):
    """Hero-eligible side pots; uncalled excess is a one-player refund pot."""
    result, previous = [], 0.
    for level in sorted({c for c in contributions if c > 0}):
        amount = sum(min(c, level)-min(c, previous) for c in contributions)
        eligible = tuple(i for i, c in enumerate(contributions) if c >= level and not folded[i])
        if result and (not eligible or eligible == result[-1][1]):
            result[-1] = (result[-1][0]+amount, result[-1][1])
        else:
            result.append((amount, eligible))
        previous = level
    return [(amount, eligible) for amount, eligible in result if hero in eligible]


def _scenarios(state, players, hero, paid, raise_sizes=None):
    me = state.my_player
    outstanding = max(p.chips_bet for p in players)-me.chips_bet
    call = min(me.chips_in_stack, max(0, outstanding))
    left = me.chips_in_stack-outstanding
    sizes = [0]
    if left > 0 and any(p.id != me.id and not p.has_folded and p.chips_in_stack > 0 for p in players):
        requested = (int(fraction*(state.chips_in_pot+call)) for fraction in (.5, 1.)) if raise_sizes is None else raise_sizes
        sizes.extend(min(left, max(state.min_raise, size)) for size in requested)
    scenarios = []
    for size in sorted(set(sizes)):
        contributions = list(paid)
        cost = call+size
        contributions[hero] += cost
        if size:
            target = me.chips_bet+outstanding+size
            for i, p in enumerate(players):
                if i != hero and not p.has_folded:
                    contributions[i] += min(p.chips_in_stack, max(0, target-p.chips_bet))
        pots = _pots(contributions, [p.has_folded for p in players], hero)
        scenarios.append((size, cost, pots))
    return scenarios


def estimate_actions(state, memory, deadline, *, raise_sizes=None, baseline_size=None):
    """Monte Carlo chip EV; independent ranges conditioned on no card collisions."""
    players = _ordered(state.players)
    hero = next(i for i, p in enumerate(players) if p.id == state.my_player.id)
    opponents = [p for p in players if p.id != state.my_player.id and not p.has_folded]
    opponent_seats = [i for i, p in enumerate(players) if p.id != state.my_player.id and not p.has_folded]
    hole = tuple(sorted(CARD_INDEX[card_text(c)] for c in state.my_player.hole_cards))
    board = tuple(sorted(CARD_INDEX[card_text(c)] for c in state.community_cards))
    ranges = opponent_ranges(state, opponents, memory, board, hole)
    _, paid = _starting_stacks(state, players)
    # Preserve unassigned dead money in synthetic states (real histories sum exactly).
    extra_pot = max(0., state.chips_in_pot-sum(paid))
    scenarios = _scenarios(state, players, hero, paid, raise_sizes)
    if extra_pot:
        for _, _, pots in scenarios:
            pots.append((extra_pot, (hero, *opponent_seats)))
    if baseline_size is not None and outstanding_call(state) > 0:
        scenarios.append((-1, 0, []))  # Folding has zero incremental EV.
    baseline_index = next((i for i, (size, _, _) in enumerate(scenarios)
                           if size == baseline_size), None)
    deltas, delta_squares = [0.]*len(scenarios), [0.]*len(scenarios)
    seed = hashlib.sha256(repr((tuple((p.id, p.chips_bet, p.chips_in_stack) for p in players),
                                hole, board, tuple(state.history))).encode()).digest()
    rng = random.Random(int.from_bytes(seed[:8], 'big'))
    sums, squares = [0.]*len(scenarios), [0.]*len(scenarios)
    count = 0
    while count < SIMULATIONS and time.perf_counter() < deadline:
        # Reject the WHOLE joint draw when two opponents overlap, avoiding
        # order-dependent sequential range sampling and impossible deals.
        for _ in range(64):
            if time.perf_counter() >= deadline:
                break
            dead, hands = set((*hole, *board)), []
            for holdings, cumulative in ranges:
                pair = rng.choices(holdings, cum_weights=cumulative, k=1)[0]
                if dead.intersection(pair):
                    break
                dead.update(pair)
                hands.append(pair)
            else:
                break
        else:
            continue
        if time.perf_counter() >= deadline:
            break
        full = (*board, *rng.sample([i for i in range(52) if i not in dead], 5-len(board)))
        full_treys = [TREYS[i] for i in full]
        scores = {hero: EVALUATOR.evaluate(full_treys, [TREYS[i] for i in hole])}
        for seat, hand in zip(opponent_seats, hands):
            scores[seat] = EVALUATOR.evaluate(full_treys, [TREYS[i] for i in hand])
        profits = []
        for index, (_, cost, pots) in enumerate(scenarios):
            returned = 0.
            for amount, eligible in pots:
                best = min(scores[i] for i in eligible)
                winners = [i for i in eligible if scores[i] == best]
                if hero in winners:
                    returned += amount/len(winners)
            profit = returned-cost
            sums[index] += profit
            squares[index] += profit*profit
            profits.append(profit)
        if baseline_index is not None:
            for index, profit in enumerate(profits):
                difference = profit-profits[baseline_index]
                deltas[index] += difference
                delta_squares[index] += difference*difference
        count += 1
    if not count:
        return [], 0
    estimates = []
    for index, ((size, cost, pots), total, square) in enumerate(zip(scenarios, sums, squares)):
        ev = total/count
        error = math.sqrt(max(0., square/count-ev*ev)/count)
        eligible_pot = sum(amount for amount, _ in pots)
        estimates.append(dict(raise_by=size, cost=cost, ev=ev, stderr=error,
                              equity=(ev+cost)/eligible_pot if eligible_pot else 1.,
                              pot_odds=cost/eligible_pot if eligible_pot else 0.))
        if baseline_index is not None:
            difference = deltas[index]/count
            estimates[-1].update(delta=difference,
                delta_stderr=math.sqrt(max(0., delta_squares[index]/count-difference*difference)/count))
    return estimates, count


def _observe_board(memory, current_cards):
    """GameState exposes a set: recover street prefixes from successive turns.

    Sorting a whole river board would fabricate its flop/turn. If first attached
    mid-hand without those observations, use carried/heuristic ranges until a
    fresh hand instead of feeding invented prefixes to the classifier.
    """
    current = {CARD_INDEX[card_text(c)] for c in current_cards}
    previous = memory.ordered_board
    if not current:
        memory.ordered_board = ()
    elif len(current) == 3:
        memory.ordered_board = tuple(sorted(current))
    elif previous is not None and set(previous) == current:
        return
    elif (previous is not None and len(previous) >= 3
          and len(current) == len(previous)+1 and set(previous) < current):
        memory.ordered_board = previous + tuple(current-set(previous))
    else:
        memory.ordered_board = None


def outstanding_call(state):
    return max(p.chips_bet for p in state.players)-state.my_player.chips_bet


def defaultAI(state: GameState) -> Action:
    to_call = outstanding_call(state)
    return Action.check() if to_call <= 0 else Action.fold()


def myAI(state: GameState, *, memory: Memory | None = None) -> Action:
    start = time.perf_counter()
    #log_completed_hands(state)
    if memory is None:
        hero_id = state.my_player.id
        memory = _MEMORIES.setdefault(hero_id, Memory())
        _MEMORIES.move_to_end(hero_id)
        if len(_MEMORIES) > 32:
            _MEMORIES.popitem(last=False)
    _learn(state, memory, start+DECISION_SECONDS)
    if state.previous_hands:
        memory.latest_hand = max(record.number for record in state.previous_hands)
    # A new hand has a different deal or a history that no longer extends the
    # preceding call. Do not carry ranges into another hand or another hero.
    key = (memory.latest_hand, tuple(sorted(p.id for p in state.players if p.id is not None)),
           tuple(sorted(card_text(c) for c in state.my_player.hole_cards)))
    old_key = memory.hand_key
    history = tuple(state.history)
    if old_key is None or old_key[0] != key or history[:len(old_key[1])] != old_key[1]:
        memory.ranges.clear()
        memory.ordered_board = ()
    memory.hand_key = (key, history)
    if not 2 <= len(state.players) <= 8 or len(state.community_cards) not in (0, 3, 4, 5):
        return defaultAI(state)
    _observe_board(memory, state.community_cards)
    estimates, count = estimate_actions(state, memory, start+DECISION_SECONDS)
    memory.last_decision = dict(simulations=count, actions=estimates, model=MODEL_STATUS)
    if not estimates:
        return defaultAI(state)
    calling = estimates[0]
    to_call = max(p.chips_bet for p in state.players)-state.my_player.chips_bet
    best = max(estimates, key=lambda item: item['ev'])
    # Require a clear value advantage to raise; uncertainty discourages marginal
    # paid calls. Checking is always preferable to folding when it is free.
    raise_margin = max(state.big_blind, .03*state.chips_in_pot, best['stderr'])
    if best['raise_by'] and best['ev'] > max(0., calling['ev'])+raise_margin:
        return Action.raise_by(int(best['raise_by']))
    if to_call <= 0:
        return Action.check()
    return Action.call() if calling['ev'] > .5*calling['stderr'] else Action.fold()
