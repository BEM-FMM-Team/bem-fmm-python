import unittest
from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np

from scripts.uniform_sphere_report import (
    LETTER_SIZE,
    SPHERE_TISSUES,
    add_tissue_boundaries,
    radial_rms_summary,
    surface_error_figure,
    surface_rmse_figure,
)


def test_tissue_boundaries_identify_unsampled_layers():
    fig, ax = plt.subplots()
    try:
        add_tissue_boundaries(ax)
        np.testing.assert_allclose(
            [line.get_xdata()[0] for line in ax.lines], [25, 28, 36, 42]
        )
        assert ax.get_xlim()[1] > 42
        assert any("No samples" in text.get_text() for text in ax.texts)
    finally:
        plt.close(fig)


class SurfaceRmseFigureTest(unittest.TestCase):
    def test_percentages_use_outer_reference_and_are_not_capped(self):
        rows = [
            {
                "interface": "brain-csf",
                "depth_from_outer_mm": 17,
                "RMSE_over_outer_reference_RMS": 0.008,
            },
            {
                "interface": "skin-air",
                "depth_from_outer_mm": 0,
                "RMSE_over_outer_reference_RMS": 1.2,
            },
            {"interface": "all", "RMSE_over_outer_reference_RMS": 0.5},
        ]
        figure = surface_rmse_figure(rows)
        try:
            axis = figure.axes[0]
            np.testing.assert_allclose(
                [bar.get_width() for bar in axis.patches], [0.8, 120.0]
            )
            self.assertGreater(axis.get_xlim()[1], 120.0)
            self.assertIn("120.000%", [text.get_text() for text in axis.texts])
            np.testing.assert_array_equal(figure.get_size_inches(), LETTER_SIZE)
        finally:
            plt.close(figure)


class RadialRmsSummaryTest(unittest.TestCase):
    def test_equal_weighted_rms_mean_and_population_sd(self):
        rows = [
            {"radius_mm": 1.0, "RMS_error_V_per_m": 1.0, "sample_points": 2},
            {"radius_mm": 2.0, "RMS_error_V_per_m": 2.0, "sample_points": 5},
            {"radius_mm": 4.0, "RMS_error_V_per_m": 6.0, "sample_points": 8},
        ]
        summary = radial_rms_summary(rows)
        self.assertEqual(summary["radial_samples"], 3)
        self.assertEqual(summary["radius_min_mm"], 1.0)
        self.assertEqual(summary["radius_max_mm"], 4.0)
        self.assertEqual(summary["radius_weighting"], "equal")
        self.assertEqual(summary["standard_deviation_ddof"], 0)
        self.assertAlmostEqual(summary["mean_RMS_error_V_per_m"], 3.0)
        self.assertAlmostEqual(summary["SD_RMS_error_V_per_m"], np.sqrt(14 / 3))


class SurfaceErrorFigureTest(unittest.TestCase):
    def test_signed_normalized_distribution_and_constant_interface(self):
        indices = np.repeat(np.arange(4), 3)
        model = SimpleNamespace(
            facets=lambda tissue: indices == SPHERE_TISSUES.index(tissue)
        )
        values = np.array([-2.0, 0.0, 4.0] * 3 + [0.0, 0.0, 0.0])
        result = SimpleNamespace(fields={"c": values})
        rows = [{"interface": "skin-air", "reference_RMS_V_per_m": 2.0}]
        figure = surface_error_figure(model, result, np.zeros(12), rows)
        try:
            violin, box = figure.axes
            vertices = violin.collections[0].get_paths()[0].vertices
            self.assertAlmostEqual(vertices[:, 1].min(), -1.0)
            self.assertAlmostEqual(vertices[:, 1].max(), 2.0)
            self.assertIn("Signed", violin.get_ylabel())
            self.assertIn("Boxplot", box.get_title())
            np.testing.assert_array_equal(figure.get_size_inches(), LETTER_SIZE)
            self.assertGreater(violin.get_position().y0, box.get_position().y0)
            self.assertLess(box.get_ylim()[0], -1.0)
            self.assertGreater(box.get_ylim()[1], 2.0)
        finally:
            plt.close(figure)
