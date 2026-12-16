"""Color each sphere facet by whether its normal points outward or inward.

Run `python scripts/visualize_sphere_normals.py` to view each shell in turn.
Green facets point outward; red facets point inward.
"""

import sys

import numpy as np

from bemfmm.mesh import mesh_radial_alignment


def normal_orientation_mesh(path, center=(0.0, 0.0, 0.0)):
    import vedo

    mesh = vedo.Mesh(str(path))
    alignment = mesh_radial_alignment(mesh.vertices, mesh.cells, center)
    if not np.isfinite(alignment).all() or np.any(alignment == 0):
        raise ValueError(f"{path} contains degenerate or invalid face normals")
    mesh.celldata["normal_outward"] = (alignment > 0).astype(np.uint8)
    return mesh.cmap(
        ["#d62728", "#2ca02c"],
        "normal_outward",
        on="cells",
        vmin=0,
        vmax=1,
    ).lighting("off")


def visualize_sphere_normals():
    import vedo

    from bemfmm.model import read_index, sphere_index

    for tissue, (_, _, path) in read_index(sphere_index()).items():
        mesh = normal_orientation_mesh(path)
        vedo.show(
            mesh,
            axes=1,
            title=f"{tissue}: green = outward, red = inward",
        )


if __name__ == "__main__":
    from bemfmm import softgl

    if not softgl.setup():
        sys.exit("visualize_sphere_normals: no usable OpenGL")
    visualize_sphere_normals()
