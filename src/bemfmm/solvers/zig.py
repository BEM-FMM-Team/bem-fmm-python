"""
The TMS and TES solves on zbemfmm, which does everything between the head model
and the fields in one call. tms.solve and tdcs.solve use it unless BEMFMM_ZIG=0
"""

import os
from dataclasses import asdict
from time import perf_counter

import numpy as np

# pyrefly: ignore [missing-import]
import zbemfmm

from bemfmm.constants import mu0
from bemfmm.mesh import mesh_areas, mesh_tricenter
from bemfmm.results import Result

from .common import report

# relative error of the FMM in every iteration. TES needs the tighter one to be
# as close in gray matter as FMM3D at 1e-2
EPS_SOLVE_TMS = 1e-3
EPS_SOLVE_TES = 1e-4


def enabled():
    return os.environ.get("BEMFMM_ZIG") != "0"


def _options(options, eps_solve, neighbors_p=16):
    return zbemfmm.Options(
        eps_solve=eps_solve,
        neighbors=options.num_neighbors,
        potential_neighbors=neighbors_p,
        gauss=options.gauss,
        max_iterations=options.iter,
        tolerance=options.relres,
        weight=options.weight,
    )


def _progress(progress, total):
    def forward(stage, iteration, residual):
        steps = (iteration, total) if stage == "solve" else (0, 0)
        report(progress, stage, *steps, residual if iteration else None)

    return forward


def coil_wire(coils):
    centers, moments = [], []
    for coil in coils:
        P0 = coil.Pwire[coil.Ewire[:, 0]]
        P1 = coil.Pwire[coil.Ewire[:, 1]]
        centers.append(0.5 * (P0 + P1))
        moments.append((P1 - P0) * coil.Swire * mu0 * coil.dIdt)
    return np.vstack(centers), np.vstack(moments)


def solve_tms(model, coils, options, progress=None) -> Result:
    mesh = zbemfmm.Mesh(model.P, model.t, model.normals, model.condin, model.condout)
    s = zbemfmm.tms(
        mesh,
        *coil_wire(coils),
        _options(options, EPS_SOLVE_TMS),
        _progress(progress, options.iter),
    )
    result = Result(
        kind="tms",
        tissues=list(model.names),
        P=model.P,
        t=model.t,
        normals=model.normals,
        interface=model.interface,
        fields={
            "c": s.density,
            "E": s.field,
            "Emag": s.magnitude,
            "En": s.normal_field,
            "Jn": s.normal_current,
        },
        resvec=s.residuals,
    )
    charge = s.density * mesh.areas
    result.stamp(
        tissue_index=str(model.index_path),
        model_fingerprint=model.fingerprint(),
        options=asdict(options),
        coils=[coil.to_dict() for coil in coils],
        iterations=len(s.residuals),
        relres=float(s.residuals[-1]),
        conservation_law_error=float(np.sum(charge) / np.sum(np.abs(charge))),
        timings=s.seconds,
    )
    return result


def solve_tdcs(model, electrodes, options, progress=None) -> Result:
    from .tdcs import imprint_electrodes

    start = perf_counter()
    report(progress, "imprint")
    P, t, normals, condin, condout, interface, indicator = imprint_electrodes(
        model.P,
        model.t,
        model.normals,
        model.condin,
        model.condout,
        model.interface,
        model.tissue_id(options.skin),
        np.array([e.center for e in electrodes], dtype=float),
        np.array([e.effective_radius for e in electrodes], dtype=float),
        [e.outline for e in electrodes],
        [e.is_circle for e in electrodes],
    )
    imprint = perf_counter() - start

    mesh = zbemfmm.Mesh(
        P,
        t,
        normals,
        condin,
        condout,
        centers=mesh_tricenter(P, t),
        areas=mesh_areas(P, t),
    )
    facets = [np.flatnonzero(indicator == m + 1) for m in range(len(electrodes))]
    s = zbemfmm.tes(
        mesh,
        facets,
        [e.voltage for e in electrodes],
        _options(options, EPS_SOLVE_TES, options.num_neighbors_p),
        _progress(progress, options.iter),
    )
    result = Result(
        kind="tdcs",
        tissues=list(model.names),
        P=P,
        t=t,
        normals=normals,
        interface=interface,
        fields={
            "c": s.density,
            "E": s.field,
            "Emag": s.magnitude,
            "En": s.normal_field,
            "Jn": s.normal_current,
            "Pot": s.potential,
        },
        resvec=s.residuals,
        electrodes=indicator,
    )
    result.stamp(
        tissue_index=str(model.index_path),
        model_fingerprint=model.fingerprint(),
        options=asdict(options),
        electrodes=[
            {
                **electrode.to_dict(),
                "facets": int(len(index)),
                "solved_voltage": float(v),
                "current": float(current),
            }
            for electrode, index, v, current in zip(
                electrodes, facets, s.voltages, s.currents
            )
        ],
        total_current=float(np.sum(s.currents)),
        power=float(np.sum(s.voltages * s.currents)),
        iterations=len(s.residuals),
        relres=float(s.residuals[-1]),
        timings={"imprint": imprint, **s.seconds},
    )
    return result
