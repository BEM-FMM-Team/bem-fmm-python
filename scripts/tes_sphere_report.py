"""TES finite-electrode sphere comparison using analytical EEG reciprocity.

Run: OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 uv run --no-sync python -m scripts.tes_sphere_report
The full 8-by-8 sweep is computationally expensive. Completed solves are saved
and reused when the same command is restarted.
"""

import csv
import json
import os
from pathlib import Path

os.environ["BEMFMM_NO_CACHE"] = "1"

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import typer
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from bemfmm.charge import (
    potential_neighbor_ints,
    surface_field_electric_plain,
    volume_field_electric,
)
from bemfmm.electrode import Electrode
from bemfmm.examples.tes_reciprocity import electrode_leadfield, reciprocal_field
from bemfmm.examples.uniform_field import SPHERE_CONDUCTIVITIES, SPHERE_RADII
from bemfmm.mesh import mesh_areas, mesh_tricenter
from bemfmm.model import HeadModel, facet_contrast, sphere_index
from bemfmm.solvers import tdcs
from bemfmm.solvers.common import field_neighbor_ints, nearest_neighbors
from scripts.eeg_sphere_neighbors import (
    NEIGHBORS,
    field_prefix,
    heatmap_text_color,
    potential_prefix,
)
from scripts.eeg_sphere_report import scalp_rows
from scripts.uniform_sphere_report import add_tissue_boundaries, fibonacci_directions

RADII = np.array([0.002, 0.008, 0.014, 0.020, 0.023])
DIRECTIONS = 256
BASELINE = 128


def montage():
    return [
        Electrode("positive", [0, 0, 0.042], 0.008, 1.0),
        Electrode("negative", [0, 0, -0.042], 0.008, -1.0),
    ]


def geometry(model):
    electrodes = montage()
    P, t, normals, condin, condout, interface, indicator = tdcs.imprint_electrodes(
        model.P,
        model.t,
        model.normals,
        model.condin,
        model.condout,
        model.interface,
        model.tissue_id("skin"),
        np.array([e.center for e in electrodes]),
        np.array([e.effective_radius for e in electrodes]),
        outlines=[e.outline for e in electrodes],
        circular=[True, True],
    )
    center = mesh_tricenter(P, t)
    area = mesh_areas(P, t).ravel()
    index = np.flatnonzero(indicator)
    groups = [np.flatnonzero(indicator == i) for i in (1, 2)]
    contrast = facet_contrast(condin, condout)
    contrast[index] = 1.0
    points = (
        RADII[:, None, None] * fibonacci_directions(DIRECTIONS)[None, :, :]
    ).reshape(-1, 3)
    return {
        "P": P,
        "t": t,
        "normals": normals,
        "condin": condin,
        "condout": condout,
        "interface": interface,
        "indicator": indicator,
        "center": center,
        "area": area,
        "index": index,
        "groups": groups,
        "contrast": contrast,
        "points": points,
    }


def geometry_figure(g):
    fig = plt.figure(figsize=(8.5, 11), constrained_layout=True)
    fig.suptitle("TES model: actual imprinted scalp mesh")
    outer = g["condout"] == 0
    polygons = g["P"][g["t"][outer]] * 1000
    labels = g["indicator"][outer]
    colors = np.empty((len(labels), 4))
    colors[:] = (0.78, 0.80, 0.82, 1)
    colors[labels == 1] = (0.88, 0.22, 0.17, 1)
    colors[labels == 2] = (0.15, 0.39, 0.78, 1)
    for i, elevation in enumerate((55, -55), start=1):
        ax = fig.add_subplot(2, 1, i, projection="3d")
        ax.add_collection3d(
            Poly3DCollection(
                polygons,
                facecolors=colors,
                edgecolors=(0.2, 0.2, 0.2, 0.3),
                linewidths=0.08,
                rasterized=True,
            )
        )
        ax.set(xlim=(-43, 43), ylim=(-43, 43), zlim=(-43, 43))
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elevation, azim=35)
        ax.set_axis_off()
        ax.set_title("View from +z" if elevation > 0 else "View from −z")
    fig.legend(
        handles=[
            Patch(facecolor="#c7cccf", label="Skin"),
            Patch(facecolor="#e0382b", label="Positive electrode (+1 V)"),
            Patch(facecolor="#2663c7", label="Negative electrode (−1 V)"),
        ],
        loc="lower center",
        ncol=3,
        fontsize=9,
    )
    return fig


def sampling_figure(g):
    fig, ax = plt.subplots(figsize=(8.5, 11))
    for radius, color, label in zip(
        SPHERE_RADII * 1000,
        ("#557799", "#7bb3ce", "#c5a176", "#c98770"),
        ("brain", "CSF", "bone", "skin"),
    ):
        ax.add_patch(plt.Circle((0, 0), radius, fill=False, color=color, label=label))
    ax.scatter(
        g["points"][:, 0] * 1000,
        g["points"][:, 2] * 1000,
        s=8,
        alpha=0.65,
        color="#315e9d",
        label="Brain samples (projected)",
    )
    ax.scatter([0, 0], [42, -42], marker="s", color=["red", "blue"], s=25)
    ax.set_aspect("equal")
    ax.set(
        xlim=(-46, 46),
        ylim=(-46, 46),
        xlabel="x (mm)",
        ylabel="z (mm)",
        title=f"Sphere cross-section: {len(g['points'])} projected brain samples",
    )
    ax.legend(fontsize=8, loc="upper right")
    return fig


def radial_statistics(points, reference, numerical):
    error = np.linalg.norm(numerical - reference, axis=1)
    rows = []
    for radius in RADII:
        mask = np.isclose(np.linalg.norm(points, axis=1), radius, atol=1e-12)
        e, r = error[mask], np.linalg.norm(reference[mask], axis=1)
        rows.append(
            {
                "radius_mm": float(radius * 1000),
                "samples": int(mask.sum()),
                "RMSE_V_per_m": float(np.sqrt(np.mean(e**2))),
                "reference_RMS_V_per_m": float(np.sqrt(np.mean(r**2))),
                "relative_L2": float(np.linalg.norm(e) / np.linalg.norm(r)),
                "p95_error_V_per_m": float(np.percentile(e, 95)),
                "max_error_V_per_m": float(np.max(e)),
            }
        )
    return rows


def compute_solution(g, lead, ec, pc):
    c, residual = tdcs.charge_engine(
        normals=g["normals"],
        area=g["area"],
        center=g["center"],
        contrast=g["contrast"],
        condin=g["condin"],
        EC=ec,
        PC=pc,
        indexe=g["index"],
        ElectrodeIndexes=g["groups"],
        voltages=np.array([1.0, -1.0]),
        iter=50,
        relres=1e-6,
        weight=0.5,
        prec=1e-2,
    )
    if not np.isfinite(residual[-1]) or residual[-1] > 1e-6:
        raise RuntimeError(f"TES solve did not converge: {residual[-1]}")
    _, center_field = surface_field_electric_plain(c, g["center"], g["area"], prec=1e-2)
    en = -c / 2 + ec @ c + np.einsum("ij,ij->i", g["normals"], center_field)
    incoming = -en * g["condin"] * g["area"]
    electrode_current = incoming[g["index"]]
    reference = reciprocal_field(lead, electrode_current)
    numerical = volume_field_electric(
        g["points"], c, g["P"], g["t"], g["center"], g["area"], g["normals"], 2, 1e-4
    )
    leakage = np.sum(np.abs(incoming[(g["indicator"] == 0) & (g["condout"] == 0)]))
    return {
        "charge": c,
        "incoming_current_A": electrode_current,
        "reference_V_per_m": reference,
        "numerical_V_per_m": numerical,
        "residual": float(residual[-1]),
        "current_imbalance": float(
            abs(electrode_current.sum()) / np.abs(electrode_current).sum()
        ),
        "non_electrode_leakage_ratio": float(leakage / np.abs(electrode_current).sum()),
    }


def sweep_heatmap(errors, neighbors, sample_count):
    fig, ax = plt.subplots(figsize=(8.5, 11), constrained_layout=True)
    fig.get_layout_engine().set(rect=(0, 0.1, 1, 0.95))
    if len(neighbors) == 1:
        ax.axis("off")
        ax.set_title("TES pilot: one neighbor setting")
        ax.text(
            0.5,
            0.5,
            f"E-field neighbors: {neighbors[0]}\n"
            f"Electrode-potential neighbors: {neighbors[0]}\n\n"
            f"Relative L2 vector-field error: {100 * errors[0, 0]:.2f}%\n\n"
            "One setting only; no convergence sweep was performed.",
            ha="center",
            va="center",
            transform=ax.transAxes,
            linespacing=1.6,
        )
    else:
        image = ax.imshow(100 * errors, origin="lower", cmap="jet")
        ticks = np.arange(len(neighbors))
        ax.set_xticks(ticks, neighbors)
        ax.set_yticks(ticks, neighbors)
        ax.set(
            xlabel="E-field neighbors",
            ylabel="Electrode-potential neighbors",
            title="TES brain electric field: relative L2 vector error (%)",
        )
        fig.colorbar(
            image, ax=ax, label="Relative L2 vector-field error (%)", shrink=0.8
        )
        for i in ticks:
            for j in ticks:
                ax.text(
                    j,
                    i,
                    f"{100 * errors[i, j]:.5f}",
                    ha="center",
                    va="center",
                    color=heatmap_text_color(image, 100 * errors[i, j]),
                    fontsize=8,
                )
    neighbor_description = (
        "Zero disables all near-field corrections, including self; positive counts include self."
        if 0 in neighbors
        else "Neighbor counts include each source facet itself."
    )
    fig.text(
        0.5,
        0.04,
        "Relative L2 = ||numerical − reference|| / ||reference|| over all field components\n"
        f"and {sample_count} equally weighted brain locations. The reference uses numerical currents.\n"
        + neighbor_description
        + "\n"
        "Cell values are percentages; small differences may not change the color visibly.",
        ha="center",
        fontsize=9,
    )
    return fig


def radial_error_figure(radial, baseline_count):
    fig, ax = plt.subplots(figsize=(8.5, 11))
    ax.plot(
        [row["radius_mm"] for row in radial],
        [row["relative_L2"] * 100 for row in radial],
        "o-",
    )
    ax.set(
        xlabel="Radius (mm)",
        ylabel="Relative L2 vector-field error (%)",
        title=f"TES conditional field error by brain radius\n{baseline_count} field / {baseline_count} potential neighbors",
    )
    add_tissue_boundaries(ax)
    ax.grid(alpha=0.25)
    fig.subplots_adjust(bottom=0.3, top=0.75)
    return fig


def make_report(output_dir, g, results, neighbors):
    baseline_count = min(BASELINE, max(neighbors))
    errors = np.empty((len(neighbors), len(neighbors)))
    summaries = []
    for i, potential_count in enumerate(neighbors):
        for j, field_count in enumerate(neighbors):
            data = results[field_count, potential_count]
            ref, num = data["reference_V_per_m"], data["numerical_V_per_m"]
            err = num - ref
            relative = np.linalg.norm(err) / np.linalg.norm(ref)
            errors[i, j] = relative
            summaries.append(
                {
                    "field_neighbors": field_count,
                    "potential_neighbors": potential_count,
                    "relative_L2": float(relative),
                    "vector_RMSE_V_per_m": float(
                        np.sqrt(np.mean(np.sum(err**2, axis=1)))
                    ),
                    "reference_RMS_V_per_m": float(
                        np.sqrt(np.mean(np.sum(ref**2, axis=1)))
                    ),
                    "current_imbalance": float(data["current_imbalance"]),
                    "non_electrode_leakage_ratio": float(
                        data["non_electrode_leakage_ratio"]
                    ),
                    "residual": float(data["residual"]),
                }
            )
    baseline = results[baseline_count, baseline_count]
    radial = radial_statistics(
        g["points"], baseline["reference_V_per_m"], baseline["numerical_V_per_m"]
    )
    for filename, rows in (("summary.csv", summaries), ("radial.csv", radial)):
        with (output_dir / filename).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    with (output_dir / "brain_samples.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "x_m",
                "y_m",
                "z_m",
                "reference_x_V_m",
                "reference_y_V_m",
                "reference_z_V_m",
                "numerical_x_V_m",
                "numerical_y_V_m",
                "numerical_z_V_m",
            ]
        )
        for point, reference, numerical in zip(
            g["points"], baseline["reference_V_per_m"], baseline["numerical_V_per_m"]
        ):
            writer.writerow([*point, *reference, *numerical])
    latex = [
        r"\begin{tabular}{rrrrr}",
        rf"\multicolumn{{5}}{{l}}{{Field neighbors: {baseline_count}; potential neighbors: {baseline_count}}} \\",
        r"\hline",
        r"Radius (mm) & RMSE (V/m) & Reference RMS (V/m) & Relative $L^2$ (\%) & Maximum (V/m) \\",
        r"\hline",
    ]
    for row in radial:
        latex.append(
            f"{row['radius_mm']:.1f} & {row['RMSE_V_per_m']:.4g} & "
            f"{row['reference_RMS_V_per_m']:.4g} & {100 * row['relative_L2']:.3f} & "
            f"{row['max_error_V_per_m']:.4g} " + r"\\"
        )
    latex.extend([r"\hline", r"\end{tabular}", ""])
    (output_dir / "radial.tex").write_text("\n".join(latex))
    fig = sweep_heatmap(errors, neighbors, len(g["points"]))
    fig.savefig(output_dir / "neighbor_heatmap.pdf")
    fig.savefig(output_dir / "neighbor_heatmap.png", dpi=180)
    fig_geometry = geometry_figure(g)
    fig_geometry.savefig(output_dir / "geometry.pdf")
    fig_geometry.savefig(output_dir / "geometry.png", dpi=180)
    fig_samples = sampling_figure(g)
    fig_samples.savefig(output_dir / "sampling_geometry.pdf")
    fig_samples.savefig(output_dir / "sampling_geometry.png", dpi=180)
    fig_radial = radial_error_figure(radial, baseline_count)
    fig_radial.savefig(output_dir / "radial_error.pdf")
    fig_radial.savefig(output_dir / "radial_error.png", dpi=180)
    fig_distribution, axes = plt.subplots(
        2, 1, figsize=(8.5, 11), constrained_layout=True
    )
    differences = baseline["numerical_V_per_m"] - baseline["reference_V_per_m"]
    axes[0].violinplot([differences[:, i] for i in range(3)], showmedians=True)
    axes[1].boxplot(
        [differences[:, i] for i in range(3)],
        tick_labels=["x", "y", "z"],
        whis=(5, 95),
        showfliers=False,
    )
    for ax in axes:
        ax.set_ylabel("Signed field error (V/m)")
        ax.axhline(0, color="black", linewidth=0.7)
        ax.grid(axis="y", alpha=0.2)
    axes[0].set_xticks([1, 2, 3], ["x", "y", "z"])
    axes[0].set_title("Violin: individually scaled densities")
    axes[1].set_title("Boxplot: 5th–95th percentile whiskers")
    fig_distribution.suptitle(
        "TES brain-field errors: numerical − conditional reference\n"
        f"{baseline_count} field / {baseline_count} potential neighbors"
    )
    fig_distribution.savefig(output_dir / "error_distributions.pdf")
    fig_distribution.savefig(output_dir / "error_distributions.png", dpi=180)
    with PdfPages(output_dir / "tes_sphere_report.pdf") as pdf:
        page, ax = plt.subplots(figsize=(8.5, 11))
        ax.axis("off")
        row = next(
            r
            for r in summaries
            if r["field_neighbors"] == baseline_count
            and r["potential_neighbors"] == baseline_count
        )
        ax.text(
            0.03,
            0.95,
            "TES sphere: reciprocity validation",
            fontsize=18,
            weight="bold",
            va="top",
        )
        ax.text(
            0.03,
            0.85,
            f"Two opposite 8 mm electrodes; prescribed voltages +1 V and −1 V.\n"
            f"Brain samples: {len(g['points'])} locations, equal weight.\n"
            f"Baseline: {baseline_count} field and {baseline_count} potential neighbors.\n\n"
            f"Relative L2 vector-field error: {row['relative_L2']:.3%}\n"
            f"Vector RMSE: {row['vector_RMSE_V_per_m']:.5g} V/m\n"
            f"Reference vector RMS: {row['reference_RMS_V_per_m']:.5g} V/m\n"
            f"Current imbalance: {row['current_imbalance']:.3%} of absolute electrode current.\n"
            f"Non-electrode outward-flux magnitude: {row['non_electrode_leakage_ratio']:.3%} "
            "of absolute electrode current.\n\n"
            "Reference uses the numerical current on each electrode facet, so it is\n"
            "conditional and does not independently validate the electrode currents.\n"
            "Projected spherical quadrature and the flat mesh also contribute error.\n"
            "The preset's CSF and bone conductivities are 0.01 and 1.79 S/m.",
            va="top",
            fontsize=10,
            linespacing=1.6,
        )
        pdf.savefig(page)
        plt.close(page)
        table_page, table_ax = plt.subplots(figsize=(8.5, 11))
        table_ax.axis("off")
        table_ax.set_title(
            "Brain-field errors by radius\n"
            f"{baseline_count} field / {baseline_count} potential neighbors",
            fontsize=15,
            pad=20,
        )
        table_ax.table(
            cellText=[
                [
                    f"{r['radius_mm']:.1f}",
                    f"{r['RMSE_V_per_m']:.4g}",
                    f"{r['reference_RMS_V_per_m']:.4g}",
                    f"{100 * r['relative_L2']:.2f}%",
                    f"{r['max_error_V_per_m']:.4g}",
                ]
                for r in radial
            ],
            colLabels=[
                "Radius\n(mm)",
                "Vector RMSE\n(V/m)",
                "Reference RMS\n(V/m)",
                "Relative L2",
                "Max error\n(V/m)",
            ],
            cellLoc="center",
            loc="center",
        ).scale(1, 1.8)
        table_ax.text(
            0.02,
            0.14,
            f"Each radius has {radial[0]['samples']} equally weighted directions. Relative L2 uses\n"
            "the vector error norm divided by the conditional reference norm.",
            transform=table_ax.transAxes,
            fontsize=9,
        )
        for page in (
            fig_geometry,
            fig_samples,
            fig,
            table_page,
            fig_radial,
            fig_distribution,
        ):
            pdf.savefig(page)
        plt.close(table_page)
    for page in (fig_geometry, fig_samples, fig, fig_radial, fig_distribution):
        plt.close(page)


def load_or_compute_leadfield(output_dir, g, chunk_size=32):
    chunks = []
    for start in range(0, len(g["points"]), chunk_size):
        end = min(start + chunk_size, len(g["points"]))
        path = output_dir / f"leadfield_{start:04d}_{end:04d}.npz"
        if path.exists():
            with np.load(path) as saved:
                lead = saved["leadfield"]
        else:
            print(
                f"Computing analytical dipole lead fields {start + 1}–{end}...",
                flush=True,
            )
            lead = electrode_leadfield(
                SPHERE_RADII,
                SPHERE_CONDUCTIVITIES[:-1],
                g["points"][start:end],
                g["P"],
                g["t"][g["index"]],
            )
            temporary = path.with_suffix(".tmp.npz")
            np.savez_compressed(temporary, leadfield=lead)
            temporary.replace(path)
        if lead.shape != (end - start, 3, len(g["index"])) or not np.all(
            np.isfinite(lead)
        ):
            raise ValueError(f"invalid saved TES lead field: {path}")
        chunks.append(lead)
    return np.concatenate(chunks, axis=0)


def validate_reuse_source(source_dir, metadata, g):
    source_metadata = json.loads((source_dir / "metadata.json").read_text())
    expected = dict(metadata)
    expected["field_neighbors"] = [c for c in metadata["field_neighbors"] if c != 0]
    expected["potential_neighbors"] = [
        c for c in metadata["potential_neighbors"] if c != 0
    ]
    if source_metadata != json.loads(json.dumps(expected)):
        raise ValueError("saved TES study settings do not match")
    with np.load(source_dir / "geometry.npz") as saved:
        for key in ("P", "t", "indicator", "area"):
            if not np.array_equal(saved[key], g[key]):
                raise ValueError(f"saved TES geometry has incompatible {key}")
        if not np.array_equal(saved["electrode_indices"], g["index"]):
            raise ValueError("saved TES electrode facets do not match")
        if not np.array_equal(saved["brain_points"], g["points"]):
            raise ValueError("saved TES brain samples do not match")


def main(
    output_dir: Path = Path("__output__/tes-sphere-report"),
    max_neighbors: int = 512,
    include_zero: bool = False,
    reuse_from: Path | None = None,
):
    if max_neighbors not in NEIGHBORS:
        raise typer.BadParameter(
            f"must be one of {NEIGHBORS}", param_hint="max_neighbors"
        )
    counts = tuple(count for count in NEIGHBORS if count <= max_neighbors)
    if include_zero:
        if reuse_from is None:
            raise typer.BadParameter("requires --reuse-from", param_hint="include_zero")
        counts = (0, *counts)
    model = HeadModel.load(sphere_index(), verbose=False)
    scalp_rows(model, count=8)
    g = geometry(model)
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "model_fingerprint": model.fingerprint(),
        "field_neighbors": counts,
        "potential_neighbors": counts,
        "radii_m": RADII.tolist(),
        "directions_per_radius": DIRECTIONS,
        "electrodes": [e.to_dict() for e in montage()],
        "analytical_terms": 60,
        "electrode_quadrature": 7,
        "conditional_reference": "analytical EEG weighted by solved electrode facet currents",
        "neighbor_selection": f"prefix of {max_neighbors} source-to-observer neighbor list",
    }
    if reuse_from is not None:
        validate_reuse_source(reuse_from, metadata, g)
        metadata["reused_results_from"] = str(reuse_from.resolve())
    metadata_path = output_dir / "metadata.json"
    if metadata_path.exists():
        if json.loads(metadata_path.read_text()) != json.loads(json.dumps(metadata)):
            raise ValueError(
                "saved TES study settings do not match; use another output directory"
            )
    else:
        metadata_path.write_text(json.dumps(metadata, indent=2) + "\n")
    np.savez_compressed(
        output_dir / "geometry.npz",
        P=g["P"],
        t=g["t"],
        indicator=g["indicator"],
        area=g["area"],
        electrode_indices=g["index"],
        brain_points=g["points"],
    )
    geometry_figure(g).savefig(output_dir / "geometry.png", dpi=180)
    plt.close("all")
    lead = load_or_compute_leadfield(
        reuse_from if reuse_from is not None else output_dir, g
    )
    print("Computing maximum E-field correction...", flush=True)
    neighbors = nearest_neighbors(g["center"], max_neighbors)
    full_field = field_neighbor_ints(
        g["P"], g["t"], g["normals"], g["center"], g["area"], neighbors
    )
    full_field = full_field.T.tocsr()
    print("Computing maximum electrode-potential correction...", flush=True)
    full_potential = potential_neighbor_ints(
        g["P"], g["t"], g["normals"], g["center"], g["area"], g["index"], max_neighbors
    )
    results = {}
    for field_count in counts:
        ec = field_prefix(full_field, neighbors, field_count)
        for potential_count in counts:
            path = output_dir / f"field_{field_count}_potential_{potential_count}.npz"
            print(f"Field {field_count}, potential {potential_count}", flush=True)
            if (
                not path.exists()
                and reuse_from is not None
                and field_count != 0
                and potential_count != 0
            ):
                source_path = reuse_from / path.name
                if not source_path.exists():
                    raise FileNotFoundError(
                        f"missing saved TES solution: {source_path}"
                    )
                path = source_path
            if path.exists():
                with np.load(path) as saved:
                    data = {key: saved[key] for key in saved.files}
            else:
                pc = potential_prefix(
                    full_potential, neighbors, g["index"], potential_count
                )
                data = compute_solution(g, lead, ec, pc)
                np.savez_compressed(path, **data)
                del pc
            if (
                data["charge"].shape != (len(g["center"]),)
                or data["incoming_current_A"].shape != (len(g["index"]),)
                or data["reference_V_per_m"].shape != g["points"].shape
                or data["numerical_V_per_m"].shape != g["points"].shape
                or not all(np.all(np.isfinite(value)) for value in data.values())
                or float(data["residual"]) > 1e-6
            ):
                raise ValueError(f"invalid TES solution: {path}")
            results[field_count, potential_count] = data
        del ec
    make_report(output_dir, g, results, counts)
    print(f"TES report saved to {output_dir}")


if __name__ == "__main__":
    typer.run(main)
