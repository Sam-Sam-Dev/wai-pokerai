"""Opponent v2.1: compact, mutually exclusive poker-relative made-hand labels.

V2 public/action/context structure is retained, with new class/board-prior widths.
Class indices are labels, not a universally ordered strength scale.
"""
from contextlib import contextmanager
from functools import lru_cache
from itertools import combinations
import json
import math
from pathlib import Path
import sqlite3
import numpy as np
from .hand_categories import _category
from .opponent_features_v2 import DECK, cards

SCHEMA = 'opponent-v2.1'
CACHE_VERSION = 'v2_1'
CLASSES = ('weak_high_card','strong_high_card','pocket_pair','overpair',
           'top_pair','middle_pair','bottom_pair','board_pair','two_pair',
           'three_of_a_kind','lower_end_straight','top_end_straight','flush',
           'full_house','quads_or_better')
LABEL_DEFINITION = ('v1: strongest made category first; high-card strong iff an A/K is in the hole; '
    'preflop all pairs=pocket_pair; postflop one-pair pocket overpair iff above board max, otherwise pocket_pair; '
    'nonpocket match highest/lowest/interior distinct board rank=top/bottom/middle; '
    'one pair without a hole match=board_pair; straight top-end iff highest straight possible with two legal hole cards; '
    'quads, straight flush and royal flush merged')
RANKS = '23456789TJQKA'
INDEXED_DECK = tuple((i//4,i%4) for i in range(52))
CARD_INDICES = {c:i for i,c in enumerate(DECK)}


def _straight_high(mask):
    for high in range(12,3,-1):
        pattern = 31 << (high-4)
        if mask & pattern == pattern:
            return high+2
    return 5 if mask & 0x100F == 0x100F else 0


def _top_straight(board_mask):
    for high in range(14,4,-1):
        pattern = 0x100F if high == 5 else 31 << (high-6)
        if (pattern & ~board_mask).bit_count() <= 2:
            return high
    return 0


def _label(base, r1, r2, board_ranks, mask, top_straight):
    if base >= 7:
        return 14
    if base == 6:
        return 13
    if base == 5:
        return 12
    if base == 4:
        return 11 if _straight_high(mask) == top_straight else 10
    if base == 3:
        return 9
    if base == 2:
        return 8
    if base == 1:
        if r1 == r2:
            return 3 if r1 > max(board_ranks) else 2
        matches = {r1,r2}.intersection(board_ranks)
        if not matches:
            return 7
        matched = next(iter(matches))
        return 4 if matched == max(board_ranks) else 6 if matched == min(board_ranks) else 5
    return int(max(r1,r2) >= 11)  # K or A in the player's hole cards.


def category(hole, board):
    parsed = cards(hole+board)
    if len(hole) != 4 or len(board) not in (0,6,8,10):
        raise ValueError('Expected two hole cards and preflop/flop/turn/river')
    indices = [CARD_INDICES[c] for c in parsed]
    r1,r2 = indices[0]//4,indices[1]//4
    if not board:
        return 2 if r1 == r2 else int(max(r1,r2) >= 11)
    counts,suits,mask = [0]*13,[0]*4,0
    for i in indices:
        rank,suit = INDEXED_DECK[i]
        counts[rank] += 1;suits[suit] |= 1 << rank;mask |= 1 << rank
    ranks = {i//4 for i in indices[2:]}
    board_mask = sum(1 << r for r in ranks)
    return _label(_category(counts,suits,mask),r1,r2,ranks,mask,_top_straight(board_mask))


_ODDS_DATABASE = None
_FULL_TABLES = {}


@contextmanager
def persistent_board_cache(path, full_cache=None):
    """A separate signed cache: v2's 19-class counts cannot supply these priors."""
    global _ODDS_DATABASE,_FULL_TABLES
    if _ODDS_DATABASE is not None:
        raise RuntimeError('A v2.1 board cache is already open')
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    connection=sqlite3.connect(path)
    try:
        connection.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT)')
        signature=json.dumps([SCHEMA,CLASSES,LABEL_DEFINITION])
        existing=connection.execute("SELECT value FROM metadata WHERE key='signature'").fetchone()
        if existing and existing[0] != signature:
            raise ValueError('Board cache has incompatible v2.1 class definitions')
        connection.execute("INSERT OR IGNORE INTO metadata VALUES ('signature',?)",(signature,))
        connection.execute('CREATE TABLE IF NOT EXISTS odds (board TEXT PRIMARY KEY,probabilities TEXT NOT NULL) WITHOUT ROWID')
        connection.commit()
        if full_cache is not None and (Path(full_cache)/'metadata.json').exists():
            folder=Path(full_cache);m=json.loads((folder/'metadata.json').read_text())
            if (m.get('schema') != SCHEMA or m.get('classes') != list(CLASSES)
                    or m.get('label_definition') != LABEL_DEFINITION or m.get('deck') != list(DECK)
                    or m.get('format') != 'lexicographic-DECK-combinations-uint16-le-v1'):
                raise ValueError('Full board cache has incompatible v2.1 definitions')
            for k in m.get('completed',[]):
                shape=(math.comb(52,k),len(CLASSES));p=folder/f'counts_{k}.bin'
                if p.stat().st_size != math.prod(shape)*2:
                    raise ValueError('Incomplete v2.1 full board cache')
                _FULL_TABLES[k]=np.memmap(p,dtype='<u2',mode='r',shape=shape)
        _ODDS_DATABASE=connection
        _canonical_board_odds.cache_clear()
        yield connection
    finally:
        connection.commit();connection.close()
        _ODDS_DATABASE=None;_FULL_TABLES={}
        _canonical_board_odds.cache_clear()


def board_odds(board):
    parsed=cards(board)
    if len(parsed) not in (0,3,4,5):
        raise ValueError('Expected preflop/flop/turn/river')
    return _canonical_board_odds(''.join(sorted(parsed)))


@lru_cache(maxsize=8192)
def _canonical_board_odds(board):
    if _ODDS_DATABASE is not None:
        row=_ODDS_DATABASE.execute('SELECT probabilities FROM odds WHERE board=?',(board,)).fetchone()
        if row:return tuple(json.loads(row[0]))
    indices=sorted(CARD_INDICES[c] for c in cards(board));k=len(indices)
    if k in _FULL_TABLES:
        row,previous=0,-1
        for i,current in enumerate(indices):
            row+=math.comb(51-previous,k-i)-math.comb(52-current,k-i);previous=current
        counts=[int(v) for v in _FULL_TABLES[k][row]]
    else:
        counts=[0]*len(CLASSES)
        rank_counts,suits,mask=[0]*13,[0]*4,0
        for i in indices:
            rank,suit=INDEXED_DECK[i]
            rank_counts[rank]+=1;suits[suit] |= 1 << rank;mask |= 1 << rank
        ranks={i//4 for i in indices};top=_top_straight(mask)
        remaining=[i for i in range(52) if i not in indices]
        for a,b in combinations(remaining,2):
            r1,s1=INDEXED_DECK[a];r2,s2=INDEXED_DECK[b]
            if not board:
                label=2 if r1==r2 else int(max(r1,r2)>=11)
            else:
                rank_counts[r1]+=1;rank_counts[r2]+=1
                current_suits=suits.copy();current_suits[s1] |= 1 << r1;current_suits[s2] |= 1 << r2
                current_mask=mask | (1 << r1) | (1 << r2)
                label=_label(_category(rank_counts,current_suits,current_mask),r1,r2,ranks,current_mask,top)
                rank_counts[r1]-=1;rank_counts[r2]-=1
            counts[label]+=1
    total=sum(counts)
    probabilities=tuple(n/total for n in counts)
    if _ODDS_DATABASE is not None:
        _ODDS_DATABASE.execute('INSERT OR IGNORE INTO odds VALUES (?,?)',(board,json.dumps(probabilities)))
        if _ODDS_DATABASE.total_changes % 256 == 0:_ODDS_DATABASE.commit()
    return probabilities


ROUND_SIZE = 1 + 2*len(CLASSES)
ROUND_OFFSET = 4 + 8*7 + 3 + 52
BASE_SIZE = ROUND_OFFSET + 4*ROUND_SIZE + 4*8*5
CONTEXT_SIZE = 1 + BASE_SIZE + 52 + len(CLASSES)
INPUT_SIZE = BASE_SIZE + 3*CONTEXT_SIZE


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
    if len(current) != BASE_SIZE:
        raise ValueError('Invalid v2.1 current feature count')
    result = list(current)
    for previous in list(history)[-3:][::-1]:
        if len(previous) != CONTEXT_SIZE-1:
            raise ValueError('Context belongs to another opponent feature version')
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
