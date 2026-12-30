#!/usr/bin/env bash
# runs scripts/paper_benchmark.py on 32 cores and 128 GB of wpi's turing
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
# 128 GB fits every case with zbemfmm, the largest, TES Accurate on the 1:16
# mesh, needs about 70. A case that runs out is kept as failed and not tried
# again until its line is deleted. BEMFMM_ZIG=0, the solver in python, needs
# about 160 GB there
#
# the EPYC-9654 nodes have 192 cores and 1.5 TB (sinfo, 2026-12-09), so the
# times all come from the same cpu
#SBATCH --job-name=bemfmm-benchmark
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --constraint=EPYC-9654
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --time=0-08:00:00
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

# zbemfmm, fmm3d and cbemfmm are openmp, numpy and scipy use blas threads
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
export OPENBLAS_NUM_THREADS="$SLURM_CPUS_PER_TASK" MKL_NUM_THREADS="$SLURM_CPUS_PER_TASK"

echo "$(hostname): $SLURM_CPUS_PER_TASK cores, job $SLURM_JOB_ID"
# the compute nodes have no git to ask
echo "commit $(cat ".git/$(cut -d' ' -f2 .git/HEAD)")"
.venv/bin/python scripts/paper_benchmark.py run --machine "${MACHINE:-TURING}" "$@"
