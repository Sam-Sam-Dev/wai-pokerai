"""Public-state features for opponent hand-category prediction (v2, independent of SR4/5)."""
from functools import lru_cache
from itertools import combinations
import math
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
import numpy as np
import treys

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


def cards(text):
    result = [text[i:i+2] for i in range(0, len(text), 2)]
    if len(text) % 2 or len(set(result)) != len(result) or any(c not in DECK for c in result):
        raise ValueError('Invalid or concealed cards')
    return result


def category(hole, board):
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


_FULL_BOARD_CACHE = None
_ODDS_DATABASE = None


@contextmanager
def persistent_board_cache(path, full_cache=None):
    """Reuse indexed disk entries on demand; bound RAM use with the LRU."""
    global _ODDS_DATABASE, _FULL_BOARD_CACHE
    if _ODDS_DATABASE is not None:
        raise RuntimeError('A board cache is already open')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)')
        signature = json.dumps([SCHEMA, CLASSES, SCORE_RANGES, 'preflop-pair8-high11-v1'])
        existing = connection.execute("SELECT value FROM metadata WHERE key='signature'").fetchone()
        if existing and existing[0] != signature:
            raise ValueError('Board cache category definitions do not match this model')
        connection.execute("INSERT OR IGNORE INTO metadata VALUES ('signature', ?)", (signature,))
        connection.execute('CREATE TABLE IF NOT EXISTS odds (board TEXT PRIMARY KEY, probabilities TEXT NOT NULL) WITHOUT ROWID')
        connection.commit()
        full_folder = Path(full_cache) if full_cache is not None else Path(__file__).resolve().parent/'datasets'/'board_cache_v2_full'
        _FULL_BOARD_CACHE = FullBoardCache(full_folder) if (full_folder/'metadata.json').exists() else None
        _canonical_board_odds.cache_clear()
        _ODDS_DATABASE = connection
        yield connection
    finally:
        connection.commit()
        _ODDS_DATABASE = None
        _FULL_BOARD_CACHE = None
        _canonical_board_odds.cache_clear()
        connection.close()


def board_odds(board):
    # Canonicalize only AFTER taking a street prefix in round_features.
    parsed = cards(board)
    if len(parsed) not in (0, 3, 4, 5):
        raise ValueError('Expected preflop/flop/turn/river')
    return _canonical_board_odds(''.join(sorted(parsed)))


@lru_cache(maxsize=8192)
def _canonical_board_odds(board):
    """Uniform unordered hole-card combinations, excluding public board only."""
    if _FULL_BOARD_CACHE is not None:
        cached = _FULL_BOARD_CACHE.odds(board)
        if cached is not None:
            return cached
    if _ODDS_DATABASE is not None:
        row = _ODDS_DATABASE.execute('SELECT probabilities FROM odds WHERE board=?', (board,)).fetchone()
        if row:
            return tuple(json.loads(row[0]))
    visible = set(cards(board))
    if len(board) not in (0, 6, 8, 10):
        raise ValueError('Expected preflop/flop/turn/river')
    counts = [0]*len(CLASSES)
    for pair in combinations([c for c in DECK if c not in visible], 2):
        counts[category(''.join(pair), board)] += 1
    total = sum(counts)
    probabilities = tuple(n/total for n in counts)
    if _ODDS_DATABASE is not None:
        _ODDS_DATABASE.execute('INSERT OR IGNORE INTO odds VALUES (?, ?)',
                               (board, json.dumps(probabilities)))
        # Preserve progress during long collections without a commit per board.
        if _ODDS_DATABASE.total_changes % 256 == 0:
            _ODDS_DATABASE.commit()
    return probabilities


def class_strength_percentiles(board):
    """Mean board-relative midrank percentile within each contiguous class.

    Percentile is 100*(fraction strictly weaker + half the tied fraction).
    Averaging that percentile across a class equals the midpoint of its mass.
    Impossible classes have None. This is not a specific holding's percentile.
    """
    weaker = 0.
    result = []
    for probability in board_odds(board):
        result.append(100*(weaker+probability/2) if probability else None)
        weaker += probability
    return tuple(result)


def distinct_rank_percentile(hole, board):
    """Percentile of distinct five-card rank values, 0=worst, 100=royal.

    This absolute ordering is not frequency-weighted and is not win equity.
    """
    combined = cards(hole+board)
    if len(hole) != 4 or len(board) not in (6,8,10):
        raise ValueError('Expected two hole cards and flop/turn/river')
    score = EVALUATOR.evaluate([treys.Card.new(c) for c in combined[2:]],
                               [treys.Card.new(c) for c in combined[:2]])
    return 100*(7462-score)/7461


@lru_cache(maxsize=128)
def _board_rank_scores(canonical_board):
    visible = set(cards(canonical_board))
    board = [treys.Card.new(c) for c in cards(canonical_board)]
    remaining = [treys.Card.new(c) for c in DECK if c not in visible]
    return tuple(sorted(EVALUATOR.evaluate(board,list(pair))
                        for pair in combinations(remaining,2)))


def hand_strength_percentile(hole, board):
    """Exact holding midrank among all board-legal holdings, not showdown equity.

    Full tables store class totals, not every distinct rank's frequency. This
    finer within-class query enumerates a board once and caches its rank scores.
    """
    from bisect import bisect_left, bisect_right
    combined = cards(hole+board)
    if len(hole) != 4 or len(board) not in (6,8,10):
        raise ValueError('Expected two hole cards and flop/turn/river')
    score = EVALUATOR.evaluate([treys.Card.new(c) for c in combined[2:]],
                               [treys.Card.new(c) for c in combined[:2]])
    scores = _board_rank_scores(''.join(sorted(cards(board))))
    left, right = bisect_left(scores,score), bisect_right(scores,score)
    return 100*(len(scores)-(left+right)/2)/len(scores)


ROUND_SIZE = 1 + 2*len(CLASSES)
ROUND_OFFSET = 4 + 8*7 + 3 + 52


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


# Public features: street one-hot, target seat, occupancy, starting stacks,
# remaining stacks, street contributions, folded flags, target blind, pot,
# outstanding call, board card mask, four street availability/possible/probability blocks,
# then four streets x eight seats x [checks, calls, raises, folds, chips added/BB].
BASE_SIZE = 4 + 8*7 + 3 + 52 + 4*ROUND_SIZE + 4*8*5
# Each historical slot: mask, final public features, revealed hole-card mask,
# final category one-hot. Slots are newest first and zero padded.
CONTEXT_SIZE = 1 + BASE_SIZE + 52 + len(CLASSES)
INPUT_SIZE = BASE_SIZE + 3*CONTEXT_SIZE


def public_features(street, target, stacks, remaining, bets, folded, blinds,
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


def with_context(current, history):
    result = list(current)
    for previous in list(history)[-3:][::-1]:
        result += [1.] + list(previous)
    result += [0.] * (INPUT_SIZE-len(result))
    return result


def historical_record(public, hole, label):
    known = set(cards(hole))
    return list(public) + [float(c in known) for c in DECK] + [float(i == label) for i in range(len(CLASSES))]


def hand_samples(hand, history):
    """Yield (features, label, target); update history only AFTER hand completion.

    Historical hands must have explicit public `sm` reveals. Current labels may
    use privately recorded `dh` cards, but those cards never enter current inputs.
    """
    stacks = list(map(float, hand['starting_stacks']))
    n = len(stacks)
    if hand.get('variant') != 'NT' or not 2 <= n <= 8:
        return
    blinds = list(map(float, hand['blinds_or_straddles']))
    if n == 2:
        blinds.reverse()
    bb = max(map(abs, blinds))
    if bb <= 0 or not all(math.isfinite(s) and s > 0 for s in stacks):
        return
    players = hand.get('players')
    if not players or len(set(players)) != n:
        return
    known, revealed = {}, {}
    for line in hand['actions']:
        parts = line.split()
        if parts[:2] == ['d', 'dh'] and len(parts) == 4:
            seat = int(parts[2][1:])-1
            try:
                if len(cards(parts[3])) == 2:
                    known[seat] = parts[3]
            except ValueError:
                pass
        elif len(parts) >= 3 and parts[0].startswith('p') and parts[1] == 'sm':
            seat = int(parts[0][1:])-1
            try:
                if len(cards(''.join(parts[2:]))) == 2:
                    known[seat] = revealed[seat] = ''.join(parts[2:])
            except ValueError:
                pass
    antes = hand.get('antes', [0]*n)
    if isinstance(antes, (int, float)):
        antes = [antes]*n
    bets = [min(abs(b), max(0., s-float(a))) for s, a, b in zip(stacks, antes, blinds)]
    remaining = [s-min(s, float(a))-b for s, a, b in zip(stacks, antes, bets)]
    pot = sum(s-r for s, r in zip(stacks, remaining))
    folded = [False]*n
    summaries = np.zeros((4, 8, 5), dtype=np.float32)
    street, board = 0, ''

    def refund_uncalled():
        nonlocal pot
        top = max(range(n), key=bets.__getitem__)
        second = max(bets[i] for i in range(n) if i != top)
        refund = max(0., bets[top]-second)
        bets[top] -= refund
        remaining[top] += refund
        pot -= refund

    for line in hand['actions']:
        parts = line.split()
        if parts[:2] == ['d', 'db']:
            refund_uncalled()
            street += 1
            if street > 3:
                raise ValueError('Too many streets')
            board += parts[2]
            bets = [0.]*n
            continue
        if not parts[0].startswith('p') or parts[1] not in ('f', 'cc', 'cbr'):
            continue
        target = int(parts[0][1:])-1
        action = parts[1]
        amount = 0.
        if action == 'f':
            folded[target] = True
            summaries[street, target, 3] += 1
        else:
            call = max(0., max(bets)-bets[target])
            if action == 'cbr':
                amount = min(remaining[target], max(0., float(parts[2])-bets[target]))
                summaries[street, target, 2] += 1
            else:
                amount = min(remaining[target], call)
                summaries[street, target, int(call > 0)] += 1
            bets[target] += amount
            remaining[target] -= amount
            pot += amount
            summaries[street, target, 4] += amount/bb
        if action != 'f' and target in known:
            public = public_features(street, target, stacks, remaining, bets, folded,
                                     blinds, pot, board, summaries, bb)
            yield with_context(public, history.get(players[target], [])), category(known[target], board), target
    if len(board) in (6, 8, 10):
        refund_uncalled()
        for target, hole in revealed.items():
            public = public_features(street, target, stacks, remaining, bets, folded,
                                     blinds, pot, board, summaries, bb)
            record = historical_record(public, hole, category(hole, board))
            history.setdefault(players[target], []).append(record)
            history[players[target]] = history[players[target]][-3:]
