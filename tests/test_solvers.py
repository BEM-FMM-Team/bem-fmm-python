"""
Regression tests on the four-layer sphere. The TMS reference numbers are of
the charge after the low-pass filter. The tDCS ones come from the snap to the
lowest facet index among ties, E0 and E1 sit on the poles where 8 skin facets
are equally close. The solvers run without the cache
"""

import dataclasses
import importlib

import numpy as np
import pytest

# pyrefly: ignore [missing-import]
from cbemfmm import neighbor_ints_Pn, potint2

from bemfmm.charge import (
    potential_neighbor_ints,
    surface_field_electric_subdiv,
    volume_field_electric,
)
from bemfmm.coils import default_coil
from bemfmm.electrode import Electrode
from bemfmm.fgmres import fgmres
from bemfmm.mesh.mesh_tri import mesh_tri
from bemfmm.results import Result
from bemfmm.solvers import tdcs, tms, uniform
from bemfmm.solvers.common import check_solution, nearest_neighbors

RTOL = 1e-6

# the references were made with these, not the defaults
TMS_OPTIONS = tms.TMSOptions(num_neighbors=4, iter=20, relres=1e-4)
TDCS_OPTIONS = tdcs.TDCSOptions(
    num_neighbors=512, num_neighbors_p=32, iter=50, relres=1e-6
)
TDCS_FACETS = [807, 807, 465]
TDCS_CURRENTS = [
    1.1083815356367741e-2,
    -1.4623928903979705e-2,
    3.540049697076225e-3,
]
UNIFORM_NORM_C = 493.7848575424039


@pytest.mark.slow
def test_tms_default_coil(sphere, tmp_path):
    result = tms.solve(sphere, [default_coil()], TMS_OPTIONS)
    c, Emag, En = result.fields["c"], result.fields["Emag"], result.fields["En"]

    np.testing.assert_allclose(np.linalg.norm(c), 8597.781903372437, rtol=RTOL)
    np.testing.assert_allclose(Emag.max(), 24.403629649357367, rtol=RTOL)
    np.testing.assert_allclose(
        Emag[sphere.facets("brain")].max(), 9.081840359815644, rtol=RTOL
    )
    np.testing.assert_allclose(
        En[sphere.facets("brain")].sum(), -103.82001594835106, rtol=RTOL
    )
    # nothing flows into the air
    assert np.all(result.fields["Jn"][sphere.facets("skin")] == 0)

    result.save(tmp_path)
    again = Result.load(tmp_path)
    assert again.kind == "tms"
    np.testing.assert_array_equal(again.fields["c"], c)
    assert again.info["coils"][0]["type"] == "default"


@pytest.mark.slow
def test_tdcs_three_electrodes(sphere, monkeypatch):
    electrodes = [
        Electrode("E0", [0, 0, 0.042], 0.008, 1.0),
        Electrode("E1", [0, 0, -0.042], 0.008, -1.0),
        Electrode("E2", [0.042, 0, 0], 0.006, 0.5),
    ]
    plain_calls = 0
    plain = tdcs.surface_field_electric_plain

    def counted_plain(*args, **kwargs):
        nonlocal plain_calls
        plain_calls += 1
        return plain(*args, **kwargs)

    monkeypatch.setattr(tdcs, "surface_field_electric_plain", counted_plain)
    result = tdcs.solve(sphere, electrodes, TDCS_OPTIONS)
    info = result.info["electrodes"]

    assert plain_calls == 1
    assert [e["facets"] for e in info] == TDCS_FACETS
    np.testing.assert_allclose([e["current"] for e in info], TDCS_CURRENTS, rtol=RTOL)
    np.testing.assert_allclose(
        [e["solved_voltage"] for e in info], [1.0, -1.0, 0.5], atol=2e-4
    )
    # what goes in comes out
    assert abs(result.info["total_current"]) < 1e-3 * max(
        abs(e["current"]) for e in info
    )


@pytest.mark.slow
def test_tdcs_gauss(sphere):
    electrodes = [
        Electrode("E0", [0, 0, 0.042], 0.008, 1.0),
        Electrode("E1", [0, 0, -0.042], 0.008, -1.0),
        Electrode("E2", [0.042, 0, 0], 0.006, 0.5),
    ]
    options = dataclasses.replace(TDCS_OPTIONS, gauss=7)
    result = tdcs.solve(sphere, electrodes, options)
    currents = np.array([e["current"] for e in result.info["electrodes"]])

    # the references use 25 points, 7 points lands about 2e-4 away
    np.testing.assert_allclose(currents, TDCS_CURRENTS, rtol=1e-3)
    assert np.abs(currents / TDCS_CURRENTS - 1).max() > 1e-5


@pytest.mark.slow
def test_tdcs_symmetric_pair(sphere):
    electrodes = [
        Electrode("A", [0, 0, 0.042], 0.008, 1.0),
        Electrode("C", [0, 0, -0.042], 0.008, -1.0),
    ]
    result = tdcs.solve(sphere, electrodes, TDCS_OPTIONS)
    a, c = (e["current"] for e in result.info["electrodes"])
    np.testing.assert_allclose(a, -c, rtol=1e-6)
    np.testing.assert_allclose(result.info["power"], 2 * a, rtol=1e-6)


@pytest.mark.slow
def test_potential_integrals_by_source_facet(sphere):
    # the rows picked out of the integrals over the neighbors of every facet
    rows = np.array([5, 3000, 7000, 13000])
    PC = potential_neighbor_ints(
        sphere.P, sphere.t, sphere.normals, sphere.center, sphere.area, rows, 16
    )
    full = neighbor_ints_Pn(
        sphere.P,
        sphere.t,
        sphere.normals,
        sphere.center,
        nearest_neighbors(sphere.center, 16),
        np.ravel(sphere.area),
        25,
    )
    assert PC.nnz == full[rows].nnz
    assert abs(PC - full[rows]).max() < 1e-15


def test_subdivided_field_is_the_direct_sum(sphere):
    # 300 facets, every sub-charge sees all the others but not itself
    t = sphere.t[:300]
    area = np.ravel(sphere.area)[:300]
    c = np.random.default_rng(0).normal(size=300)
    Pot, E = surface_field_electric_subdiv(c, sphere.P, t, area, prec=1e-10)

    coeff, weights, G = mesh_tri(3)
    points = np.einsum("pg,npx->ngx", coeff, sphere.P[t]).reshape(-1, 3)
    q = np.outer(c * area, weights).ravel()
    d = points[:, None, :] - points[None, :, :]
    r = np.linalg.norm(d, axis=2)
    np.fill_diagonal(r, np.inf)
    pot = (q / r).sum(axis=1) / (4 * np.pi)
    field = (q[None, :, None] * d / r[:, :, None] ** 3).sum(axis=1) / (4 * np.pi)

    np.testing.assert_allclose(Pot, pot.reshape(-1, G) @ weights, rtol=1e-8)
    np.testing.assert_allclose(
        E, np.einsum("ngx,g->nx", field.reshape(-1, G, 3), weights), atol=1e-8
    )


def test_volume_field_replaces_near_facets(sphere, monkeypatch):
    # with every facet near, only the exact integrals are left
    module = importlib.import_module("bemfmm.charge.volume_field_electric")
    monkeypatch.setattr(module, "CHUNK", 7)
    m = slice(0, 300)
    c = np.random.default_rng(0).normal(size=300)
    points = sphere.center[:20] * np.linspace(0.9, 1.1, 20)[:, None]
    E = volume_field_electric(
        points,
        c,
        sphere.P,
        sphere.t[m],
        sphere.center[m],
        sphere.area[m],
        sphere.normals[m],
        1e4,
        1e-10,
    )
    exact = np.zeros((20, 3))
    for charge, corners, normal in zip(c, sphere.P[sphere.t[m]], sphere.normals):
        r1, r2, r3 = corners[:, None, :].astype(float)
        normal = normal[None, :].astype(float)
        exact -= charge / (4 * np.pi) * potint2(r1, r2, r3, normal, points)
    np.testing.assert_allclose(E, exact, atol=1e-9 * np.abs(exact).max())


@pytest.mark.slow
def test_uniform_field_is_shielded(sphere):
    # no current leaves into air, so the total field inside must vanish
    result = uniform.solve(sphere)
    np.testing.assert_allclose(
        np.linalg.norm(result.fields["c"]), UNIFORM_NORM_C, rtol=RTOL
    )

    rng = np.random.default_rng(0)
    points = rng.normal(size=(200, 3))
    points *= 0.020 / np.linalg.norm(points, axis=1)[:, None]
    E = volume_field_electric(
        points,
        result.fields["c"],
        sphere.P,
        sphere.t,
        sphere.center,
        sphere.area,
        sphere.normals,
        2,
        1e-4,
    )
    E_total = E + np.array([1.0, 0.0, 0.0])
    assert np.median(np.linalg.norm(E_total, axis=1)) < 0.05


@pytest.mark.parametrize("restart, max_iters", [(30, 1), (5, 20)])
def test_fgmres_dense(restart, max_iters):
    rng = np.random.default_rng(0)
    M = 4 * np.eye(30) + rng.normal(size=(30, 30)) / np.sqrt(30)
    x_true = rng.normal(size=30)
    b = M @ x_true
    calls = []

    x, its, resids = fgmres(
        lambda v: M @ v,
        b,
        1e-10,
        restart,
        max_iters,
        callback=lambda j, r: calls.append(r),
    )

    assert resids[-1] < 1e-10
    assert calls == resids
    assert its[0] <= max_iters and its[1] <= restart
    assert np.linalg.norm(M @ x - b) / np.linalg.norm(b) < 1e-9
    assert np.linalg.norm(x - x_true) / np.linalg.norm(x_true) < 1e-9


def test_fgmres_stops_on_nan():
    rng = np.random.default_rng(0)
    M = 4 * np.eye(30) + rng.normal(size=(30, 30)) / np.sqrt(30)
    calls = []

    def matvec(v):
        calls.append(1)
        return M @ v if len(calls) < 3 else np.full(30, np.nan)

    x, _, resids = fgmres(matvec, rng.normal(size=30), 1e-10, 30, 5)

    assert len(calls) == 3
    assert np.isnan(resids[-1])
    with pytest.raises(RuntimeError, match="not finite"):
        check_solution(x, resids)
