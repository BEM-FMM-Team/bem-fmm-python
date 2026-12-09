import json

import numpy as np
import pytest
from shapely.geometry import Polygon

from bemfmm.electrode import Electrode
from bemfmm.electrode_shapes import (
    builtin_shapes,
    default_polygon_size_mm,
    load_personal_shapes,
    make_regular_polygon_shape,
    make_shape,
    save_personal_shape,
)
from bemfmm.mesh.mesh_imprint_footprints import mesh_imprint_footprints
from bemfmm.scene import Scene


def test_builtin_shapes_are_valid_polygons():
    for shape in builtin_shapes().values():
        polygon = Polygon(shape["vertices"])
        assert polygon.is_valid
        assert polygon.area > 0


def test_imprint_clips_concave_footprint_with_correct_area():
    points = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=float)
    triangles = np.array([[0, 1, 2], [0, 2, 3]])
    normals = np.tile([0.0, 0.0, 1.0], (2, 1))
    outline = np.array(
        [
            [-0.4, -0.4],
            [0.4, -0.4],
            [0.4, -0.1],
            [-0.1, -0.1],
            [-0.1, 0.4],
            [-0.4, 0.4],
        ]
    )

    result_points, result_triangles, _, labels = mesh_imprint_footprints(
        points,
        triangles,
        normals,
        [[0.5, 0.5, 0]],
        [[0, 0, 1]],
        [outline],
    )
    face_points = result_points[result_triangles]
    areas = (
        np.linalg.norm(
            np.cross(
                face_points[:, 1] - face_points[:, 0],
                face_points[:, 2] - face_points[:, 0],
            ),
            axis=1,
        )
        / 2
    )

    assert areas.sum() == pytest.approx(1.0)
    assert areas[labels == 1].sum() == pytest.approx(0.39)
    assert np.all(np.isfinite(result_points))


def test_electrode_shape_roundtrips_and_legacy_setup_defaults_to_circle(tmp_path):
    electrode = Electrode("custom", [0, 0, 1], 0.01, 2.0, builtin_shapes()["Star"])
    electrode.set_transform(scale=1.4, rotation_deg=-37)
    restored = Electrode.from_dict(electrode.to_dict())

    assert restored.shape == electrode.shape
    assert restored.scale == pytest.approx(1.4)
    assert restored.rotation_deg == pytest.approx(-37)
    assert np.max(np.linalg.norm(restored.outline, axis=1)) == pytest.approx(0.014)

    path = tmp_path / "setup.json"
    Scene(electrodes=[electrode]).save(path)
    saved = Scene.load(path).electrodes[0]
    assert saved.shape["name"] == electrode.shape["name"]
    np.testing.assert_allclose(saved.shape["vertices"], electrode.shape["vertices"])

    legacy = Electrode.from_dict(
        {"name": "legacy", "center": [0, 0, 1], "radius": 0.01, "voltage": 1.0}
    )
    assert legacy.shape["name"] == "Circle"
    assert legacy.scale == 1
    assert legacy.rotation_deg == 0


def test_personal_shape_library_is_saved_and_reloaded(tmp_path):
    path = tmp_path / "electrode_shapes.json"
    shape = make_shape("Concave", [[-1, -1], [1, -1], [1, 0], [0, 0], [0, 1], [-1, 1]])

    save_personal_shape(path, shape)

    restored = load_personal_shapes(path)["Concave"]
    assert restored["name"] == shape["name"]
    np.testing.assert_allclose(restored["vertices"], shape["vertices"])
    assert json.loads(path.read_text())[0]["name"] == "Concave"


def test_invalid_self_intersecting_shape_is_rejected():
    with pytest.raises(ValueError, match="simple polygon"):
        make_shape("Bow tie", [[-1, -1], [1, 1], [-1, 1], [1, -1]])


def test_regular_polygon_designer_options_create_rounded_custom_shape():
    shape = make_regular_polygon_shape("Rounded octagon", 8, True, 2.0, 40.0, 20.0)
    polygon = Polygon(shape["vertices"])

    assert polygon.is_valid
    assert shape["sides"] == 8
    assert shape["rounded"] is True
    assert shape["corner_radius"] == 2.0
    assert shape["width"] == 40.0
    assert shape["height"] == 20.0
    assert len(shape["vertices"]) > shape["sides"]
    outline = shape["base_radius"] * 1e-3 * np.asarray(shape["vertices"])
    np.testing.assert_allclose(np.ptp(outline, axis=0), [0.04, 0.02], atol=1e-10)


def test_electrode_rotation_and_scale_transform_custom_footprint(tmp_path):
    shape = make_regular_polygon_shape("Wide", 4, False, 0, 40, 20)
    electrode = Electrode("custom", [0, 0, 1], shape=shape)
    original = electrode.outline.copy()

    electrode.set_transform(scale_x=1.5, scale_y=2.0, rotation_deg=90)

    expected = (original * [1.5, 2.0]) @ np.array([[0, -1], [1, 0]]).T
    np.testing.assert_allclose(electrode.outline, expected, atol=1e-12)
    assert electrode.effective_radius == pytest.approx(shape["base_radius"] * 2e-3)

    path = tmp_path / "transformed.json"
    Scene(electrodes=[electrode]).save(path)
    restored = Scene.load(path).electrodes[0]
    np.testing.assert_allclose(restored.outline, electrode.outline)
    assert restored.shape["sides"] == 4
    assert restored.shape["rounded"] is False
    assert restored.scale_x == pytest.approx(1.5)
    assert restored.scale_y == pytest.approx(2.0)


def test_rounded_polygon_rejects_corner_radius_larger_than_edges():
    with pytest.raises(ValueError, match="too large"):
        make_regular_polygon_shape("Too round", 3, True, 100, 40, 30)


@pytest.mark.parametrize(
    ("diameter_m", "expected_mm"), [(0.08, 8.0), (0.2, 10.0), (0.03, 5.0)]
)
def test_default_polygon_size_scales_with_surface(diameter_m, expected_mm):
    points = np.array(
        [
            [-diameter_m / 2, -diameter_m / 2, -diameter_m / 2],
            [diameter_m / 2, diameter_m / 2, diameter_m / 2],
        ]
    )

    assert default_polygon_size_mm(points) == pytest.approx(expected_mm)


def test_custom_shape_dimensions_in_millimeters_convert_to_model_meters():
    shape = make_regular_polygon_shape("Small square", 4, False, 0, 1, 1)
    electrode = Electrode("small", [0, 0, 1], shape=shape)

    np.testing.assert_allclose(np.ptp(electrode.outline, axis=0), [0.001, 0.001])


def test_nonuniform_scale_turns_circle_into_ellipse():
    electrode = Electrode("ellipse", [0, 0, 1], radius=0.005)

    electrode.set_transform(scale_x=2.0, scale_y=1.0)

    width, height = np.ptp(electrode.outline, axis=0)
    assert width == pytest.approx(0.02, rel=1e-3)
    assert height == pytest.approx(0.01, rel=1e-3)
