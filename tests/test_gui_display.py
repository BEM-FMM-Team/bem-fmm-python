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
