"""Sweep EEG sphere field and potential neighbor counts.

Run: uv run --no-sync python -m scripts.eeg_sphere_neighbors
"""

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import typer
from scipy.sparse import csr_matrix

from bemfmm.model import HeadModel, sphere_index
from bemfmm.solvers.common import (
    apply_contrast,
    field_neighbor_ints,
    nearest_neighbors,
)

if __package__:
    from scripts.eeg_sphere_report import (
        CASES,
        evaluate,
        potential_correction,
        scalp_rows,
        solve_charge,
    )
else:
    from eeg_sphere_report import (
        CASES,
        evaluate,
        potential_correction,
        scalp_rows,
        solve_charge,
    )

NEIGHBORS = (4, 8, 16, 32, 64, 128, 256, 512)


def field_prefix(full_by_source, neighbors, count):
    """Select the first count observation neighbors for each source."""
    n = len(neighbors)
    if count == neighbors.shape[1]:
        return full_by_source.T
    indices = np.ascontiguousarray(neighbors[:, :count]).ravel()
    mask = csr_matrix(
        (
            np.ones(len(indices), dtype=bool),
            indices,
            np.arange(n + 1, dtype=np.int64) * count,
        ),
        shape=(n, n),
    )
    return full_by_source.multiply(mask).T


def potential_prefix(full, neighbors, rows, count, chunk=4096):
    """Select the same source-to-observer neighbor prefixes for scalp rows."""
    if count == neighbors.shape[1]:
        return full
    position = np.full(len(neighbors), -1)
    position[rows] = np.arange(len(rows))
    observers, sources = [], []
    for start in range(0, len(neighbors), chunk):
        mapped = position[neighbors[start : start + chunk, :count]]
        source, rank = np.nonzero(mapped >= 0)
        observers.append(mapped[source, rank])
        sources.append(source + start)
    obs = np.concatenate(observers)
    src = np.concatenate(sources)
    mask = csr_matrix(
        (np.ones(len(src), dtype=bool), (obs, src)),
        shape=full.shape,
    )
    return full.multiply(mask).tocsr()


def heatmap_text_color(image, value):
    red, green, blue, _ = image.cmap(image.norm(value))
    brightness = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return "black" if brightness > 0.5 else "white"


def heatmap(neighbors, errors, case, sample_count=128):
    fig, ax = plt.subplots(figsize=(8.5, 11), constrained_layout=True)
    fig.get_layout_engine().set(rect=(0, 0.1, 1, 0.95))
    image = ax.imshow(100 * errors, origin="lower", cmap="jet", aspect="equal")
    ticks = np.arange(len(neighbors))
    ax.set_xticks(ticks, neighbors)
    ax.set_yticks(ticks, neighbors)
    ax.set_xlabel("E-field neighbors")
    ax.set_ylabel("Potential neighbors")
    ax.set_title(
        f"EEG scalp voltage: relative L2 error (%)\n" f"{case.replace('_', ' ')} dipole"
    )
    fig.colorbar(image, ax=ax, label="Relative L2 voltage error (%)", shrink=0.8)
    for row in range(len(neighbors)):
        for col in range(len(neighbors)):
            ax.text(
                col,
                row,
                f"{100 * errors[row, col]:.2f}",
                ha="center",
                va="center",
                color=heatmap_text_color(image, 100 * errors[row, col]),
                fontsize=8,
            )
    neighbor_description = (
        "Zero disables all near-field corrections, including self; positive counts include self.\n"
        if 0 in neighbors
        else "Neighbor counts include the self facet.\n"
    )
    fig.text(
        0.5,
        0.04,
        f"Each value is relative L2 error (%) over {sample_count} equally weighted scalp samples,\n"
        "after average referencing.\n"
        + neighbor_description
        + "Positive counts are logarithmically sampled; each square is one setting.",
        ha="center",
        fontsize=9,
    )
    return fig


def plot_saved(stem):
    metadata = json.loads(stem.with_suffix(".json").read_text())
    counts = metadata["neighbor_counts"]
    errors = np.full((len(counts), len(counts)), np.nan)
    with stem.with_suffix(".csv").open(newline="") as stream:
        for record in csv.DictReader(stream):
            row = counts.index(int(record["potential_neighbors"]))
            col = counts.index(int(record["field_neighbors"]))
            if np.isfinite(errors[row, col]):
                raise ValueError("duplicate neighbor pair in saved results")
            errors[row, col] = float(record["relative_L2"])
    if not np.all(np.isfinite(errors)):
        raise ValueError("saved sweep is incomplete or contains invalid errors")
    fig = heatmap(counts, errors, metadata["case"], metadata["sample_count"])
    fig.savefig(stem.with_suffix(".pdf"))
    fig.savefig(stem.with_suffix(".png"), dpi=180)
    plt.close(fig)
    return errors


def load_saved_solutions(source_dir, case, position, moment, model):
    metadata = json.loads((source_dir / f"{case}.json").read_text())
    expected = {
        "case": case,
        "position_m": list(position),
        "moment_A_m": list(moment),
        "model_fingerprint": model.fingerprint(),
        "neighbor_counts": list(NEIGHBORS),
        "neighbor_convention": "nearest observation facets per source, including self",
        "neighbor_selection": "prefix of the single 512-neighbor list",
        "field_fmm_precision": 1e-4,
        "potential_fmm_precision": 1e-6,
        "gmres_tolerance": 1e-6,
        "analytical_terms": 60,
    }
    for key, value in expected.items():
        if metadata.get(key) != value:
            raise ValueError(f"saved EEG solutions have incompatible {key}")
    solutions = []
    for count in NEIGHBORS:
        path = source_dir / f"{case}_field_{count}.npz"
        with np.load(path) as data:
            charge, potential, residual = (
                data["charge"],
                data["potential"],
                float(data["residual"]),
            )
        if (
            charge.shape != (len(model.center),)
            or potential.shape != charge.shape
            or not np.all(np.isfinite(charge))
            or not np.all(np.isfinite(potential))
            or not np.isfinite(residual)
            or residual < 0
            or residual > 1e-6
        ):
            raise ValueError(f"invalid EEG charge solution: {path}")
        solutions.append((charge, potential, residual))
    return solutions


def main(
    case: str = "centered",
    output_dir: Path = Path("__output__/eeg-sphere-neighbors"),
    plot_only: bool = False,
    sample_count: int = 128,
    reuse_solutions_from: Path | None = None,
    include_zero: bool = False,
):
    """Run an 8-by-8 convergence sweep for one dipole orientation."""
    stem = output_dir / case
    if plot_only:
        plot_saved(stem)
        print(f"Regenerated heatmap from {stem.with_suffix('.csv')}")
        return
    cases = {name: (position, moment) for name, position, moment in CASES}
    if case not in cases:
        raise typer.BadParameter(f"case must be one of {', '.join(cases)}")
    position, moment = cases[case]
    model = HeadModel.load(sphere_index(), verbose=False)
    if sample_count < 1:
        raise typer.BadParameter("must be positive", param_hint="sample_count")
    if include_zero and reuse_solutions_from is None:
        raise typer.BadParameter(
            "requires --reuse-solutions-from", param_hint="include_zero"
        )
    rows = scalp_rows(model, sample_count)
    counts = (0, *NEIGHBORS) if include_zero else NEIGHBORS

    output_dir.mkdir(parents=True, exist_ok=True)
    if stem.with_suffix(".json").exists():
        raise FileExistsError(
            f"{stem.with_suffix('.json')} already exists; choose a different output "
            "directory or use --plot-only"
        )
    metadata = {
        "case": case,
        "position_m": position,
        "moment_A_m": moment,
        "model_fingerprint": model.fingerprint(),
        "sample_count": len(rows),
        "neighbor_counts": counts,
        "neighbor_convention": "nearest observation facets per source, including self",
        "neighbor_selection": "prefix of the single 512-neighbor list",
        "reference": "unweighted mean of sampled scalp voltages",
        "field_fmm_precision": 1e-4,
        "potential_fmm_precision": 1e-6,
        "gmres_tolerance": 1e-6,
        "analytical_terms": 60,
    }
    if reuse_solutions_from is not None:
        solutions = load_saved_solutions(
            reuse_solutions_from, case, position, moment, model
        )
        metadata["reused_solutions_from"] = str(reuse_solutions_from.resolve())
    else:
        solutions = []
    stem.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    neighbors = nearest_neighbors(model.center, max(NEIGHBORS))
    if reuse_solutions_from is None:
        print("Computing the maximum E-field correction once...", flush=True)
        raw = field_neighbor_ints(
            model.P, model.t, model.normals, model.center, model.area, neighbors
        )
        full_field = apply_contrast(raw, neighbors, model.contrast)
        del raw
        full_field = full_field.T.tocsr()
        for count in NEIGHBORS:
            print(f"E-field neighbors: {count}", flush=True)
            ec = field_prefix(full_field, neighbors, count)
            charge, potential, residual = solve_charge(model, ec, position, moment)
            solutions.append((charge, potential, residual))
            np.savez_compressed(
                output_dir / f"{case}_field_{count}.npz",
                charge=charge,
                potential=potential,
                residual=residual,
            )
            del ec
        del full_field
    else:
        print(f"Reusing {len(solutions)} saved EEG charge solutions.", flush=True)
    if include_zero:
        print("Solving with no E-field corrections...", flush=True)
        n = len(model.center)
        charge, potential, residual = solve_charge(
            model, csr_matrix((n, n)), position, moment
        )
        solutions.insert(0, (charge, potential, residual))
        np.savez_compressed(
            output_dir / f"{case}_field_0.npz",
            charge=charge,
            potential=potential,
            residual=residual,
        )

    print("Computing the maximum scalp potential correction once...", flush=True)
    full_potential = potential_correction(model, rows, max(NEIGHBORS))
    with (
        stem.with_suffix(".csv").open("w", newline="") as summary_file,
        (output_dir / f"{case}_voltages.csv").open("w", newline="") as voltage_file,
    ):
        writer = None
        voltage_writer = csv.writer(voltage_file)
        voltage_writer.writerow(
            [
                "field_neighbors",
                "potential_neighbors",
                "facet_index",
                "direction_x",
                "direction_y",
                "direction_z",
                "analytical_V",
                "numerical_V",
            ]
        )
        for count in counts:
            print(f"Potential neighbors: {count}", flush=True)
            pc = potential_prefix(full_potential, neighbors, rows, count)
            for col, field_count in enumerate(counts):
                charge, potential, residual = solutions[col]
                directions, analytical, numerical, summary = evaluate(
                    model, rows, pc, position, moment, charge, potential, residual
                )
                record = {
                    "field_neighbors": field_count,
                    "potential_neighbors": count,
                    **summary,
                }
                if writer is None:
                    writer = csv.DictWriter(summary_file, fieldnames=list(record))
                    writer.writeheader()
                writer.writerow(record)
                for facet, direction, expected, actual in zip(
                    rows, directions, analytical, numerical
                ):
                    voltage_writer.writerow(
                        [field_count, count, facet, *direction, expected, actual]
                    )
            summary_file.flush()
            voltage_file.flush()
            del pc

    errors = plot_saved(stem)
    print(f"Saved {case} sweep to {output_dir}")
    print(f"Relative L2 at 512/512: {errors[-1, -1]:.3%}")


if __name__ == "__main__":
    typer.run(main)
