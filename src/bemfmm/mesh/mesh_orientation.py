import numpy as np


def mesh_radial_alignment(P, t, center=(0.0, 0.0, 0.0)):
    """Signed face-normal alignment with the radial direction from center."""
    triangles = np.asarray(P)[np.asarray(t)]
    normals = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    radial = triangles.mean(axis=1) - np.asarray(center)
    return np.einsum("ij,ij->i", normals, radial)


def mesh_orient_radial(P, t, center=(0.0, 0.0, 0.0)):
    """Orient a consistently wound radial mesh outward from center."""
    faces = np.asarray(t, dtype=np.int64)
    alignment = mesh_radial_alignment(P, faces, center)
    if not np.isfinite(alignment).all() or np.any(alignment == 0):
        raise ValueError("Mesh contains degenerate or invalid face normals")
    if np.all(alignment > 0):
        return faces.copy()
    if np.all(alignment < 0):
        return faces[:, [0, 2, 1]]
    raise ValueError("Mesh face normals do not have a consistent orientation")
