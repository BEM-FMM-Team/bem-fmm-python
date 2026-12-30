"""
The solves on zbemfmm against the references of test_solvers.py. They are not
expected to be the same digits: the FMM errors differ, and at the electrode rims
the integrals react differently to the normals of the imprinted skin
"""

import numpy as np
from test_solvers import TDCS_CURRENTS, TDCS_FACETS, TMS_OPTIONS

from bemfmm.coils import default_coil
from bemfmm.electrode import Electrode
from bemfmm.solvers import tdcs, tms


def test_tms_default_coil(sphere):
    stages = []
    result = tms.solve(
        sphere, [default_coil()], TMS_OPTIONS, lambda stage, *_: stages.append(stage)
    )
    c, Emag = result.fields["c"], result.fields["Emag"]
    np.testing.assert_allclose(np.linalg.norm(c), 8597.78, rtol=1e-2)
    np.testing.assert_allclose(Emag[sphere.facets("brain")].max(), 9.082, rtol=1e-2)
    assert list(dict.fromkeys(stages)) == ["neighbors", "rhs", "solve", "fields"]


def test_tdcs_three_electrodes(sphere):
    electrodes = [
        Electrode("E0", [0, 0, 0.042], 0.008, 1.0),
        Electrode("E1", [0, 0, -0.042], 0.008, -1.0),
        Electrode("E2", [0.042, 0, 0], 0.006, 0.5),
    ]
    result = tdcs.solve(sphere, electrodes)
    info = result.info["electrodes"]
    currents = [e["current"] for e in info]
    assert [e["facets"] for e in info] == TDCS_FACETS
    np.testing.assert_allclose(currents, TDCS_CURRENTS, rtol=2e-2)
    np.testing.assert_allclose(
        [e["solved_voltage"] for e in info], [1.0, -1.0, 0.5], atol=2e-4
    )
