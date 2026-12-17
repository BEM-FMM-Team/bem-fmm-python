"""Post-process saved EEG and TES sweeps without repeating charge solves."""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import typer
from scipy.spatial import cKDTree

from bemfmm.charge.fmm3d import lfmm3d
from bemfmm.examples.eeg_sphere import centered_dipole_brain_potential
from bemfmm.examples.tes_reciprocity import electrode_voltage_leadfield
from bemfmm.examples.uniform_field import SPHERE_CONDUCTIVITIES, SPHERE_RADII
from bemfmm.model import HeadModel, sphere_index
from scripts.eeg_sphere_neighbors import (
    NEIGHBORS,
    heatmap_text_color,
    load_saved_solutions,
)
from scripts.eeg_sphere_report import CASES, primary_field
from scripts.tes_sphere_report import (
    DIRECTIONS,
    RADII,
    geometry,
    validate_reuse_source,
)
from scripts.uniform_sphere_report import fibonacci_directions

COUNTS = (0, *NEIGHBORS)
BASELINE = 256


def relative_charge_difference(charge, baseline, area):
    charge = np.asarray(charge).ravel()
    baseline = np.asarray(baseline).ravel()
    area = np.asarray(area).ravel()
    if (
        charge.shape != baseline.shape
        or charge.shape != area.shape
        or not np.all(np.isfinite(charge))
        or not np.all(np.isfinite(baseline))
        or not np.all(np.isfinite(area))
        or np.any(area <= 0)
    ):
        raise ValueError("invalid charge or facet areas")
    denominator = np.dot(area, baseline**2)
    if denominator <= 0:
        raise ValueError("charge baseline has zero weighted norm")
    return float(np.sqrt(np.dot(area, (charge - baseline) ** 2) / denominator))


def heatmap(errors, title, caption, colorbar_label="Relative L2 difference (%)"):
    if errors.shape != (len(COUNTS), len(COUNTS)) or not np.all(np.isfinite(errors)):
        raise ValueError("incomplete or invalid metric grid")
    fig, ax = plt.subplots(figsize=(8.5, 11), constrained_layout=True)
    fig.get_layout_engine().set(rect=(0, 0.1, 1, 0.95))
    image = ax.imshow(100 * errors, origin="lower", cmap="jet")
    ticks = np.arange(len(COUNTS))
    ax.set_xticks(ticks, COUNTS)
    ax.set_yticks(ticks, COUNTS)
    ax.set(xlabel="E-field neighbors", ylabel="Potential neighbors", title=title)
    fig.colorbar(image, ax=ax, label=colorbar_label, shrink=0.8)
    for i in ticks:
        for j in ticks:
            value = 100 * errors[i, j]
            ax.text(
                j,
                i,
                f"{value:.2f}",
                ha="center",
                va="center",
                color=heatmap_text_color(image, value),
                fontsize=7,
            )
    fig.text(
        0.5,
        0.04,
        caption
        + "\nZero disables all near-field corrections, including self; positive counts include self.",
        ha="center",
        fontsize=8,
    )
    return fig


def save_grid(output_dir, name, grid, title, caption, colorbar_label=None):
    with (output_dir / f"{name}.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["field_neighbors", "potential_neighbors", "relative_L2"])
        for i, potential in enumerate(COUNTS):
            for j, field in enumerate(COUNTS):
                writer.writerow([field, potential, grid[i, j]])
    fig = heatmap(
        grid, title, caption, colorbar_label or "Relative L2 difference (%)"
    )
    fig.savefig(output_dir / f"{name}.pdf")
    fig.savefig(output_dir / f"{name}.png", dpi=180)
    plt.close(fig)


def voltage_leadfield(output_dir, g, chunk_size=32):
    chunks = []
    for start in range(0, len(g["points"]), chunk_size):
        end = min(start + chunk_size, len(g["points"]))
        path = output_dir / f"voltage_lead_{start:04d}_{end:04d}.npz"
        if path.exists():
            with np.load(path) as saved:
                lead = saved["leadfield"]
        else:
            print(
                f"Analytical potential leadfield: samples {start + 1}–{end}", flush=True
            )
            lead = electrode_voltage_leadfield(
                SPHERE_RADII,
                SPHERE_CONDUCTIVITIES[:-1],
                g["points"][start:end],
                g["P"],
                g["t"][g["index"]],
            )
            temporary = path.with_suffix(".tmp.npz")
            np.savez_compressed(temporary, leadfield=lead)
            temporary.replace(path)
        if lead.shape != (end - start, len(g["index"])) or not np.all(
            np.isfinite(lead)
        ):
            raise ValueError(f"invalid saved potential leadfield: {path}")
        chunks.append(lead)
    return np.concatenate(chunks)


def tes_solution_path(sweep_dir, source_dir, field, potential):
    name = f"field_{field}_potential_{potential}.npz"
    return (sweep_dir if field == 0 or potential == 0 else source_dir) / name


def numerical_brain_potential(charge, center, area, brain_points):
    points = np.vstack((np.zeros((1, 3)), brain_points))
    potential = lfmm3d(
        eps=1e-6,
        sources=center.T,
        charges=charge * area,
        targets=points.T,
        pgt=1,
    ).pottarg
    potential = np.asarray(potential).ravel()
    return potential[1:] - potential[0]


def tes_metrics(output_dir, sweep_dir, model):
    metadata = json.loads((sweep_dir / "metadata.json").read_text())
    if (
        metadata["model_fingerprint"] != model.fingerprint()
        or metadata["field_neighbors"] != list(COUNTS)
        or metadata["potential_neighbors"] != list(COUNTS)
    ):
        raise ValueError("TES sweep does not match the model and neighbor grid")
    g = geometry(model)
    source_dir = Path(metadata["reused_results_from"])
    source_metadata = dict(metadata)
    del source_metadata["reused_results_from"]
    validate_reuse_source(source_dir, source_metadata, g)
    with np.load(sweep_dir / "geometry.npz") as saved:
        if not np.array_equal(saved["brain_points"], g["points"]):
            raise ValueError("TES brain sample locations do not match")
    distance = cKDTree(g["center"]).query(g["points"])[0]
    if np.min(distance) <= 2 * np.mean(np.sqrt(g["area"])):
        raise ValueError("brain potential targets require near-field integration")
    with np.load(tes_solution_path(sweep_dir, source_dir, BASELINE, BASELINE)) as saved:
        baseline = saved["charge"]
    lead = voltage_leadfield(output_dir, g)
    charge_grid = np.empty((len(COUNTS), len(COUNTS)))
    potential_grid = np.empty_like(charge_grid)
    for i, potential in enumerate(COUNTS):
        for j, field in enumerate(COUNTS):
            with np.load(
                tes_solution_path(sweep_dir, source_dir, field, potential)
            ) as saved:
                charge = saved["charge"]
                current = saved["incoming_current_A"]
            if (
                current.shape != (len(g["index"]),)
                or not np.all(np.isfinite(current))
                or np.sum(np.abs(current)) == 0
                or abs(np.sum(current)) > 1e-3 * np.sum(np.abs(current))
            ):
                raise ValueError(
                    f"invalid TES electrode currents for {field}/{potential}"
                )
            charge_grid[i, j] = relative_charge_difference(charge, baseline, g["area"])
            reference = lead @ current
            path = output_dir / f"tes_voltage_{field}_{potential}.npz"
            if path.exists():
                with np.load(path) as saved:
                    numerical = saved["numerical_V"]
                    if not np.allclose(saved["reference_V"], reference, rtol=1e-12):
                        raise ValueError(
                            f"saved TES potential reference differs: {path}"
                        )
            else:
                numerical = numerical_brain_potential(
                    charge, g["center"], g["area"], g["points"]
                )
                np.savez_compressed(path, numerical_V=numerical, reference_V=reference)
            denominator = np.linalg.norm(reference)
            if (
                denominator == 0
                or numerical.shape != (len(g["points"]),)
                or not np.all(np.isfinite(numerical))
            ):
                raise ValueError(f"invalid TES potential for {field}/{potential}")
            potential_grid[i, j] = np.linalg.norm(numerical - reference) / denominator
            print(f"TES metrics {field}/{potential}", flush=True)
    save_grid(
        output_dir,
        "tes_potential_error",
        potential_grid,
        "TES brain potential: relative L2 error (%)",
        "1,280 brain points, equal weight; potentials referenced to the origin.\n"
        "Analytical reciprocity reference is conditional on numerical electrode currents.",
        colorbar_label="Relative L2 error (%)",
    )
    save_grid(
        output_dir,
        "tes_charge_difference",
        charge_grid,
        "TES surface charge: relative L2 difference (%)",
        "Area-weighted over all surface facets; reference is the 256/256 numerical solution.\n"
        "This is a convergence comparison, not an absolute error.",
    )


def eeg_charge_metrics(output_dir, sweep_dir, model):
    metadata = json.loads((sweep_dir / "centered.json").read_text())
    if (
        metadata["model_fingerprint"] != model.fingerprint()
        or metadata["neighbor_counts"] != list(COUNTS)
        or metadata["sample_count"] != 1024
    ):
        raise ValueError("EEG sweep does not match the model and neighbor grid")
    name, position, moment = CASES[0]
    solutions = load_saved_solutions(
        Path(metadata["reused_solutions_from"]), name, position, moment, model
    )
    with np.load(sweep_dir / "centered_field_0.npz") as saved:
        zero_charge = saved["charge"]
    charges = [zero_charge, *[solution[0] for solution in solutions]]
    baseline = charges[COUNTS.index(BASELINE)]
    values = [
        relative_charge_difference(charge, baseline, model.area) for charge in charges
    ]
    grid = np.tile(values, (len(COUNTS), 1))
    save_grid(
        output_dir,
        "eeg_charge_difference",
        grid,
        "EEG surface charge: relative L2 difference (%)",
        "Centered dipole; area-weighted over all facets; numerical 256/256 baseline.\n"
        "Charge is independent of EEG potential-neighbor corrections; not an absolute error.",
    )


def eeg_brain_potential_metrics(output_dir, sweep_dir, model):
    metadata = json.loads((sweep_dir / "centered.json").read_text())
    if (
        metadata["model_fingerprint"] != model.fingerprint()
        or metadata["neighbor_counts"] != list(COUNTS)
    ):
        raise ValueError("EEG sweep does not match the model and neighbor grid")
    name, position, moment = CASES[0]
    solutions = load_saved_solutions(
        Path(metadata["reused_solutions_from"]), name, position, moment, model
    )
    with np.load(sweep_dir / "centered_field_0.npz") as saved:
        zero_charge = saved["charge"]
    charges = [zero_charge, *[solution[0] for solution in solutions]]
    points = (RADII[:, None, None] * fibonacci_directions(DIRECTIONS)[None, :, :]).reshape(-1, 3)
    distances = cKDTree(model.center).query(points)[0]
    if np.min(distances) <= 2 * np.mean(np.sqrt(model.area)):
        raise ValueError("EEG brain potential targets require near-field integration")
    reference = centered_dipole_brain_potential(
        SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], moment, points
    )
    reference -= reference.mean()
    _, primary = primary_field(position, moment, points)
    values = []
    for field, charge in zip(COUNTS, charges):
        numerical = lfmm3d(
            eps=1e-6,
            sources=model.center.T,
            charges=charge * np.ravel(model.area),
            targets=points.T,
            pgt=1,
        ).pottarg
        numerical = np.ravel(numerical) + np.ravel(primary)
        numerical -= numerical.mean()
        if not np.all(np.isfinite(numerical)) or np.linalg.norm(reference) == 0:
            raise ValueError(f"invalid EEG brain potential for field count {field}")
        values.append(np.linalg.norm(numerical - reference) / np.linalg.norm(reference))
        print(f"EEG brain potential: field {field}", flush=True)
    grid = np.tile(values, (len(COUNTS), 1))
    save_grid(
        output_dir,
        "eeg_brain_potential_error",
        grid,
        "EEG brain potential: relative L2 error (%)",
        "Centered dipole; 1,280 brain points, equal weight and average reference.\n"
        "Large voltages near the dipole can dominate the L2 norm.\n"
        "Potential neighbors do not affect these far-from-surface evaluations.",
        colorbar_label="Relative L2 error (%)",
    )


def main(
    output_dir: Path = Path("__output__/sphere-additional-metrics"),
    eeg_sweep: Path = Path("__output__/eeg-sphere-neighbors-zero"),
    tes_sweep: Path = Path("__output__/tes-sphere-zero-neighbors"),
):
    model = HeadModel.load(sphere_index(), verbose=False)
    metadata = {
        "model_fingerprint": model.fingerprint(),
        "eeg_sweep": str(eeg_sweep.resolve()),
        "tes_sweep": str(tes_sweep.resolve()),
        "neighbor_counts": COUNTS,
        "potential_gauge": "origin",
        "charge_reference": "256 field / 256 potential neighbors",
        "analytical_terms": 60,
        "electrode_quadrature": 7,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "metadata.json"
    if path.exists():
        if json.loads(path.read_text()) != json.loads(json.dumps(metadata)):
            raise ValueError("saved post-processing settings do not match")
    else:
        path.write_text(json.dumps(metadata, indent=2) + "\n")
    eeg_charge_metrics(output_dir, eeg_sweep, model)
    eeg_brain_potential_metrics(output_dir, eeg_sweep, model)
    tes_metrics(output_dir, tes_sweep, model)
    print(f"Saved additional metrics to {output_dir}", flush=True)


if __name__ == "__main__":
    typer.run(main)
