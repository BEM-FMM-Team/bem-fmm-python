#!/usr/bin/env bash
set -uo pipefail

# runs scripts/paper_benchmark.py with the .venv from run.command, results go
# to benchmark-NAME.jsonl in the repo root, NAME defaults to the host name
# when the first argument is an option
# usage: scripts/benchmark.command ECE-93 --refine 0 --refine 1

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
PYTHON=".venv/bin/python"

pause() {
    # keeps a terminal opened by double clicking readable
    if [ -t 0 ]; then
        read -r -p "press enter to close"
    fi
}

fail() {
    echo
    echo "error: $1"
    pause
    exit 1
}

[ -x "$PYTHON" ] || fail ".venv not found, start run.command once first, it installs everything"

MACHINE="$(hostname -s)"
if [ $# -gt 0 ] && [ "${1#-}" = "$1" ]; then
    MACHINE="$1"
    shift
fi

"$PYTHON" scripts/paper_benchmark.py run --machine "$MACHINE" "$@" || fail "the benchmark exited with an error"
pause
