import numpy as np

from bemfmm.gui.field_display import (
    AUTO_COLOR_PERCENTILES,
    charge_density_display_scale,
    percentile_color_limits,
    selected_result_values,
)


def test_charge_density_display_scale_uses_prefix_for_magnitude():
    scale, unit = charge_density_display_scale(np.array([-2e-10, 5e-10]))

    assert scale == 1e12
    assert unit == "pC/m^2"


def test_charge_density_display_scale_keeps_zero_in_base_units():
    scale, unit = charge_density_display_scale(np.zeros(3))

    assert scale == 1
    assert unit == "C/m^2"


def test_percentile_color_limits_use_requested_percentiles():
    low, high = percentile_color_limits(np.arange(100), 5, 95)

    np.testing.assert_allclose([low, high], [4.95, 94.05])


def test_auto_color_limits_use_half_and_ninety_nine_and_a_half_percentiles():
    low, high = percentile_color_limits(np.arange(100), *AUTO_COLOR_PERCENTILES)

    np.testing.assert_allclose([low, high], [0.495, 98.505])


def test_manual_percentile_color_limits():
    low, high = percentile_color_limits(np.arange(100), 10, 90)

    np.testing.assert_allclose([low, high], [9.9, 89.1])


def test_selected_result_values_combines_checked_tissues():
    class Result:
        tissue_values = {
            "gm": np.array([1.0, 2.0]),
            "wm": np.array([3.0]),
        }

        def on(self, name, tissue):
            return self.tissue_values[tissue]

    values = selected_result_values(Result(), "E", ["gm", "wm"])

    np.testing.assert_array_equal(values, [1.0, 2.0, 3.0])


def test_selected_result_values_is_empty_when_none_checked():
    class Result:
        def on(self, name, tissue):
            raise AssertionError("no tissues were selected")

    assert selected_result_values(Result(), "E", []) is None


def test_viewport_toggles_normal_orientation_colors():
    from vedo import Mesh

    from bemfmm.gui.viewport import Viewport

    points = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])
    faces = np.array([[0, 1, 2], [0, 2, 1]])
    mesh = Mesh([points, faces]).color("#888888")

    viewport = object.__new__(Viewport)
    viewport.surfaces = {"sphere": mesh}
    viewport.surface_colors = {"sphere": "#888888"}
    viewport.surface_normal_outward = {}
    viewport.normal_orientation = False
    viewport.render = lambda: None

    viewport.set_normal_orientation(True)

    np.testing.assert_array_equal(mesh.celldata["normal_outward"], [1, 0])
    assert mesh.actor.GetMapper().GetScalarVisibility()

    viewport.set_normal_orientation(False)

    assert not mesh.actor.GetMapper().GetScalarVisibility()


def test_viewport_toggles_triangle_edges():
    from vedo import Mesh

    from bemfmm.gui.viewport import Viewport

    mesh = Mesh([np.eye(3), np.array([[0, 1, 2]])])
    viewport = object.__new__(Viewport)
    viewport.surfaces = {"sphere": mesh}
    viewport.triangle_edges = False
    viewport.edge_color = (0.46, 0.43, 0.42)
    viewport.render = lambda: None

    viewport.set_triangle_edges(True)

    prop = mesh.actor.GetProperty()
    assert prop.GetEdgeVisibility()
    assert tuple(prop.GetEdgeColor()) == viewport.edge_color
    assert prop.GetLineWidth() == 1.0

    viewport.set_triangle_edges(False)

    assert not prop.GetEdgeVisibility()
