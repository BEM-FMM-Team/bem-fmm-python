import json
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

BUILTIN_SHAPE_NAMES = (
    "Circle",
    "Rectangle",
    "Rounded rectangle",
    "Triangle",
    "Hexagon",
    "Heart",
    "Star",
)


def normalize_outline(vertices):
    outline = np.asarray(vertices, dtype=float)
    if outline.ndim != 2 or outline.shape[1] != 2 or len(outline) < 3:
        raise ValueError("A footprint needs at least three 2D vertices")
    if not np.isfinite(outline).all():
        raise ValueError("Footprint vertices must be finite")
    if len(outline) > 3 and np.allclose(outline[0], outline[-1]):
        outline = outline[:-1]
    keep = np.r_[True, np.linalg.norm(np.diff(outline, axis=0), axis=1) > 1e-12]
    outline = outline[keep]
    if len(outline) < 3:
        raise ValueError("A footprint needs at least three distinct vertices")

    center = (outline.min(axis=0) + outline.max(axis=0)) / 2
    outline = outline - center
    scale = np.linalg.norm(outline, axis=1).max()
    if scale == 0:
        raise ValueError("Footprint must have nonzero area")
    outline = outline / scale
    polygon = Polygon(outline)
    if not polygon.is_valid or polygon.area <= 1e-12:
        raise ValueError("Footprint must be a simple polygon with nonzero area")
    if not polygon.exterior.is_ccw:
        outline = outline[::-1]
    return outline


def make_shape(name, vertices):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Shape name cannot be empty")
    return {"name": name.strip(), "vertices": normalize_outline(vertices).tolist()}


def make_regular_polygon_shape(name, sides, rounded, corner_radius, width, height):
    if not isinstance(sides, (int, np.integer)) or not 3 <= sides <= 64:
        raise ValueError("A polygon must have between 3 and 64 sides")
    if not isinstance(rounded, bool):
        raise ValueError("Rounded must be a boolean")
    dimensions = np.asarray([width, height, corner_radius], dtype=float)
    if not np.isfinite(dimensions).all() or width <= 0 or height <= 0:
        raise ValueError("Polygon width and height must be finite and positive")
    if corner_radius < 0:
        raise ValueError("Corner radius cannot be negative")

    angle = np.pi / 2 + np.arange(sides) * 2 * np.pi / sides
    points = np.column_stack((np.cos(angle), np.sin(angle)))
    bounds = points.max(axis=0) - points.min(axis=0)
    points *= np.array([width, height]) / bounds

    if rounded and corner_radius > 0:
        points = _round_polygon_corners(points, corner_radius)
    points -= (points.min(axis=0) + points.max(axis=0)) / 2
    points *= np.array([width, height]) / (points.max(axis=0) - points.min(axis=0))
    base_radius = np.linalg.norm(points, axis=1).max()
    shape = make_shape(name, points)
    shape.update(
        {
            "sides": int(sides),
            "rounded": rounded,
            "corner_radius": float(corner_radius),
            "width": float(width),
            "height": float(height),
            "base_radius": float(base_radius),
        }
    )
    return shape


def validate_shape(shape):
    if not isinstance(shape, dict) or "name" not in shape or "vertices" not in shape:
        raise ValueError("Shape must contain a name and vertices")
    result = make_shape(shape["name"], shape["vertices"])
    metadata = {
        "sides",
        "rounded",
        "corner_radius",
        "width",
        "height",
        "base_radius",
    }
    for key in metadata & shape.keys():
        result[key] = shape[key]
    if "sides" in result and (
        not isinstance(result["sides"], int) or not 3 <= result["sides"] <= 64
    ):
        raise ValueError("Polygon side count must be between 3 and 64")
    if "rounded" in result and not isinstance(result["rounded"], bool):
        raise ValueError("Rounded must be a boolean")
    for key in ("corner_radius", "width", "height", "base_radius"):
        if key in result:
            value = result[key]
            if not isinstance(value, (int, float)) or not np.isfinite(value):
                raise ValueError(f"{key} must be finite")
            if (
                key != "corner_radius"
                and value <= 0
                or (key == "corner_radius" and value < 0)
            ):
                raise ValueError(f"{key} is out of range")
    return result


def shape_outline(shape):
    return np.asarray(validate_shape(shape)["vertices"], dtype=float)


def default_polygon_size_mm(surface_points):
    points = np.asarray(surface_points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not points.size:
        return 10.0
    smallest_span_mm = np.ptp(points, axis=0).min() * 1000
    if not np.isfinite(smallest_span_mm) or smallest_span_mm <= 0:
        return 10.0
    return float(np.clip(smallest_span_mm * 0.1, 5.0, 10.0))


def builtin_shapes():
    angle = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    circle = np.column_stack((np.cos(angle), np.sin(angle)))
    rectangle = np.array([[-1, -0.65], [1, -0.65], [1, 0.65], [-1, 0.65]])
    rounded = _rounded_rectangle()
    triangle_angles = np.pi / 2 + np.arange(3) * 2 * np.pi / 3
    triangle = np.column_stack((np.cos(triangle_angles), np.sin(triangle_angles)))
    hex_angles = np.pi / 2 + np.arange(6) * np.pi / 3
    hexagon = np.column_stack((np.cos(hex_angles), np.sin(hex_angles)))
    heart_angle = np.linspace(0, 2 * np.pi, 128, endpoint=False)
    heart = np.column_stack(
        (
            16 * np.sin(heart_angle) ** 3,
            13 * np.cos(heart_angle)
            - 5 * np.cos(2 * heart_angle)
            - 2 * np.cos(3 * heart_angle)
            - np.cos(4 * heart_angle),
        )
    )
    star_angle = np.pi / 2 + np.arange(10) * np.pi / 5
    star_radius = np.tile([1.0, 0.42], 5)
    star = np.column_stack(
        (star_radius * np.cos(star_angle), star_radius * np.sin(star_angle))
    )

    outlines = (circle, rectangle, rounded, triangle, hexagon, heart, star)
    return {
        name: make_shape(name, outline)
        for name, outline in zip(BUILTIN_SHAPE_NAMES, outlines)
    }


def _rounded_rectangle():
    radius = 0.25
    centers = np.array(
        [
            [0.75, -0.40],
            [0.75, 0.40],
            [-0.75, 0.40],
            [-0.75, -0.40],
        ]
    )
    starts = [-90, 0, 90, 180]
    corners = []
    for center, start in zip(centers, starts):
        angle = np.deg2rad(np.linspace(start, start + 90, 9))
        corners.extend(
            center + radius * np.column_stack((np.cos(angle), np.sin(angle)))
        )
    return np.asarray(corners)


def _round_polygon_corners(points, radius):
    rounded = []
    count = len(points)
    for index, point in enumerate(points):
        previous = points[index - 1]
        following = points[(index + 1) % count]
        to_previous = previous - point
        to_following = following - point
        previous_length = np.linalg.norm(to_previous)
        following_length = np.linalg.norm(to_following)
        previous_direction = to_previous / previous_length
        following_direction = to_following / following_length
        interior_angle = np.arccos(
            np.clip(np.dot(previous_direction, following_direction), -1.0, 1.0)
        )
        tangent = radius / np.tan(interior_angle / 2)
        if tangent > min(previous_length, following_length) / 2:
            raise ValueError(
                "Corner radius is too large for this polygon; reduce it to "
                "avoid overlapping rounded corners"
            )

        bisector = previous_direction + following_direction
        bisector /= np.linalg.norm(bisector)
        center = point + bisector * radius / np.sin(interior_angle / 2)
        start = point + previous_direction * tangent
        end = point + following_direction * tangent
        start_angle = np.arctan2(start[1] - center[1], start[0] - center[0])
        end_angle = np.arctan2(end[1] - center[1], end[0] - center[0])
        while end_angle < start_angle:
            end_angle += 2 * np.pi
        angles = np.linspace(start_angle, end_angle, 9)
        rounded.extend(
            center + radius * np.column_stack((np.cos(angles), np.sin(angles)))
        )
    return np.asarray(rounded)


def load_personal_shapes(path):
    path = Path(path)
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as file:
        shapes = json.load(file)
    if not isinstance(shapes, list):
        raise ValueError("Personal electrode shape library must be a JSON list")

    builtins = {name.casefold() for name in BUILTIN_SHAPE_NAMES}
    result = {}
    for raw_shape in shapes:
        shape = validate_shape(raw_shape)
        key = shape["name"].casefold()
        if key in builtins or key in {name.casefold() for name in result}:
            raise ValueError(f"Duplicate electrode shape name: {shape['name']}")
        result[shape["name"]] = shape
    return result


def save_personal_shape(path, shape):
    shape = validate_shape(shape)
    if shape["name"].casefold() in {name.casefold() for name in BUILTIN_SHAPE_NAMES}:
        raise ValueError(f"{shape['name']} is a built-in shape name")

    path = Path(path)
    existing = load_personal_shapes(path)
    existing = {
        name: value
        for name, value in existing.items()
        if name.casefold() != shape["name"].casefold()
    }
    existing[shape["name"]] = shape
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(list(existing.values()), indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)
    return shape
