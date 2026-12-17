import numpy as np

SPHERE_TISSUES = ("brain", "csf", "bone", "skin")
SPHERE_RADII = np.array([0.025, 0.028, 0.036, 0.042])
SPHERE_CONDUCTIVITIES = np.array([0.33, 0.01, 1.79, 0.33, 0.0])


def concentric_uniform_surface_charge(radii, conductivities, points, applied_field):
    """Analytic charge density divided by eps0 on concentric spherical shells.

    ``points`` contains one ``(n, 3)`` array per interface, in inner-to-outer
    order. Each point is projected radially onto its ideal spherical interface.
    """
    radii = np.asarray(radii, dtype=float)
    conductivities = np.asarray(conductivities, dtype=float)
    applied_field = np.asarray(applied_field, dtype=float)
    points = tuple(np.asarray(shell, dtype=float) for shell in points)
    count = len(radii)

    if radii.ndim != 1 or count == 0:
        raise ValueError("radii must be a non-empty one-dimensional array")
    if conductivities.shape != (count + 1,):
        raise ValueError("conductivities must have one value per region")
    if not np.all(np.isfinite(radii)) or np.any(radii <= 0):
        raise ValueError("radii must be finite and positive")
    if np.any(np.diff(radii) <= 0):
        raise ValueError("radii must be strictly increasing")
    if not np.all(np.isfinite(conductivities)) or np.any(conductivities < 0):
        raise ValueError("conductivities must be finite and non-negative")
    if len(points) != count:
        raise ValueError("points must contain one array per interface")
    if applied_field.shape != (3,) or not np.all(np.isfinite(applied_field)):
        raise ValueError("applied_field must be a finite three-vector")

    matrix = np.zeros((2 * count, 2 * count + 2))
    rhs = np.zeros(2 * count)
    for k, radius in enumerate(radii):
        inner = 2 * k
        outer = 2 * (k + 1)
        matrix[2 * k, inner : inner + 2] = (radius, radius**-2)
        matrix[2 * k, outer : outer + 2] = (-radius, -(radius**-2))
        matrix[2 * k + 1, inner : inner + 2] = (
            conductivities[k],
            -2 * conductivities[k] * radius**-3,
        )
        matrix[2 * k + 1, outer : outer + 2] = (
            -conductivities[k + 1],
            2 * conductivities[k + 1] * radius**-3,
        )

    field_magnitude = np.linalg.norm(applied_field)
    fixed = {1: 0.0, 2 * count: -field_magnitude}
    free = [i for i in range(2 * count + 2) if i not in fixed]
    for i, value in fixed.items():
        rhs -= matrix[:, i] * value
    coefficients = np.zeros(2 * count + 2)
    coefficients[free] = np.linalg.solve(matrix[:, free], rhs)
    for i, value in fixed.items():
        coefficients[i] = value
    a, b = coefficients[::2], coefficients[1::2]

    charges = []
    for k, (radius, shell_points) in enumerate(zip(radii, points)):
        if shell_points.ndim != 2 or shell_points.shape[1] != 3:
            raise ValueError("each point array must have shape (n, 3)")
        point_norm = np.linalg.norm(shell_points, axis=1)
        if not np.all(np.isfinite(point_norm)) or np.any(point_norm == 0):
            raise ValueError("interface points must be finite and non-zero")
        normal = shell_points / point_norm[:, None]
        surface_points = radius * normal

        def electric_field(region):
            return -a[region] * applied_field - b[region] * (
                applied_field / radius**3
                - 3
                * (surface_points @ applied_field)[:, None]
                * surface_points
                / radius**5
            )

        field_inside = electric_field(k)
        field_outside = electric_field(k + 1)
        charges.append(np.einsum("ij,ij->i", field_outside - field_inside, normal))
    return tuple(charges)
