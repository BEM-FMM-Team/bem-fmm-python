"""Generate publication tables and figures for the uniform-field sphere check.

    python scripts/uniform_sphere_report.py
    python scripts/uniform_sphere_report.py --output-dir __output__/sphere-report

The radial summary is the mean and population SD (ddof=0) of the
per-radius RMS errors, with each sampled radius weighted equally.
"""

import csv
import json
import os
import platform
import sys
import textwrap
from pathlib import Path
from time import perf_counter

os.environ["BEMFMM_NO_CACHE"] = "1"

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import typer
from matplotlib.backends.backend_pdf import PdfPages

from bemfmm.charge.volume_field_electric import volume_field_electric
from bemfmm.examples.uniform_field import (
    SPHERE_CONDUCTIVITIES,
    SPHERE_RADII,
    SPHERE_TISSUES,
    concentric_uniform_surface_charge,
)
from bemfmm.model import HeadModel, sphere_index
from bemfmm.solvers.uniform import UniformOptions, solve

APPLIED_FIELD = np.array([1.0, 0.0, 0.0])
INTERFACES = ("brain-csf", "csf-bone", "bone-skin", "skin-air")
RADIAL_FIELD_PRECISION = 1e-4
LETTER_SIZE = (8.5, 11)


def surface_reference(model, result):
    masks = [model.facets(tissue) for tissue in SPHERE_TISSUES]
    points = [model.center[mask] for mask in masks]
    reference_by_shell = concentric_uniform_surface_charge(
        SPHERE_RADII, SPHERE_CONDUCTIVITIES, points, APPLIED_FIELD
    )
    expected = np.zeros(model.num_facets)
    areas = np.asarray(model.area).ravel()
    rows = []

    for tissue, interface, radius, mask, reference in zip(
        SPHERE_TISSUES, INTERFACES, SPHERE_RADII, masks, reference_by_shell
    ):
        expected[mask] = reference
        actual = result.fields["c"][mask]
        error = actual - reference
        weights = areas[mask]
        area = weights.sum()
        reference_rms = np.sqrt(np.dot(weights, reference**2) / area)
        rows.append(
            {
                "interface": interface,
                "tissue": tissue,
                "radius_mm": float(radius * 1e3),
                "depth_from_outer_mm": float((SPHERE_RADII[-1] - radius) * 1e3),
                "facets": int(mask.sum()),
                "area_cm2": float(area * 1e4),
                "bias_V_per_m": float(np.dot(weights, error) / area),
                "MAE_V_per_m": float(np.dot(weights, np.abs(error)) / area),
                "RMSE_V_per_m": float(np.sqrt(np.dot(weights, error**2) / area)),
                "max_abs_error_V_per_m": float(np.max(np.abs(error))),
                "reference_RMS_V_per_m": float(reference_rms),
                "relative_L2": (
                    float(
                        np.sqrt(
                            np.dot(weights, error**2) / np.dot(weights, reference**2)
                        )
                    )
                    if np.dot(weights, reference**2) > 0
                    else None
                ),
            }
        )

    outer_mask = masks[-1]
    outer_weights = areas[outer_mask]
    outer_reference = expected[outer_mask]
    outer_reference_rms = np.sqrt(
        np.dot(outer_weights, outer_reference**2) / outer_weights.sum()
    )
    for row in rows:
        row["RMSE_over_outer_reference_RMS"] = row["RMSE_V_per_m"] / outer_reference_rms

    error = result.fields["c"] - expected
    total_area = areas.sum()
    reference_norm_squared = np.dot(areas, expected**2)
    overall_rmse = np.sqrt(np.dot(areas, error**2) / total_area)
    rows.append(
        {
            "interface": "all",
            "tissue": "all",
            "radius_mm": None,
            "depth_from_outer_mm": None,
            "facets": int(model.num_facets),
            "area_cm2": float(total_area * 1e4),
            "bias_V_per_m": float(np.dot(areas, error) / total_area),
            "MAE_V_per_m": float(np.dot(areas, np.abs(error)) / total_area),
            "RMSE_V_per_m": float(overall_rmse),
            "max_abs_error_V_per_m": float(np.max(np.abs(error))),
            "reference_RMS_V_per_m": float(
                np.sqrt(reference_norm_squared / total_area)
            ),
            "relative_L2": float(
                np.sqrt(np.dot(areas, error**2) / reference_norm_squared)
            ),
            "RMSE_over_outer_reference_RMS": float(overall_rmse / outer_reference_rms),
        }
    )
    return expected, rows


def fibonacci_directions(count):
    index = np.arange(count, dtype=float) + 0.5
    z = 1 - 2 * index / count
    angle = np.pi * (1 + np.sqrt(5)) * index
    radial = np.sqrt(1 - z**2)
    return np.column_stack((radial * np.cos(angle), radial * np.sin(angle), z))


def radial_profile(model, result, radial_samples, directions_count):
    radii = np.linspace(0.001, 0.024, radial_samples)
    directions = fibonacci_directions(directions_count)
    points = (radii[:, None, None] * directions[None, :, :]).reshape(-1, 3)
    secondary = volume_field_electric(
        points,
        result.fields["c"],
        model.P,
        model.t,
        model.center,
        model.area,
        model.normals,
        2,
        RADIAL_FIELD_PRECISION,
    )
    total = secondary + APPLIED_FIELD
    magnitude = np.linalg.norm(total, axis=1).reshape(radial_samples, directions_count)
    rows = []
    for radius, values in zip(radii, magnitude):
        rows.append(
            {
                "radius_mm": float(radius * 1e3),
                "radius_over_brain_radius": float(radius / SPHERE_RADII[0]),
                "sample_points": int(directions_count),
                "median_error_V_per_m": float(np.median(values)),
                "RMS_error_V_per_m": float(np.sqrt(np.mean(values**2))),
                "p95_error_V_per_m": float(np.percentile(values, 95)),
                "max_error_V_per_m": float(np.max(values)),
                "median_error_over_applied": float(
                    np.median(values) / np.linalg.norm(APPLIED_FIELD)
                ),
                "RMS_error_over_applied": float(
                    np.sqrt(np.mean(values**2)) / np.linalg.norm(APPLIED_FIELD)
                ),
                "p95_error_over_applied": float(
                    np.percentile(values, 95) / np.linalg.norm(APPLIED_FIELD)
                ),
                "max_error_over_applied": float(
                    np.max(values) / np.linalg.norm(APPLIED_FIELD)
                ),
            }
        )
    return rows


def radial_rms_summary(rows):
    rms = np.array([row["RMS_error_V_per_m"] for row in rows])
    radii = [row["radius_mm"] for row in rows]
    return {
        "radius_min_mm": float(min(radii)),
        "radius_max_mm": float(max(radii)),
        "radial_samples": len(rows),
        "radius_weighting": "equal",
        "standard_deviation_ddof": 0,
        "mean_RMS_error_V_per_m": float(np.mean(rms)),
        "SD_RMS_error_V_per_m": float(np.std(rms, ddof=0)),
    }


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_surface_tex(path, rows, field_neighbors=0):
    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\begin{tabular}{lrrrrrr}",
        r"\hline",
        r"Interface & Radius (mm) & Depth (mm) & RMSE (V/m) & Max error (V/m) & Relative $L_2$ & Outer RMS (\%) \\",
        r"\hline",
    ]
    for row in rows:
        radius = "--" if row["radius_mm"] is None else f'{row["radius_mm"]:.1f}'
        depth = (
            "--"
            if row["depth_from_outer_mm"] is None
            else f'{row["depth_from_outer_mm"]:.1f}'
        )
        relative = "--" if row["relative_L2"] is None else f'{row["relative_L2"]:.3e}'
        lines.append(
            f'{row["interface"]} & {radius} & {depth} & '
            f'{row["RMSE_V_per_m"]:.3e} & {row["max_abs_error_V_per_m"]:.3e} & '
            f'{relative} & {100 * row["RMSE_over_outer_reference_RMS"]:.3f} \\\\'
        )
    lines.extend(
        [
            r"\hline",
            r"\end{tabular}",
            r"\caption{Area-weighted surface-charge errors against the analytic concentric-sphere solution. "
            f"Field neighbors: {field_neighbors}. "
            r"Normalized RMSE is relative to the analytic skin--air RMS charge.}",
            r"\label{tab:uniform-sphere-surface-error}",
            r"\end{table}",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def write_radial_tex(path, rows, summary, field_neighbors=0):
    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\begin{tabular}{rrrrr}",
        r"\hline",
        r"Radius (mm) & Median (V/m) & RMS (V/m) & 95th percentile (V/m) & Maximum (V/m) \\",
        r"\hline",
    ]
    for row in rows:
        lines.append(
            f'{row["radius_mm"]:.1f} & {row["median_error_V_per_m"]:.3e} & '
            f'{row["RMS_error_V_per_m"]:.3e} & {row["p95_error_V_per_m"]:.3e} & '
            f'{row["max_error_V_per_m"]:.3e} \\\\'
        )
    lines.extend(
        [
            r"\hline",
            r"\end{tabular}",
            r"\caption{Residual total-field magnitude inside the brain versus radial distance from the sphere center. "
            f"Field neighbors: {field_neighbors}. "
            f'Mean per-radius RMS = {summary["mean_RMS_error_V_per_m"]:.6e} V/m; '
            f'population SD across radii = {summary["SD_RMS_error_V_per_m"]:.6e} V/m '
            r"(equal weight per sampled radius; not uncertainty).}",
            r"\label{tab:uniform-sphere-radial-error}",
            r"\end{table}",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def save_figure(figure, output_dir, name):
    figure.savefig(output_dir / f"{name}.pdf")
    figure.savefig(output_dir / f"{name}.png", dpi=300)


def surface_rmse_figure(rows, field_neighbors=0):
    interfaces = [row for row in rows if row["interface"] != "all"]
    figure, axis = plt.subplots(figsize=LETTER_SIZE)
    figure.subplots_adjust(left=0.19, right=0.95, bottom=0.32, top=0.70)
    labels = [
        f'{row["interface"]} ({row["depth_from_outer_mm"]:.0f} mm)'
        for row in interfaces
    ]
    values = [100 * row["RMSE_over_outer_reference_RMS"] for row in interfaces]
    bars = axis.barh(labels, values, color="#3366a3")
    axis.bar_label(bars, labels=[f"{value:.3f}%" for value in values], padding=4)
    axis.set_xlim(0, max(values) * 1.25 if max(values) else 1)
    axis.set_xlabel("Area-weighted RMSE / analytic skin-air RMS charge (%)")
    axis.set_title(
        "Surface-charge error by interface\n"
        f"(depth from outer surface); {field_neighbors} field neighbors"
    )
    axis.invert_yaxis()
    axis.grid(axis="x", alpha=0.2)
    axis.set_axisbelow(True)
    return figure


def surface_error_figure(model, result, expected, rows, field_neighbors=0):
    figure, (violin_axis, box_axis) = plt.subplots(
        2, 1, figsize=LETTER_SIZE, sharey=True, constrained_layout=True
    )
    outer_scale = next(
        row["reference_RMS_V_per_m"] for row in rows if row["interface"] == "skin-air"
    )
    errors = [
        (result.fields["c"][model.facets(tissue)] - expected[model.facets(tissue)])
        / outer_scale
        for tissue in SPHERE_TISSUES
    ]
    nonconstant = [(i + 1, values) for i, values in enumerate(errors) if np.ptp(values)]
    if nonconstant:
        positions, values = zip(*nonconstant)
        violins = violin_axis.violinplot(
            values, positions=positions, showextrema=False, showmedians=True
        )
        for body in violins["bodies"]:
            body.set_facecolor("#8bb6d9")
            body.set_edgecolor("#3366a3")
            body.set_alpha(0.7)
        violins["cmedians"].set_color("#203040")
    for i, values in enumerate(errors):
        if not np.ptp(values):
            violin_axis.hlines(values[0], i + 0.75, i + 1.25, color="#203040")

    box_axis.boxplot(
        errors,
        tick_labels=INTERFACES,
        whis=(5, 95),
        showfliers=False,
        patch_artist=True,
        boxprops={"facecolor": "#8bb6d9", "alpha": 0.7},
        medianprops={"color": "#203040", "linewidth": 1.5},
    )
    violin_axis.set_xticks(range(1, len(INTERFACES) + 1), INTERFACES)
    violin_axis.set_title("Violin: density estimate, widths scaled individually")
    box_axis.set_title("Boxplot (whiskers: 5th-95th percentiles)")
    for axis in (violin_axis, box_axis):
        axis.set_ylabel("Signed charge error /\nanalytic skin-air RMS charge")
        axis.axhline(0, color="black", linewidth=0.8)
        axis.grid(axis="y", alpha=0.2)
    figure.suptitle(
        "Surface-charge error: numerical - analytic\n"
        f"{field_neighbors} field neighbors; equal weight per facet\n"
        "A constant violin is shown as a line"
    )
    return figure


def add_tissue_boundaries(axis):
    radii_mm = SPHERE_RADII * 1000
    axis.axvspan(radii_mm[0], radii_mm[-1], color="gray", alpha=0.07)
    for radius, interface in zip(radii_mm, INTERFACES):
        axis.axvline(radius, color="gray", linestyle=":", linewidth=0.9)
        axis.text(
            radius,
            0.98,
            f"{interface} ({radius:g} mm)",
            transform=axis.get_xaxis_transform(),
            rotation=90,
            va="top",
            ha="right",
            fontsize=7,
            color="#555555",
        )
    axis.text(
        (radii_mm[0] + radii_mm[-1]) / 2,
        0.03,
        "No samples\noutside brain",
        transform=axis.get_xaxis_transform(),
        ha="center",
        va="bottom",
        fontsize=8,
        color="#555555",
    )
    axis.set_xlim(0, radii_mm[-1] + 1)


def radial_figure(rows, summary, field_neighbors=0):
    figure, axis = plt.subplots(figsize=LETTER_SIZE)
    figure.subplots_adjust(left=0.16, right=0.95, bottom=0.32, top=0.70)
    radius = np.array([row["radius_mm"] for row in rows])
    median = np.array([row["median_error_V_per_m"] for row in rows])
    rms = np.array([row["RMS_error_V_per_m"] for row in rows])
    p95 = np.array([row["p95_error_V_per_m"] for row in rows])
    axis.fill_between(
        radius,
        median,
        p95,
        color="#8bb6d9",
        alpha=0.35,
        label="Median to 95th percentile",
    )
    axis.plot(radius, median, "o-", color="#245c8a", label="Median")
    axis.plot(radius, rms, "s--", color="#d07020", label="RMS")
    axis.set_xlabel("Radial distance from center (mm)")
    axis.set_ylabel("Residual total-field magnitude (V/m)")
    axis.set_title(
        f"Field shielding error inside the brain\n{field_neighbors} field neighbors"
    )
    add_tissue_boundaries(axis)
    axis.grid(alpha=0.25)
    axis.legend()
    axis.text(
        0.02,
        0.03,
        f'Mean per-radius RMS: {summary["mean_RMS_error_V_per_m"]:.6e} V/m\n'
        f'SD across radii (ddof=0): {summary["SD_RMS_error_V_per_m"]:.6e} V/m',
        transform=axis.transAxes,
        fontsize=8,
        va="bottom",
        bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "none"},
    )
    return figure


def add_table_page(pdf, title, columns, rows, formats, note, highlight_column=None):
    figure, axis = plt.subplots(figsize=LETTER_SIZE)
    figure.subplots_adjust(left=0.06, right=0.97, bottom=0.08, top=0.91)
    axis.axis("off")
    axis.set_title(title, fontsize=15, pad=20)
    body = [
        [formatter(row.get(key)) for (key, _), formatter in zip(columns, formats)]
        for row in rows
    ]
    table = axis.table(
        cellText=body,
        colLabels=[column[1] for column in columns],
        cellLoc="right",
        colLoc="right",
        loc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(7)
    table.scale(1, 1.7)
    if highlight_column is not None:
        for row in range(len(rows) + 1):
            cell = table[row, highlight_column]
            cell.set_facecolor("#dcecf8")
            cell.get_text().set_weight("bold")
    wrapped_note = "\n".join(textwrap.fill(line, width=95) for line in note.split("\n"))
    axis.text(
        0.02, 0.04, wrapped_note, transform=axis.transAxes, fontsize=8, va="bottom"
    )
    pdf.savefig(figure)
    plt.close(figure)


def write_report_pdf(path, metadata, surface_rows, radial_rows, figures):
    with PdfPages(path) as pdf:
        figure, axis = plt.subplots(figsize=LETTER_SIZE)
        figure.subplots_adjust(left=0.07, right=0.93, bottom=0.06, top=0.94)
        axis.axis("off")
        axis.text(
            0.05,
            0.94,
            "Uniform-field concentric-sphere validation",
            fontsize=20,
            weight="bold",
            transform=axis.transAxes,
        )
        summary = [
            "Model: four-layer concentric sphere preset",
            "Applied field: 1 V/m along +x",
            f"Facets: {metadata['facets']:,}",
            f"Solver iterations: {metadata['iterations']}",
            f"Final relative residual: {metadata['relative_residual']:.3e}",
            f"Field neighbors: {metadata['solver_options']['num_neighbors']}",
            "Area-weighted charge RMSE / analytic skin-air RMS:",
            *[
                f"    {row['interface']}: {row['RMSE_over_outer_reference_RMS']:.3%}"
                for row in surface_rows
                if row["interface"] != "all"
            ],
            f"Radial samples: {metadata['radial_samples']} radii x {metadata['directions_per_radius']} directions",
            "The exact total field inside the insulating outer boundary is zero.",
            "Normalized RMSE is not bounded by 100%; the denominator is the analytic skin-air RMS charge.",
            f"Model fingerprint:\n{metadata['model_fingerprint']}",
            f"Python: {metadata['python']}\nPlatform: {metadata['platform']}",
        ]
        axis.text(
            0.05,
            0.85,
            "\n\n".join(
                "\n".join(textwrap.fill(line, width=76) for line in item.split("\n"))
                for item in summary
            ),
            fontsize=9.5,
            va="top",
            transform=axis.transAxes,
        )
        pdf.savefig(figure)
        plt.close(figure)

        radial_summary = metadata["radial_rms_summary"]
        add_table_page(
            pdf,
            "Area-weighted surface-charge error metrics",
            [
                ("interface", "Interface"),
                ("radius_mm", "Radius\n(mm)"),
                ("depth_from_outer_mm", "Depth\n(mm)"),
                ("RMSE_V_per_m", "RMSE"),
                ("max_abs_error_V_per_m", "Max error"),
                ("relative_L2", "Relative L2"),
                ("RMSE_over_outer_reference_RMS", "RMSE / outer\nRMS (%)"),
            ],
            surface_rows,
            [
                str,
                lambda_num_1,
                lambda_num_1,
                lambda_num,
                lambda_num,
                lambda x: "--" if x is None else lambda_num(x),
                lambda x: f"{100 * x:.3f}%",
            ],
            f"Field neighbors: {metadata['solver_options']['num_neighbors']}. "
            "Errors are in V/m. Inner-interface relative L2 is undefined when analytic charge is zero; normalized RMSE uses the outer-interface reference RMS.",
            highlight_column=6,
        )
        for figure in figures[:2]:
            pdf.savefig(figure)

        add_table_page(
            pdf,
            "Residual total-field error by radial distance",
            [
                ("radius_mm", "Radius\n(mm)"),
                ("median_error_V_per_m", "Median"),
                ("RMS_error_V_per_m", "RMS"),
                ("p95_error_V_per_m", "95th\npercentile"),
                ("max_error_V_per_m", "Maximum"),
            ],
            radial_rows,
            [
                lambda_num_1,
                lambda_num,
                lambda_num,
                lambda_num,
                lambda_num,
            ],
            f'Mean per-radius RMS: {radial_summary["mean_RMS_error_V_per_m"]:.6e} V/m; '
            f'SD across radii (ddof=0): {radial_summary["SD_RMS_error_V_per_m"]:.6e} V/m.\n'
            f"Field neighbors: {metadata['solver_options']['num_neighbors']}. "
            "Equal weight per sampled radius; SD describes radial variation, not uncertainty. "
            "The exact total field is zero.",
        )
        pdf.savefig(figures[2])


def lambda_num(value, precision=3):
    return f"{value:.{precision}e}" if value is not None else "--"


def lambda_num_1(value):
    return f"{value:.1f}" if value is not None else "--"


def main(
    output_dir: Path = typer.Option(
        Path("__output__/uniform-sphere-report"),
        "--output-dir",
        help="Directory for CSV, LaTeX, figures, PDF report, and metadata",
    ),
    radial_samples: int = typer.Option(
        13, help="Number of radial locations sampled inside the brain"
    ),
    directions: int = typer.Option(
        256, help="Deterministic angular samples at each radial location"
    ),
):
    if radial_samples < 2:
        raise typer.BadParameter("must be at least 2", param_hint="radial_samples")
    if directions < 8:
        raise typer.BadParameter("must be at least 8", param_hint="directions")

    output_dir.mkdir(parents=True, exist_ok=True)
    model = HeadModel.load(sphere_index(), verbose=False)
    options = UniformOptions()
    solve_start = perf_counter()
    result = solve(model, options)
    solve_seconds = perf_counter() - solve_start

    expected, surface_rows = surface_reference(model, result)
    radial_start = perf_counter()
    depth_rows = radial_profile(model, result, radial_samples, directions)
    radial_seconds = perf_counter() - radial_start
    radial_summary = radial_rms_summary(depth_rows)

    overall = surface_rows[-1]
    metadata = {
        "model_index": str(model.index_path),
        "model_fingerprint": model.fingerprint(),
        "tissues_inner_to_outer": list(SPHERE_TISSUES),
        "radii_m": SPHERE_RADII.tolist(),
        "conductivities_S_per_m_inner_to_outer": SPHERE_CONDUCTIVITIES.tolist(),
        "applied_field_V_per_m": APPLIED_FIELD.tolist(),
        "facets": int(model.num_facets),
        "iterations": int(result.info["iterations"]),
        "relative_residual": float(result.info["relres"]),
        "solver_options": result.info["options"],
        "package_version": result.info["version"],
        "commit": result.info["commit"],
        "global_relative_L2": overall["relative_L2"],
        "solve_seconds": solve_seconds,
        "radial_evaluation_seconds": radial_seconds,
        "radial_samples": radial_samples,
        "directions_per_radius": directions,
        "radial_evaluation_precision": RADIAL_FIELD_PRECISION,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "cache": "off",
        "surface_metrics": surface_rows,
        "radial_profile": depth_rows,
        "radial_rms_summary": radial_summary,
    }

    write_csv(output_dir / "surface_charge_metrics.csv", surface_rows)
    write_csv(output_dir / "radial_field_profile.csv", depth_rows)
    write_csv(output_dir / "radial_field_summary.csv", [radial_summary])
    field_neighbors = result.info["options"]["num_neighbors"]
    write_surface_tex(output_dir / "surface_charge_metrics.tex", surface_rows, field_neighbors)
    write_radial_tex(
        output_dir / "radial_field_profile.tex", depth_rows, radial_summary, field_neighbors
    )
    (output_dir / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n"
    )

    figures = [
        surface_rmse_figure(surface_rows, field_neighbors),
        surface_error_figure(model, result, expected, surface_rows, field_neighbors),
        radial_figure(depth_rows, radial_summary, field_neighbors),
    ]
    names = (
        "surface_charge_rmse",
        "surface_charge_error",
        "radial_field_profile",
    )
    for figure, name in zip(figures, names):
        save_figure(figure, output_dir, name)
    write_report_pdf(
        output_dir / "uniform_sphere_report.pdf",
        metadata,
        surface_rows,
        depth_rows,
        figures,
    )
    for figure in figures:
        plt.close(figure)

    print(f"Global relative L2 surface-charge error: {overall['relative_L2']:.4%}")
    print(
        f'Mean per-radius field RMS: {radial_summary["mean_RMS_error_V_per_m"]:.6e} V/m; '
        f'SD across radii: {radial_summary["SD_RMS_error_V_per_m"]:.6e} V/m'
    )
    print(f"Report files written to {output_dir.resolve()}")


if __name__ == "__main__":
    typer.run(main)
