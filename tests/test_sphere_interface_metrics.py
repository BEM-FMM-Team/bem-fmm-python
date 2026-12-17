from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np
import pytest

from bemfmm.charge.fmm3d import lfmm3d
from scripts.eeg_sphere_report import case_figure, error_distribution_figure
from scripts import sphere_interface_metrics
from scripts.sphere_interface_metrics import (
    interface_facets, relative_error, tes_surface_potential,
)
from scripts.tes_scalp_potential import integrate_near
from scripts.tes_sphere_report import radial_error_figure


def test_interface_sampling_excludes_other_radii():
    vertices = np.array(
        [
            [1, 0, 0], [1, 0, 0], [1, 0, 0],
            [-1, 0, 0], [-1, 0, 0], [-1, 0, 0],
            [2, 0, 0], [2, 0, 0], [2, 0, 0],
        ],
        dtype=float,
    )
    triangles = np.arange(9).reshape(3, 3)
    centers = vertices[triangles].mean(axis=1)
    facets, rows = interface_facets(vertices, triangles, centers, 1, count=1)
    assert facets.tolist() == [0, 1]
    assert rows[0] in facets
    with pytest.raises(ValueError, match="not enough facets"):
        interface_facets(vertices, triangles, centers, 1, count=3)


def test_relative_interface_potential_error():
    assert relative_error([2, 4], [1, 2]) == pytest.approx(1)
    with pytest.raises(ValueError, match="zero reference"):
        relative_error([1, 2], [0, 0])


def test_tes_potential_cache_checks_charge_and_origin_gauge(tmp_path, monkeypatch):
    calls = []

    def fake_fmm(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(pottarg=np.array([0.5, 4.0]))

    monkeypatch.setattr(sphere_interface_metrics, "lfmm3d", fake_fmm)
    geometry = {"center": np.zeros((2, 3)), "area": np.ones(2)}
    charge = np.array([1.0, 2.0])
    rows = np.array([1])
    np.testing.assert_allclose(
        tes_surface_potential(tmp_path, 4, 8, charge, geometry, rows), [3.5]
    )
    np.testing.assert_allclose(
        tes_surface_potential(tmp_path, 4, 8, charge, geometry, rows), [3.5]
    )
    assert len(calls) == 1
    with pytest.raises(ValueError, match="saved numerical potential differs"):
        tes_surface_potential(tmp_path, 4, 8, charge * 2, geometry, rows)


def test_tes_contact_duffy_integration_converges():
    triangle = np.array(
        [[[0.0004, 0, 0.042], [0, 0.0004, 0.042], [-0.0004, -0.0004, 0.042]]]
    )
    target = np.array([0.0, 0.0, 1.0])
    low = integrate_near(triangle, target, 16, self_index=0)
    high = integrate_near(triangle, target, 32, self_index=0)
    assert np.isfinite(high[0])
    np.testing.assert_allclose(low, high, rtol=1e-5)


def test_target_fmm_omits_coincident_source_like_surface_fmm():
    sources = np.array([[0.1, 0.2, 0.4], [0.2, 0.5, 0.3], [0.3, 0.1, 0.7]])
    charges = np.array([1.0, -0.5, 0.25])
    surface = lfmm3d(eps=1e-6, sources=sources, charges=charges, pg=1)
    target = lfmm3d(eps=1e-6, sources=sources, charges=charges, targets=sources, pgt=1)
    np.testing.assert_allclose(target.pottarg, surface.pot, rtol=1e-6, atol=1e-10)


def test_single_setting_error_figures_identify_neighbors():
    fig = error_distribution_figure({"centered": np.array([0.0, 1e-6])}, 16, 64)
    assert "16 field / 64 potential neighbors" in fig._suptitle.get_text()
    plt.close(fig)
    fig = case_figure(
        "centered", np.array([[0, 0, 1], [0, 0, -1]]),
        np.array([1e-6, -1e-6]), np.array([1e-6, -1e-6]),
        {"relative_L2": 0.0, "RMSE_uV": 0.0}, 16, 64,
    )
    assert "16 field / 64 potential neighbors" in fig._suptitle.get_text()
    plt.close(fig)
    fig = radial_error_figure([{"radius_mm": 1, "relative_L2": 0.1}], 128)
    assert "128 field / 128 potential neighbors" in fig.axes[0].get_title()
    plt.close(fig)
