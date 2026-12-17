"""Compare point-dipole EEG voltages with a layered-sphere analytical solution.

Run with: uv run --no-sync python scripts/eeg_sphere_report.py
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
from scipy.spatial import cKDTree

from bemfmm.charge import inc_field_electric_plain_dipoles, potential_neighbor_ints
from bemfmm.charge.surface_field_lhs import surface_field_lhs
from bemfmm.charge.surface_field_potential_accurate import (
    surface_field_potential_accurate,
)
from bemfmm.examples.eeg_sphere import scalp_potential
from bemfmm.examples.uniform_field import (
    SPHERE_CONDUCTIVITIES,
    SPHERE_RADII,
    SPHERE_TISSUES,
)
from bemfmm.fgmres import fgmres
from bemfmm.model import HeadModel, sphere_index
from bemfmm.solvers.common import (
    apply_contrast,
    check_solution,
    field_neighbor_ints,
    nearest_neighbors,
)

CASES = (
    ("centered", (0, 0, 0), (0, 0, 1e-8)),
    ("eccentric_radial", (0, 0, 0.0125), (0, 0, 1e-8)),
    ("eccentric_tangential", (0, 0, 0.0125), (1e-8, 0, 0)),
)
REPORT_FIELD_NEIGHBORS = 256
REPORT_POTENTIAL_NEIGHBORS = 256


def primary_field(position, moment, points):
    """Evaluate the existing point-dipole implementation in SI units."""
    position = np.asarray(position, dtype=float)
    moment = np.asarray(moment, dtype=float)
    # The engine accepts a separation and current; their product is the moment.
    separation = moment / 1e-5
    plus = (position + separation / 2)[None, :]
    minus = (position - separation / 2)[None, :]
    conductivity = np.full((1, 2), SPHERE_CONDUCTIVITIES[0])
    current = np.array([[1e-5, -1e-5]])
    return inc_field_electric_plain_dipoles(
        plus, minus, conductivity, current, np.asarray(points)
    )


def scalp_rows(model, count=128):
    for tissue, conductivity, outside, radius in zip(
        SPHERE_TISSUES, SPHERE_CONDUCTIVITIES, SPHERE_CONDUCTIVITIES[1:], SPHERE_RADII
    ):
        mask = model.facets(tissue)
        if (
            not mask.any()
            or not np.allclose(model.condin[mask], conductivity)
            or not np.allclose(model.condout[mask], outside)
            or not np.allclose(
                np.linalg.norm(model.P[model.t[mask]], axis=2), radius, atol=1e-7
            )
        ):
            raise ValueError(f"{tissue} mesh or conductivity differs from the preset")
    skin = np.flatnonzero(model.facets("skin"))
    index = np.arange(count, dtype=float) + 0.5
    z = 1 - 2 * index / count
    angle = np.pi * (1 + np.sqrt(5)) * index
    directions = np.column_stack(
        (np.sqrt(1 - z**2) * np.cos(angle), np.sqrt(1 - z**2) * np.sin(angle), z)
    )
    _, nearest = cKDTree(model.center[skin]).query(directions * SPHERE_RADII[-1])
    rows = skin[nearest]
    if len(np.unique(rows)) != count:
        raise ValueError("sample directions selected duplicate skin facets")
    return rows


def field_correction(model, field_neighbors):
    neighbors = nearest_neighbors(model.center, field_neighbors)
    ec = field_neighbor_ints(
        model.P, model.t, model.normals, model.center, model.area, neighbors
    )
    return apply_contrast(ec, neighbors, model.contrast)


def potential_correction(model, rows, potential_neighbors):
    return potential_neighbor_ints(
        model.P,
        model.t,
        model.normals,
        model.center,
        model.area,
        rows,
        potential_neighbors,
    )


def prepare(model, count=128, field_neighbors=32, potential_neighbors=64):
    rows = scalp_rows(model, count)
    return (
        rows,
        field_correction(model, field_neighbors),
        potential_correction(model, rows, potential_neighbors),
    )


def solve_charge(model, ec, position, moment):
    incident, primary = primary_field(position, moment, model.center)
    rhs = 2 * model.contrast * np.einsum("ij,ij->i", model.normals, incident)
    matvec = lambda c: surface_field_lhs(
        c, model.center, model.area, model.contrast, model.normals, 0.5, ec, 1e-4
    )
    charge, _, residuals = fgmres(matvec, rhs, 1e-6, 50)
    check_solution(charge, residuals)
    if residuals[-1] > 1e-6:
        raise RuntimeError(f"EEG charge solve did not converge: {residuals[-1]:.3e}")
    secondary = surface_field_potential_accurate(
        charge, model.center, model.area, prec=1e-6
    )
    return charge, np.ravel(primary) + np.ravel(secondary), float(residuals[-1])


def evaluate(model, rows, pc, position, moment, charge, base_potential, residual):
    numerical = base_potential[rows] + pc @ charge
    points = model.center[rows]
    directions = points / np.linalg.norm(points, axis=1)[:, None]
    args = (SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], position, moment, directions)
    analytical = scalp_potential(*args, terms=60)
    lower_order = scalp_potential(*args, terms=30)
    series_relative_difference = np.linalg.norm(
        analytical - lower_order
    ) / np.linalg.norm(analytical)
    if not np.isfinite(series_relative_difference) or series_relative_difference > 1e-9:
        raise RuntimeError("analytical series has not converged")
    # Average reference is a common gauge: each value is a voltage difference
    # from the mean of the same sampled scalp locations.
    numerical -= numerical.mean()
    analytical -= analytical.mean()
    error = numerical - analytical
    reference_rms = np.sqrt(np.mean(analytical**2))
    summary = {
        "relative_L2": float(np.linalg.norm(error) / np.linalg.norm(analytical)),
        "RMSE_uV": float(np.sqrt(np.mean(error**2)) * 1e6),
        "MAE_uV": float(np.mean(np.abs(error)) * 1e6),
        "p95_abs_error_uV": float(np.percentile(np.abs(error), 95) * 1e6),
        "SD_signed_error_uV": float(np.std(error, ddof=0) * 1e6),
        "reference_RMS_uV": float(reference_rms * 1e6),
        "max_abs_error_uV": float(np.max(np.abs(error)) * 1e6),
        "residual": residual,
        "series_relative_difference_30_vs_60": float(series_relative_difference),
    }
    return directions, analytical, numerical, summary


def compare(model, rows, ec, pc, position, moment):
    charge, potential, residual = solve_charge(model, ec, position, moment)
    return evaluate(model, rows, pc, position, moment, charge, potential, residual)


def summary_figure(
    summaries,
    field_neighbors=REPORT_FIELD_NEIGHBORS,
    potential_neighbors=REPORT_POTENTIAL_NEIGHBORS,
    sample_count=1024,
):
    fig, ax = plt.subplots(figsize=(8.5, 11))
    ax.axis("off")
    ax.set_title("EEG layered-sphere validation", fontsize=16, pad=24)
    cells = [
        [
            row["case"].replace("_", " "),
            f"{100 * row['relative_L2']:.2f}%",
            f"{row['RMSE_uV']:.4g}",
            f"{row['reference_RMS_uV']:.4g}",
            f"{row['max_abs_error_uV']:.4g}",
        ]
        for row in summaries
    ]
    table = ax.table(
        cellText=cells,
        colLabels=[
            "Dipole",
            "Relative L2",
            "RMSE\n(µV)",
            "Reference\nRMS (µV)",
            "Max error\n(µV)",
        ],
        loc="upper center",
        cellLoc="center",
        bbox=[0, 0.64, 1, 0.2],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    explanation = (
        f"Field neighbors: {field_neighbors}; potential neighbors: {potential_neighbors}.\n"
        "The neighbor sweep is for the centered dipole only.\n\n"
        f"Each voltage is measured relative to the mean over the same {sample_count} sampled\n"
        "scalp facets; every sampled facet has equal weight. Relative L2 is the\n"
        "norm of the voltage errors divided by the norm of the analytical voltages.\n"
        "RMSE and maximum error are absolute voltage differences.\n\n"
        "The analytical value is evaluated at the projected facet center; the\n"
        "numerical near-facet correction is facet-averaged. The comparison includes\n"
        "mesh and evaluation errors, not just error in the charge solve.\n\n"
        "The preset labels the 0.01 S/m layer CSF and the 1.79 S/m layer bone;\n"
        "these are the configured values, not necessarily typical tissue values.\n\n"
        "This EEG comparison does not directly validate finite-electrode TES."
    )
    ax.text(0, 0.56, explanation, transform=ax.transAxes, va="top", fontsize=10)
    return fig


def write_latex_table(path, summaries, field_neighbors, potential_neighbors):
    lines = [
        r"\begin{tabular}{lrrrr}",
        rf"\multicolumn{{5}}{{l}}{{Field neighbors: {field_neighbors}; potential neighbors: {potential_neighbors}}} \\",
        r"\hline",
        r"Dipole & Relative $L^2$ (\%) & RMSE ($\mu$V) & Reference RMS ($\mu$V) & Max error ($\mu$V) \\",
        r"\hline",
    ]
    for row in summaries:
        lines.append(
            f"{row['case'].replace('_', ' ')} & {100 * row['relative_L2']:.2f} & "
            f"{row['RMSE_uV']:.4g} & {row['reference_RMS_uV']:.4g} & "
            f"{row['max_abs_error_uV']:.4g} " + r"\\"
        )
    lines.extend([r"\hline", r"\end{tabular}", ""])
    path.write_text("\n".join(lines))


def error_distribution_figure(errors, field_neighbors, potential_neighbors):
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 11), constrained_layout=True)
    labels = [name.replace("_", " ") for name in errors]
    samples = [values * 1e6 for values in errors.values()]
    axes[0].violinplot(samples, showmedians=True, showextrema=False)
    axes[0].set_title("Violin: densities scaled individually")
    axes[1].boxplot(samples, tick_labels=labels, whis=(5, 95), showfliers=False)
    axes[1].set_title("Boxplot: whiskers are 5th–95th percentiles")
    axes[0].set_xticks(range(1, len(labels) + 1), labels)
    for ax in axes:
        ax.axhline(0, color="black", linewidth=0.8)
        ax.grid(axis="y", alpha=0.2)
        ax.set_ylabel("Signed voltage error (µV)")
    fig.suptitle(
        "Average-referenced numerical − analytical EEG voltage\n"
        f"{field_neighbors} field / {potential_neighbors} potential neighbors; "
        "equal weight per scalp sample"
    )
    return fig


def sampling_figure(model, rows):
    fig = plt.figure(figsize=(8.5, 11), constrained_layout=True)
    fig.suptitle(f"EEG measurement geometry\n{len(rows)} scalp samples")
    points = model.center[rows]
    points = 1000 * SPHERE_RADII[-1] * points / np.linalg.norm(points, axis=1)[:, None]
    u = np.linspace(0, 2 * np.pi, 25)
    v = np.linspace(0, np.pi, 13)
    x = 42 * np.outer(np.cos(u), np.sin(v))
    y = 42 * np.outer(np.sin(u), np.sin(v))
    z = 42 * np.outer(np.ones_like(u), np.cos(v))
    ax = fig.add_subplot(1, 1, 1, projection="3d")
    ax.plot_wireframe(x, y, z, color="gray", alpha=0.15, linewidth=0.4)
    ax.scatter(*points.T, s=12, color="#286fa6", label="Scalp sample")
    ax.set(xlabel="x (mm)", ylabel="y (mm)", zlabel="z (mm)")
    ax.set_xlim(-45, 45)
    ax.set_ylim(-45, 45)
    ax.set_zlim(-45, 45)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=22, azim=35)
    ax.legend(loc="upper left", fontsize=8)
    return fig


def dipole_geometry_figure():
    fig, ax = plt.subplots(figsize=(8.5, 11))
    for radius, color, label in zip(
        SPHERE_RADII * 1000,
        ("#557799", "#7bb3ce", "#c5a176", "#c98770"),
        ("brain", "CSF", "bone", "skin"),
    ):
        ax.add_patch(plt.Circle((0, 0), radius, fill=False, color=color, label=label))
    for (_, position, moment), color in zip(CASES, ("#e47722", "#ba2330", "#ba2330")):
        origin = 1000 * np.asarray(position)[[0, 2]]
        direction = np.asarray(moment)[[0, 2]]
        direction = 6 * direction / np.linalg.norm(direction)
        ax.scatter(*origin, color=color, zorder=5)
        ax.arrow(
            *origin,
            *direction,
            color=color,
            head_width=1.5,
            length_includes_head=True,
        )
    centered = 1000 * np.asarray(CASES[0][1])[[0, 2]]
    eccentric = 1000 * np.asarray(CASES[1][1])[[0, 2]]
    ax.annotate(
        "Centered dipole", centered, xytext=(-30, -10), arrowprops={"arrowstyle": "->"}
    )
    ax.annotate(
        "Off-center dipole", eccentric, xytext=(10, 23), arrowprops={"arrowstyle": "->"}
    )
    ax.text(eccentric[0] + 3, eccentric[1] + 6.5, "radial")
    ax.text(eccentric[0] + 7, eccentric[1] - 1.5, "tangential")
    ax.set(
        xlim=(-46, 46),
        ylim=(-46, 46),
        xlabel="x (mm)",
        ylabel="z (mm)",
        title="EEG dipole locations and orientations\nx–z cross-section",
    )
    ax.set_aspect("equal")
    ax.legend(loc="lower right")
    return fig


def load_neighbor_heatmap(sweep_dir, model_fingerprint, sample_count):
    if __package__:
        from scripts.eeg_sphere_neighbors import heatmap
    else:
        from eeg_sphere_neighbors import heatmap

    stem = sweep_dir / "centered"
    metadata = json.loads(stem.with_suffix(".json").read_text())
    if metadata["model_fingerprint"] != model_fingerprint:
        raise ValueError("EEG sweep and report use different sphere models")
    if metadata["sample_count"] != sample_count:
        raise ValueError("EEG sweep and report use different scalp sample counts")
    counts = metadata["neighbor_counts"]
    errors = np.full((len(counts), len(counts)), np.nan)
    with stem.with_suffix(".csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            i = counts.index(int(row["potential_neighbors"]))
            j = counts.index(int(row["field_neighbors"]))
            if np.isfinite(errors[i, j]):
                raise ValueError("duplicate neighbor pair in EEG sweep")
            errors[i, j] = float(row["relative_L2"])
    if not np.all(np.isfinite(errors)):
        raise ValueError("EEG neighbor sweep is incomplete")
    return heatmap(counts, errors, "centered", sample_count)


def case_figure(
    name, directions, analytical, numerical, summary, field_neighbors, potential_neighbors
):
    fig, axes = plt.subplots(2, 1, figsize=(8.5, 11), constrained_layout=True)
    fig.get_layout_engine().set(rect=(0, 0.06, 1, 0.94))
    fig.suptitle(
        f"EEG layered sphere: {name.replace('_', ' ')}\n"
        f"{field_neighbors} field / {potential_neighbors} potential neighbors"
    )
    ax = axes[0]
    ax.scatter(analytical * 1e6, numerical * 1e6, s=12, alpha=0.7)
    bounds = (
        np.array(
            [
                min(analytical.min(), numerical.min()),
                max(analytical.max(), numerical.max()),
            ]
        )
        * 1e6
    )
    ax.plot(bounds, bounds, "k--", label="agreement")
    ax.set(xlabel="Analytical voltage (µV)", ylabel="Numerical voltage (µV)")
    ax.legend()
    ax.grid(alpha=0.25)
    axes[1].scatter(directions[:, 2], (numerical - analytical) * 1e6, s=12)
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set(xlabel="Scalp direction z", ylabel="Voltage error (µV)")
    axes[1].grid(alpha=0.25)
    fig.text(
        0.5,
        0.01,
        f"Average reference; equal sample weights. Relative L2: "
        f"{summary['relative_L2']:.3%}; RMSE: {summary['RMSE_uV']:.3g} µV.\n"
        "Numerical facet-average correction vs. ideal-sphere projected centroid.",
        ha="center",
        fontsize=9,
    )
    return fig


def rebuild_saved_report(output_dir, sweep_dir):
    model = HeadModel.load(sphere_index(), verbose=False)
    saved_metadata_path = output_dir / "metadata.json"
    if not saved_metadata_path.exists():
        raise FileNotFoundError("saved EEG metadata is required to rebuild the report")
    saved_metadata = json.loads(saved_metadata_path.read_text())
    if saved_metadata["model_fingerprint"] != model.fingerprint():
        raise ValueError("saved EEG data use a different model")
    field_neighbors = saved_metadata["field_neighbors"]
    potential_neighbors = saved_metadata["potential_neighbors"]
    rows = scalp_rows(model, count=saved_metadata["sample_count"])
    with (output_dir / "scalp_voltages.csv").open(newline="") as stream:
        saved = list(csv.DictReader(stream))
    summaries, distributions = [], {}
    with PdfPages(output_dir / "eeg_sphere_report.pdf") as pdf:
        fig = sampling_figure(model, rows)
        pdf.savefig(fig)
        fig.savefig(output_dir / "sampling_geometry.png", dpi=180)
        fig.savefig(output_dir / "sampling_geometry.pdf")
        plt.close(fig)
        fig = dipole_geometry_figure()
        pdf.savefig(fig)
        fig.savefig(output_dir / "dipole_geometry.pdf")
        fig.savefig(output_dir / "dipole_geometry.png", dpi=180)
        plt.close(fig)
        for name, position, moment in CASES:
            samples = [row for row in saved if row["case"] == name]
            if (
                len(samples) != len(rows)
                or [int(row["facet_index"]) for row in samples] != rows.tolist()
            ):
                raise ValueError(
                    f"saved EEG samples for {name} do not match this model"
                )
            directions = np.array(
                [[float(row[f"direction_{axis}"]) for axis in "xyz"] for row in samples]
            )
            actual_directions = (
                model.center[rows] / np.linalg.norm(model.center[rows], axis=1)[:, None]
            )
            if not np.allclose(directions, actual_directions, atol=1e-12):
                raise ValueError("saved EEG directions do not match the model")
            analytical = (
                np.array([float(row["analytical_uV"]) for row in samples]) * 1e-6
            )
            numerical = np.array([float(row["numerical_uV"]) for row in samples]) * 1e-6
            expected = scalp_potential(
                SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1], position, moment, directions
            )
            expected -= expected.mean()
            if not np.allclose(analytical, expected, rtol=1e-10, atol=1e-15):
                raise ValueError(
                    "saved EEG analytical voltages do not match the current reference"
                )
            error = numerical - analytical
            if not np.all(np.isfinite(error)):
                raise ValueError("saved EEG voltages are not finite")
            summary = {
                "case": name,
                "relative_L2": float(
                    np.linalg.norm(error) / np.linalg.norm(analytical)
                ),
                "RMSE_uV": float(np.sqrt(np.mean(error**2)) * 1e6),
                "MAE_uV": float(np.mean(np.abs(error)) * 1e6),
                "p95_abs_error_uV": float(np.percentile(np.abs(error), 95) * 1e6),
                "SD_signed_error_uV": float(np.std(error) * 1e6),
                "reference_RMS_uV": float(np.sqrt(np.mean(analytical**2)) * 1e6),
                "max_abs_error_uV": float(np.max(np.abs(error)) * 1e6),
            }
            summaries.append(summary)
            distributions[name] = error
            fig = case_figure(
                name, directions, analytical, numerical, summary,
                field_neighbors, potential_neighbors,
            )
            pdf.savefig(fig)
            fig.savefig(output_dir / f"{name}.png", dpi=180)
            plt.close(fig)
        distribution = error_distribution_figure(
            distributions, field_neighbors, potential_neighbors
        )
        distribution.savefig(output_dir / "error_distributions.png", dpi=180)
        distribution.savefig(output_dir / "error_distributions.pdf")
        for fig in (
            summary_figure(summaries, field_neighbors, potential_neighbors, len(rows)),
            distribution,
            load_neighbor_heatmap(sweep_dir, model.fingerprint(), len(rows)),
        ):
            pdf.savefig(fig)
            plt.close(fig)
    write_latex_table(
        output_dir / "summary.tex", summaries, field_neighbors, potential_neighbors
    )


def main(
    output_dir: Path = Path("__output__/eeg-sphere-report-1024"),
    sweep_dir: Path = Path("__output__/eeg-sphere-neighbors-1024"),
    plot_only: bool = False,
):
    """Generate an EEG sphere comparison report and machine-readable data."""
    if plot_only:
        rebuild_saved_report(output_dir, sweep_dir)
        print(f"Report rebuilt from saved voltages in {output_dir}")
        return
    model = HeadModel.load(sphere_index(), verbose=False)
    neighbor_figure = load_neighbor_heatmap(sweep_dir, model.fingerprint(), 1024)
    print("Preparing scalp samples and near-field integrals...")
    rows, ec, pc = prepare(
        model,
        count=1024,
        field_neighbors=REPORT_FIELD_NEIGHBORS,
        potential_neighbors=REPORT_POTENTIAL_NEIGHBORS,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    distributions = {}
    with (
        (output_dir / "scalp_voltages.csv").open("w", newline="") as stream,
        PdfPages(output_dir / "eeg_sphere_report.pdf") as pdf,
    ):
        fields = [
            "case",
            "facet_index",
            "direction_x",
            "direction_y",
            "direction_z",
            "analytical_uV",
            "numerical_uV",
            "error_uV",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        fig = sampling_figure(model, rows)
        pdf.savefig(fig)
        fig.savefig(output_dir / "sampling_geometry.png", dpi=180)
        fig.savefig(output_dir / "sampling_geometry.pdf")
        plt.close(fig)
        fig = dipole_geometry_figure()
        pdf.savefig(fig)
        fig.savefig(output_dir / "dipole_geometry.pdf")
        fig.savefig(output_dir / "dipole_geometry.png", dpi=180)
        plt.close(fig)
        for name, position, moment in CASES:
            print(f"Solving {name}...")
            directions, analytical, numerical, summary = compare(
                model, rows, ec, pc, position, moment
            )
            summaries.append({"case": name, **summary})
            distributions[name] = numerical - analytical
            for facet, direction, expected, actual in zip(
                rows, directions, analytical, numerical
            ):
                writer.writerow(
                    dict(
                        case=name,
                        facet_index=int(facet),
                        direction_x=direction[0],
                        direction_y=direction[1],
                        direction_z=direction[2],
                        analytical_uV=expected * 1e6,
                        numerical_uV=actual * 1e6,
                        error_uV=(actual - expected) * 1e6,
                    )
                )
            fig = case_figure(
                name, directions, analytical, numerical, summary,
                REPORT_FIELD_NEIGHBORS, REPORT_POTENTIAL_NEIGHBORS,
            )
            pdf.savefig(fig)
            fig.savefig(output_dir / f"{name}.png", dpi=180)
            plt.close(fig)
            print(
                f"  relative L2 = {summary['relative_L2']:.3%}; "
                f"RMSE = {summary['RMSE_uV']:.4g} µV"
            )
        fig = summary_figure(summaries)
        pdf.savefig(fig)
        plt.close(fig)
        fig = error_distribution_figure(
            distributions, REPORT_FIELD_NEIGHBORS, REPORT_POTENTIAL_NEIGHBORS
        )
        pdf.savefig(fig)
        fig.savefig(output_dir / "error_distributions.png", dpi=180)
        fig.savefig(output_dir / "error_distributions.pdf")
        plt.close(fig)
        pdf.savefig(neighbor_figure)
        plt.close(neighbor_figure)
    with (output_dir / "summary.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    write_latex_table(
        output_dir / "summary.tex", summaries,
        REPORT_FIELD_NEIGHBORS, REPORT_POTENTIAL_NEIGHBORS,
    )
    metadata = {
        "model_fingerprint": model.fingerprint(),
        "radii_m": SPHERE_RADII.tolist(),
        "conductivities_S_per_m": SPHERE_CONDUCTIVITIES.tolist(),
        "cases": [
            {"name": name, "position_m": position, "moment_A_m": moment}
            for name, position, moment in CASES
        ],
        "sample_count": len(rows),
        "reference": "unweighted mean of sampled scalp voltages",
        "comparison": (
            "numeric facet-centre potential with facet-averaged near-field corrections "
            "versus ideal spherical surface at the radially projected facet centre"
        ),
        "field_neighbors": REPORT_FIELD_NEIGHBORS,
        "potential_neighbors": REPORT_POTENTIAL_NEIGHBORS,
        "field_fmm_precision": 1e-4,
        "potential_fmm_precision": 1e-6,
        "gmres_tolerance": 1e-6,
        "analytical_terms": 60,
        "heatmap": "centered dipole only; loaded from saved neighbor sweep",
        "heatmap_sweep_directory": str(sweep_dir),
        "results": summaries,
    }
    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Report written to {output_dir}")


if __name__ == "__main__":
    typer.run(main)
