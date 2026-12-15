"""
Coil placement used by the gui, on the four-layer sphere
"""

import numpy as np
import pytest

from bemfmm.coils import default_coil, default_params, make_coil
from bemfmm.coils.generators import GENERATORS
from bemfmm.coils.rotation import axis_twist, twisted
from bemfmm.gui.stimulation import Stimulation


class Quiet:
    # stands in for the 3D view
    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def coil_axis(coil):
    axis = coil.centerline[0] - coil.centerline[1]
    return axis / np.linalg.norm(axis)


def placed_coil(sphere):
    stim = Stimulation(Quiet())
    stim.set_surface(*sphere.surface("skin"))
    coil = make_coil("ring", default_params("ring"))
    return stim, stim.add_coil(coil), coil


def test_ray_leaves_the_skin(sphere):
    stim, _, _ = placed_coil(sphere)
    hit = stim.surface.first_hit(np.zeros(3), np.array([0.0, 0.0, 1.0]))
    np.testing.assert_allclose(hit[:2], 0, atol=1e-12)
    np.testing.assert_allclose(hit[2], 0.042, rtol=1e-3)
    assert stim.surface.first_hit(np.array([0, 0, 0.05]), np.array([0, 0, 1.0])) is None


def test_aim_follows_the_skin_normal(sphere):
    stim, id, coil = placed_coil(sphere)
    target = np.array([0.010, 0.005, 0.020])
    stim.aim_coil(id, target, 0.010)

    _, point, normal = stim.nearest(target)
    np.testing.assert_allclose(
        coil.com, point + normal * (0.010 + coil.bottom_to_com), atol=1e-12
    )
    np.testing.assert_allclose(coil_axis(coil), normal, atol=1e-9)


def test_aim_follows_the_align_tissue(sphere):
    stim, id, coil = placed_coil(sphere)
    stim.set_align(*sphere.surface("brain"))
    target = np.array([0.010, 0.005, 0.020])
    stim.aim_coil(id, target, 0.010)

    _, anchor, normal = stim.align.nearest(target)
    np.testing.assert_allclose(coil_axis(coil), normal, atol=1e-9)
    hit = stim.surface.first_hit(anchor, normal)
    np.testing.assert_allclose(np.linalg.norm(hit), 0.042, rtol=5e-3)
    np.testing.assert_allclose(
        coil.com, hit + normal * (0.010 + coil.bottom_to_com), atol=1e-12
    )

    # a new distance slides the coil along its own axis
    stim.set_distance(id, 0.020)
    np.testing.assert_allclose(coil_axis(coil), normal, atol=1e-9)
    np.testing.assert_allclose(
        coil.com, hit + normal * (0.020 + coil.bottom_to_com), atol=1e-9
    )


@pytest.mark.parametrize(("angle", "facing"), [(40, 1), (140, -1)])
@pytest.mark.parametrize("separate_align", [False, True])
def test_drag_preserves_coil_facing_and_keeps_other_coils_still(
    angle, facing, separate_align
):
    points = np.array(
        [[-0.02, -0.02, 0], [0.02, -0.02, 0], [0.02, 0.02, 0], [-0.02, 0.02, 0]]
    )
    triangles = np.array([[0, 1, 2], [0, 2, 3]])
    stim = Stimulation(Quiet())
    stim.set_surface(points, triangles)
    if separate_align:
        stim.set_align(points - [0, 0, 0.01], triangles)
    coil, other = default_coil(), default_coil()
    angle = np.radians(angle)
    coil.place(
        np.array([0, 0, 0.04]),
        twisted(np.array([np.sin(angle), 0, np.cos(angle)]), 35),
    )
    coil.distance = 0.01
    coil_id = stim.insert_coil(coil)
    stim.insert_coil(other)
    other_position, other_rotation = other.com.copy(), other.rot.copy()
    _, initial_twist = axis_twist(coil.rot)

    stim.drag_coil(coil_id, np.array([0.005, 0.004, 0]))

    np.testing.assert_allclose(coil_axis(coil), [0, 0, facing], atol=1e-9)
    np.testing.assert_allclose(axis_twist(coil.rot)[1], initial_twist, atol=1e-9)
    assert coil.com[2] > 0
    np.testing.assert_array_equal(other.com, other_position)
    np.testing.assert_array_equal(other.rot, other_rotation)


@pytest.mark.parametrize("facing", [1, -1])
def test_drag_gesture_keeps_facing_across_opposite_sides_of_sphere(sphere, facing):
    stim, coil_id, coil = placed_coil(sphere)
    stim.aim_coil(coil_id, np.array([0, 0, 0.042]), 0.01)
    if facing < 0:
        stim.flip_coil(coil_id)
    stim.begin_coil_drag(coil_id)

    for point in (np.array([0, 0, -0.042]), np.array([0.042, 0, 0])):
        stim.drag_coil(coil_id, point)
        _, _, normal = stim.nearest(coil.com)
        assert facing * np.dot(coil_axis(coil), normal) > 0.99

    stim.end_coil_drag()
    assert stim.drag_facing is None


@pytest.mark.parametrize("separate_align", [False, True])
def test_flipped_coil_keeps_facing_when_reoriented_aimed_and_repositioned(
    separate_align,
):
    points = np.array(
        [[-0.02, -0.02, 0], [0.02, -0.02, 0], [0.02, 0.02, 0], [-0.02, 0.02, 0]]
    )
    triangles = np.array([[0, 1, 2], [0, 2, 3]])
    stim = Stimulation(Quiet())
    stim.set_surface(points, triangles)
    if separate_align:
        stim.set_align(points - [0, 0, 0.01], triangles)
    coil = default_coil()
    coil.place(np.array([0, 0, 0.04]), twisted(np.array([0, 0, 1]), 20))
    coil_id = stim.insert_coil(coil)
    stim.flip_coil(coil_id)

    stim.auto_orient(coil_id)
    np.testing.assert_allclose(coil_axis(coil), [0, 0, -1], atol=1e-9)
    stim.aim_coil(coil_id, np.array([0.005, 0.004, 0]), 0.01)
    np.testing.assert_allclose(coil_axis(coil), [0, 0, -1], atol=1e-9)
    stim.set_distance(coil_id, 0.02)
    np.testing.assert_allclose(coil_axis(coil), [0, 0, -1], atol=1e-9)
    assert coil.com[2] > 0


@pytest.mark.parametrize(
    "make", [default_coil, lambda: make_coil("ring", default_params("ring"))]
)
def test_distance_is_to_the_coil_bottom(sphere, make):
    stim = Stimulation(Quiet())
    stim.set_surface(*sphere.surface("skin"))
    coil = make()
    id = stim.add_coil(coil)

    stim.set_distance(id, 0.010)
    axis = coil_axis(coil)
    bottom = np.min((coil.cad_P - coil.com) @ axis)
    np.testing.assert_allclose(bottom, -coil.bottom_to_com, atol=1e-12)
    lowest = coil.com + bottom * axis
    np.testing.assert_allclose(stim.nearest(lowest)[0], 0.010, atol=1e-4)

    # moving by hand reads the distance back the same way
    stim.move_coil(id, coil.com + 0.005 * axis)
    np.testing.assert_allclose(coil.distance, 0.015, atol=1e-4)


def test_wire_and_cad_share_a_frame():
    # the generators give both in one frame, placing must not shift one
    params = default_params("MagVenture_Cool_B35")
    made = GENERATORS["MagVenture_Cool_B35"](**params)
    coil = make_coil("MagVenture_Cool_B35", params)
    np.testing.assert_allclose(
        coil.Pwire - coil.cad_P.mean(axis=0),
        made["Pwire"] - made["P"].mean(axis=0),
        atol=1e-12,
    )


class Recorder(Quiet):
    # keeps the last mesh drawn for every key
    def __init__(self):
        self.meshes = {}

    def add_mesh(self, key, P, t, *args, **kwargs):
        self.meshes[key] = (P, t)

    def update_mesh(self, key, P, arrow=None, t=None):
        self.meshes[key] = (P, t)


def test_electrode_shows_the_imprint(sphere):
    # same facets the solver imprints, see TDCS_FACETS in test_solvers.py
    view = Recorder()
    stim = Stimulation(view)
    stim.set_surface(*sphere.surface("skin"))

    placed = [([0, 0, 0.042], 0.008, 807), ([0.042, 0, 0], 0.006, 465)]
    for center, radius, facets in placed:
        id = stim.add_electrode(radius)
        stim.move_electrode(id, np.array(center))
        P, t = view.meshes[f"electrode:{id}"]
        assert len(t) == facets

        # on the skin sphere and inside the electrode, less the lift
        center = stim.electrodes[id].center
        np.testing.assert_allclose(np.linalg.norm(P, axis=1), 0.042, rtol=5e-3)
        assert np.linalg.norm(P - center, axis=1).max() < radius + 2e-4


def test_add_electrode_snaps_to_requested_position(sphere):
    view = Recorder()
    stim = Stimulation(view)
    stim.set_surface(*sphere.surface("skin"))
    position = np.array([0.0, 0.0, 0.042])

    id = stim.add_electrode(xyz=position)

    np.testing.assert_allclose(stim.electrodes[id].center, stim.nearest(position)[1])


@pytest.mark.parametrize("radius", [1e-4, 0.002, 0.008, 0.015])
def test_electrode_imprint_matches_solver(sphere, radius):
    from bemfmm.solvers.tdcs import imprint_electrodes

    view = Recorder()
    stim = Stimulation(view)
    stim.set_surface(*sphere.surface("skin"))
    id = stim.add_electrode(radius)
    electrode = stim.electrodes[id]

    *_, indicator = imprint_electrodes(
        sphere.P,
        sphere.t,
        sphere.normals,
        sphere.condin,
        sphere.condout,
        sphere.interface,
        sphere.tissue_id("skin"),
        electrode.center[None, :],
        np.array([radius]),
    )
    _, t = view.meshes[f"electrode:{id}"]
    assert len(t) == np.sum(indicator == 1)


def test_rotated_scaled_polygon_preview_matches_solver(sphere):
    from bemfmm.electrode_shapes import make_regular_polygon_shape
    from bemfmm.solvers.tdcs import imprint_electrodes

    view = Recorder()
    stim = Stimulation(view)
    stim.set_surface(*sphere.surface("skin"))
    id = stim.add_electrode(xyz=np.array([0, 0, 0.042]))
    shape = make_regular_polygon_shape("Rounded pentagon", 5, True, 1, 24, 18)
    stim.set_shape(id, shape)
    stim.set_electrode_transform(id, scale_x=1.2, scale_y=0.8, rotation_deg=31)
    electrode = stim.electrodes[id]

    *_, indicator = imprint_electrodes(
        sphere.P,
        sphere.t,
        sphere.normals,
        sphere.condin,
        sphere.condout,
        sphere.interface,
        sphere.tissue_id("skin"),
        electrode.center[None, :],
        np.array([electrode.effective_radius]),
        [electrode.outline],
        [False],
    )
    _, preview_triangles = view.meshes[f"electrode:{id}"]

    assert len(preview_triangles) == np.sum(indicator == 1)
