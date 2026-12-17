import numpy as np
import pytest
import vedo

from scripts.view_mesh import load_mesh


def test_load_mesh(tmp_path):
    points = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    path = tmp_path / "triangle.stl"
    vedo.Mesh([points, np.array([[0, 1, 2]])]).write(str(path))

    mesh = load_mesh(path)
    assert mesh.npoints == 3
    assert mesh.ncells == 1


def test_load_mesh_reports_invalid_input(tmp_path):
    with pytest.raises(ValueError, match="Mesh file not found"):
        load_mesh(tmp_path / "missing.stl")
    path = tmp_path / "unsupported.txt"
    path.touch()
    with pytest.raises(ValueError, match="Unsupported mesh format"):
        load_mesh(path)
