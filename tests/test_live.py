import numpy as np
import pytest

from bemfmm.coils import default_coil
from bemfmm.solvers import tms
from bemfmm.solvers.live import LiveTMS


def coil_at(x):
    coil = default_coil()
    coil.place([x, 0, 0.06])
    return coil


@pytest.fixture(scope="module")
def live(sphere):
    # room for so few directions that they are compressed on the way
    live = LiveTMS(
        sphere.P,
        sphere.t,
        sphere.normals,
        sphere.condin,
        sphere.condout,
        max_directions=16,
    )
    steps = 0
    for x in (0.0, 0.01, 0.02, 0.03):
        live.move([coil_at(x)])
        while live.residual > 1e-3 and steps < 60:
            live.step()
            steps += 1
        assert live.residual <= 1e-3
    assert steps > live.count
    return live


def test_live_field_is_the_one_of_the_full_solve(sphere, live):
    full = tms.solve(sphere, [coil_at(0.03)]).fields["Emag"]
    error = live.magnitude(averaged=True) - full
    assert np.linalg.norm(error) < 5e-3 * np.linalg.norm(full)


def test_live_directions_stay_consistent(live):
    k = live.count
    images = live.images[:k]
    np.testing.assert_allclose(images @ images.T, np.eye(k), atol=1e-4)
    # the kept image and field are those of the kept density
    image, field = live.apply(live.densities[0])
    assert np.linalg.norm(image - live.images[0]) < 1e-2
    kept = live.fields[0]
    assert np.linalg.norm(field - kept) < 1e-2 * np.linalg.norm(kept)


def test_live_starts_from_earlier_positions(live):
    live.move([coil_at(0.02)])
    assert live.residual < 1e-2
