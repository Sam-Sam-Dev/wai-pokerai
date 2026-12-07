#!/bin/sh
set -eu

cd "$(dirname "$0")"
export PATH="$PWD/.venv/bin:$PATH"

exec python3 - "${1:-100}" <<'PY'
import ast
import os
from pathlib import Path
import random
import shlex
import sys

try:
    matches = int(sys.argv[1])
except ValueError:
    sys.exit('The match count must be a positive integer.')
if matches < 1:
    sys.exit('The match count must be a positive integer.')

examples = []
for path in Path('examples').glob('*.py'):
    try:
        tree = ast.parse(path.read_text())
    except (SyntaxError, UnicodeError):
        continue
    if any(isinstance(node, ast.FunctionDef) and node.name == 'myAI' for node in tree.body):
        examples.append(str(path))
if len(examples) < 8:
    sys.exit('At least 8 example bots are required.')


bots = ['myAI2.py','myAI.py','myAI1.py'] + examples

bot = ['myAI.py','myAI2.py','myAI1.py','myAI03.py','myAI8.py','myAI9_distilled.py','myAI10_league.py','examples/exploiter.py','examples/player_notes.py','myAIold.py']
bots = ['myAI10_league.py','myAI.py','myAI1.py','myAI2.py']
#bots = ['monte_carlo.py'] + examples
#bots = ['myAI2.py','examples/exploiter.py','examples/player_notes.py','examples/phil_hellmuth.py','myAI.py']
#bots = ['myAI.py','examples/exploiter.py','examples/player_notes.py','myAIold.py','myAI2.py']
#bots = ['myAI.py','examples/raise_by_half_of_stack.py','examples/raise_by_pot.py','examples/call_preflop.py','examples/call.py','examples/bill_chen.py','examples/phil_hellmuth.py','examples/real_play_statistics.py']
bots = ['myAI.py','myAI2.py','myAI1.py','myAI_v2_1_mc.py','myAI_v2_1_no_mc.py','myAI_v3_mc.py','myAI_v3_no_mc.py'] + examples
#bots = ['myAI2.py'] + ['examples/exploiter.py']*7
#bots = ['myAIold2.py','myAIold.py','myAI2.py','myAI.py','myAIrlmps.py','myAIkag.py']
bots = ['myAI_rl6_self_play5k_mc.py','myAI2_no_mc.py']
#bots = ['myAI.py','bots/rl6/myAI_rl6_human_balanced_e04.py']
#bots.remove('examples/exploiter.py')
#bots.remove('examples/player_notes.py')
random.shuffle(bots)
command = ['poker', 'test', str(matches), *bots]
command = ['poker', 'test', str(100), *bots]
command = ['poker', 'test', '--stack', '1200', '--blinds', '2/4', '50', *bots]
#command = ['poker','run',*bots]
print(shlex.join(command), flush=True)
os.execvp('poker', command)
PY





