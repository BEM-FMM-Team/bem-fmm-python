#!/usr/bin/env bash
# runs scripts/paper_benchmark.py on 32 cores and 256 GB of wpi's turing
# cluster, every core on the solver. Submit from the repo root on a login node,
# arguments go on to paper_benchmark.py run:
#
#     module load slurm
#     sbatch scripts/turing-benchmark.sbatch
#     sbatch --export=ALL,MACHINE=TUX scripts/turing-benchmark.sbatch --refine 0
#
# runs land in benchmark-$MACHINE.jsonl (TURING when not set), the log with
# the machine and the table in benchmark-<job id>.out. Runs already in the
# jsonl are skipped, so submitting again after the time limit carries on.
# 256 GB fits everything up to the 1:4 mesh. TES on the 1:16 mesh needs ~550
# GB (MEMORY_GUESS), and a case that runs out is kept as failed and not tried
# again, so give the 1:16 mesh its own job with the memory it needs:
#
#     sbatch scripts/turing-benchmark.sbatch --refine 0 --refine 1
#     sbatch --mem=600G scripts/turing-benchmark.sbatch --refine 2
#
# the EPYC-9654 nodes have 192 cores and 1.5 TB (sinfo, 2026-12-09), so the
# times all come from the same cpu
#SBATCH --job-name=bemfmm-benchmark
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --constraint=EPYC-9654
#SBATCH --cpus-per-task=32
#SBATCH --mem=256G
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
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
export OPENBLAS_NUM_THREADS="$SLURM_CPUS_PER_TASK" MKL_NUM_THREADS="$SLURM_CPUS_PER_TASK"

echo "$(hostname): $SLURM_CPUS_PER_TASK cores, job $SLURM_JOB_ID"
.venv/bin/python scripts/paper_benchmark.py run --machine "${MACHINE:-TURING}" "$@"
