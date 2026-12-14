import sys
from types import SimpleNamespace

import numpy as np

from bemfmm.solvers.tms import coil_incident_field

AUTO_COLOR_PERCENTILES = (0.5, 99.5)


def compute_incident_fields(surfaces, coils):
    values = [
        np.linalg.norm(coil_incident_field(P, t, coils), axis=1) for P, t in surfaces
    ]
    if any(not np.all(np.isfinite(field)) for field in values):
        raise ValueError("The incident field contains non-finite values.")
    return values


def save_incident_request(path, surfaces, coils):
    arrays = {"num_surfaces": len(surfaces), "num_coils": len(coils)}
    for i, (P, t) in enumerate(surfaces):
        arrays[f"P{i}"], arrays[f"t{i}"] = P, t
    for i, coil in enumerate(coils):
        for name in ("Pwire", "Ewire", "Swire", "dIdt"):
            arrays[f"{name}{i}"] = getattr(coil, name)
    np.savez(path, **arrays)


def run_incident_request(input_path, output_path):
    with np.load(input_path) as data:
        surfaces = [
            (data[f"P{i}"], data[f"t{i}"]) for i in range(int(data["num_surfaces"]))
        ]
        coils = [
            SimpleNamespace(
                **{
                    name: data[f"{name}{i}"]
                    for name in ("Pwire", "Ewire", "Swire", "dIdt")
                }
            )
            for i in range(int(data["num_coils"]))
        ]
    values = compute_incident_fields(surfaces, coils)
    np.savez(output_path, **{f"field{i}": value for i, value in enumerate(values)})


def charge_density_display_scale(values):
    prefixes = {
        -24: "y",
        -21: "z",
        -18: "a",
        -15: "f",
        -12: "p",
        -9: "n",
        -6: "µ",
        -3: "m",
        0: "",
        3: "k",
        6: "M",
        9: "G",
        12: "T",
        15: "P",
        18: "E",
        21: "Z",
        24: "Y",
    }
    values = np.asarray(values)
    finite = np.abs(values[np.isfinite(values)])
    magnitude = np.max(finite, initial=0.0)
    exponent = 0
    if magnitude:
        exponent = int(np.clip(3 * np.floor(np.log10(magnitude) / 3), -24, 24))
    return 10.0**-exponent, f"{prefixes[exponent]}C/m^2"


def percentile_color_limits(values, lower, upper):
    return np.percentile(values, [lower, upper])


def selected_result_values(result, name, tissues):
    if not tissues:
        return None
    return np.concatenate([result.on(name, tissue) for tissue in tissues])


if __name__ == "__main__":
    run_incident_request(sys.argv[1], sys.argv[2])
