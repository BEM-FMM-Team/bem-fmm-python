"""Compare saved sphere solutions on internal interfaces without new solves.

Run: uv run --no-sync python -m scripts.sphere_interface_metrics
"""

import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import typer
from matplotlib.backends.backend_pdf import PdfPages
from scipy.spatial import cKDTree

from bemfmm.charge import potential_neighbor_ints
from bemfmm.charge.fmm3d import lfmm3d
from bemfmm.examples.eeg_sphere import centered_dipole_interface_potential
from bemfmm.examples.tes_reciprocity import electrode_voltage_leadfield
from bemfmm.examples.uniform_field import SPHERE_CONDUCTIVITIES, SPHERE_RADII
from bemfmm.model import HeadModel, sphere_index
from bemfmm.solvers.common import nearest_neighbors
from scripts.eeg_sphere_neighbors import load_saved_solutions, potential_prefix
from scripts.eeg_sphere_report import CASES
from scripts.sphere_additional_metrics import (
    BASELINE,
    COUNTS,
    heatmap,
    relative_charge_difference,
    tes_solution_path,
)
from scripts.tes_sphere_report import geometry, validate_reuse_source
from scripts.uniform_sphere_report import fibonacci_directions

INTERFACES = ("brain–CSF", "CSF–bone", "bone–skin")
SAMPLES = 128
TERMS = 160
CHECK_TERMS = 120
CAPTIONS = {
    "eeg_interface_potential": (
        "Centered dipole; 128 samples per interface; each solution is average referenced.\n"
        "Potential neighbors control interface evaluation; field neighbors control the charge solve.\n"
        "Numerical facet-averaged correction vs analytical projected facet center."
    ),
    "eeg_interface_charge": (
        "Area-weighted charge difference from 256/256; not an absolute error.\n"
        "EEG charge does not depend on potential-neighbor corrections."
    ),
    "tes_interface_potential": (
        "128 samples per interface; origin-referenced potentials.\n"
        "Analytical reciprocity is conditional on numerical electrode currents;\n"
        "potential neighbors apply to both the electrode solve and interface evaluation.\n"
        "Facet-averaged correction vs analytical projected facet center."
    ),
    "tes_interface_charge": (
        "Area-weighted charge difference from 256/256; not an absolute error."
    ),
}


def array_digest(*arrays):
    digest = hashlib.sha256()
    for array in arrays:
        value = np.ascontiguousarray(array)
        digest.update(str(value.shape).encode())
        digest.update(value.dtype.str.encode())
        digest.update(value.tobytes())
    return digest.hexdigest()


def interface_facets(vertices, triangles, center, radius, count=SAMPLES):
    vertices = np.asarray(vertices)
    triangles = np.asarray(triangles)
    center = np.asarray(center)
    radii = np.linalg.norm(vertices[triangles], axis=2)
    facets = np.flatnonzero(np.all(np.abs(radii - radius) < 1e-7, axis=1))
    if len(facets) < count:
        raise ValueError(f"not enough facets at radius {radius}")
    _, nearest = cKDTree(center[facets]).query(fibonacci_directions(count) * radius)
    rows = facets[nearest]
    if len(np.unique(rows)) != count:
        raise ValueError(f"duplicate sample facets at radius {radius}")
    return facets, rows


def sample_geometry(vertices, triangles, center):
    facets, rows = zip(
        *[
            interface_facets(vertices, triangles, center, radius)
            for radius in SPHERE_RADII[:3]
        ]
    )
    rows = np.concatenate(rows)
    points = center[rows]
    points = points / np.linalg.norm(points, axis=1)[:, None]
    points *= np.repeat(SPHERE_RADII[:3], SAMPLES)[:, None]
    return facets, rows, points


def relative_error(numerical, reference):
    numerical = np.asarray(numerical)
    reference = np.asarray(reference)
    denominator = np.linalg.norm(reference)
    if (
        numerical.shape != reference.shape
        or not np.all(np.isfinite(numerical))
        or not np.all(np.isfinite(reference))
        or not np.isfinite(denominator)
        or denominator == 0
    ):
        raise ValueError("invalid potential or zero reference norm")
    return float(np.linalg.norm(numerical - reference) / denominator)


def corrections(vertices, triangles, normals, center, area, rows):
    print("Preparing interface potential corrections", flush=True)
    neighbors = nearest_neighbors(center, max(COUNTS))
    full = potential_neighbor_ints(
        vertices, triangles, normals, center, area, rows, max(COUNTS)
    )
    return [potential_prefix(full, neighbors, rows, count) for count in COUNTS]


def save_results(output, prefix, grids, quantity, caption):
    with (output / f"{prefix}.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "interface", "radius_mm", "field_neighbors",
                "potential_neighbors", "relative_L2",
            ]
        )
        for k, interface in enumerate(INTERFACES):
            for i, potential in enumerate(COUNTS):
                for j, field in enumerate(COUNTS):
                    writer.writerow(
                        [
                            interface, 1000 * SPHERE_RADII[k], field,
                            potential, grids[k, i, j],
                        ]
                    )
    label = "error" if quantity == "potential" else "difference"
    with PdfPages(output / f"{prefix}.pdf") as pdf:
        for k, interface in enumerate(INTERFACES):
            fig = heatmap(
                grids[k],
                f"{prefix.upper().replace('_', ' ')}: relative L2 {label} (%)\n"
                f"{interface}, {1000 * SPHERE_RADII[k]:.0f} mm",
                caption,
                colorbar_label=f"Relative L2 {label} (%)",
            )
            pdf.savefig(fig)
            plt.close(fig)


def eeg_metrics(output, sweep, model):
    metadata = json.loads((sweep / "centered.json").read_text())
    if (
        metadata["model_fingerprint"] != model.fingerprint()
        or metadata["neighbor_counts"] != list(COUNTS)
    ):
        raise ValueError("EEG sweep metadata does not match model or counts")
    name, position, moment = CASES[0]
    solutions = load_saved_solutions(
        Path(metadata["reused_solutions_from"]), name, position, moment, model
    )
    with np.load(sweep / "centered_field_0.npz") as saved:
        zero = (saved["charge"], saved["potential"], float(saved["residual"]))
    solutions = [zero, *solutions]
    facets, rows, points = sample_geometry(model.P, model.t, model.center)
    np.savez_compressed(output / "eeg_samples.npz", facet_indices=rows, points_m=points)
    reference = np.concatenate(
        [
            centered_dipole_interface_potential(
                SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], radius, moment,
                points[k * SAMPLES:(k + 1) * SAMPLES] / radius,
            )
            for k, radius in enumerate(SPHERE_RADII[:3])
        ]
    )
    pcs = corrections(model.P, model.t, model.normals, model.center, model.area, rows)
    charge_grid = np.empty((3, len(COUNTS), len(COUNTS)))
    potential_grid = np.empty_like(charge_grid)
    baseline = solutions[COUNTS.index(BASELINE)][0]
    for j, (charge, base, residual) in enumerate(solutions):
        if not np.isfinite(residual) or residual > 1e-6:
            raise ValueError("invalid saved EEG residual")
        for i, pc in enumerate(pcs):
            numerical = base[rows] + pc @ charge
            for k, group in enumerate(facets):
                subset = slice(k * SAMPLES, (k + 1) * SAMPLES)
                num = numerical[subset] - numerical[subset].mean()
                ref = reference[subset] - reference[subset].mean()
                potential_grid[k, i, j] = relative_error(num, ref)
                charge_grid[k, i, j] = relative_charge_difference(
                    charge[group], baseline[group], np.ravel(model.area)[group]
                )
        print(f"EEG interface metrics: field {COUNTS[j]}", flush=True)
    save_results(
        output, "eeg_interface_potential", potential_grid, "potential",
        CAPTIONS["eeg_interface_potential"],
    )
    save_results(
        output, "eeg_interface_charge", charge_grid, "charge",
        CAPTIONS["eeg_interface_charge"],
    )


def voltage_leadfield(output, g, points):
    chunks = []
    fingerprint = array_digest(points, g["P"], g["t"][g["index"]])
    for start in range(0, len(points), 16):
        end = min(start + 16, len(points))
        path = output / f"tes_interface_lead_{start:04d}_{end:04d}.npz"
        if path.exists():
            with np.load(path) as saved:
                if str(saved["fingerprint"]) != fingerprint:
                    raise ValueError(f"saved leadfield geometry differs: {path}")
                lead = saved["leadfield"]
        else:
            print(f"TES interface reference: samples {start + 1}–{end}", flush=True)
            lead = electrode_voltage_leadfield(
                SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], points[start:end],
                g["P"], g["t"][g["index"]], terms=TERMS, check_terms=CHECK_TERMS,
            )
            temporary = path.with_suffix(".tmp.npz")
            np.savez_compressed(temporary, leadfield=lead, fingerprint=fingerprint)
            temporary.replace(path)
        if lead.shape != (end - start, len(g["index"])) or not np.all(np.isfinite(lead)):
            raise ValueError(f"invalid interface leadfield: {path}")
        chunks.append(lead)
    return np.concatenate(chunks)


def tes_surface_potential(output, field, potential, charge, g, rows):
    path = output / f"tes_surface_potential_{field}_{potential}.npz"
    fingerprint = array_digest(charge, g["center"], g["area"], rows)
    if path.exists():
        with np.load(path) as saved:
            if str(saved["fingerprint"]) != fingerprint:
                raise ValueError(f"saved numerical potential differs: {path}")
            base = saved["potential"]
    else:
        # FMM skips coincident source/target pairs, as in surface evaluation.
        result = lfmm3d(
            eps=1e-6, sources=g["center"].T, charges=charge * g["area"],
            targets=np.vstack((np.zeros((1, 3)), g["center"][rows])).T, pgt=1,
        )
        potential_values = np.ravel(result.pottarg)
        base = potential_values[1:] - potential_values[0]
        temporary = path.with_suffix(".tmp.npz")
        np.savez_compressed(temporary, potential=base, fingerprint=fingerprint)
        temporary.replace(path)
    if base.shape != (len(rows),) or not np.all(np.isfinite(base)):
        raise ValueError(f"invalid numerical surface potential: {path}")
    return base


def tes_metrics(output, sweep, model):
    metadata = json.loads((sweep / "metadata.json").read_text())
    if (
        metadata["model_fingerprint"] != model.fingerprint()
        or metadata["field_neighbors"] != list(COUNTS)
        or metadata["potential_neighbors"] != list(COUNTS)
    ):
        raise ValueError("TES sweep metadata does not match model or counts")
    g = geometry(model)
    source = Path(metadata["reused_results_from"])
    expected = dict(metadata)
    del expected["reused_results_from"]
    validate_reuse_source(source, expected, g)
    facets, rows, points = sample_geometry(g["P"], g["t"], g["center"])
    np.savez_compressed(output / "tes_samples.npz", facet_indices=rows, points_m=points)
    lead = voltage_leadfield(output, g, points)
    pcs = corrections(g["P"], g["t"], g["normals"], g["center"], g["area"], rows)
    with np.load(tes_solution_path(sweep, source, BASELINE, BASELINE)) as saved:
        baseline = saved["charge"]
    charge_grid = np.empty((3, len(COUNTS), len(COUNTS)))
    potential_grid = np.empty_like(charge_grid)
    for i, potential in enumerate(COUNTS):
        for j, field in enumerate(COUNTS):
            with np.load(tes_solution_path(sweep, source, field, potential)) as saved:
                charge = saved["charge"]
                current = saved["incoming_current_A"]
                residual = float(saved["residual"])
            if (
                charge.shape != baseline.shape or not np.all(np.isfinite(charge))
                or current.shape != (len(g["index"]),) or not np.all(np.isfinite(current))
                or np.sum(np.abs(current)) == 0
                or abs(np.sum(current)) > 1e-3 * np.sum(np.abs(current))
                or not np.isfinite(residual) or residual > 1e-6
            ):
                raise ValueError(f"invalid saved TES solution {field}/{potential}")
            numerical = (
                tes_surface_potential(output, field, potential, charge, g, rows)
                + pcs[i] @ charge
            )
            reference = lead @ current
            for k, group in enumerate(facets):
                subset = slice(k * SAMPLES, (k + 1) * SAMPLES)
                potential_grid[k, i, j] = relative_error(numerical[subset], reference[subset])
                charge_grid[k, i, j] = relative_charge_difference(
                    charge[group], baseline[group], g["area"][group]
                )
            print(f"TES interface metrics: {field}/{potential}", flush=True)
    save_results(
        output, "tes_interface_potential", potential_grid, "potential",
        CAPTIONS["tes_interface_potential"],
    )
    save_results(
        output, "tes_interface_charge", charge_grid, "charge",
        CAPTIONS["tes_interface_charge"],
    )


def plot_saved(output, prefix):
    grid = np.full((3, len(COUNTS), len(COUNTS)), np.nan)
    with (output / f"{prefix}.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            k = INTERFACES.index(row["interface"])
            i = COUNTS.index(int(row["potential_neighbors"]))
            j = COUNTS.index(int(row["field_neighbors"]))
            if not np.isnan(grid[k, i, j]) or not np.isclose(
                float(row["radius_mm"]), 1000 * SPHERE_RADII[k]
            ):
                raise ValueError(f"duplicate or invalid interface record in {prefix}")
            grid[k, i, j] = float(row["relative_L2"])
    if not np.all(np.isfinite(grid)) or np.any(grid < 0):
        raise ValueError(f"incomplete interface metrics in {prefix}")
    quantity = "potential" if prefix.endswith("potential") else "charge"
    save_results(output, prefix, grid, quantity, CAPTIONS[prefix])


def main(
    output_dir: Path = Path("__output__/sphere-interface-metrics"),
    eeg_sweep: Path = Path("__output__/eeg-sphere-neighbors-zero"),
    tes_sweep: Path = Path("__output__/tes-sphere-zero-neighbors"),
    plot_only: bool = False,
):
    if plot_only:
        for prefix in CAPTIONS:
            plot_saved(output_dir, prefix)
        return
    output_dir.mkdir(parents=True, exist_ok=True)
    model = HeadModel.load(sphere_index(), verbose=False)
    metadata = {
        "model_fingerprint": model.fingerprint(),
        "eeg_sweep": str(eeg_sweep.resolve()),
        "tes_sweep": str(tes_sweep.resolve()),
        "neighbors": list(COUNTS),
        "samples_per_interface": SAMPLES,
        "tes_series_terms": TERMS,
        "tes_series_check_terms": CHECK_TERMS,
        "tes_quadrature_points": 7,
        "charge_baseline": [BASELINE, BASELINE],
        "eeg_gauge": "average over each interface's sampled facets",
        "tes_gauge": "origin",
    }
    path = output_dir / "metadata.json"
    if path.exists() and json.loads(path.read_text()) != metadata:
        raise ValueError("saved interface settings do not match")
    if not path.exists():
        path.write_text(json.dumps(metadata, indent=2) + "\n")
    eeg_metrics(output_dir, eeg_sweep, model)
    tes_metrics(output_dir, tes_sweep, model)
    print(f"Saved standalone interface comparisons to {output_dir}", flush=True)


if __name__ == "__main__":
    typer.run(main)
