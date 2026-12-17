"""TES scalp-potential comparison, including electrode-contact facets."""

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np
import typer
from numpy.polynomial.legendre import leggauss
from scipy.spatial import cKDTree

from bemfmm.examples.eeg_sphere import scalp_boundary_monopole_difference
from bemfmm.examples.uniform_field import SPHERE_CONDUCTIVITIES, SPHERE_RADII
from bemfmm.mesh.mesh_tri import GAUSS_RULES, mesh_tri
from bemfmm.model import HeadModel, sphere_index
from scripts.sphere_additional_metrics import COUNTS, save_grid, tes_solution_path
from scripts.sphere_interface_metrics import corrections, tes_surface_potential
from scripts.tes_sphere_report import geometry, validate_reuse_source
from scripts.uniform_sphere_report import fibonacci_directions

SAMPLES = 256
TERMS = 80
CHECK_TERMS = 60


def kernel(directions, target, terms):
    cosine = np.clip(directions @ target, -1, 1)
    return scalp_boundary_monopole_difference(
        SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], cosine, terms=terms
    )


def triangle_points(triangles, order, self_index=None):
    """Flat-triangle averages by tensor Gauss quadrature and a Duffy map."""
    nodes, weights = leggauss(order)
    nodes = (nodes + 1) / 2
    weights = weights / 2
    u, v = np.meshgrid(nodes, nodes, indexing="ij")
    w = np.outer(weights, weights)
    u, v, w = u.ravel(), v.ravel(), w.ravel()
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    points = (
        a[:, None, :]
        + u[None, :, None] * (b - a)[:, None, :]
        + ((1 - u) * v)[None, :, None] * (c - a)[:, None, :]
    )
    weight = 2 * (1 - u) * w
    if self_index is not None:
        triangle = triangles[self_index]
        center = triangle.mean(axis=0)
        wedges = []
        for i in range(3):
            first, second = triangle[i], triangle[(i + 1) % 3]
            wedges.append(
                center
                + u[:, None]
                * ((1 - v)[:, None] * (first - center) + v[:, None] * (second - center))
            )
        return points, weight, np.concatenate(wedges), np.tile(2 * u * w / 3, 3)
    return points, weight, None, None


def integrate_near(triangles, target, order, self_index=None):
    points, weights, self_points, self_weights = triangle_points(
        triangles, order, self_index
    )
    directions = points / np.linalg.norm(points, axis=2)[:, :, None]
    if self_index is not None:
        # The self triangle is integrated separately with the singularity at
        # a Duffy vertex, never at an interior quadrature node.
        directions[self_index] = -target
    values = kernel(directions, target, TERMS) @ weights
    if self_index is not None:
        directions = self_points / np.linalg.norm(self_points, axis=1)[:, None]
        values[self_index] = kernel(directions, target, TERMS) @ self_weights
    return values


def scalp_samples(g):
    facets = np.flatnonzero(g["condout"] == 0)
    _, nearest = cKDTree(g["center"][facets]).query(
        fibonacci_directions(SAMPLES) * SPHERE_RADII[-1]
    )
    rows = facets[nearest]
    if len(np.unique(rows)) != SAMPLES:
        raise ValueError("duplicate TES scalp samples")
    if not all(np.any(g["indicator"][rows] == i) for i in (1, 2)):
        raise ValueError("TES scalp samples must include both electrode contacts")
    return rows


def leadfield(output, g, rows):
    triangles = g["P"][g["t"][g["index"]]]
    coeff, weights, _ = mesh_tri(*GAUSS_RULES[7])
    weights = np.ravel(weights)
    quadrature = np.einsum("pg,npx->ngx", coeff, triangles)
    quadrature /= np.linalg.norm(quadrature, axis=2)[:, :, None]
    target_points = g["center"][rows]
    targets = target_points / np.linalg.norm(target_points, axis=1)[:, None]
    electrode_directions = g["center"][g["index"]]
    electrode_directions /= np.linalg.norm(electrode_directions, axis=1)[:, None]
    facet_width = np.sqrt(g["area"][g["index"]])
    digest = hashlib.sha256()
    for array in (triangles, rows, g["center"][rows]):
        digest.update(np.ascontiguousarray(array).tobytes())
    fingerprint = digest.hexdigest()
    values = []
    for i, (row, target) in enumerate(zip(rows, targets)):
        path = output / f"lead_{i:04d}.npz"
        if path.exists():
            with np.load(path) as saved:
                if str(saved["fingerprint"]) != fingerprint:
                    raise ValueError(f"saved scalp leadfield geometry differs: {path}")
                lead = saved["lead"]
        else:
            cosine = np.clip(quadrature @ target, -1, 1)
            self_facets = np.flatnonzero(g["index"] == row)
            if len(self_facets):
                cosine[self_facets[0]] = -1
            fine = scalp_boundary_monopole_difference(
                SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], cosine, terms=TERMS
            )
            coarse = scalp_boundary_monopole_difference(
                SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], cosine, terms=CHECK_TERMS
            )
            if np.linalg.norm(fine - coarse) > 1e-8 * np.linalg.norm(fine):
                raise RuntimeError(f"scalp series did not converge for sample {i}")
            lead = fine @ weights
            distance = SPHERE_RADII[-1] * np.linalg.norm(
                electrode_directions - target, axis=1
            )
            near = np.flatnonzero(distance < 4 * facet_width)
            if len(near):
                self_index = None
                if len(self_facets):
                    self_index = int(np.flatnonzero(near == self_facets[0])[0])
                low = integrate_near(triangles[near], target, 16, self_index)
                high = integrate_near(triangles[near], target, 32, self_index)
                scale = max(np.linalg.norm(high), np.finfo(float).tiny)
                if np.linalg.norm(high - low) > 1e-5 * scale:
                    low, high = high, integrate_near(triangles[near], target, 64, self_index)
                    if np.linalg.norm(high - low) > 1e-5 * max(np.linalg.norm(high), np.finfo(float).tiny):
                        raise RuntimeError(f"scalp quadrature did not converge for sample {i}")
                lead[near] = high
            lead -= lead.mean()
            temporary = path.with_suffix(".tmp.npz")
            np.savez_compressed(temporary, lead=lead, fingerprint=fingerprint)
            temporary.replace(path)
            print(f"TES scalp reference {i + 1}/{len(rows)}", flush=True)
        if lead.shape != (len(g["index"]),) or not np.all(np.isfinite(lead)):
            raise ValueError(f"invalid scalp leadfield: {path}")
        values.append(lead)
    return np.array(values)


def study_settings(model, sweep):
    return {
        "model_fingerprint": model.fingerprint(),
        "sweep": str(sweep.resolve()),
        "samples": SAMPLES,
        "neighbor_counts": list(COUNTS),
        "series_terms": TERMS,
        "series_check_terms": CHECK_TERMS,
        "far_quadrature_points": 7,
        "near_quadrature_orders": [16, 32, 64],
        "near_facet_widths": 4,
        "quadrature_relative_tolerance": 1e-5,
        "reference": "origin gauge; conditional on numerical electrode currents",
    }


def main(
    output_dir: Path = Path("__output__/tes-scalp-potential"),
    sweep: Path = Path("__output__/tes-sphere-zero-neighbors"),
):
    output_dir.mkdir(parents=True, exist_ok=True)
    model = HeadModel.load(sphere_index(), verbose=False)
    metadata = json.loads((sweep / "metadata.json").read_text())
    if (
        metadata["model_fingerprint"] != model.fingerprint()
        or metadata["field_neighbors"] != list(COUNTS)
        or metadata["potential_neighbors"] != list(COUNTS)
    ):
        raise ValueError("TES sweep does not match model and neighbor grid")
    g = geometry(model)
    source = Path(metadata["reused_results_from"])
    expected = dict(metadata)
    del expected["reused_results_from"]
    validate_reuse_source(source, expected, g)
    rows = scalp_samples(g)
    settings = study_settings(model, sweep)
    settings_path = output_dir / "metadata.json"
    if settings_path.exists() and json.loads(settings_path.read_text()) != settings:
        raise ValueError("saved TES scalp settings do not match")
    if not settings_path.exists():
        settings_path.write_text(json.dumps(settings, indent=2) + "\n")
    np.savez_compressed(output_dir / "samples.npz", rows=rows, indicator=g["indicator"][rows])
    lead = leadfield(output_dir, g, rows)
    pcs = corrections(g["P"], g["t"], g["normals"], g["center"], g["area"], rows)
    grid = np.empty((len(COUNTS), len(COUNTS)))
    for i, potential in enumerate(COUNTS):
        for j, field in enumerate(COUNTS):
            with np.load(tes_solution_path(sweep, source, field, potential)) as saved:
                charge = saved["charge"]
                current = saved["incoming_current_A"]
                residual = float(saved["residual"])
            if (
                charge.shape != (len(g["center"]),)
                or current.shape != (len(g["index"]),)
                or not np.all(np.isfinite(charge))
                or not np.all(np.isfinite(current))
                or np.sum(np.abs(current)) == 0
                or abs(np.sum(current)) > 1e-3 * np.sum(np.abs(current))
                or not np.isfinite(residual) or residual > 1e-6
            ):
                raise ValueError(f"invalid saved TES solution {field}/{potential}")
            numerical = tes_surface_potential(output_dir, field, potential, charge, g, rows) + pcs[i] @ charge
            reference = lead @ current
            denominator = np.linalg.norm(reference)
            if denominator == 0 or not np.all(np.isfinite(numerical)):
                raise ValueError(f"invalid scalp potential for {field}/{potential}")
            grid[i, j] = np.linalg.norm(numerical - reference) / denominator
            print(f"TES scalp metrics {field}/{potential}", flush=True)
    save_grid(
        output_dir, "tes_scalp_potential_error", grid,
        "TES skin–air potential: relative L2 error (%)",
        "256 scalp facets include both electrode contacts; potentials use the origin gauge.\n"
        "Analytical reference is conditional on numerical electrode currents;\n"
        "electrode singularities use converged Duffy quadrature; mesh projection differs.",
        colorbar_label="Relative L2 error (%)",
    )
    print(f"Saved scalp potential results to {output_dir}", flush=True)


if __name__ == "__main__":
    typer.run(main)
