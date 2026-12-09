"""Write the four-tissue icosahedral sphere used by `bemfmm sphere`."""

from pathlib import Path

import numpy as np
import vedo
from scipy.spatial import ConvexHull, SphericalVoronoi

from bemfmm.mesh import mesh_orient_radial, mesh_radial_alignment

OUT = Path(__file__).resolve().parents[1] / "src/bemfmm/assets/sphere_3L"

# name: (radius [mm], condin [S/m], outside)
SHELLS = {
    "skin": (42, 0.33, "FreeSpace"),
    "bone": (36, 1.79, "skin"),
    "csf": (28, 0.01, "bone"),
    "brain": (25, 0.33, "csf"),
}

REFINEMENT = 6
RELAXATION_STEPS = 20


def icosahedral_sphere(refinement):
    """Return a normalized icosphere using spherical edge midpoints."""
    phi = (1 + np.sqrt(5)) / 2
    points = np.array(
        [
            [0, 1, phi],
            [0, -1, phi],
            [0, 1, -phi],
            [0, -1, -phi],
            [-1, phi, 0],
            [-1, -phi, 0],
            [1, phi, 0],
            [1, -phi, 0],
            [phi, 0, 1],
            [phi, 0, -1],
            [-phi, 0, 1],
            [-phi, 0, -1],
        ],
        dtype=float,
    )
    faces = np.array(
        [
            [0, 1, 8],
            [0, 8, 6],
            [0, 6, 4],
            [0, 4, 10],
            [0, 10, 1],
            [1, 5, 7],
            [1, 7, 8],
            [8, 7, 9],
            [8, 9, 6],
            [6, 9, 2],
            [6, 2, 4],
            [4, 2, 11],
            [4, 11, 10],
            [10, 11, 5],
            [10, 5, 1],
            [3, 7, 5],
            [3, 5, 11],
            [3, 11, 2],
            [3, 2, 9],
            [3, 9, 7],
        ],
        dtype=np.int64,
    )
    points /= np.linalg.norm(points, axis=1)[:, None]

    for _ in range(refinement):
        midpoints = {}
        subdivided = []

        def midpoint(a, b):
            edge = tuple(sorted((a, b)))
            if edge not in midpoints:
                midpoints[edge] = len(points_list)
                point = (points[a] + points[b]) / 2
                points_list.append(point / np.linalg.norm(point))
            return midpoints[edge]

        points_list = list(points)
        for a, b, c in faces:
            ab = midpoint(a, b)
            bc = midpoint(b, c)
            ca = midpoint(c, a)
            subdivided.extend(((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))
        points = np.asarray(points_list)
        faces = np.asarray(subdivided, dtype=np.int64)

    return points, mesh_orient_radial(points, faces)


def relax_spherical_points(points, iterations):
    """Redistribute unit-sphere points toward spherical Voronoi centroids."""
    points = np.asarray(points, dtype=float).copy()
    for _ in range(iterations):
        voronoi = SphericalVoronoi(points, radius=1.0)
        voronoi.sort_vertices_of_regions()
        centroids = np.array(
            [voronoi.vertices[region].mean(axis=0) for region in voronoi.regions]
        )
        points = centroids / np.linalg.norm(centroids, axis=1)[:, None]
    return points


def spherical_delaunay_faces(points):
    """Triangulate the sphere points and orient every face outward."""
    faces = np.asarray(ConvexHull(points).simplices, dtype=np.int64)
    alignment = mesh_radial_alignment(points, faces)
    if not np.isfinite(alignment).all() or np.any(alignment == 0):
        raise ValueError("Spherical triangulation contains degenerate faces")
    inward = alignment < 0
    faces[inward] = faces[inward][:, [0, 2, 1]]
    return mesh_orient_radial(points, faces)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    points, _ = icosahedral_sphere(REFINEMENT)
    points = relax_spherical_points(points, RELAXATION_STEPS)
    faces = spherical_delaunay_faces(points)

    lines = [
        "# Four-tissue uniform icosahedral sphere, radii 42, 36, 28 and 25 mm",
        "# Conductivities in [S/m], mesh coordinates in [mm]",
        "# Spherical Voronoi relaxation with a spherical Delaunay triangulation",
        "# Regenerate with scripts/make_sphere_model.py",
        "",
        "shells:",
    ]
    for name, (radius, cond, outside) in SHELLS.items():
        mesh = vedo.Mesh([points * radius, faces])
        mesh.write(str(OUT / f"{name}.stl"), binary=True)
        lines.append(f'  {name:<5} : [{cond:.8g}, "{outside}", "{name}.stl"]')

    (OUT / "tissue_index.yaml").write_text("\n".join(lines) + "\n")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
