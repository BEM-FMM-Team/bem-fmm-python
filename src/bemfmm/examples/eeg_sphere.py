"""Analytical scalp potentials for a dipole in concentric conducting spheres."""

import numpy as np
from scipy.special import eval_legendre


def _validate_geometry(
    radii, conductivities, position, directions, terms, source_limit
):
    radii = np.asarray(radii, dtype=float)
    conductivities = np.asarray(conductivities, dtype=float)
    position = np.asarray(position, dtype=float)
    directions = np.asarray(directions, dtype=float)
    if (
        radii.ndim != 1
        or not len(radii)
        or not np.all(np.isfinite(radii))
        or np.any(radii <= 0)
        or np.any(np.diff(radii) <= 0)
    ):
        raise ValueError("radii must be finite, positive and strictly increasing")
    if (
        conductivities.shape != radii.shape
        or not np.all(np.isfinite(conductivities))
        or np.any(conductivities <= 0)
    ):
        raise ValueError("one positive conductivity per sphere layer is required")
    if position.shape != (3,) or not np.all(np.isfinite(position)):
        raise ValueError("position must be a finite three-vector")
    if (
        directions.ndim != 2
        or directions.shape[1] != 3
        or not np.all(np.isfinite(directions))
        or not np.allclose(np.linalg.norm(directions, axis=1), 1.0)
    ):
        raise ValueError("directions must be an array of unit three-vectors")
    if not isinstance(terms, int) or terms < 1:
        raise ValueError("terms must be a positive integer")
    distance = np.linalg.norm(position)
    if distance >= source_limit(radii):
        raise ValueError("source must lie strictly inside the permitted sphere")
    return radii, conductivities, position, directions


def _source_transfer(radii, conductivities, degree):
    outer = radii[-1]
    value, derivative = 1.0, 0.0
    for layer in range(len(radii) - 1, 0, -1):
        regular = (derivative + (degree + 1) * value) / (2 * degree + 1)
        singular = (degree * value - derivative) / (2 * degree + 1)
        ratio = radii[layer - 1] / radii[layer]
        value = regular * ratio**degree + singular * ratio ** (-degree - 1)
        derivative = (
            (
                degree * regular * ratio**degree
                - (degree + 1) * singular * ratio ** (-degree - 1)
            )
            * conductivities[layer]
            / conductivities[layer - 1]
        )
    return (
        (degree * value - derivative)
        / (2 * degree + 1)
        * (radii[0] / outer) ** (degree + 1)
    )


def _regular_radial(radii, conductivities, degree, distance):
    outer = radii[-1]
    if distance <= radii[0]:
        return (distance / outer) ** degree
    value = (radii[0] / outer) ** degree
    derivative = degree * value
    for layer in range(1, len(radii)):
        derivative *= conductivities[layer - 1] / conductivities[layer]
        regular = (derivative + (degree + 1) * value) / (2 * degree + 1)
        singular = (degree * value - derivative) / (2 * degree + 1)
        radius = min(distance, radii[layer])
        ratio = radius / radii[layer - 1]
        value = regular * ratio**degree + singular * ratio ** (-degree - 1)
        derivative = degree * regular * ratio**degree - (
            degree + 1
        ) * singular * ratio ** (-degree - 1)
        if distance <= radii[layer]:
            return value
    raise ValueError("source must be inside the outer sphere")


def _outer_radial_value(radii, conductivities, degree, radius):
    value, derivative = 1.0, 0.0
    for layer in range(len(radii) - 1, 0, -1):
        regular = (derivative + (degree + 1) * value) / (2 * degree + 1)
        singular = (degree * value - derivative) / (2 * degree + 1)
        target = max(radius, radii[layer - 1])
        ratio = target / radii[layer]
        value = regular * ratio**degree + singular * ratio ** (-degree - 1)
        derivative = degree * regular * ratio**degree - (
            degree + 1
        ) * singular * ratio ** (-degree - 1)
        if radius >= radii[layer - 1]:
            return value
        derivative *= conductivities[layer] / conductivities[layer - 1]
    return value


def centered_dipole_interface_potential(
    radii, conductivities, radius, moment, directions
):
    """Potential at an interface due to a dipole at the sphere center."""
    radii = np.asarray(radii, dtype=float)
    if radius not in radii:
        raise ValueError("radius must be one of the sphere interfaces")
    potential = scalp_potential(radii, conductivities, [0, 0, 0], moment, directions)
    return potential * _outer_radial_value(
        radii, np.asarray(conductivities, dtype=float), 1, radius
    )


def centered_dipole_brain_potential(radii, conductivities, moment, points):
    """Potential inside the innermost sphere from a centered dipole."""
    radii = np.asarray(radii, dtype=float)
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not np.all(np.isfinite(points)):
        raise ValueError("points must be finite three-vectors")
    distances = np.linalg.norm(points, axis=1)
    if np.any(distances <= 0) or np.any(distances > radii[0]):
        raise ValueError("points must be inside the innermost sphere, away from the dipole")
    directions = points / distances[:, None]
    interface = centered_dipole_interface_potential(
        radii, conductivities, radii[0], moment, directions
    )
    angular = directions @ np.asarray(moment, dtype=float)
    coefficient = angular / (4 * np.pi * conductivities[0])
    return coefficient / distances**2 + distances / radii[0] * (
        interface - coefficient / radii[0] ** 2
    )


def scalp_boundary_monopole_difference(radii, conductivities, cos_angle, terms=80):
    """Scalp-to-scalp source/sink potential, excluding the coincident singularity."""
    radii, conductivities, _, _ = _validate_geometry(
        radii, conductivities, [0, 0, 0], np.array([[1.0, 0.0, 0.0]]),
        terms, lambda r: r[-1],
    )
    x = np.asarray(cos_angle, dtype=float)
    if not np.all(np.isfinite(x)) or np.any(x < -1) or np.any(x >= 1):
        raise ValueError("scalp points must be distinct with cosine in [-1, 1)")
    separation = np.sqrt(2 * (1 - x))
    factor = conductivities[0] / conductivities[-1]
    result = factor * (
        2 * (1 / separation - 1) + np.log(2 / (1 - x + separation))
    )
    p_previous = np.ones_like(x)
    p_current = x.copy()
    for degree in range(1, terms + 1):
        coefficient = (
            _regular_radial(radii, conductivities, degree, radii[-1])
            / _source_transfer(radii, conductivities, degree)
            - factor * (2 * degree + 1) / degree
        )
        result += coefficient * p_current
        p_next = ((2 * degree + 1) * x * p_current - degree * p_previous) / (
            degree + 1
        )
        p_previous, p_current = p_current, p_next
    return result / (4 * np.pi * conductivities[0] * radii[-1])


def scalp_monopole_difference(radii, conductivities, position, directions, terms=60):
    """Scalp voltage for a unit source at position and unit sink at the origin."""
    radii, conductivities, position, directions = _validate_geometry(
        radii, conductivities, position, directions, terms, lambda r: r[-1]
    )
    outer = radii[-1]
    distance = np.linalg.norm(position)
    if distance == 0:
        return np.zeros(len(directions))
    cos_angle = np.clip(directions @ (position / distance), -1.0, 1.0)
    potential = np.zeros(len(directions))
    for degree in range(1, terms + 1):
        potential += (
            _regular_radial(radii, conductivities, degree, distance)
            * eval_legendre(degree, cos_angle)
            / _source_transfer(radii, conductivities, degree)
        )
    return potential / (4 * np.pi * conductivities[0] * outer)


def scalp_potential(radii, conductivities, position, moment, directions, terms=60):
    """Potential at the insulating outer sphere, in volts.

    Radii and dipole position are in metres, conductivities in S/m and moment
    in A m. Directions are unit vectors pointing to the scalp measurements.
    The arbitrary constant potential is chosen to be zero.
    """
    radii, conductivities, position, directions = _validate_geometry(
        radii, conductivities, position, directions, terms, lambda r: r[0]
    )
    moment = np.asarray(moment, dtype=float)
    if moment.shape != (3,) or not np.all(np.isfinite(moment)):
        raise ValueError("moment must be a finite three-vector")

    outer = radii[-1]
    distance = np.linalg.norm(position)
    rho = distance / outer
    if distance == 0:
        axis = np.array([0.0, 0.0, 1.0])
    else:
        axis = position / distance
    cos_angle = np.clip(directions @ axis, -1.0, 1.0)
    radial_moment = moment @ axis
    tangential_moment = directions @ moment - cos_angle * radial_moment
    potential = np.zeros(len(directions))

    for degree in range(1, terms + 1):
        singular = _source_transfer(radii, conductivities, degree)
        legendre = eval_legendre(degree, cos_angle)
        # P'_n(x) = sum of odd-spaced lower Legendre polynomials, which is
        # also well behaved at the poles x = +/-1.
        derivative_legendre = sum(
            (2 * k + 1) * eval_legendre(k, cos_angle) for k in range(degree - 1, -1, -2)
        )
        angular = (
            degree * legendre * radial_moment + derivative_legendre * tangential_moment
        )
        potential += rho ** (degree - 1) * angular / singular
    return potential / (4 * np.pi * conductivities[0] * outer**2)
