"""Write the icosahedral three-layer sphere used by `bemfmm sphere`."""

from pathlib import Path

import numpy as np
import vedo

OUT = Path(__file__).resolve().parents[1] / "src/bemfmm/assets/sphere_3L"

# name: (radius [mm], condin [S/m], outside)
SHELLS = {
    "skin": (42, 0.465, "FreeSpace"),
    "bone": (36, 0.010, "skin"),
    "gm": (28, 0.275, "bone"),
    "wm": (25, 0.126, "gm"),
}

REFINEMENT = 4


def icosahedral_sphere(refinement):
    """Return a unit sphere made by midpoint-subdividing an icosahedron."""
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

    for _ in range(refinement):
        midpoints = {}
        subdivided = []

        def midpoint(a, b):
            edge = tuple(sorted((a, b)))
            if edge not in midpoints:
                midpoints[edge] = len(points_list)
                points_list.append((points[a] + points[b]) / 2)
            return midpoints[edge]

        points_list = list(points)
        for a, b, c in faces:
            ab = midpoint(a, b)
            bc = midpoint(b, c)
            ca = midpoint(c, a)
            subdivided.extend(
                ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))
            )
        points = np.asarray(points_list)
        faces = np.asarray(subdivided, dtype=np.int64)

    points /= np.linalg.norm(points, axis=1)[:, None]
    return points, faces


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    points, faces = icosahedral_sphere(REFINEMENT)

    lines = [
        "# Icosahedral sphere, radii 42, 36, 28 and 25 mm, all meshes in [mm]",
        "# Regenerate with scripts/make_sphere_model.py",
        "",
        "shells:",
    ]
    for name, (radius, cond, outside) in SHELLS.items():
        mesh = vedo.Mesh([points * radius, faces])
        mesh.write(str(OUT / f"{name}.stl"), binary=True)
        lines.append(f'  {name:<4} : [{cond:.4f}, "{outside}", "{name}.stl"]')

    (OUT / "tissue_index.yaml").write_text("\n".join(lines) + "\n")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
