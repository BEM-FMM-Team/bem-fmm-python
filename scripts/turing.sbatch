#!/usr/bin/env bash
# runs the whole test suite, slow tests included, on 16 cores of wpi's turing
# cluster, 8 pytest workers with 2 threads each. Submit from the repo root on
# a login node:
#
#     module load slurm
#     sbatch scripts/turing.sbatch
#
# output lands in tests-<job id>.out, the 20 slowest tests at the end
#SBATCH --job-name=bemfmm-tests
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=0-02:00:00
#SBATCH --output=tests-%j.out

set -e

yell() { echo "$0: $*" >&2; }
die() { yell "$*"; exit 111; }
try() { "$@" || die "cannot $*"; }

exit_trap() {
  local lc="$BASH_COMMAND" rc=$?
  yell "Command [$lc] exited with code [$rc]"
}

trap exit_trap EXIT

cd "$SLURM_SUBMIT_DIR"
try module load python/3.13.5 uv/0.7.2
# the libxkbcommon module drags in python 3.9 ahead of this one on PATH
python=$(command -v python3)
# pyside6's qtgui links libEGL and libxkbcommon, the nodes only ship libGL.
# Mesa goes last so its newer libxcb comes first
try module load libxkbcommon/1.7.0/5zdbzue mesa/25.0.5/uyltdzh

# 2 threads per worker, so the workers stay inside the cores slurm gave us
workers=$((SLURM_CPUS_PER_TASK / 2))
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1

# same install as scripts/dev.sh plus xdist, redone when pyproject.toml
# changes
if ! cmp -s pyproject.toml .venv/pyproject.toml; then
  rm -rf .venv
  try uv venv --quiet --python "$python" .venv
  try uv pip install --quiet --python .venv/bin/python \
    --index-url https://bem-fmm-team.github.io/simple-index/simple/ \
    --extra-index-url https://pypi.org/simple -e . pytest pytest-xdist==3.8.0
  cp pyproject.toml .venv/pyproject.toml
fi

echo "$(hostname): $SLURM_CPUS_PER_TASK cores, $workers workers"
.venv/bin/python -m pytest -q -p xdist -n "$workers" --durations=20
