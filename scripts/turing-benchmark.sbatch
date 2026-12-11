#!/usr/bin/env bash
# runs scripts/paper_benchmark.py on a whole node of wpi's turing cluster,
# every core on the solver. Submit from the repo root on a login node,
# arguments go on to paper_benchmark.py run:
#
#     module load slurm
#     sbatch scripts/turing-benchmark.sbatch
#     sbatch --export=ALL,MACHINE=TUX scripts/turing-benchmark.sbatch --refine 0
#
# runs land in benchmark-$MACHINE.jsonl (TURING when not set), the log with
# the machine and the table in benchmark-<job id>.out. Runs already in the
# jsonl are skipped, so submitting again after the time limit carries on.
# The EPYC-9654 nodes are the biggest cpu only ones in short: 192 cores,
# 1.5 TB (sinfo, 2026-12-09), the only ones that fit TES on the 1:16 mesh
#SBATCH --job-name=bemfmm-benchmark
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --constraint=EPYC-9654
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --time=1-00:00:00
#SBATCH --output=benchmark-%j.out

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

# same install as scripts/dev.sh, redone when pyproject.toml changes
if ! cmp -s pyproject.toml .venv/pyproject.toml; then
  rm -rf .venv
  try uv venv --quiet --python "$(command -v python3)" .venv
  try uv pip install --quiet --python .venv/bin/python \
    --index-url https://bem-fmm-team.github.io/simple-index/simple/ \
    --extra-index-url https://pypi.org/simple -e .
  cp pyproject.toml .venv/pyproject.toml
fi

# fmm3d and cbemfmm are openmp, numpy and scipy use blas threads
export OMP_NUM_THREADS="$SLURM_CPUS_ON_NODE"
export OPENBLAS_NUM_THREADS="$SLURM_CPUS_ON_NODE" MKL_NUM_THREADS="$SLURM_CPUS_ON_NODE"

echo "$(hostname): $SLURM_CPUS_ON_NODE cores, job $SLURM_JOB_ID"
.venv/bin/python scripts/paper_benchmark.py run --machine "${MACHINE:-TURING}" "$@"
