import sys
from types import SimpleNamespace

import numpy as np

from bemfmm.charge import coil_incident_field

COIL_ARRAYS = ("Pwire", "Ewire", "Swire", "dIdt")
DONE = "incident field saved"


def coil_arrays(coils):
    return [
        {name: np.array(getattr(coil, name)) for name in COIL_ARRAYS} for coil in coils
    ]


def same_coils(arrays, coils):
    return len(arrays) == len(coils) and all(
        np.array_equal(a[name], getattr(coil, name))
        for a, coil in zip(arrays, coils)
        for name in COIL_ARRAYS
    )


def save_model(path, P, t):
    np.savez(path, P=P, t=t)


def save_coils(path, coils):
    np.savez(
        path,
        num_coils=len(coils),
        **{f"{name}{i}": coil[name] for i, coil in enumerate(coils) for name in coil},
    )


def load_model(path):
    with np.load(path) as data:
        return data["P"], data["t"]


def load_coils(path):
    with np.load(path) as data:
        return [
            SimpleNamespace(**{name: data[f"{name}{i}"] for name in COIL_ARRAYS})
            for i in range(int(data["num_coils"]))
        ]


def incident_field(P, t, coils):
    field = np.linalg.norm(coil_incident_field(P, t, coils), axis=1)
    if not np.all(np.isfinite(field)):
        raise ValueError("The incident field contains non-finite values.")
    return field


def main():
    # stays up between updates: the mesh loads once, every line on stdin asks
    # for the field of the coils file as it is now
    model_path, coils_path, output_path = sys.argv[1:]
    P, t = load_model(model_path)
    for _ in sys.stdin:
        np.save(output_path, incident_field(P, t, load_coils(coils_path)))
        print(DONE, flush=True)


if __name__ == "__main__":
    main()
