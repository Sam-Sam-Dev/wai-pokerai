"""Compare classifier swaps in the myAI2 policy on matched WAI deals and decisions."""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys

import torch
from torch import nn

from grand_benchmark import ROOT, load_bot, summarize
from poker.internals.rules import Rules
from poker.internals.tournament import Tournament

sys.path.insert(0, str(ROOT.parent/'phh-dataset-main'))
from evaluate_opponent_v2 import load
from opponent_features_v2 import ROUND_OFFSET, ROUND_SIZE

LINEUPS = (
    ('examples/bill_chen', 'examples/exploiter'),
    ('examples/phil_hellmuth', 'examples/sklansky_and_malmuth'),
)


class Classifier(nn.Module):
    """Apply validation-fitted calibration before myAI2's existing range construction."""
    def __init__(self, model, checkpoint):
        super().__init__()
        self.model = model
        self.temperature = checkpoint.get('temperature', 1.)
        if not math.isfinite(self.temperature) or self.temperature <= 0:
            raise ValueError('Invalid opponent calibration temperature')
        self.mask = checkpoint.get('mask_board_impossible_classes', False)
        self.register_buffer('mean', checkpoint['mean'])
        self.register_buffer('std', checkpoint['std'])
        self.calls = 0

    def forward(self, x):
        self.calls += len(x)
        logits = self.model(x) / self.temperature
        if self.mask:
            street = x[:, :4] * self.std[:4] + self.mean[:4]
            offsets = ROUND_OFFSET + street.argmax(1, keepdim=True)*ROUND_SIZE + 1
            offsets = offsets + torch.arange(logits.shape[1])
            possible = x.gather(1, offsets)*self.std[offsets] + self.mean[offsets] > .5
            logits = logits.masked_fill(~possible, -1e9)
        return logits


def policy(name, path):
    _, ai = load_bot(name, ROOT/'myAI2.py')
    model, checkpoint = load(path)
    classifier = Classifier(model, checkpoint).eval()
    ai.__globals__.update(_MODEL=classifier, _MEAN=checkpoint['mean'], _STD=checkpoint['std'],
                          MODEL_STATUS=path.name)
    return ai, classifier


def decision(ai, state):
    action = ai(state)
    ns = ai.__globals__
    last = ns['_MEMORIES'][state.my_player.id].last_decision
    count = last.get('simulations', 0)
    return dict(action=repr(action), simulations=count,
                call_ev_bb=last['actions'][0]['ev']/state.big_blind if count else None,
                street=max(0, len(state.community_cards)-2))


def run_match(name, ai, seed, lineup, hands, trace):
    random.seed(seed)
    decisions = []

    def capture(state):
        action = ai(state)
        if trace is not None:
            trace.append(state)
        decisions.append(ai.__globals__['_MEMORIES'][state.my_player.id].last_decision.get('simulations', 0))
        return action

    ais = [(name, capture) if bot == 'candidate' else load_bot(bot, ROOT/f'{bot}.py')
           for bot in lineup]
    rules = Rules()
    rules.hands = hands
    rules.timeout = 1.
    rules.check()
    game = Tournament(ais=ais, rules=rules, seed=seed, table_size=len(lineup))
    game.play()
    return game, decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evaluation', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=2026112907)
    parser.add_argument('--deal-seeds', type=int, default=2)
    parser.add_argument('--hands', type=int, default=12)
    args = parser.parse_args()
    if min(args.hands, args.deal_seeds) < 1:
        parser.error('Pilot limits must be positive')
    args.out.mkdir(parents=True, exist_ok=False)
    evaluation = json.loads((args.evaluation/'evaluation.json').read_text())
    weight = evaluation['best_warm_start']
    paths = {'small': ROOT/'opponent_best_2_w.pth', 'large': ROOT/'opponent_best_3.pth',
             'small_calibrated': args.evaluation/'small_calibrated.pth',
             f'{weight}_calibrated': args.evaluation/f'{weight}_calibrated.pth'}
    rng = random.Random(args.seed)
    results, decisions = [], []
    config = dict(seed=args.seed, hands=args.hands, deal_seeds=args.deal_seeds, lineups=LINEUPS,
                  policy='myAI2.py', policy_sha256=hashlib.sha256((ROOT/'myAI2.py').read_bytes()).hexdigest(),
                  checkpoints={name: dict(path=str(path.resolve()), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                               for name, path in paths.items()})
    (args.out/'config.json').write_text(json.dumps(config, indent=2))
    with (args.out/'matches.jsonl').open('x') as matches, (args.out/'decisions.jsonl').open('x') as states:
        for batch, opponents in enumerate(LINEUPS, 1):
            for _ in range(args.deal_seeds):
                seed = rng.randrange(2**63)
                original = ('candidate', *opponents)
                for seat in range(len(original)):
                    lineup = original[-seat:] + original[:-seat]
                    trace = []
                    for name, path in paths.items():
                        ai, classifier = policy(name, path)
                        game, counts = run_match(name, ai, seed, lineup, args.hands,
                                                 trace if name == 'small' else None)
                        result = dict(suite='rotating', batch=batch, seed=seed, seat=seat, lineup=lineup,
                                      candidate=name, hands=game.hands_played(),
                                      simulations_target=ai.__globals__['SIMULATIONS'],
                                      standings=[asdict(row) for row in game.standings()],
                                      simulation_counts=dict(Counter(counts)), model_calls=classifier.calls)
                        matches.write(json.dumps(result)+'\n')
                        matches.flush()
                        results.append(result)
                    replays = {}
                    for name, path in paths.items():
                        ai, classifier = policy(name, path)
                        replays[name] = [decision(ai, state) for state in trace]
                    for i, state in enumerate(trace):
                        row = dict(batch=batch, seed=seed, seat=seat, index=i,
                                   simulations_target=ai.__globals__['SIMULATIONS'],
                                   by_model={name: rows[i] for name, rows in replays.items()})
                        states.write(json.dumps(row)+'\n')
                        decisions.append(row)
            print(f'Completed lineup {batch}', flush=True)

    summarize(results, args.out)
    full = [row for row in decisions if all(
        action['simulations'] == row['simulations_target'] for action in row['by_model'].values()
    )]
    comparison = {}
    for name in paths:
        games = [match for match in results if match['candidate'] == name]
        standings = [next(r for r in match['standings'] if r['name'] == name) for match in games]
        differences = [row['by_model'][name]['call_ev_bb'] - row['by_model']['small']['call_ev_bb']
                       for row in full]
        comparison[name] = dict(matches=len(games),
                                wins=sum(r['place'] == 1 for r in standings),
                                mean_wai_score=statistics.mean(r['score'] for r in standings),
                                bad_actions=sum(r['errors'] for r in standings),
                                model_calls=sum(match['model_calls'] for match in games),
                                decisions=sum(sum(m['simulation_counts'].values()) for m in games),
                                decisions_below_budget=sum(count for m in games for sims, count
                                                           in m['simulation_counts'].items()
                                                           if sims < m['simulations_target']),
                                action_changes=sum(row['by_model'][name]['action'] != row['by_model']['small']['action']
                                                   for row in full),
                                mean_absolute_call_ev_change_bb=statistics.mean(map(abs, differences)) if full else None)
    (args.out/'comparison.json').write_text(json.dumps(dict(trace_states=len(decisions),
        full_budget_states=len(full), comparison=comparison), indent=2))


if __name__ == '__main__':
    main()
