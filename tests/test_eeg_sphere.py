import csv
import json
from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np
import pytest
from scipy.sparse import csr_matrix

from bemfmm.charge import potential_neighbor_ints
from bemfmm.examples.eeg_sphere import (
    centered_dipole_brain_potential,
    centered_dipole_interface_potential,
    scalp_boundary_monopole_difference,
    scalp_monopole_difference,
    scalp_potential,
)
from bemfmm.examples.uniform_field import SPHERE_CONDUCTIVITIES, SPHERE_RADII
from bemfmm.solvers.common import apply_contrast, field_neighbor_ints, nearest_neighbors
from scripts.eeg_sphere_neighbors import (
    NEIGHBORS,
    field_prefix,
    heatmap,
    load_saved_solutions,
    plot_saved,
    potential_prefix,
)
from scripts.eeg_sphere_report import (
    CASES,
    compare,
    dipole_geometry_figure,
    load_neighbor_heatmap,
    prepare,
    primary_field,
    sampling_figure,
)


def test_heatmap_uses_jet_and_legible_annotations():
    fig = heatmap((4, 8), np.array([[0.01, 0.02], [0.03, 0.04]]), "centered")
    try:
        assert fig.axes[0].images[0].get_cmap().name == "jet"
        assert "relative L2 error (%)" in fig.axes[0].get_title()
        assert {text.get_color() for text in fig.axes[0].texts} == {"black", "white"}
    finally:
        plt.close(fig)


def test_sampling_and_dipole_geometry_are_separate():
    model = SimpleNamespace(center=np.tile([0.0, 0.0, 0.042], (1024, 1)))
    samples = sampling_figure(model, np.arange(1024))
    dipoles = dipole_geometry_figure()
    try:
        assert "1024 scalp samples" in samples._suptitle.get_text()
        assert len(samples.axes) == 1
        assert all(len(axis.collections) == 2 for axis in samples.axes)
        assert len(dipoles.axes[0].collections) == len(CASES)
        texts = [text.get_text() for text in dipoles.axes[0].texts]
        assert "Centered dipole" in texts
        assert "Off-center dipole" in texts
    finally:
        plt.close(samples)
        plt.close(dipoles)


def test_report_rejects_mismatched_neighbor_sweep_sample_count(tmp_path):
    (tmp_path / "centered.json").write_text(
        json.dumps({"model_fingerprint": "model", "sample_count": 128})
    )
    with pytest.raises(ValueError, match="different scalp sample counts"):
        load_neighbor_heatmap(tmp_path, "model", 1024)


def test_saved_charge_solutions_require_matching_settings(tmp_path):
    name, position, moment = CASES[0]
    model = SimpleNamespace(center=np.zeros((3, 3)), fingerprint=lambda: "model")
    metadata = {
        "case": name,
        "position_m": position,
        "moment_A_m": moment,
        "model_fingerprint": "model",
        "neighbor_counts": NEIGHBORS,
        "neighbor_convention": "nearest observation facets per source, including self",
        "neighbor_selection": "prefix of the single 512-neighbor list",
        "field_fmm_precision": 1e-4,
        "potential_fmm_precision": 1e-6,
        "gmres_tolerance": 1e-6,
        "analytical_terms": 60,
    }
    path = tmp_path / "centered.json"
    path.write_text(json.dumps(metadata))
    for count in NEIGHBORS:
        np.savez(
            tmp_path / f"centered_field_{count}.npz",
            charge=np.ones(3) * count,
            potential=np.zeros(3),
            residual=1e-7,
        )
    saved = load_saved_solutions(tmp_path, name, position, moment, model)
    assert [solution[0][0] for solution in saved] == list(NEIGHBORS)
    metadata["model_fingerprint"] = "different"
    path.write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="model_fingerprint"):
        load_saved_solutions(tmp_path, name, position, moment, model)


def test_neighbor_prefixes_preserve_source_observer_orientation():
    neighbors = np.array([[0, 2, 1], [1, 0, 2], [2, 1, 0]])
    values = np.array([[11, 12, 13], [21, 22, 23], [31, 32, 33]])
    full = csr_matrix(values)
    selected = np.array([[11, 12, 0], [0, 22, 23], [31, 0, 33]])
    np.testing.assert_array_equal(
        field_prefix(full.T.tocsr(), neighbors, 2).toarray(), selected
    )
    rows = np.array([0, 2])
    np.testing.assert_array_equal(
        potential_prefix(full[rows], neighbors, rows, 2, chunk=1).toarray(),
        selected[rows],
    )
    np.testing.assert_array_equal(
        field_prefix(full.T.tocsr(), neighbors, 3).toarray(), values
    )
    np.testing.assert_array_equal(
        potential_prefix(full[rows], neighbors, rows, 3).toarray(), values[rows]
    )
    assert field_prefix(full.T.tocsr(), neighbors, 0).nnz == 0
    assert potential_prefix(full[rows], neighbors, rows, 0, chunk=1).nnz == 0


def test_neighbor_prefixes_match_direct_integrals(sphere):
    count = 100
    center = sphere.center[:count]
    area = sphere.area[:count]
    normals = sphere.normals[:count]
    triangles = sphere.t[:count]
    contrast = sphere.contrast[:count]
    neighbors = nearest_neighbors(center, 8)
    raw = field_neighbor_ints(sphere.P, triangles, normals, center, area, neighbors)
    full = apply_contrast(raw, neighbors, contrast).T.tocsr()
    direct_raw = field_neighbor_ints(
        sphere.P, triangles, normals, center, area, neighbors[:, :4]
    )
    direct = apply_contrast(direct_raw, neighbors[:, :4], contrast)
    np.testing.assert_allclose(
        field_prefix(full, neighbors, 4).toarray(), direct.toarray(), atol=1e-14
    )
    rows = np.array([3, 10, 48, 80])
    full_potential = potential_neighbor_ints(
        sphere.P, triangles, normals, center, area, rows, 8
    )
    direct_potential = potential_neighbor_ints(
        sphere.P, triangles, normals, center, area, rows, 4
    )
    np.testing.assert_allclose(
        potential_prefix(full_potential, neighbors, rows, 4).toarray(),
        direct_potential.toarray(),
        atol=1e-14,
    )


def test_plot_saved_uses_field_and_potential_axes(tmp_path):
    stem = tmp_path / "centered"
    stem.with_suffix(".json").write_text(
        json.dumps({"neighbor_counts": [4, 8], "case": "centered", "sample_count": 128})
    )
    with stem.with_suffix(".csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["field_neighbors", "potential_neighbors", "relative_L2"],
        )
        writer.writeheader()
        for field, potential, error in [
            (4, 4, 0.1),
            (8, 4, 0.2),
            (4, 8, 0.3),
            (8, 8, 0.4),
        ]:
            writer.writerow(
                dict(
                    field_neighbors=field,
                    potential_neighbors=potential,
                    relative_L2=error,
                )
            )
    np.testing.assert_array_equal(plot_saved(stem), [[0.1, 0.2], [0.3, 0.4]])
    assert stem.with_suffix(".pdf").exists()
    assert stem.with_suffix(".png").exists()


def test_report_primary_dipole_uses_si_units():
    position = np.array([0.0, 0.0, 0.0125])
    moment = np.array([1.0, -2.0, 3.0]) * 1e-8
    points = np.array([[0.04, 0, 0], [0, 0.04, 0]])
    field, potential = primary_field(position, moment, points)
    offset = points - position
    distance = np.linalg.norm(offset, axis=1)
    coefficient = 1 / (4 * np.pi * SPHERE_CONDUCTIVITIES[0])
    expected_potential = coefficient * (offset @ moment) / distance**3
    expected_field = coefficient * (
        3 * (offset @ moment)[:, None] * offset / distance[:, None] ** 5
        - moment / distance[:, None] ** 3
    )
    np.testing.assert_allclose(np.ravel(potential), expected_potential, rtol=1e-5)
    np.testing.assert_allclose(field, expected_field, rtol=1e-5)


def test_centered_brain_potential_matches_homogeneous_sphere():
    radius, conductivity = 0.04, 0.33
    points = np.array([[0, 0, 0.002], [0.01, 0, 0.02], [0, 0, radius]])
    moment = np.array([0, 0, 1e-8])
    distances = np.linalg.norm(points, axis=1)
    expected = (points @ moment) / (4 * np.pi * conductivity * distances) * (
        1 / distances**2 + 2 * distances / radius**3
    )
    actual = centered_dipole_brain_potential([radius], [conductivity], moment, points)
    np.testing.assert_allclose(actual, expected, rtol=1e-12)
    with pytest.raises(ValueError, match="away from the dipole"):
        centered_dipole_brain_potential([radius], [conductivity], moment, [[0, 0, 0]])


def test_boundary_monopole_matches_homogeneous_closed_form():
    radius, conductivity = 0.04, 0.33
    cosine = np.array([-1.0, 0.0, 0.7, 0.999])
    separation = np.sqrt(2 * (1 - cosine))
    expected = (
        2 * (1 / separation - 1) + np.log(2 / (1 - cosine + separation))
    ) / (4 * np.pi * conductivity * radius)
    np.testing.assert_allclose(
        scalp_boundary_monopole_difference([radius], [conductivity], cosine),
        expected, rtol=1e-12, atol=1e-12,
    )
    with pytest.raises(ValueError, match="distinct"):
        scalp_boundary_monopole_difference([radius], [conductivity], [1])


def test_boundary_monopole_matches_layered_interior_limit():
    radii = [0.025, 0.028, 0.036, 0.042]
    conductivities = [0.33, 0.01, 1.79, 0.27]
    cosine = np.array([-0.7, 0.0, 0.4, 0.8])
    directions = np.column_stack(
        (np.sqrt(1 - cosine**2), np.zeros(len(cosine)), cosine)
    )
    fractions = np.array([0.92, 0.94, 0.96, 0.98])
    interior = np.array(
        [
            scalp_monopole_difference(
                radii, conductivities, [0, 0, radii[-1] * fraction],
                directions, terms=500,
            )
            for fraction in fractions
        ]
    )
    limit = np.polynomial.polynomial.polyfit(fractions - 1, interior, 3)[0]
    boundary = scalp_boundary_monopole_difference(radii, conductivities, cosine)
    assert np.linalg.norm(limit - boundary) / np.linalg.norm(boundary) < 3e-5


@pytest.mark.parametrize("name,position,moment", CASES)
def test_eeg_forward_against_layered_sphere(
    sphere, eeg_operators, name, position, moment
):
    rows, ec, pc = eeg_operators
    _, analytical, numerical, summary = compare(sphere, rows, ec, pc, position, moment)
    assert abs(np.mean(analytical)) < 1e-18
    assert abs(np.mean(numerical)) < 1e-18
    assert summary["relative_L2"] < 0.1, (name, summary)


@pytest.fixture(scope="module")
def eeg_operators(sphere):
    return prepare(sphere, count=64)


def test_centered_homogeneous_dipole():
    radius, conductivity = 0.042, 0.33
    moment = np.array([2.0, -1.0, 3.0]) * 1e-8
    directions = np.eye(3)
    expected = 3 * directions @ moment / (4 * np.pi * conductivity * radius**2)
    np.testing.assert_allclose(
        scalp_potential([radius], [conductivity], [0, 0, 0], moment, directions),
        expected,
        rtol=1e-13,
    )


def test_centered_interface_potential_matches_homogeneous_solution():
    radius = 0.042
    r = 0.025
    sigma = 0.33
    directions = np.vstack((np.eye(3), -np.eye(3)))
    moment = np.array([0.3, -0.5, 0.7]) * 1e-8
    expected = (
        directions @ moment * (1 / r**2 + 2 * r / radius**3) / (4 * np.pi * sigma)
    )
    actual = centered_dipole_interface_potential(
        [r, 0.035, radius], [sigma] * 3, r, moment, directions
    )
    np.testing.assert_allclose(actual, expected, rtol=1e-13)


@pytest.mark.parametrize("position", [[0, 0, 0], [0.003, -0.005, 0.012]])
def test_monopole_source_difference_gradient_matches_dipole(position):
    directions = np.vstack((np.eye(3), -np.eye(3)))
    position = np.array(position, dtype=float)
    moment = np.array([0.3, -0.5, 0.7])
    step = 1e-6
    args = (SPHERE_RADII, SPHERE_CONDUCTIVITIES[:-1])
    forward = scalp_monopole_difference(*args, position + step * moment, directions)
    backward = scalp_monopole_difference(*args, position - step * moment, directions)
    derivative = (forward - backward) / (2 * step)
    np.testing.assert_allclose(
        derivative, scalp_potential(*args, position, moment, directions), rtol=2e-8
    )
    np.testing.assert_array_equal(
        scalp_monopole_difference(*args, [0, 0, 0], directions), np.zeros(6)
    )


def test_monopole_reference_continuous_across_interfaces():
    directions = np.vstack((np.eye(3), -np.eye(3)))
    epsilon = 1e-10
    for radius in SPHERE_RADII[:-1]:
        values = [
            scalp_monopole_difference(
                SPHERE_RADII,
                SPHERE_CONDUCTIVITIES[:-1],
                [0, 0, radius + offset],
                directions,
                terms=120,
            )
            for offset in (-epsilon, epsilon)
        ]
        np.testing.assert_allclose(*values, rtol=2e-6, atol=1e-9)


def test_monopole_equal_conductivity_layers_match_homogeneous_sphere():
    directions = np.vstack((np.eye(3), -np.eye(3)))
    position = [0, 0, 0.036]
    np.testing.assert_allclose(
        scalp_monopole_difference(
            [0.025, 0.035, 0.042], [0.33] * 3, position, directions, 120
        ),
        scalp_monopole_difference([0.042], [0.33], position, directions, 120),
        rtol=1e-12,
        atol=1e-10,
    )


def test_monopole_in_outer_layer_matches_interface_matrix():
    radii = SPHERE_RADII
    sigmas = SPHERE_CONDUCTIVITIES[:-1]
    source_radius = 0.030
    boundaries = [radii[0], radii[1], source_radius, radii[2]]
    layer_sigmas = [sigmas[0], sigmas[1], sigmas[2], sigmas[2], sigmas[3]]
    expected = 0.0
    for degree in range(1, 5):
        matrix = np.zeros((10, 10))
        rhs = np.zeros(10)
        matrix[0, 1] = 1
        matrix[1, -2:] = [degree, -(degree + 1)]
        for i, radius in enumerate(boundaries):
            ratio = radius / radii[-1]
            basis = np.array([ratio**degree, ratio ** (-degree - 1)])
            derivative = basis * np.array([degree, -(degree + 1)])
            matrix[2 + 2 * i, 2 * i : 2 * i + 2] = basis
            matrix[2 + 2 * i, 2 * i + 2 : 2 * i + 4] = -basis
            matrix[3 + 2 * i, 2 * i : 2 * i + 2] = layer_sigmas[i] * derivative
            matrix[3 + 2 * i, 2 * i + 2 : 2 * i + 4] = -layer_sigmas[i + 1] * derivative
            if radius == source_radius:
                rhs[3 + 2 * i] = (2 * degree + 1) * sigmas[0] / ratio
        expected += np.sum(np.linalg.solve(matrix, rhs)[-2:])
    expected /= 4 * np.pi * sigmas[0] * radii[-1]
    actual = scalp_monopole_difference(
        radii, sigmas, [0, 0, source_radius], [[0, 0, 1]], terms=4
    )
    np.testing.assert_allclose(actual, [expected], rtol=1e-12)


def test_eccentric_homogeneous_radial_dipole_at_poles():
    radius, conductivity, eccentricity = 0.042, 0.33, 0.3
    moment = 1e-8
    directions = np.array([[0, 0, 1], [0, 0, -1]])
    x = eccentricity * directions[:, 2]
    # Sum of (2n+1) * x**(n-1), n >= 1.
    series = 2 / (1 - x) ** 2 + 1 / (1 - x)
    expected = (
        directions[:, 2] * moment * series / (4 * np.pi * conductivity * radius**2)
    )
    np.testing.assert_allclose(
        scalp_potential(
            [radius],
            [conductivity],
            [0, 0, radius * eccentricity],
            [0, 0, moment],
            directions,
        ),
        expected,
        rtol=1e-13,
    )


def test_layered_reference_converges_for_radial_and_tangential_dipoles():
    directions = np.vstack((np.eye(3), -np.eye(3)))
    for moment in ([0, 0, 1e-8], [1e-8, 0, 0]):
        args = (
            SPHERE_RADII,
            SPHERE_CONDUCTIVITIES[:-1],
            [0, 0, 0.0125],
            moment,
            directions,
        )
        np.testing.assert_allclose(
            scalp_potential(*args, terms=30),
            scalp_potential(*args, terms=60),
            atol=1e-15,
        )


def test_equal_conductivity_interfaces_do_not_change_solution():
    directions = np.vstack((np.eye(3), -np.eye(3)))
    args = ([0, 0, 0.0125], [1e-8, -2e-8, 3e-8], directions)
    np.testing.assert_allclose(
        scalp_potential([0.025, 0.036, 0.042], [0.33] * 3, *args),
        scalp_potential([0.042], [0.33], *args),
        rtol=1e-13,
        atol=1e-18,
    )


def test_layered_solution_against_interface_matching_matrix():
    radii = SPHERE_RADII
    sigmas = SPHERE_CONDUCTIVITIES[:-1]
    position = np.array([0.0, 0.0, 0.0125])
    moment = np.array([1.0, -2.0, 3.0]) * 1e-8
    directions = np.vstack((np.eye(3), -np.eye(3)))
    rho = np.linalg.norm(position) / radii[-1]
    x = directions[:, 2]
    expected = np.zeros(len(directions))
    for degree in range(1, 7):
        matrix = np.zeros((8, 8))
        rhs = np.zeros(8)
        matrix[0, 1] = 1
        rhs[0] = 1
        matrix[1, 6:] = [degree, -(degree + 1)]
        for j in range(3):
            ratio = radii[j] / radii[-1]
            basis = np.array([ratio**degree, ratio ** (-degree - 1)])
            derivative = basis * np.array([degree, -(degree + 1)])
            matrix[2 + 2 * j, 2 * j : 2 * j + 2] = basis
            matrix[2 + 2 * j, 2 * j + 2 : 2 * j + 4] = -basis
            matrix[3 + 2 * j, 2 * j : 2 * j + 2] = sigmas[j] * derivative
            matrix[3 + 2 * j, 2 * j + 2 : 2 * j + 4] = -sigmas[j + 1] * derivative
        coefficients = np.linalg.solve(matrix, rhs)
        transfer = sum(coefficients[-2:])
        polynomial = np.polynomial.Legendre.basis(degree)
        angular = degree * polynomial(x) * moment[2] + polynomial.deriv()(x) * (
            directions @ moment - x * moment[2]
        )
        expected += rho ** (degree - 1) * transfer * angular
    expected /= 4 * np.pi * sigmas[0] * radii[-1] ** 2
    np.testing.assert_allclose(
        scalp_potential(radii, sigmas, position, moment, directions, terms=6),
        expected,
        rtol=1e-12,
        atol=1e-18,
    )


def test_rejects_source_on_interface():
    with pytest.raises(ValueError, match="strictly inside"):
        scalp_potential([0.02], [0.33], [0, 0, 0.02], [1, 0, 0], np.eye(3))
