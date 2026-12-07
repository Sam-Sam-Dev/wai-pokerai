from __future__ import annotations

import argparse
import csv
import datetime
import gzip
import importlib.util
import json
import math
import multiprocessing
import queue
import random
import secrets
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from .engine import AI
from .rules import Rules
from .sandbox import IMAGE, Sandbox
from .score import score as score_ai
from .tournament import TABLE_SIZE, Tournament


STARTING_PATH = list(sys.path)  # The module search path from before any bot is loaded, for the window to start with
OPEN_FILES = 4096  # Enough files for every team's container to keep a few open, and the window


def load_ais(specs: list[str], least: int = 2, taken: list[str] = ()) -> list[tuple[str, AI]]:
    # Each spec is a path to a python file with a myAI function, optionally written as NAME=PATH. Names in taken are already used.
    ais = []

    for index, spec in enumerate(specs):
        name, _, path = spec.rpartition("=")
        path = Path(path)
        name = name or path.stem

        if not path.is_file():
            raise SystemExit(f"poker: there is no file at {path}")

        if str(path.parent.resolve()) not in sys.path:
            sys.path.append(str(path.parent.resolve()))  # So that an AI can import files which are next to it

        module_spec = importlib.util.spec_from_file_location(f"poker_ai_{index}", path)

        if module_spec is None:
            raise SystemExit(f"poker: {path} is not a python file")

        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)

        if not callable(getattr(module, "myAI", None)):
            raise SystemExit(f"poker: {path} doesn't have a myAI function")

        used = [*taken, *(other for other, _ in ais)]
        base = name
        number = 2

        while name in used:
            name = f"{base} {number}"
            number += 1

        ais.append((name, module.myAI))

    if len(ais) < least:
        raise SystemExit(f"poker: expected at least {least} AIs, but there were {len(ais)}")

    return ais


@dataclass
class Team:
    # Where a bot came from, so that its result can be recorded against the team's submission on the website
    repo: str
    commit: str


def load_snapshots(folder: str) -> tuple[list[tuple[str, Path]], dict[str, Team]]:
    # Reads the folder which the website's db/download-snapshots.ts makes: a manifest.csv, and a folder for each team's repo
    # at the commit which was picked. Returns each team's name and its myAI.py, and which team each name is.
    # Nothing is loaded, as their code is only ever run in a container unless --no-sandbox says otherwise.
    folder = Path(folder)
    manifest = folder / "manifest.csv"

    if not manifest.is_file():
        raise SystemExit(f"poker: there is no manifest.csv in {folder}. Make the folder with the website's db/download-snapshots.ts")

    with manifest.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    # Teams are shown by who owns their repo, as many repos keep the template's name
    owners = [row["repo"].split("/")[0] for row in rows]
    bots, teams = [], {}

    for row, owner in zip(rows, owners):
        path = folder / row["folder"] / "myAI.py" if row["folder"] else None

        if path is None or not path.is_file():
            print(f"poker: skipping {row['repo']}, as there is no myAI.py in its snapshot", file=sys.stderr)
            continue

        if float(row["score"] or 0) <= 0:
            print(f"poker: skipping {row['repo']}, as none of its bots has passed the tests", file=sys.stderr)
            continue

        name = owner if owners.count(owner) == 1 else row["repo"]
        bots.append((name, path))
        teams[name] = Team(repo=row["repo"], commit=row["commit"])

    return bots, teams


def write_results(path: str, tournament: Tournament, teams: dict[str, Team], seed: int | None):
    # Writes everyone's result, for the website's db/record-round.ts to add to the leaderboard. Players who aren't one
    # of the teams, such as example bots added to make up the numbers, are listed without a repo and aren't recorded.
    complete = tournament.is_over()  # False if it was stopped early, such as by closing the window

    results = {
        "playedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "seed": seed,
        "complete": complete,
        "hands": max(table.hands_played() for table in tournament.tables),
        "players": [
            {
                "name": result.name,
                "repo": teams[result.name].repo if result.name in teams else None,
                "commit": teams[result.name].commit if result.name in teams else None,
                "place": result.place,
                "peakChips": result.peak,
                "score": result.score,
            }
            for result in tournament.standings()
        ],
    }

    Path(path).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"\nResults written to {path}" + ("" if complete else ", but the tournament was stopped before it finished"))


def write_averaged_results(path: str, ranking: list[str], totals: dict[str, dict], teams: dict[str, Team], games: int, seed: int | None, showcase: int | None, multiply: float):
    # Each player's average over many games, ranked by average score, in the same form as write_results so the website's
    # db/record-round.ts can record it as one round. The score is the average times multiply, as averaging pulls everyone's
    # scores together, which takes away from how much the round can change the leaderboard.
    results = {
        "playedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "seed": seed,  # Game n used seed + n - 1
        "complete": True,
        "games": games,
        "multiply": multiply,
        "showcase": showcase,
        "players": [
            {
                "name": name,
                "repo": teams[name].repo if name in teams else None,
                "commit": teams[name].commit if name in teams else None,
                "place": place,
                "score": round(totals[name]["score"] / games * multiply),
                "averageScore": round(totals[name]["score"] / games),
                "peakChips": round(totals[name]["peak"] / games),
                "averagePlace": round(totals[name]["place"] / games, 2),
                "wins": totals[name]["wins"],
            }
            for place, name in enumerate(ranking, start=1)
        ],
    }

    Path(path).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"\nAveraged results written to {path}")


def parse_blinds(text: str) -> tuple[int, int]:
    try:
        small, big = (int(part) for part in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected blinds like 10/20, but got {text}")

    if not 0 < small <= big:
        raise argparse.ArgumentTypeError(f"expected 0 < small blind <= big blind, but got {text}")

    return small, big


def positive(text: str) -> int:
    value = int(text)

    if value <= 0:
        raise argparse.ArgumentTypeError(f"expected a number greater than 0, but got {text}")

    return value


def whole(text: str) -> int:
    value = int(text)

    if value < 0:
        raise argparse.ArgumentTypeError(f"expected a whole number of at least 0, but got {text}")

    return value


def load_rules(args: argparse.Namespace) -> Rules:
    # The rules come from poker/internals/rules.yaml or the file given with --rules, and then the command line can change a few of them
    try:
        rules = Rules(args.rules)

        if args.hands is not None:
            rules.hands = args.hands

        if args.stack is not None:
            rules.stack = args.stack

        bonus = getattr(args, "bonus", None)
        if bonus is not None:
            rules.bonus = bonus

        if args.blinds is not None:
            rules.small_blind, rules.big_blind = args.blinds

        if args.timeout is not None:
            rules.timeout = args.timeout

        rules.check()

    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as e:
        raise SystemExit(f"poker: the rules can't be used: {e}")

    return rules


def new_tournament(args: argparse.Namespace, ais: list[tuple[str, AI]], rules: Rules) -> Tournament:
    if args.seed is not None:
        random.seed(args.seed)  # For AIs which use the random module

    return Tournament(ais=ais, rules=rules, seed=args.seed)


def print_standings(tournament: Tournament):
    tables = len(tournament.tables)
    print(f"Played {tournament.hands_played()} hands" + (f" across {tables} tables" if tables > 1 else ""))

    print(f"    {'Player':<20} {'Chips':>8} {'Peak chips':>11} {'Score':>6}")

    for result in tournament.standings():
        notes = []

        if result.hand is not None:
            notes.append(f"out on hand {result.hand}" + (f" at table {result.table}" if tables > 1 else ""))

        if result.errors:
            notes.append(f"{result.errors} bad actions")

        print(f"{result.place:>2}. {result.name:<20} {result.stack:>8} {result.peak:>11} {result.score:>6}" + (f"  ({', '.join(notes)})" if notes else ""))

    out = tournament.out()

    if out:
        print()
        print("Went out")

        for number, result in enumerate(out, start=1):
            where = f"hand {result.hand}" + (f" at table {result.table}" if tables > 1 else "")
            print(f"{number:>2}. {result.name:<20} {where:<22} finished {ordinal(result.place)} with peak chips of {result.peak}, scoring {result.score}")


def ordinal(number: int) -> str:
    suffix = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def ending(tournament: Tournament) -> list[str]:
    # The lines shown over each table once the tournament is over
    standings = tournament.standings()
    most = standings[0].stack
    leaders = [result.name for result in standings if result.stack == most]
    lines = [f"{leaders[0]} wins with {most:,} chips" if len(leaders) == 1 else f"{' and '.join(leaders)} tie on {most:,} chips"]

    if len(tournament.tables) > 1:
        lines += [f"{ordinal(result.place)}  {result.name}" for result in standings[1:3]]

    return lines


def table_news(tournament: Tournament, rules: Rules, told: dict[int, str], title: str) -> list[tuple]:
    # What to tell the window once a table has nothing more to play, so it can say why after the table's last hand. told is
    # what each table has been told already, and is updated.
    over = tournament.is_over()
    news_for = []

    for table in tournament.tables:
        # A table which is down to one player is still in play, as players may be moved to it, so it stays in the window
        if table.closed:
            news = "closed"
        elif over:
            news = "over"
        elif not table.in_play():
            news = "waiting"
        else:
            continue

        if told.get(table.number) == news:
            continue

        told[table.number] = news

        if news == "closed":
            moved = " and ".join(str(number) for number in table.moved_to)
            news_for.append(("finish", table.number, "TABLE CLOSED", [f"Everyone here moved to table{'s' if len(table.moved_to) > 1 else ''} {moved}"], False, 4.0))
        elif news == "over":
            news_for.append(("finish", table.number, title, ending(tournament), True, None))
        else:
            news_for.append(("finish", table.number, "TABLE FINISHED", [f"All {rules.hands} hands have been played here", "Waiting for the other tables"], True, None))

    return news_for


def end_title(tournament: Tournament) -> str:
    return "MATCH OVER" if len(tournament.tables) == 1 else "TOURNAMENT OVER"


def seating(tournament: Tournament) -> dict[int, list[str]]:
    return {table.number: [seat.name for seat in table.match.seats] for table in tournament.tables}


def play_recorded(tournament: Tournament, rules: Rules) -> dict:
    # Plays a whole tournament without watching it, as Tournament.play does, keeping everything the window would have been
    # sent so that poker replay can show it. Each hand is copied through JSON as it's played, as the replay is saved that way.
    told: dict[int, str] = {}
    title = end_title(tournament)
    game = {"hands": rules.hands, "seating": seating(tournament), "steps": []}

    while not tournament.is_over():
        table = next(table for table in tournament.tables if tournament.may_deal(table))
        hand = json.loads(json.dumps(tournament.play_hand(table)))
        game["steps"].append({"table": table.number, "hand": hand, "news": table_news(tournament, rules, told, title)})

    return game


def most_like(games: list[dict[str, dict]], ranking: list[str]) -> int:
    # The match most like the averages, to show: the one in which the most of the averaged top places finish in exactly those
    # places, and of those, the one whose places are closest to the averages. Counts from 0.
    matching = lambda game: next((count for count, name in enumerate(ranking) if game[name]["place"] != count + 1), len(ranking))
    distance = lambda game: sum(abs(game[name]["place"] - place) for place, name in enumerate(ranking, start=1))
    return min(range(len(games)), key=lambda index: (-matching(games[index]), distance(games[index])))


def load_players(args: argparse.Namespace, rules: Rules) -> tuple[list[tuple[str, AI]], dict[str, Team], Sandbox | None]:
    # The teams from --snapshots, each in a container of its own unless --no-sandbox is given, and any other AIs, which are
    # the organiser's own and run here. Returns the players, which team each is, and the sandbox, to stop when it's over.
    bots, teams = load_snapshots(args.snapshots) if args.snapshots else ([], {})
    sandbox = None

    if bots and not args.no_sandbox:
        sandbox = Sandbox(image=args.image, timeout=rules.timeout, seed=args.seed, logs=Path(args.logs))
        ais = sandbox.start([(name, path.parent, teams[name].repo) for name, path in bots])
    else:
        ais = load_ais([f"{name}={path}" for name, path in bots], least=0)

    ais += load_ais(args.ais, least=0, taken=[name for name, _ in ais])

    if len(ais) < 2:
        if sandbox:
            sandbox.stop()

        raise SystemExit(f"poker: expected at least 2 AIs, but there were {len(ais)}")

    if args.snapshots:
        # Seats are drawn at random, as in a real tournament, and the same seed draws them the same way
        random.Random(args.seed).shuffle(ais)

    return ais, teams, sandbox


def run(args: argparse.Namespace):
    rules = load_rules(args)
    ais, teams, sandbox = load_players(args, rules)

    try:
        watch(args, ais, teams, rules)
    finally:
        if sandbox:
            sandbox.stop()


def watch(args: argparse.Namespace, ais: list[tuple[str, AI]], teams: dict[str, Team], rules: Rules):
    from .render import CONTROLS  # Imported here so that poker test works without a screen
    from .window import Window

    print(f"Controls: {CONTROLS}")
    tournament = new_tournament(args, ais, rules)
    title = end_title(tournament)
    window = Window(total_hands=rules.hands, fullscreen=args.fullscreen, sys_path=STARTING_PATH)
    told: dict[int, str] = {}  # What the window has been told about how each table ended

    def tell_window():
        for command in table_news(tournament, rules, told, title):
            window.send(*command)

    window.start(seating(tournament))
    waiting: list[int] = []  # Tables which are ready for their next hand, in the order they asked

    def deal_to_waiting():
        # The tables play hand for hand, so a table can be ready before it may deal. Every hand played may let another table go.
        dealt = True

        while dealt:
            dealt = False

            for number in list(waiting):
                table = tournament.tables[number - 1]

                if tournament.is_over() or not table.in_play():
                    waiting.remove(number)  # It has nothing more to play, and tell_window says why. A table which is only waiting for players stays.

                elif tournament.may_deal(table):
                    waiting.remove(number)
                    window.send("hand", number, tournament.play_hand(table))
                    tell_window()
                    dealt = True

    try:
        # Each table in the window asks for its next hand once it has shown the last one, and the hand is played just before it is
        # sent. Moving players between tables happens straight after a hand, while every table is between hands. Closing the
        # window ends everything, as ESC always has.
        while window.open:
            event = window.next_event()

            if event is None:
                continue

            number, message = event

            if message == "need":
                if number not in waiting:
                    waiting.append(number)

                deal_to_waiting()

            elif message == "restart":
                tournament = new_tournament(args, ais, rules)
                told = {}
                waiting = []
                window.start(seating(tournament))

    except KeyboardInterrupt:
        print()  # Ctrl+C stops the window, and the results so far are still printed

    finally:
        window.close()

    print_standings(tournament)

    if args.results:
        write_results(args.results, tournament, teams, args.seed)


def test(args: argparse.Namespace):
    rules = load_rules(args)

    if args.workers > 1:
        # Each worker loads every bot for itself, so here only which team is which is needed
        play_matches(args, None, rules, load_snapshots(args.snapshots)[1] if args.snapshots else {})
        return

    ais, teams, sandbox = load_players(args, rules)

    try:
        play_matches(args, ais, rules, teams)
    finally:
        if sandbox:
            sandbox.stop()


def play_match(args: argparse.Namespace, ais: list[tuple[str, AI]], rules: Rules, number: int) -> tuple[dict[str, dict], str]:
    # One match of poker test, counting from 0, and who won it. Its seed deals the cards and draws the seats, so it's the same
    # match whichever worker plays it.
    seed = args.seed + number
    random.seed(seed)  # For AIs which use the random module
    tournament = Tournament(ais=random.Random(seed).sample(sorted(ais, key=lambda ai: ai[0]), len(ais)), rules=rules, seed=seed)

    if args.replays:
        game = play_recorded(tournament, rules)
        (Path(args.replays) / f"game-{number + 1:0{len(str(args.matches))}}.json.gz").write_bytes(gzip.compress(json.dumps({**game, "seed": seed}).encode("utf-8")))
    else:
        tournament.play()

    standings = tournament.standings()
    leaders = sum(1 for result in standings if result.stack == standings[0].stack)  # Who shares the win if the hands run out
    return {
        result.name: {"score": result.score, "peak": result.peak, "chips": result.stack, "place": result.place, "errors": result.errors, "wins": 1 / leaders if result.stack == standings[0].stack else 0.0}
        for result in standings
    }, standings[0].name


def play_share(args: argparse.Namespace, worker: int, results: multiprocessing.Queue):
    # A worker for --workers, in a process of its own: it loads every bot itself, with logs of its own, and plays every
    # --workers'th match, starting from match worker
    args.logs = str(Path(args.logs) / f"worker-{worker + 1}")
    rules = load_rules(args)
    ais, _, sandbox = load_players(args, rules)

    try:
        for number in range(worker, args.matches, args.workers):
            results.put((number, *play_match(args, ais, rules, number)))
    except KeyboardInterrupt:
        pass  # Ctrl+C reaches every worker as well as the main process, which keeps the matches already played
    finally:
        if sandbox:
            sandbox.stop()


def play_matches(args: argparse.Namespace, ais: list[tuple[str, AI]] | None, rules: Rules, teams: dict[str, Team]):
    # Plays many matches without watching, with the seats shuffled every match, and prints everyone's averages. --results
    # writes them for the website, as one round, and --replays keeps every match to show with poker replay. With --workers,
    # that many play at once, which ais is None for, as each worker has bots of its own.
    games: dict[int, dict[str, dict]] = {}  # Each match's result for every AI, by name, by the match's number
    digits = len(str(args.matches))

    if args.replays:
        Path(args.replays).mkdir(parents=True, exist_ok=True)

    started = time.monotonic()

    def played_one(number: int, result: dict[str, dict], winner: str):
        games[number] = result  # All at once, so that stopping with Ctrl+C never counts part of a match

        if args.results or args.replays:
            left = (time.monotonic() - started) / len(games) * (args.matches - len(games))
            print(f"Match {number + 1} of {args.matches}: {winner} won" + (f", about {math.ceil(left / 60)} min left" if left else ""), flush=True)

    try:
        if ais is not None:
            for number in range(args.matches):
                played_one(number, *play_match(args, ais, rules, number))
        else:
            context = multiprocessing.get_context("spawn")
            finished = context.Queue()
            workers = [context.Process(target=play_share, args=(args, worker, finished), daemon=True) for worker in range(args.workers)]

            for worker in workers:
                worker.start()

            try:
                while len(games) < args.matches:
                    try:
                        played_one(*finished.get(timeout=1))
                    except queue.Empty:
                        if not any(worker.is_alive() for worker in workers) and finished.empty():
                            print(f"\npoker: the workers stopped after {len(games)} matches, so the averages are over those", file=sys.stderr)
                            break
            finally:
                for worker in workers:
                    worker.join(timeout=30)  # Each stops its bots' containers

                    if worker.is_alive():
                        worker.terminate()

    except KeyboardInterrupt:
        # Ctrl+C keeps the matches already played, e.g. if a round is running late
        print(f"\nStopped after {len(games)} matches, so the averages are over those")

    played = len(games)

    if not played:
        return

    numbers = sorted(games)
    results = [games[number] for number in numbers]
    totals = {name: {key: sum(game[name][key] for game in results) for key in results[0][name]} for name in results[0]}

    # Best average score first, which is what the competition counts, then best average place
    ranking = sorted(totals, key=lambda name: (-totals[name]["score"], totals[name]["place"]))
    width = max(len(name) for name in totals)
    tables = -(-len(totals) // TABLE_SIZE)
    length = (f"of up to {rules.hands} hands" + (" a table" if tables > 1 else "")) if rules.hands else "played until one AI has every chip"
    print(f"{played} matches {length}" + (f", starting on {tables} tables" if tables > 1 else ""))
    print(f"{'AI':<{width}}  {'Avg score':>9}  {'Won':>6}  {'Avg chips':>9}  {'Avg place':>9}  {'Bad actions':>11}")

    for name in ranking:
        total = totals[name]
        print(f"{name:<{width}}  {total['score'] / played:>9.1f}  {total['wins'] / played:>6.1%}  {total['chips'] / played:>9.1f}  {total['place'] / played:>9.2f}  {total['errors']:>11}")

    showcase = numbers[most_like(results, ranking)] if args.replays else None

    if showcase is not None:
        print(f"\nThe match most like the averages is match {showcase + 1}. Show it with:")
        print(f"  poker replay {Path(args.replays) / f'game-{showcase + 1:0{digits}}.json.gz'}")

    if args.results:
        write_averaged_results(args.results, ranking, totals, teams, played, args.seed, None if showcase is None else showcase + 1, args.multiply)


def replay(args: argparse.Namespace):
    # Shows a match kept by poker test --replays, exactly as it was played. The tables play hand for hand, as in poker run.
    from .render import CONTROLS
    from .window import Window

    try:
        game = json.loads(gzip.decompress(Path(args.file).read_bytes()))
        tables = {int(number): names for number, names in game["seating"].items()}  # JSON keeps the table numbers as text
        total_hands, steps = game["hands"], game["steps"]
    except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise SystemExit(f"poker: {args.file} isn't a whole match kept by poker test --replays ({type(e).__name__}: {e})")

    print(f"Controls: {CONTROLS}")
    window = Window(total_hands=total_hands, fullscreen=args.fullscreen, sys_path=STARTING_PATH)

    def start() -> tuple[dict[int, list[int]], list[tuple[int, tuple]]]:
        # Each table's hands still to show, by their place in the match, and what the tables are told about how they ended, with
        # the place of the hand after which it was found out
        window.start(tables)
        left = {number: [index for index, step in enumerate(steps) if step["table"] == number] for number in tables}
        return left, [(index, tuple(command)) for index, step in enumerate(steps) for command in step["news"]]

    left, news = start()
    waiting: list[int] = []

    def show_waiting():
        # A table's next hand is shown once every other table has shown the hand before it, as when it was played
        shown = True

        while shown:
            shown = False
            next_hands = [steps[indexes[0]]["hand"]["number"] for indexes in left.values() if indexes]

            for number in list(waiting):
                if not left[number]:
                    waiting.remove(number)
                elif steps[left[number][0]]["hand"]["number"] == min(next_hands):
                    waiting.remove(number)
                    window.send("hand", number, steps[left[number].pop(0)]["hand"])
                    shown = True
                    break

        tell()

    def tell():
        # The tables can ask for their hands in a different order to the one they were played in, so a table is only told how it
        # ended once the hand after which that was found out has been shown, and so have all its own hands from before then.
        # Otherwise it could be told it has closed with a hand still to show, which it would then never ask for.
        unsent = {index for indexes in left.values() for index in indexes}
        held: set[int] = set()  # Tables with news still to come, which keeps what each is told in order

        for item in list(news):
            index, command = item
            table = command[1]

            if table in held or index in unsent or (left.get(table) and left[table][0] < index):
                held.add(table)
            else:
                news.remove(item)
                window.send(*command)

    try:
        while window.open:
            event = window.next_event()

            if event is None:
                continue

            number, message = event

            if message == "need":
                if number not in waiting:
                    waiting.append(number)

                show_waiting()

            elif message == "restart":
                left, news = start()
                waiting = []

    except KeyboardInterrupt:
        print()

    finally:
        window.close()


def score(args: argparse.Namespace):
    (_, ai), = load_ais([args.ai], least=1)
    score_ai(ai, args.output)


def allow_open_files():
    # macOS lets a process have only 256 files open unless it asks for more, which about 60 teams' containers use up by themselves
    try:
        import resource
    except ImportError:
        return  # Windows has no such limit

    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)

    if soft != resource.RLIM_INFINITY and soft < OPEN_FILES:
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (OPEN_FILES if hard == resource.RLIM_INFINITY else min(OPEN_FILES, hard), hard))
        except (ValueError, OSError):
            pass  # The limit stays as it was, which is enough for fewer teams


def main(argv: list[str] | None = None):
    allow_open_files()
    options = argparse.ArgumentParser(add_help=False)
    options.add_argument("--rules", metavar="FILE", help="a yaml file of rules to play by, like poker/internals/rules.yaml. It only needs the rules which are different")
    options.add_argument("--hands", type=whole, help="most hands each table plays, or 0 to play until one AI has every chip, in place of what the rules say")
    options.add_argument("--stack", type=positive, help="chips each AI starts with, in place of what the rules say")
    options.add_argument("--bonus", type=whole, help="the bonus for each place a player finishes above last, in place of what the rules say")
    options.add_argument("--blinds", type=parse_blinds, metavar="SMALL/BIG", help="the blinds at the start, like 10/20, in place of what the rules say")
    options.add_argument("--timeout", type=float, metavar="SECONDS", help="how long an AI gets for each action, or 0 for no limit, in place of what the rules say")

    seeded = argparse.ArgumentParser(add_help=False, parents=[options])
    seeded.add_argument("--seed", type=int, help="deals the same cards as before with this seed. A new random one is used if left out")

    ais_help = f"path to a python file with a myAI function, or NAME=PATH to choose the name it is shown with (at least 2, and more than {TABLE_SIZE} are split between tables)"

    parser = argparse.ArgumentParser(prog="poker", description="Play poker AIs against each other.")
    commands = parser.add_subparsers(dest="command", required=True)

    snapshots = argparse.ArgumentParser(add_help=False)
    snapshots.add_argument("--snapshots", metavar="FOLDER", help="also play every team's bot from a folder made by the website's db/download-snapshots.ts, each in a Docker container of its own")
    snapshots.add_argument("--image", default=IMAGE, help=f"the Docker image to run the teams' bots in ({IMAGE}, which the competitions repo's results/run.sh builds, if left out)")
    snapshots.add_argument("--logs", default="bot-logs", metavar="FOLDER", help="where to keep what each team's bot prints (bot-logs if left out)")
    snapshots.add_argument("--no-sandbox", action="store_true", help="run the teams' bots here instead of in containers. Their code can then do anything you can, so only use this for bots you trust")

    run_parser = commands.add_parser("run", parents=[seeded, snapshots], help="play a match and watch it, with every table in one window")
    run_parser.add_argument("ais", nargs="*", metavar="AI", help=ais_help)
    run_parser.add_argument("--results", metavar="FILE", help="write everyone's result to this file, for the website's db/record-round.ts")
    run_parser.add_argument("--fullscreen", action="store_true", help="start with the window filling the screen")
    run_parser.set_defaults(function=run)

    test_parser = commands.add_parser("test", parents=[seeded, snapshots], help="play many matches without watching and print the results")
    test_parser.add_argument("matches", type=positive, help="how many matches to play")
    test_parser.add_argument("ais", nargs="*", metavar="AI", help=ais_help)
    test_parser.add_argument("--results", metavar="FILE", help="write everyone's averages to this file, for the website's db/record-round.ts to record as one round")
    test_parser.add_argument("--replays", metavar="FOLDER", help="keep every match in this folder to show with poker replay, and say which is most like the averages")
    test_parser.add_argument("--workers", type=positive, default=1, metavar="N", help="play this many matches at once, each with its own copy of every bot, to use more of the computer")
    test_parser.add_argument("--multiply", type=float, default=1.0, metavar="N", help="multiply everyone's average by this in --results, as the last two rounds do")
    test_parser.set_defaults(function=test)

    replay_parser = commands.add_parser("replay", help="show a match kept by poker test --replays")
    replay_parser.add_argument("file", metavar="FILE", help="a match from the --replays folder, like game-037.json.gz")
    replay_parser.add_argument("--fullscreen", action="store_true", help="start with the window filling the screen")
    replay_parser.set_defaults(function=replay)

    score_parser = commands.add_parser("score", help="score an AI as the competition does when you push, and write the score to a file")
    score_parser.add_argument("ai", nargs="?", default="myAI.py", metavar="AI", help="path to a python file with a myAI function (myAI.py if left out)")
    score_parser.add_argument("--output", default="score.txt", metavar="FILE", help="where to write the score (score.txt if left out)")
    score_parser.set_defaults(function=score)

    args = parser.parse_args(argv)

    if "seed" in args and args.seed is None:
        # Every match has a seed, so that it can be played again, and a random one, as a bot which could guess the seed
        # could shuffle the deck just as the engine does, and know every card
        args.seed = secrets.randbits(63)
        print(f"Seed {args.seed}, which --seed {args.seed} plays again with the same cards", file=sys.stderr)

    args.function(args)


if __name__ == "__main__":
    main()
