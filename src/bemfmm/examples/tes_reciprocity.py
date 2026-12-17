"""Conditional TES field reference from analytical EEG dipole potentials."""

import numpy as np

from bemfmm.examples.eeg_sphere import scalp_monopole_difference, scalp_potential
from bemfmm.mesh.mesh_tri import GAUSS_RULES, mesh_tri


def _quadrature_geometry(brain_points, vertices, triangles, gauss):
    if gauss not in GAUSS_RULES:
        raise ValueError(f"gauss must be one of {list(GAUSS_RULES)}")
    points = np.asarray(brain_points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not np.all(np.isfinite(points)):
        raise ValueError("brain_points must be finite three-vectors")
    coeff, weights, _ = mesh_tri(*GAUSS_RULES[gauss])
    weights = np.ravel(weights)
    quad = np.einsum("pg,npx->ngx", coeff, np.asarray(vertices)[triangles])
    directions = quad.reshape(-1, 3)
    lengths = np.linalg.norm(directions, axis=1)
    if np.any(lengths == 0) or not np.all(np.isfinite(lengths)):
        raise ValueError("electrode quadrature points must be finite and nonzero")
    directions = directions / lengths[:, None]
    return points, directions, weights


def electrode_leadfield(
    radii, conductivities, brain_points, vertices, triangles, gauss=7
):
    """Dipole scalp potentials averaged over projected electrode triangles.

    Returns shape (brain points, 3 dipole orientations, electrode facets).
    The three dipoles each have moment 1 A m. Flat-facet quadrature points are
    radially projected to the ideal sphere before evaluating the analytical
    solution; the returned potentials use a common zero-mean gauge per dipole.
    """
    points, directions, weights = _quadrature_geometry(
        brain_points, vertices, triangles, gauss
    )
    lead = np.empty((len(points), 3, len(triangles)))
    for i, point in enumerate(points):
        for component in range(3):
            moment = np.eye(3)[component]
            values = scalp_potential(
                radii, conductivities, point, moment, directions, terms=60
            )
            previous = scalp_potential(
                radii, conductivities, point, moment, directions, terms=40
            )
            if np.linalg.norm(values - previous) > 1e-8 * np.linalg.norm(values):
                raise RuntimeError("analytical EEG series has not converged")
            facet_means = values.reshape(-1, len(weights)) @ weights
            lead[i, component] = facet_means - facet_means.mean()
    return lead


def electrode_voltage_leadfield(
    radii,
    conductivities,
    brain_points,
    vertices,
    triangles,
    gauss=7,
    terms=60,
    check_terms=40,
):
    """Scalp leadfield for potential differences relative to the origin."""
    if not isinstance(terms, int) or not isinstance(check_terms, int) or not (
        0 < check_terms < terms
    ):
        raise ValueError("series orders must satisfy 0 < check_terms < terms")
    points, directions, weights = _quadrature_geometry(
        brain_points, vertices, triangles, gauss
    )
    lead = np.empty((len(points), len(triangles)))
    for i, point in enumerate(points):
        values = scalp_monopole_difference(
            radii, conductivities, point, directions, terms=terms
        )
        previous = scalp_monopole_difference(
            radii, conductivities, point, directions, terms=check_terms
        )
        if np.linalg.norm(values - previous) > 1e-8 * np.linalg.norm(values):
            raise RuntimeError("analytical monopole series has not converged")
        facet_means = values.reshape(-1, len(weights)) @ weights
        lead[i] = facet_means - facet_means.mean()
    return lead


def reciprocal_field(leadfield, incoming_current, balance_tolerance=1e-3):
    """Return E in V/m from the leadfield and incoming facet currents in A."""
    lead = np.asarray(leadfield, dtype=float)
    current = np.asarray(incoming_current, dtype=float)
    if lead.ndim != 3 or lead.shape[1] != 3 or lead.shape[2:] != current.shape:
        raise ValueError("leadfield and facet current shapes do not match")
    if not np.all(np.isfinite(lead)) or not np.all(np.isfinite(current)):
        raise ValueError("leadfield and currents must be finite")
    total = np.sum(np.abs(current))
    if total == 0:
        raise ValueError("electrode currents are zero")
    imbalance = abs(np.sum(current)) / total
    if imbalance > balance_tolerance:
        raise ValueError(
            f"electrode current imbalance {imbalance:.3g} exceeds tolerance"
        )
    return -np.einsum("sct,t->sc", lead, current)
