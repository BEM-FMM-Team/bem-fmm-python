import numpy as np
import pytest
import vedo
from types import SimpleNamespace
from unittest.mock import Mock

from scripts.deidentify_skin import shared_vertices, smooth_region


def test_shared_vertices_are_pinned_after_smoothing(tmp_path):
    points = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    )
    faces = np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]])
    other = tmp_path / "other.stl"
    vedo.Mesh([points[:3], np.array([[0, 1, 2]])]).write(str(other))
    shared = shared_vertices(points, [other])
    np.testing.assert_array_equal(shared, [True, True, True, False])
    result, selected = smooth_region(
        points, faces, shared, (-1, 2, -1, 2, -1, 2), 1, 0.1
    )
    np.testing.assert_array_equal(result[shared], points[shared])
    assert selected.sum() == 1
    assert not np.array_equal(result[3], points[3])


def test_smoothing_rejects_empty_selection():
    points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    with pytest.raises(ValueError, match="no movable"):
        smooth_region(
            points,
            np.array([[0, 1, 2]]),
            np.ones(3, dtype=bool),
            (-1, 2, -1, 2, -1, 2),
            1,
            0.1,
        )


def test_preview_hides_selection_and_displays_smoothed_points(monkeypatch):
    from bemfmm.gui import deidentify_skin

    points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    result = points.copy()
    result[0, 2] = 0.1
    smooth = Mock(return_value=(result, np.array([True, False, False])))
    monkeypatch.setattr(deidentify_skin, "smooth_region", smooth)
    dialog = SimpleNamespace(
        box=Mock(),
        points=points,
        faces=np.array([[0, 1, 2]]),
        shared=np.zeros(3, dtype=bool),
        iterations=Mock(value=Mock(return_value=4)),
        strength=Mock(value=Mock(return_value=0.1)),
        show_points=Mock(),
        save_button=Mock(),
        status=Mock(),
    )
    deidentify_skin.DeidentifyDialog.preview(dialog)
    dialog.box.Off.assert_called_once()
    np.testing.assert_array_equal(dialog.show_points.call_args.args[0], result)
    assert smooth.call_args.args[-2:] == (4, 0.1)
    dialog.save_button.setEnabled.assert_called_once_with(True)
