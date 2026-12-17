import json

import matplotlib.pyplot as plt
import numpy as np
import pytest

from bemfmm.examples.eeg_sphere import scalp_potential
from bemfmm.examples.tes_reciprocity import (
    electrode_leadfield,
    electrode_voltage_leadfield,
    reciprocal_field,
)
from bemfmm.examples.uniform_field import SPHERE_CONDUCTIVITIES, SPHERE_RADII
from scripts.sphere_additional_metrics import (
    numerical_brain_potential,
    relative_charge_difference,
)
from scripts.tes_sphere_report import (
    load_or_compute_leadfield,
    sweep_heatmap,
    validate_reuse_source,
)


def test_single_setting_is_not_presented_as_a_sweep():
    fig = sweep_heatmap(np.array([[0.0379]]), (4,), 80)
    try:
        assert len(fig.axes) == 1
        assert not fig.axes[0].images
        assert any(
            "no convergence sweep" in text.get_text() for text in fig.axes[0].texts
        )
    finally:
        plt.close(fig)


def test_multiple_neighbor_settings_preserve_error_grid():
    errors = np.array([[0.01, 0.02], [0.03, 0.04]])
    fig = sweep_heatmap(errors, (0, 4), 1280)
    try:
        np.testing.assert_array_equal(fig.axes[0].images[0].get_array(), 100 * errors)
        assert fig.axes[0].images[0].get_cmap().name == "jet"
        assert "relative L2 vector error (%)" in fig.axes[0].get_title()
        assert any("Zero disables" in text.get_text() for text in fig.texts)
        assert [text.get_text() for text in fig.axes[0].texts] == [
            "1.00000",
            "2.00000",
            "3.00000",
            "4.00000",
        ]
    finally:
        plt.close(fig)


def test_reused_tes_results_require_matching_settings_and_geometry(tmp_path):
    metadata = {"field_neighbors": (0, 4), "potential_neighbors": (0, 4), "model": "a"}
    source = {"field_neighbors": [4], "potential_neighbors": [4], "model": "a"}
    path = tmp_path / "metadata.json"
    path.write_text(json.dumps(source))
    g = {
        "P": np.zeros((3, 3)),
        "t": np.array([[0, 1, 2]]),
        "indicator": np.array([1]),
        "area": np.array([1.0]),
        "index": np.array([0]),
        "points": np.array([[0.0, 0.0, 0.002]]),
    }
    np.savez(
        tmp_path / "geometry.npz",
        P=g["P"],
        t=g["t"],
        indicator=g["indicator"],
        area=g["area"],
        electrode_indices=g["index"],
        brain_points=g["points"],
    )
    validate_reuse_source(tmp_path, metadata, g)
    source["model"] = "b"
    path.write_text(json.dumps(source))
    with pytest.raises(ValueError, match="settings"):
        validate_reuse_source(tmp_path, metadata, g)


def test_leadfield_chunks_are_reused(tmp_path, monkeypatch):
    calls = []

    def fake_leadfield(radii, conductivities, points, vertices, triangles):
        calls.append(len(points))
        return np.broadcast_to(
            points[:, :, None], (len(points), 3, len(triangles))
        ).copy()

    monkeypatch.setattr("scripts.tes_sphere_report.electrode_leadfield", fake_leadfield)
    g = {
        "points": np.arange(15).reshape(5, 3),
        "P": np.zeros((3, 3)),
        "t": np.array([[0, 1, 2]]),
        "index": np.array([0]),
    }
    first = load_or_compute_leadfield(tmp_path, g, chunk_size=2)
    assert calls == [2, 2, 1]
    calls.clear()
    np.testing.assert_array_equal(load_or_compute_leadfield(tmp_path, g, 2), first)
    assert calls == []


def test_reciprocity_centered_homogeneous_dipole():
    radius, conductivity = 0.042, 0.33
    scale = radius / np.sqrt(3)
    vertices = scale * np.array(
        [
            [1, 1, 1],
            [-1, 1, 1],
            [0, -1, 2**0.5],
            [1, 1, -1],
            [-1, 1, -1],
            [0, -1, -(2**0.5)],
        ]
    )
    triangles = np.array([[0, 1, 2], [3, 4, 5]])
    lead = electrode_leadfield(
        [radius], [conductivity], [[0, 0, 0]], vertices, triangles
    )
    current = np.array([0.001, -0.001])
    field = reciprocal_field(lead, current)
    # Mirror symmetry and the centered homogeneous dipole formula fix the sign.
    assert field[0, 2] < 0
    np.testing.assert_allclose(field[0, :2], 0, atol=1e-14)
    np.testing.assert_allclose(
        reciprocal_field(lead + np.array([[[3.0], [5.0], [7.0]]]), current),
        field,
        atol=1e-14,
    )


def test_reciprocity_rejects_unbalanced_current():
    with pytest.raises(ValueError, match="imbalance"):
        reciprocal_field(np.ones((1, 3, 2)), [1, -0.5])


def test_voltage_reciprocity_gradient_matches_electric_field():
    radius = 0.042
    vertices = (
        radius
        / np.sqrt(3)
        * np.array(
            [[1, 1, 1], [-1, 1, 1], [1, -1, 1], [1, 1, -1], [-1, 1, -1], [1, -1, -1]]
        )
    )
    triangles = np.array([[0, 1, 2], [3, 4, 5]])
    point = np.array([0.002, -0.003, 0.012])
    current = np.array([0.001, -0.001])
    dipoles = electrode_leadfield([radius], [0.33], [point], vertices, triangles)
    field = reciprocal_field(dipoles, current)[0]
    step = 1e-6
    gradient = np.empty(3)
    for axis in range(3):
        offset = np.eye(3)[axis] * step
        leads = electrode_voltage_leadfield(
            [radius], [0.33], [point + offset, point - offset], vertices, triangles
        )
        gradient[axis] = ((leads[0] - leads[1]) @ current) / (2 * step)
    np.testing.assert_allclose(-gradient, field, rtol=2e-8, atol=1e-10)


def test_potential_is_referenced_to_origin():
    center = np.array([[0.04, 0, 0], [0, 0.04, 0]])
    area = np.array([0.001, 0.002])
    charge = np.array([2.0, -0.5])
    points = np.array([[0.01, 0, 0], [0, 0.01, 0]])
    expected = []
    for point in points:
        expected.append(
            np.sum(charge * area / np.linalg.norm(center - point, axis=1))
            - np.sum(charge * area / np.linalg.norm(center, axis=1))
        )
    np.testing.assert_allclose(
        numerical_brain_potential(charge, center, area, points),
        np.array(expected) / (4 * np.pi),
        rtol=1e-12,
    )


def test_charge_difference_is_area_weighted():
    charge = np.array([2.0, 1.0])
    baseline = np.ones(2)
    area = np.array([3.0, 1.0])
    assert relative_charge_difference(charge, baseline, area) == pytest.approx(
        np.sqrt(3 / 4)
    )
    assert relative_charge_difference(baseline, baseline, area) == 0


def test_series_is_converged_near_outer_brain_sample():
    directions = np.vstack((np.eye(3), -np.eye(3)))
    args = (
        SPHERE_RADII,
        SPHERE_CONDUCTIVITIES[:-1],
        [0, 0, 0.023],
        [1, 0, 0],
        directions,
    )
    a = scalp_potential(*args, terms=60)
    b = scalp_potential(*args, terms=90)
    np.testing.assert_allclose(a, b, rtol=1e-11, atol=1e-13)
