"""
Times every solver preset for TMS and TES on a model at three mesh sizes
(as loaded, each facet split in 4, and in 16) and keeps the step times,
iterations and peak memory of every run, and the memory of every step

    python scripts/paper_benchmark.py run --machine ECE-93
    python scripts/paper_benchmark.py run --machine MAC --refine 0 --refine 1
    python scripts/paper_benchmark.py table benchmark-*.jsonl --csv results.csv

Each run is a process of its own, so its peak memory is its own and one that
runs out of memory is kept as failed instead of stopping the rest. Runs go
to benchmark-<machine>.jsonl, one json line each. Runs already in the file
are skipped, so a stopped benchmark picks up where it was. After a failed
case the larger meshes of that mode and preset are skipped too, delete its
line to try it again. On a machine with 64 GB or less, a case whose
predicted peak memory is more than the RAM is skipped the same way without
solving. The prediction extrapolates the smaller meshes this machine has
run, or starts from MEMORY_GUESS. --index points at another model for a
quick check of the setup, under another machine name, since the coil and
electrodes are placed for the bundled head. run ends with the table of its
machine, table prints it for any number of files and can write the same
numbers as csv, with the peak memory of every step where the runs have it
"""

import csv
import glob
import json
import os
import statistics
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter

import numpy as np
import psutil
import typer
from benchmark import machine, peak_ram

from bemfmm.coils import default_coil
from bemfmm.mesh import (
    mesh_areas,
    mesh_refiner_light,
    mesh_reorient,
    mesh_tricenter,
)
from bemfmm.model import HeadModel, default_index
from bemfmm.solvers import TDCSOptions, TMSOptions, tdcs, tms
from bemfmm.solvers.presets import SOLVER_PRESETS

MODES = ["tms", "tdcs"]
MODE_NAMES = {"tms": "TMS", "tdcs": "TES"}
MESHES = {0: "1:1", 1: "1:4", 2: "1:16"}
# solver steps of the table in the order they run, imprint is tes only. rhs is
# the incident field of the coil or the LU of the electrode blocks. zbemfmm
# computes the potential integrals together with the field integrals
STEPS = {
    "imprint": "imprint",
    "neighbors": "E ints",
    "potential_neighbors": "phi ints",
    "rhs": "rhs",
    "solve": "GMRES",
    "fields": "fields",
}

# first guess of a case's peak memory before this machine has run its
# smaller meshes: MB, then KB per facet, per facet and neighbor integral,
# per facet and potential integral. Fitted to zbemfmm on the head at 1:1 on
# Turing, 1:4 takes up to 16% less per facet and macos up to 1.5 times as
# much. The potential integrals are part of the number per neighbor
MEMORY_GUESS = {"tms": (0, 2.2, 0.0035, 0), "tdcs": (0, 2.4, 0.0235, 0)}

SAMPLER = Path(__file__).with_name("sample_memory.py")

# exit code of a case that was not run since it would not fit in memory
SKIPPED = 3

app = typer.Typer(add_completion=False)


def refined(model, times):
    # mesh_refiner_light stacks the 4 children of every facet as 4 blocks in
    # facet order, so every per facet array repeats 4 times
    for _ in range(times):
        P, t, normals = mesh_refiner_light(model.P, model.t, model.normals)
        # two of the four children come out wound against their parent, the
        # solver reads the vertex order as well as the normals
        t = mesh_reorient(P, t, normals)

        def four(a):
            return np.concatenate([a] * 4)

        model = replace(
            model,
            P=P,
            t=t,
            normals=normals,
            condin=four(model.condin),
            condout=four(model.condout),
            interface=four(model.interface),
            center=mesh_tricenter(P, t),
            area=mesh_areas(P, t),
        )
    return model


def preset_options(mode, preset):
    neighbors, neighbors_p, max_iter, relres = SOLVER_PRESETS[mode][preset]
    if mode == "tms":
        return TMSOptions(num_neighbors=neighbors, iter=max_iter, relres=relres)
    return TDCSOptions(
        num_neighbors=neighbors,
        num_neighbors_p=neighbors_p,
        iter=max_iter,
        relres=relres,
    )


def predicted_peak(runs, mode, preset, facets, options):
    """
    Peak memory in bytes. Extrapolated in facets from the two largest meshes
    of the same mode and preset this machine has run, from MEMORY_GUESS's
    base and one run, or from MEMORY_GUESS alone
    """
    peaks = {}
    for r in runs:
        same = r["status"] == "ok" and (r["mode"], r["preset"]) == (mode, preset)
        if same and r["facets"] < facets:
            peaks.setdefault(r["facets"], []).append(r["peak_ram"])
    points = sorted((f, statistics.median(p)) for f, p in peaks.items())
    if len(points) >= 2:
        (f1, p1), (f2, p2) = points[-2:]
        return p2 + (p2 - p1) / (f2 - f1) * (facets - f2)

    base, per_facet, per_neighbor, per_neighbor_p = MEMORY_GUESS[mode]
    base *= 2**20
    if points and points[-1][1] > base:
        f1, p1 = points[-1]
        return base + (p1 - base) * facets / f1
    neighbors_p = getattr(options, "num_neighbors_p", 0)
    kb = per_facet + per_neighbor * options.num_neighbors + per_neighbor_p * neighbors_p
    return base + facets * kb * 2**10


class StepMemory:
    """
    Memory of this process per solver step: its peak, and what is still held
    when the step ends. progress goes to the solver, a new stage ends the
    step before it. The sampler is a process of its own since lfmm3d holds
    the GIL, a thread here would stand still during the whole call
    """

    def __init__(self, step):
        self.steps = {}
        self.step = step
        self.process_peak = peak_ram()
        self.sampler = subprocess.Popen(
            [sys.executable, str(SAMPLER), str(os.getpid())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def progress(self, stage, *_):
        if stage != self.step:
            self.end_step()
            self.step = stage

    def end_step(self):
        self.sampler.stdin.write("\n")
        self.sampler.stdin.flush()
        peak, end = map(int, self.sampler.stdout.readline().split())
        # the os keeps the exact peak of the whole process, so a step that
        # raised it peaked there. The others only have the samples
        process_peak = peak_ram()
        if process_peak > self.process_peak:
            peak = self.process_peak = process_peak
        self.steps[self.step] = {"peak": peak, "end": end}

    def finish(self):
        self.end_step()
        self.sampler.stdin.close()
        self.sampler.wait()
        return self.steps


def append(path, record):
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")


@app.command()
def case(
    mode: str,
    preset: str,
    refine: int,
    repeat: int,
    out: Path,
    machine_name: str,
    index: Path = None,
):
    """One run, appended to OUT. run calls this in a new process"""
    memory = StepMemory("load")
    start = perf_counter()
    model = refined(HeadModel.load(index or default_index(), verbose=False), refine)
    load = perf_counter() - start

    options = preset_options(mode, preset)
    runs = load_runs(out) if out.exists() else []
    need = predicted_peak(runs, mode, preset, model.num_facets, options)
    have = psutil.virtual_memory().total
    record = {
        "machine": machine_name,
        "mode": mode,
        "preset": preset,
        "refine": refine,
        "repeat": repeat,
    }
    # above 64 GB a case that does not fit is left to fail by itself
    if have <= 64 * 2**30 and need > have:
        status = f"skipped, needs about {need / 2**20:,.0f} MB of {have / 2**20:,.0f}"
        print(status)
        append(out, record | {"status": status, "facets": model.num_facets})
        raise SystemExit(SKIPPED)

    if mode == "tms":
        result = tms.solve(model, [default_coil()], options, memory.progress)
    else:
        result = tdcs.solve(model, tdcs.default_electrodes(), options, memory.progress)
    step_memory = memory.finish()

    timings = {"load": load, **result.info["timings"]}
    append(
        out,
        record
        | {
            "status": "ok",
            "facets": int(result.t.shape[0]),
            "options": asdict(options),
            "iterations": int(result.info["iterations"]),
            "relres": float(result.info["relres"]),
            "timings": timings,
            "peak_ram": peak_ram(),
            "memory": step_memory,
            "predicted_peak": need,
            "host": machine(),
        },
    )


@app.command()
def run(
    machine_name: str = typer.Option(..., "--machine", help="Name in the paper"),
    refine: list[int] = typer.Option([0, 1, 2], help="Times each facet is split in 4"),
    repeats: int = typer.Option(3, help="Runs of each case"),
    index: Path = typer.Option(None, help="Tissue index, the bundled head if left out"),
):
    """Every mode, preset and mesh size, smallest mesh first"""
    out = Path(f"benchmark-{machine_name}.jsonl")
    done = (
        [json.loads(line) for line in out.read_text().splitlines()]
        if out.exists()
        else []
    )
    seen = {(r["mode"], r["preset"], r["refine"], r["repeat"]) for r in done}
    failed = {}
    for r in done:
        if r["status"] != "ok":
            key = (r["mode"], r["preset"])
            failed[key] = min(failed.get(key, r["refine"]), r["refine"])

    # times the solver, not the cache. The runs inherit it
    os.environ["BEMFMM_NO_CACHE"] = "1"
    for key, value in machine().items():
        print(f"{key + ':':<17}{value}")

    for level in sorted(refine):
        for mode in MODES:
            for preset in SOLVER_PRESETS[mode]:
                for repeat in range(repeats):
                    if (mode, preset, level, repeat) in seen:
                        continue
                    if failed.get((mode, preset), level + 1) <= level:
                        continue
                    print(
                        f"\n== {mode} {preset} refine {level} run {repeat + 1}/{repeats}"
                    )
                    cmd = [
                        sys.executable,
                        __file__,
                        "case",
                        mode,
                        preset,
                        str(level),
                        str(repeat),
                        str(out),
                        machine_name,
                    ]
                    if index:
                        cmd += ["--index", str(index)]
                    code = subprocess.run(cmd).returncode
                    if code == SKIPPED:
                        failed[(mode, preset)] = level
                        break
                    if code != 0:
                        record = {
                            "machine": machine_name,
                            "mode": mode,
                            "preset": preset,
                            "refine": level,
                            "repeat": repeat,
                            "status": f"failed with exit code {code}",
                        }
                        append(out, record)
                        failed[(mode, preset)] = level
                        print(f"{mode} {preset} refine {level}: {record['status']}")
                        break

    print(f"\nRuns are in {out}\n")
    print_table(load_runs(out))


def load_runs(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def solver_seconds(run):
    # every solver step, not loading and splitting the mesh
    return sum(v for k, v in run["timings"].items() if k != "load")


def rows(runs):
    """
    One row per machine, mode, preset and mesh with the median over its
    repeats, times in seconds and memory in MB. Failed cases keep their
    status and no numbers, runs from before the memory of every step was
    kept have no peak_mb_<step>
    """
    groups = {}
    for r in runs:
        key = (r["machine"], r["mode"], r["preset"], r["refine"])
        groups.setdefault(key, []).append(r)

    out = []
    for (name, mode, preset, refine), group in groups.items():
        ok = [r for r in group if r["status"] == "ok"]
        row = {
            "machine": name,
            "mode": MODE_NAMES[mode],
            "preset": preset,
            "mesh": MESHES.get(refine, f"refine {refine}"),
            # one failed repeat marks the case, its other runs are not comparable
            "status": next((r["status"] for r in group if r["status"] != "ok"), "ok"),
        }
        if row["status"] == "ok":
            totals = [solver_seconds(r) for r in ok]
            row |= {
                "facets": ok[0]["facets"],
                "runs": len(ok),
                "iterations": round(statistics.median(r["iterations"] for r in ok)),
                "relres": statistics.median(r["relres"] for r in ok),
                **{
                    step: seconds(statistics.median(r["timings"][step] for r in ok))
                    for step in STEPS
                    if step in ok[0]["timings"]
                },
                "total": seconds(statistics.median(totals)),
                "total_sd": seconds(statistics.stdev(totals) if len(totals) > 1 else 0),
                "peak_mb": median_mb(r["peak_ram"] for r in ok),
            }
            sampled = [r["memory"] for r in ok if "memory" in r]
            if sampled:
                row |= {
                    f"peak_mb_{step}": median_mb(m[step]["peak"] for m in sampled)
                    for step in STEPS
                    if step in sampled[0]
                }
        out.append(row)
    return out


def median_mb(values):
    return round(statistics.median(values) / 2**20, 1)


def seconds(value):
    return round(value, 3)


def minutes(value):
    m, s = divmod(round(value, 1), 60)
    return f"{int(m)}:{s:04.1f}"


def print_table(runs):
    hosts = {r["machine"]: r["host"] for r in runs if r["status"] == "ok"}
    for name, host in hosts.items():
        print(f"{name}: {host['CPU']}, {host['Cores']}, {host['RAM']}, {host['OS']}")

    header = ["machine", "mode", "preset", "mesh", "facets", "runs", "iters", "relres"]
    header += list(STEPS.values()) + ["total", "sd", "peak MB"]
    lines = [header]
    found = rows(runs)
    for row in found:
        line = [row["machine"], row["mode"], row["preset"], row["mesh"]]
        if row["status"] != "ok":
            lines.append(line + [row["status"]])
            continue
        line += [f"{row['facets']:,}", str(row["runs"]), str(row["iterations"])]
        line += [f"{row['relres']:.1e}"]
        line += [minutes(row[step]) if step in row else "-" for step in STEPS]
        line += [minutes(row["total"]), minutes(row["total_sd"])]
        lines.append(line + [f"{row['peak_mb']:,.0f}"])

    print("times are medians in minutes:seconds, solver steps only")
    print_columns(lines)

    lines = [header[:4] + list(STEPS.values())]
    for row in found:
        peaks = [row.get(f"peak_mb_{step}") for step in STEPS]
        if any(peaks):
            line = [row["machine"], row["mode"], row["preset"], row["mesh"]]
            lines.append(line + ["-" if p is None else f"{p:,.0f}" for p in peaks])
    if len(lines) > 1:
        print("\npeak MB in every step, medians")
        print_columns(lines)


def print_columns(lines):
    # a failed row only has its status after the mesh
    header = lines[0]
    full = [line for line in lines if len(line) == len(header)]
    widths = [max(len(line[i]) for line in full) for i in range(len(header))]
    for line in lines:
        print("  ".join(cell.rjust(w) for cell, w in zip(line, widths)))


@app.command()
def table(
    patterns: list[str],
    csv_path: Path = typer.Option(None, "--csv", help="Also write the rows here"),
):
    """Medians of every case in one or more run files"""
    # cmd and powershell pass a pattern on as it is
    paths = [p for pattern in patterns for p in sorted(glob.glob(pattern))]
    if not paths:
        raise SystemExit(f"no run files match {' '.join(patterns)}")
    runs = [r for path in paths for r in load_runs(path)]
    print_table(runs)
    if csv_path:
        found = rows(runs)
        fields = ["machine", "mode", "preset", "mesh", "status", "facets", "runs"]
        fields += ["iterations", "relres", *STEPS, "total", "total_sd", "peak_mb"]
        fields += [f"peak_mb_{step}" for step in STEPS]
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fields)
            writer.writeheader()
            writer.writerows(found)
        print(f"\nWrote {csv_path}, times in seconds")


if __name__ == "__main__":
    app()
