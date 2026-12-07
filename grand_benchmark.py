#!/usr/bin/env python3
"""Run reproducible WAI tournaments across rotating lineups."""
import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from itertools import combinations
import csv
import json
import math
import multiprocessing
import os
from pathlib import Path
import random
import sys
import time

from poker.internals.poker import load_ais, load_rules, parse_blinds, positive
from poker.internals.rules import Rules
from poker.internals.tournament import Tournament


ROOT = Path(__file__).resolve().parent


def discover():
    # Top-level submissions and standalone challengers, plus both bot folders.
    paths = list(ROOT.glob('*.py'))
    for folder in ('examples', 'bots'):
        paths.extend((ROOT/folder).rglob('*.py'))
    bots = {}
    for path in sorted(paths):
        syntax = ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
        if any(isinstance(node, ast.FunctionDef) and node.name == 'myAI' for node in syntax.body):
            relative = path.relative_to(ROOT)
            bots[relative.with_suffix('').as_posix()] = path
    return bots


def plan(bots, batches, matches, full_field, duels, table_size, seed):
    rng = random.Random(seed)
    pair_counts = Counter()
    seeded_matches = []

    def add(suite, batch, lineup, count):
        for _ in range(count):
            seats = rng.sample(lineup, len(lineup))
            seeded_matches.append((suite, batch, rng.randrange(2**63), seats))

    for batch in range(1, batches+1):
        # Everyone appears once per batch. Prefer combinations that occurred
        # least often in earlier batches.
        remaining = rng.sample(bots, len(bots))
        groups = math.ceil(len(remaining)/table_size)
        for size in range(groups):
            target = math.ceil(len(remaining)/(groups-size))
            group = [remaining.pop()]
            while len(group) < target:
                choice = min(remaining, key=lambda bot: sum(
                    pair_counts[tuple(sorted((bot, peer)))] for peer in group))
                remaining.remove(choice)
                group.append(choice)
            pair_counts.update(tuple(sorted(pair)) for pair in combinations(group, 2))
            add('rotating', batch, group, matches)
    add('full-field', 1, bots, full_field)
    for batch, pair in enumerate(combinations(bots, 2), 1):
        # Pair games share the deal seed and swap seats.
        for _ in range(duels):
            deal = rng.randrange(2**63)
            seeded_matches.extend(('heads-up', batch, deal, list(order))
                                  for order in (pair, pair[::-1]))
    return seeded_matches


def load_bot(name, path):
    return load_ais([f'{name}={path}'], least=1)[0]


def run_match(job, *, rules=None):
    suite, batch, seed, names, paths, table_size, hands, timeout = job
    # Individual tournament IDs are randomized. Clear persistent bot-local
    # notes between matches by loading fresh functions for every tournament.
    random.seed(seed)
    ais = [load_bot(name, paths[name]) for name in names]
    for index, (_, ai) in enumerate(ais):
        namespace = ai.__globals__
        if 'RNG' in namespace:
            import numpy as np
            if isinstance(namespace['RNG'], np.random.Generator):
                namespace['RNG'] = np.random.default_rng([seed, index])
    if rules is None:
        rules = Rules()
        rules.hands = hands
        rules.timeout = timeout
        rules.check()
    game = Tournament(ais=ais, rules=rules, seed=seed, table_size=table_size)
    game.play()
    return dict(suite=suite, batch=batch, seed=seed, lineup=names,
                hands=game.hands_played(), standings=[asdict(row) for row in game.standings()])


def save_csv(path, rows, fields):
    with path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summarize(results, out):
    scores = defaultdict(lambda: [0, 0., 0., 0, 0, 0])
    pairs = defaultdict(lambda: [0, 0])
    batches = defaultdict(lambda: [0, 0., 0, 0])
    for match in results:
        suite = match['suite']
        rows = match['standings']
        n = len(rows)
        top = max(row['stack'] for row in rows)
        ties = sum(row['stack']==top for row in rows)
        for row in rows:
            name = row['name']
            win = (row['stack']==top)/ties
            values = scores[suite, name]
            values[0] += 1
            values[1] += win
            values[2] += (n-row['place'])/(n-1)
            values[3] += row['peak']
            values[4] += row['score']
            values[5] += row['errors']
            bracket = batches[suite,match['batch'],name]
            bracket[0] += 1
            bracket[1] += win
            bracket[2] += row['place']
            bracket[3] += row['errors']
        for a, b in combinations(rows, 2):
            for first, second in ((a,b),(b,a)):
                pair = pairs[suite, first['name'], second['name']]
                pair[0] += 1
                pair[1] += first['place'] < second['place']

    rankings = []
    for (suite, name), (games, wins, place, peak, wai, errors) in scores.items():
        rankings.append(dict(suite=suite, bot=name, appearances=games, wins=round(wins,3),
            win_pct=round(100*wins/games,2), mean_finish_percentile=round(100*place/games,2),
            mean_peak_chips=round(peak/games,2), mean_wai_score=round(wai/games,2),
            bad_actions=errors))
    rankings.sort(key=lambda x: (x['suite'], -x['win_pct'], -x['mean_finish_percentile'], x['bot']))
    save_csv(out/'leaderboard.csv', rankings, ['suite','bot','appearances','wins','win_pct',
            'mean_finish_percentile','mean_peak_chips','mean_wai_score','bad_actions'])
    pair_rows = [dict(suite=s, bot=a, opponent=b, shared_matches=n,
                      finished_ahead=w, ahead_pct=round(100*w/n,2))
                 for (s,a,b),(n,w) in sorted(pairs.items())]
    save_csv(out/'matchups.csv', pair_rows, ['suite','bot','opponent','shared_matches','finished_ahead','ahead_pct'])
    save_csv(out/'batches.csv', [dict(suite=s,batch=b,bot=name,appearances=n,wins=round(w,3),
                avg_place=round(p/n,2),bad_actions=e)
                for (s,b,name),(n,w,p,e) in sorted(batches.items())],
             ['suite','batch','bot','appearances','wins','avg_place','bad_actions'])
    lines = ['# WAI Poker benchmark', '', f'Completed matches: {len(results)}.', '',
             'Ranked by win rate, then by finish percentile. Higher finish percentile is better.',
             'Matchup rates count how often a bot finished ahead when both appeared.',
             'Treat small gaps and sparsely tested pairings as uncertain. The suites report different formats.', '']
    for suite in ('rotating','full-field','heads-up'):
        entries = [row for row in rankings if row['suite']==suite]
        if not entries:
            continue
        lines += [f'## {suite}', '',
                  '| Rank | Bot | Played | Wins | Win % | Finish percentile | Mean WAI score | Bad actions |',
                  '|---:|---|---:|---:|---:|---:|---:|---:|']
        for i, row in enumerate(entries, 1):
            lines.append(f"| {i} | {row['bot']} | {row['appearances']} | {row['wins']} | "
                         f"{row['win_pct']:.2f} | {row['mean_finish_percentile']:.2f} | "
                         f"{row['mean_wai_score']:.2f} | {row['bad_actions']} |")
        lines.append('')
    (out/'report.md').write_text('\n'.join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true', help='Show discovered bot names')
    parser.add_argument('--include', nargs='+', help='Use only these names from --list')
    parser.add_argument('--batches', type=int, default=12, help='Rotating lineup rounds')
    parser.add_argument('--matches', type=int, default=8, help='Matches per lineup per batch')
    parser.add_argument('--full-field', type=int, default=12, help='All-bot tournament count')
    parser.add_argument('--duels', type=int, default=0, help='Seat-swapped deal pairs per bot pairing')
    parser.add_argument('--table-size', type=int, default=8)
    parser.add_argument('--rules', metavar='FILE', help='WAI rules YAML overrides, including antes and blind levels')
    parser.add_argument('--stack', type=positive, help='Starting chips per bot')
    parser.add_argument('--blinds', type=parse_blinds, metavar='SMALL/BIG', help='Opening blinds, for example 10/20')
    parser.add_argument('--hands', type=int, help='Maximum hands per table, 0 uses full matches')
    parser.add_argument('--timeout', type=float, help='Seconds per action')
    parser.add_argument('--workers', type=int, default=min(os.cpu_count() or 1, 6))
    parser.add_argument('--seed', type=int, default=20261123)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    bots = discover()
    if args.list:
        print('\n'.join(bots))
        return
    if args.include:
        missing = set(args.include)-bots.keys()
        if missing:
            parser.error(f'Unknown bots: {sorted(missing)}')
        bots = {name:bots[name] for name in dict.fromkeys(args.include)}
    if len(bots)<2 or not 3<=args.table_size<=8 or args.matches<1 or args.workers<1:
        parser.error('Use at least two bots, a table size of 3–8, and positive matches/workers.')
    if min(args.batches,args.full_field,args.duels)<0:
        parser.error('Match counts must be nonnegative.')
    rules = load_rules(args)
    schedule = plan(list(bots),args.batches,args.matches,args.full_field,args.duels,args.table_size,args.seed)
    if not schedule:
        parser.error('Enable at least one benchmark suite.')
    # Preflight in the worker pool to catch a broken submission
    # before spending time on the tournament schedule.
    out = (args.out or ROOT/'benchmark_results'/time.strftime('grand-%Y%m%d-%H%M%S')).resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = {name:str(path) for name,path in bots.items()}
    (out/'config.json').write_text(json.dumps(dict(vars(args),out=str(out),bots=paths,
                                                 planned_matches=len(schedule),
                                                 hands=rules.hands,timeout=rules.timeout,stack=rules.stack,
                                                 blinds=(rules.small_blind,rules.big_blind),
                                                 effective_rules=vars(rules)),indent=2))
    started = time.monotonic()
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context('spawn'),
                             initializer=worker_setup, initargs=(out,)) as pool:
        for status in pool.map(preflight, paths.items(), chunksize=1):
            if status:
                parser.error(status)
        jobs = ((*match,paths,args.table_size,rules.hands,rules.timeout) for match in schedule)
        print(f'{len(paths)} bots | {len(schedule)} matches | {args.workers} workers | {out}',flush=True)
        with (out/'matches.jsonl').open('w', buffering=1) as raw:
            try:
                for result in pool.map(partial(run_match, rules=rules),jobs,chunksize=1):
                    rows.append(result)
                    print(json.dumps(result), file=raw)
                    if len(rows)%10==0 or len(rows)==len(schedule):
                        print(f'{len(rows)}/{len(schedule)} matches · {time.monotonic()-started:.0f}s',flush=True)
            finally:
                summarize(rows,out)
    print(f'Report: {out/"report.md"}')


def worker_setup(out):
    # Older submissions import the evaluator from its former public path.
    from poker.internals import hand
    sys.modules.setdefault('poker.hand', hand)
    os.environ['POKER_HAND_LOG'] = str(out/'hand_logs'/f'worker-{os.getpid()}.phhs')


def preflight(item):
    name,path = item
    try:
        load_bot(name,path)
    except (Exception, SystemExit) as exc:
        return f'{name}: {type(exc).__name__}: {exc}'
    return None


if __name__=='__main__':
    main()
