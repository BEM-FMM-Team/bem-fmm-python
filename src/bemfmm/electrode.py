import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

from bemfmm.electrode_shapes import builtin_shapes, shape_outline, validate_shape
from bemfmm.mesh import mesh_imprint, mesh_imprint_footprints


class Electrode:
    """
    A TES electrode, a shaped patch of skin held at a fixed voltage. Always
    sits on the skin surface; radius and scale set its size and rotation turns
    the normalized footprint in the local tangent plane.
    """

    def __init__(
        self,
        name="",
        center=None,
        radius=0.005,
        voltage=0.0,
        shape=None,
        scale=1.0,
        rotation_deg=0.0,
        scale_x=None,
        scale_y=None,
    ):
        self.id = ""
        self.name = name

        self.center = np.zeros(3) if center is None else np.asarray(center, float)
        self.normal = np.array([0.0, 0.0, 1.0])

        self.radius = radius  # m
        self.voltage = voltage  # V
        self.shape = validate_shape(shape or builtin_shapes()["Circle"])
        self.scale_x = float(scale if scale_x is None else scale_x)
        self.scale_y = float(scale if scale_y is None else scale_y)
        self.rotation_deg = float(rotation_deg)
        self._validate_transform()
        self.rotation_deg = (self.rotation_deg + 180) % 360 - 180

    @property
    def scale(self):
        """Uniform scale for legacy callers; geometric mean when anisotropic."""
        return float(np.sqrt(self.scale_x * self.scale_y))

    @scale.setter
    def scale(self, value):
        self.scale_x = self.scale_y = float(value)

    def _validate_transform(self):
        scales = np.array([self.scale_x, self.scale_y])
        if not np.isfinite(scales).all() or np.any(scales <= 0):
            raise ValueError("Electrode X and Y scales must be finite and positive")
        if not np.isfinite(self.rotation_deg):
            raise ValueError("Electrode rotation must be finite")

    @property
    def effective_radius(self):
        base_radius = self.shape.get("base_radius", self.radius * 1000) * 1e-3
        return base_radius * max(self.scale_x, self.scale_y)

    @property
    def is_circle(self):
        return self.shape["name"].casefold() == "circle" and np.isclose(
            self.scale_x, self.scale_y
        )

    @property
    def outline(self):
        angle = np.deg2rad(self.rotation_deg)
        rotation = np.array(
            [[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]]
        )
        base_radius = self.shape.get("base_radius", self.radius * 1000) * 1e-3
        outline = shape_outline(self.shape) * np.array([self.scale_x, self.scale_y])
        return base_radius * (outline @ rotation.T)

    def set_shape(self, shape):
        self.shape = validate_shape(shape)

    def set_transform(self, scale=None, rotation_deg=None, scale_x=None, scale_y=None):
        old_scales = self.scale_x, self.scale_y
        old_rotation = self.rotation_deg
        if scale is not None:
            self.scale_x = self.scale_y = float(scale)
        if scale_x is not None:
            self.scale_x = float(scale_x)
        if scale_y is not None:
            self.scale_y = float(scale_y)
        if rotation_deg is not None:
            self.rotation_deg = float(rotation_deg)
        try:
            self._validate_transform()
        except ValueError:
            self.scale_x, self.scale_y = old_scales
            self.rotation_deg = old_rotation
            raise
        self.rotation_deg = (self.rotation_deg + 180) % 360 - 180

    def disk(self, lift=1e-4, res=40):
        return electrode_disk(self.center, self.normal, self.radius, lift, res)

    def to_dict(self):
        return {
            "name": self.name,
            "center": self.center.tolist(),
            "normal": self.normal.tolist(),
            "radius": float(self.radius),
            "voltage": float(self.voltage),
            "shape": self.shape,
            "scale": self.scale,
            "scale_x": self.scale_x,
            "scale_y": self.scale_y,
            "rotation_deg": self.rotation_deg,
        }

    @classmethod
    def from_dict(cls, d):
        electrode = cls(
            d["name"],
            d["center"],
            d["radius"],
            d["voltage"],
            shape=d.get("shape"),
            scale=d.get("scale", 1.0),
            rotation_deg=d.get("rotation_deg", 0.0),
            scale_x=d.get("scale_x"),
            scale_y=d.get("scale_y"),
        )
        if "normal" in d:
            electrode.normal = np.asarray(d["normal"], dtype=float)
        return electrode


def montage_problem(electrodes):
    """
    Why a set of electrodes cannot drive a current, None when it can. Current
    enters and leaves through the electrodes, so it needs at least two of them
    at different voltages
    """
    if len(electrodes) == 0:
        return "Add electrodes first."
    if len(electrodes) == 1:
        return (
            "A TES run needs at least two electrodes, the current has to leave "
            "the head through another one."
        )
    voltages = {float(e.voltage) for e in electrodes}
    if len(voltages) == 1:
        return (
            f"All electrodes are at {voltages.pop():g} V, so no current flows. "
            "Give at least one a different voltage."
        )
    return None


def electrode_disk(center, normal, radius, lift=1e-4, res=40):
    # Builds a filled disk (points + triangle fan) tangent to normal at center,
    # lifted slightly off the surface so it does not z-fight with the skin mesh
    n = normal / np.linalg.norm(normal)

    tmp = np.array([1.0, 0.0, 0.0])
    if abs(np.dot(tmp, n)) > 0.9:
        tmp = np.array([0.0, 1.0, 0.0])
    u = np.cross(n, tmp)
    u = u / np.linalg.norm(u)
    v = np.cross(n, u)

    theta = np.linspace(0, 2 * np.pi, res, endpoint=False)
    ring = radius * (np.outer(np.cos(theta), u) + np.outer(np.sin(theta), v))

    hub = center + n * lift
    P = np.vstack([hub, ring + hub])

    t = np.array(
        [[0, i + 1, (i + 1) % res + 1] for i in range(res)],
        dtype=int,
    )

    return P, t


def imprint_patch(
    P,
    t,
    normals,
    center,
    radius,
    margin,
    lift=1e-4,
    outline=None,
    normal=None,
    circular=False,
):
    """
    Facets of the surface (P, t) inside the electrode, cut the same way the
    TES solver imprints the skin. Only facets with a vertex within radius +
    margin are imprinted, margin should be at least the longest edge. Returns
    (P, t) lifted along the facet normals, or None when no facet is inside
    """
    outline = (
        radius * shape_outline(builtin_shapes()["Circle"])
        if outline is None
        else np.asarray(outline, dtype=float)
    )
    normal = np.array([0.0, 0.0, 1.0]) if normal is None else normal
    near_vertex = np.linalg.norm(P - center, axis=1) < radius + margin
    near = near_vertex[t].any(axis=1)
    if not near.any():
        return None

    used, tl = np.unique(t[near], return_inverse=True)
    if circular:
        Pi, ti, ni, indicator = mesh_imprint(
            P[used], tl.reshape(-1, 3), normals[near], center, radius
        )
    else:
        Pi, ti, ni, indicator = mesh_imprint_footprints(
            P[used],
            tl.reshape(-1, 3),
            normals[near],
            center,
            normal,
            [outline],
        )
    inside = indicator == 1
    if not inside.any():
        return None

    used, ti = np.unique(ti[inside], return_inverse=True)
    ti = ti.reshape(-1, 3)
    Pi = Pi[used]

    # move every vertex along the mean normal of its facets
    vn = np.zeros_like(Pi)
    np.add.at(vn, ti.ravel(), np.repeat(ni[inside], 3, axis=0))
    vn /= np.linalg.norm(vn, axis=1, keepdims=True)
    return Pi + lift * vn, ti


def electrode_outline_mesh(center, normal, outline, lift=1e-4):
    """Triangulate and lift a planar electrode outline for display."""
    center = np.asarray(center, dtype=float)
    normal = np.asarray(normal, dtype=float)
    normal /= np.linalg.norm(normal)
    axis = np.array([1.0, 0.0, 0.0])
    if abs(np.dot(axis, normal)) > 0.9:
        axis = np.array([0.0, 1.0, 0.0])
    u = np.cross(normal, axis)
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    outline = np.asarray(outline, dtype=float)
    triangles = constrained_delaunay_triangles(Polygon(outline)).geoms

    points = []
    faces = []
    for triangle in triangles:
        xy = np.asarray(triangle.exterior.coords[:-1], dtype=float)
        if xy.shape != (3, 2):
            continue
        points.extend(center + xy[:, :1] * u + xy[:, 1:] * v + lift * normal)
        first = len(points) - 3
        faces.append([first, first + 1, first + 2])
    return np.asarray(points, dtype=float).reshape(-1, 3), np.asarray(
        faces, dtype=int
    ).reshape(-1, 3)
