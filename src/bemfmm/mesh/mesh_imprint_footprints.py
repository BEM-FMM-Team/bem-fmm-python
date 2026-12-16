import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

from .mesh_areas import mesh_areas
from .mesh_fix import mesh_fix
from .mesh_reorient import mesh_reorient
from .mesh_simpqual import mesh_simpqual
from .mesh_tricenter import mesh_tricenter


def mesh_imprint_footprints(P, t, normals, centers, footprint_normals, outlines):
    """Split a surface along simple polygon footprints in local tangent planes."""
    P = np.asarray(P, dtype=float)
    t = np.asarray(t, dtype=np.int64)
    normals = np.asarray(normals, dtype=float)
    centers = np.atleast_2d(np.asarray(centers, dtype=float))
    footprint_normals = np.atleast_2d(np.asarray(footprint_normals, dtype=float))
    outlines = [np.asarray(outline, dtype=float) for outline in outlines]

    if P.ndim != 2 or P.shape[1] != 3 or not np.isfinite(P).all():
        raise ValueError("P must be a finite array of 3D points")
    if t.ndim != 2 or t.shape[1] != 3 or np.any(t < 0) or np.any(t >= len(P)):
        raise ValueError("t must contain valid triangle vertex indices")
    if normals.shape != (len(t), 3) or not np.isfinite(normals).all():
        raise ValueError("normals must contain one finite 3D normal per triangle")
    count = len(centers)
    if (
        count == 0
        or centers.shape != (count, 3)
        or footprint_normals.shape != (count, 3)
        or len(outlines) != count
        or not np.isfinite(centers).all()
        or not np.isfinite(footprint_normals).all()
    ):
        raise ValueError("Each footprint needs a center, normal, and outline")

    indicators = np.zeros(len(t), dtype=int)
    for electrode_index, (center, normal, outline) in enumerate(
        zip(centers, footprint_normals, outlines), start=1
    ):
        if outline.ndim != 2 or outline.shape[1] != 2 or len(outline) < 3:
            raise ValueError(f"Electrode {electrode_index} outline must be Nx2")
        if not np.isfinite(outline).all():
            raise ValueError(f"Electrode {electrode_index} outline must be finite")
        footprint = Polygon(outline)
        if not footprint.is_valid or footprint.area <= 0:
            raise ValueError(
                f"Electrode {electrode_index} outline must be a simple polygon "
                "with nonzero area"
            )
        normal_length = np.linalg.norm(normal)
        if normal_length == 0:
            raise ValueError(f"Electrode {electrode_index} normal must be nonzero")
        normal = normal / normal_length
        axis = np.array([1.0, 0.0, 0.0])
        if abs(np.dot(axis, normal)) > 0.9:
            axis = np.array([0.0, 1.0, 0.0])
        u = np.cross(normal, axis)
        u /= np.linalg.norm(u)
        v = np.cross(normal, u)
        basis = np.column_stack((u, v))

        xyz = P[t]
        projected = (xyz - center) @ basis
        bounds_min = outline.min(axis=0)
        bounds_max = outline.max(axis=0)
        projected_min = projected.min(axis=1)
        projected_max = projected.max(axis=1)
        bounds_overlap = np.all(
            (projected_max >= bounds_min) & (projected_min <= bounds_max), axis=1
        )
        distance = np.linalg.norm(xyz - center, axis=2)
        edge_lengths = np.linalg.norm(xyz - np.roll(xyz, 1, axis=1), axis=2).max(axis=1)
        footprint_radius = np.linalg.norm(outline, axis=1).max()
        candidates = np.flatnonzero(
            bounds_overlap
            & (distance.min(axis=1) <= 2 * footprint_radius + edge_lengths)
        )

        replace = np.zeros(len(t), dtype=bool)
        added_points = []
        added_faces = []
        added_normals = []
        added_indicators = []
        added_point_count = 0
        original_point_count = len(P)

        for face_index in candidates:
            triangle_xy = projected[face_index]
            triangle_xyz = xyz[face_index]
            triangle = Polygon(triangle_xy)
            triangle_area = triangle.area
            if triangle_area <= 0:
                continue

            inside = triangle.intersection(footprint)
            tolerance = max(triangle_area, footprint.area) * 1e-12
            inside_area = inside.area
            previous = indicators[face_index]
            if previous and inside_area > tolerance:
                raise ValueError(f"Electrodes {previous} and {electrode_index} overlap")
            if inside_area <= tolerance:
                continue
            if inside_area >= triangle_area - tolerance:
                indicators[face_index] = electrode_index
                continue

            outside = triangle.difference(footprint)
            inside_points, inside_faces = _triangulate_region(
                inside, triangle_xy, triangle_xyz
            )
            outside_points, outside_faces = _triangulate_region(
                outside, triangle_xy, triangle_xyz
            )
            if not len(inside_faces) or not len(outside_faces):
                raise RuntimeError(
                    f"Could not triangulate the clipped area of electrode "
                    f"{electrode_index}"
                )

            replace[face_index] = True
            point_offset = added_point_count
            added_points.extend((inside_points, outside_points))
            added_faces.extend(
                (
                    inside_faces + point_offset,
                    outside_faces + point_offset + len(inside_points),
                )
            )
            added_point_count += len(inside_points) + len(outside_points)
            added_normals.extend(
                (
                    np.repeat(normals[face_index][None, :], len(inside_faces), axis=0),
                    np.repeat(normals[face_index][None, :], len(outside_faces), axis=0),
                )
            )
            added_indicators.extend(
                (
                    np.full(len(inside_faces), electrode_index, dtype=int),
                    np.full(len(outside_faces), previous, dtype=int),
                )
            )

        if not np.any(indicators == electrode_index) and not any(
            np.any(labels == electrode_index) for labels in added_indicators
        ):
            raise ValueError(
                f"Electrode {electrode_index} does not intersect the surface mesh"
            )

        if replace.any():
            P = np.vstack((P, *added_points))
            t = np.vstack(
                (t[~replace], *(faces + original_point_count for faces in added_faces))
            )
            normals = np.vstack((normals[~replace], *added_normals))
            indicators = np.concatenate((indicators[~replace], *added_indicators))

    areas = mesh_areas(P, t).ravel()
    keep = areas >= 1e-12
    t = t[keep]
    normals = normals[keep]
    indicators = indicators[keep]
    P, t, _ = mesh_fix(P, t)
    centers = mesh_tricenter(P, t)
    _, unique = np.unique(centers, axis=0, return_index=True)
    t = t[unique]
    normals = normals[unique]
    indicators = indicators[unique]
    keep = mesh_simpqual(P, t) >= 1e-2
    t = t[keep]
    normals = normals[keep]
    indicators = indicators[keep]
    P, t, _ = mesh_fix(P, t)
    t = mesh_reorient(P, t, normals)
    return P, t, normals, indicators


def _triangulate_region(region, parent_xy, parent_xyz):
    triangles = constrained_delaunay_triangles(region).geoms
    if not triangles:
        return np.empty((0, 3)), np.empty((0, 3), dtype=int)

    parent = np.column_stack((parent_xy, np.ones(3)))
    if abs(np.linalg.det(parent)) <= np.finfo(float).eps:
        return np.empty((0, 3)), np.empty((0, 3), dtype=int)
    inverse = np.linalg.inv(parent)
    points = []
    faces = []
    for triangle in triangles:
        coordinates = np.asarray(triangle.exterior.coords[:-1], dtype=float)
        if coordinates.shape != (3, 2):
            continue
        weights = np.column_stack((coordinates, np.ones(3))) @ inverse
        points.extend(weights @ parent_xyz)
        first = len(points) - 3
        faces.append([first, first + 1, first + 2])
    return np.asarray(points, dtype=float).reshape(-1, 3), np.asarray(
        faces, dtype=int
    ).reshape(-1, 3)
