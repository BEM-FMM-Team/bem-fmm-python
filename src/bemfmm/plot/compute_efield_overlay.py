import time

import numpy as np

from bemfmm.charge.inc_field_electric import inc_field_electric
from bemfmm.my_types import EfieldSlice
from bemfmm.planes import Plane


def compute_efield_overlay(
    P: np.ndarray,
    t: np.ndarray,
    centers: np.ndarray,
    area: np.ndarray,
    normals: np.ndarray,
    c: np.ndarray,
    planes: list[Plane],
    interface: np.ndarray,
    th1: float = 1,
    th2: float = 0,
    Ms: int = 200,
    prec: float = 1e-4,
    R: int = 8,
    INNER_IDX: list | int | None = None,
    coils: list = [],
) -> list[EfieldSlice]:
    """
    Total E-field on an Ms x Ms grid covering the model in every plane, with the
    tissue outlines where the plane cuts the surfaces. Grid and outlines are in
    the plane's own coordinates (Plane.frame), which for a plane normal to an
    axis are the other two world coordinates. mask marks the grid points inside
    the outline of tissue INNER_IDX (the outside of the skin), th1 and th2 are
    the color limits. The color scale is applied when drawing (slice_image)
    """
    from bemfmm.charge import volume_field_electric

    if not planes:
        return []
    if not isinstance(INNER_IDX, (list, tuple, np.ndarray)):
        INNER_IDX = [INNER_IDX] if INNER_IDX is not None else [0]

    grids = [_plane_grid(P, plane, Ms) for plane in planes]
    points_obs = np.vstack([points for _, _, points in grids])

    t0 = time.perf_counter()
    Etotal = volume_field_electric(points_obs, c, P, t, centers, area, normals, R, prec)
    # the primary field of every coil
    for coil in coils:
        Etotal += inc_field_electric(coil, points_obs, coil.dIdt, prec=1e-1)
    E_mag = np.linalg.norm(Etotal, axis=1).reshape(len(planes), -1)
    print(f"E-field computation: {time.perf_counter() - t0:.3f}s")

    slices = []
    for plane, (u, v, _), values in zip(planes, grids, E_mag):
        points_2d, edges, ci = _outlines(P, t, interface, plane)
        inner = np.isin(ci, INNER_IDX)
        slices.append(
            EfieldSlice(
                E_mag=values,
                mask=_grid_inside(u, v, points_2d, edges[inner]),
                u=u,
                v=v,
                th1=float(th1),
                th2=float(th2),
                points_2d=points_2d,
                edges=edges,
                ci=ci,
                plane=plane.name(),
                cfg=plane.labels(),
            )
        )
    return slices


def _in_plane(P: np.ndarray, plane: Plane) -> np.ndarray:
    # P in plane coordinates (e1, e2, n), the plane is at n = plane origin. The
    # origin has no in-plane part, so it only shifts the n coordinate. In the
    # mesh's own precision an axis plane is then exactly the old axis slice
    _, e1, e2, n = plane.frame()
    return P @ np.column_stack((e1, e2, n)).astype(P.dtype)


def _plane_grid(
    P: np.ndarray, plane: Plane, Ms: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    # the in-plane coordinates of the columns and rows, and the points, one row
    # of the grid after the other
    origin, e1, e2, _ = plane.frame()
    Q = _in_plane(P, plane)
    u = np.linspace(Q[:, 0].min(), Q[:, 0].max(), Ms)
    v = np.linspace(Q[:, 1].min(), Q[:, 1].max(), Ms)
    G0, G1 = np.meshgrid(u, v)
    return u, v, origin + np.outer(G0.ravel(), e1) + np.outer(G1.ravel(), e2)


def _outlines(
    P: np.ndarray, t: np.ndarray, interface: np.ndarray, plane: Plane
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    # where the plane cuts the surfaces: points, edges and the tissue of each
    from bemfmm.mesh import meshplaneint_axis_nonmanifold

    origin, _, _, n = plane.frame()
    Pi, edges, _, ci, _, _ = meshplaneint_axis_nonmanifold(
        _in_plane(P, plane),
        t,
        axis=2,
        val=float(np.dot(n, origin)),
        compTri=interface[:, 1],
    )
    return Pi[:, :2], edges, ci


def _grid_inside(
    u: np.ndarray, v: np.ndarray, vertices: np.ndarray, edges: np.ndarray
) -> np.ndarray:
    # even-odd ray casting over unordered edges, handles several loops. All
    # points of a row share the crossings, a point is inside when an odd number
    # of them is to its right
    x1, y1 = vertices[edges[:, 0]].T
    x2, y2 = vertices[edges[:, 1]].T
    inside = np.zeros((len(v), len(u)), dtype=bool)
    for row, y in zip(inside, v):
        cut = (y1 > y) != (y2 > y)
        slope = (x2[cut] - x1[cut]) / (y2[cut] - y1[cut])
        x = np.sort(x1[cut] + slope * (y - y1[cut]))
        row[:] = (len(x) - np.searchsorted(x, u, side="right")) % 2 == 1
    return inside.ravel()
