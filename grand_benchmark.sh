#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONHASHSEED="${PYTHONHASHSEED:-0}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
if [ -n "${WAI_BENCH_PYTHON:-}" ]; then
    exec "$WAI_BENCH_PYTHON" grand_benchmark.py "$@"
fi
# Use the shared training environment when this checkout lives under waipoker.
for candidate in ../phh-dataset-main/myenv/bin/python .venv/bin/python; do
    if [ -x "$candidate" ] && "$candidate" -c 'import numpy, torch, treys, yaml' >/dev/null 2>&1; then
        exec "$candidate" grand_benchmark.py "$@"
    fi
done
exec python3 grand_benchmark.py "$@"
