"""Opponent v3: v2 labels/board priors/context with ordered public actions.

The latest 64 actions are retained oldest-to-newest and padded with masked zero
slots. Each action has actor/street/type one-hots and actual chip values in BB.
A dropped-action count makes sequence truncation explicit.
"""
import math
from .opponent_features_v2 import (CLASSES, DECK, ROUND_SIZE, ROUND_OFFSET, cards,
    category, round_features, persistent_board_cache)

SCHEMA = 'opponent-v3'
ACTION_ENCODING = 'ordered-last-64-actions: presence, actor8, street4, type4, street-total/BB, paid/BB, call-before/BB, pot-after/BB, remaining-after/BB, all-in; dropped-count'
ACTION_OFFSET = ROUND_OFFSET + 4*ROUND_SIZE
MAX_ACTIONS = 64
ACTION_TYPES = ('check','call','raise','fold')
EVENT_SIZE = 1 + 8 + 4 + 4 + 6
ACTION_SIZE = MAX_ACTIONS*EVENT_SIZE + 1
BASE_SIZE = ACTION_OFFSET + ACTION_SIZE
CONTEXT_SIZE = 1 + BASE_SIZE + 52 + len(CLASSES)
INPUT_SIZE = BASE_SIZE + 3*CONTEXT_SIZE


def public_features(street, target, stacks, remaining, bets, folded, blinds,
                    pot, board, events, bb):
    n = len(stacks)
    pad = lambda values: list(values)+[0.]*(8-n)
    visible = set(cards(board))
    action_features = []
    for event in events[-MAX_ACTIONS:]:
        if len(event) != EVENT_SIZE:
            raise ValueError('Invalid v3 action event')
        action_features += list(event)
    action_features += [0.]*(MAX_ACTIONS*EVENT_SIZE-len(action_features))
    action_features += [float(max(0,len(events)-MAX_ACTIONS))]
    features = ([float(i == street) for i in range(4)]
        + [float(i == target) for i in range(8)]
        + [float(i < n) for i in range(8)]
        + pad(s/bb for s in stacks)+pad(s/bb for s in remaining)
        + pad(s/bb for s in bets)+pad(map(float,folded))
        + pad(abs(b)/bb for b in blinds)
        + [pot/bb,max(0.,max(bets)-bets[target])/bb,n/8]
        + [float(c in visible) for c in DECK]
        + round_features(board)+action_features)
    if len(features) != BASE_SIZE or not all(math.isfinite(v) for v in features):
        raise ValueError('Invalid v3 public features')
    return features


def with_context(current, history):
    if len(current) != BASE_SIZE:
        raise ValueError('Invalid v3 current feature count')
    result = list(current)
    for previous in list(history)[-3:][::-1]:
        if len(previous) != CONTEXT_SIZE-1:
            raise ValueError('Context belongs to a different feature schema')
        result += [1.] + list(previous)
    return result+[0.]*(INPUT_SIZE-len(result))


def historical_record(public, hole, label):
    known = set(cards(hole))
    return list(public)+[float(c in known) for c in DECK]+[float(i == label) for i in range(len(CLASSES))]


def hand_samples(hand, history):
    """V2 sample timing/labels with ordered, individual public action events.

    Current samples include the observed action. History is keyed by recorded
    player identity and updated only after the entire hand. Only public sm
    reveals can become historical context; private dh cards label samples only.
    """
    stacks = list(map(float,hand['starting_stacks']))
    n = len(stacks)
    if hand.get('variant') != 'NT' or not 2 <= n <= 8:
        return
    players = hand.get('players')
    if not players or len(players) != n or len(set(players)) != n:
        return
    blinds = list(map(float,hand['blinds_or_straddles']))
    if len(blinds) != n:
        raise ValueError('Blind/seat count mismatch')
    if n == 2:
        blinds.reverse()
    bb = max(map(abs,blinds))
    if bb <= 0 or not all(math.isfinite(s) and s > 0 for s in stacks):
        return
    known, revealed = {}, {}
    for line in hand['actions']:
        parts = line.split()
        if parts[:2] == ['d','dh'] and len(parts) == 4:
            seat, text = int(parts[2][1:])-1, parts[3]
            public = False
        elif len(parts) >= 2 and parts[0].startswith('p') and parts[1] == 'sm':
            seat, text = int(parts[0][1:])-1, ''.join(parts[2:])
            public = True
        else:
            continue
        if not 0 <= seat < n:
            raise ValueError('Invalid reveal seat')
        try:
            valid = len(cards(text)) == 2
        except ValueError:
            valid = False
        if valid:
            known[seat] = text
            if public:
                revealed[seat] = text
        elif public:
            revealed.pop(seat,None)
    antes = hand.get('antes',[0]*n)
    if isinstance(antes,(int,float)):
        antes = [antes]*n
    if len(antes) != n:
        raise ValueError('Ante/seat count mismatch')
    bets = [min(abs(b),max(0.,s-float(a))) for s,a,b in zip(stacks,antes,blinds)]
    remaining = [s-min(s,float(a))-b for s,a,b in zip(stacks,antes,bets)]
    pot = sum(s-r for s,r in zip(stacks,remaining))
    folded = [False]*n
    events = []
    street, board = 0, ''

    def refund_uncalled():
        nonlocal pot
        top = max(range(n),key=bets.__getitem__)
        refund = max(0.,bets[top]-max(bets[i] for i in range(n) if i != top))
        bets[top] -= refund
        remaining[top] += refund
        pot -= refund

    for line in hand['actions']:
        parts = line.split()
        if parts[:2] == ['d','db']:
            refund_uncalled()
            street += 1
            if street > 3:
                raise ValueError('Too many streets')
            board += parts[2]
            bets = [0.]*n
            continue
        if not parts or not parts[0].startswith('p') or len(parts) < 2 or parts[1] not in ('f','cc','cbr'):
            continue
        target, action = int(parts[0][1:])-1, parts[1]
        if not 0 <= target < n:
            raise ValueError('Invalid action seat')
        call_before = max(0.,max(bets)-bets[target])
        amount = 0.
        if action == 'f':
            folded[target] = True
            kind = 'fold'
        else:
            if action == 'cbr':
                amount = min(remaining[target],max(0.,float(parts[2])-bets[target]))
                kind = 'raise'
            else:
                amount = min(remaining[target],call_before)
                kind = 'call' if call_before > 0 else 'check'
            bets[target] += amount
            remaining[target] -= amount
            pot += amount
        events.append([1.]+[float(i == target) for i in range(8)]
            + [float(i == street) for i in range(4)]
            + [float(name == kind) for name in ACTION_TYPES]
            + [bets[target]/bb,amount/bb,call_before/bb,pot/bb,remaining[target]/bb,
               float(remaining[target] == 0 and kind in ('call','raise'))])
        if action != 'f' and target in known:
            public = public_features(street,target,stacks,remaining,bets,folded,blinds,pot,board,events,bb)
            yield with_context(public,history.get(players[target],[])),category(known[target],board),target
    if len(board) in (6,8,10):
        refund_uncalled()
        updates = []
        for target,hole in revealed.items():
            public = public_features(street,target,stacks,remaining,bets,folded,blinds,pot,board,events,bb)
            updates.append((players[target],historical_record(public,hole,category(hole,board))))
        for player,record in updates:
            history[player] = (list(history.get(player,[]))+[record])[-3:]
