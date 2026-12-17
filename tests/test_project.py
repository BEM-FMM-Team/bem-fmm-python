import shutil
import subprocess
import sys

import numpy as np
import pytest
import vedo

from bemfmm.cli import output_path
from bemfmm.model import read_index, sphere_index
from bemfmm.project import (
    PROJECT_FILE,
    Project,
    copy_project,
    default_project,
    new_project,
    sphere_project,
)


def test_project(tmp_path):
    for path in sphere_index().parent.glob("*.stl"):
        shutil.copy(path, tmp_path)
    shutil.copy(sphere_index(), tmp_path)

    # a folder with a tissue index is a project before it has project.yaml
    implicit = Project.load(tmp_path / "brain.stl")
    assert (implicit.name, implicit.skin) == (tmp_path.name, "skin")
    assert not implicit.read_only and implicit.problems() == []

    Project(tmp_path, name="sphere", skin="bone").save()
    project = Project.load(tmp_path / PROJECT_FILE)
    assert (project.name, project.skin, project.root) == ("sphere", "bone", tmp_path)
    assert project.run_dir("tms", "20260930-120000").name == "tms-20260930-120000"

    project.skin = "scalp"
    assert project.problems() == ["The skin tissue scalp is not in tissue_index.yaml"]
    with pytest.raises(FileNotFoundError):
        Project.load(tmp_path / "missing")


def test_default_project():
    project = default_project()
    assert project.name == "Default head"
    assert not project.smooth_nonmanifold
    assert project.read_only and project.problems() == []


def test_new_project(tmp_path):
    # the sphere's surfaces under other names and out of order, one flipped
    sphere = sphere_index().parent
    names = {
        "brain": "white",
        "skin": "scalp",
        "csf": "cortex",
        "bone": "skull",
    }
    for tissue, name in names.items():
        mesh = vedo.Mesh(str(sphere / f"{tissue}.stl"))
        if tissue == "brain":
            mesh = vedo.Mesh([mesh.vertices, np.asarray(mesh.cells)[:, ::-1]])
        mesh.write(str(tmp_path / f"{name}.stl"))

    meshes = [tmp_path / f"{name}.stl" for name in names.values()]
    project, problems = new_project(tmp_path / "new", meshes, name="sphere")
    assert problems == ["The normals of white point inward"]
    assert (project.name, project.skin) == ("sphere", "scalp")
    shells = read_index(project.index_path)
    assert {t: (c, o) for t, (c, o, _) in shells.items()} == {
        "scalp": (0.148297, "FreeSpace"),
        "skull": (0.01, "scalp"),
        "cortex": (0.419055, "skull"),
        "white": (0.347954, "cortex"),
    }
    assert all(path.parent == project.root for _, _, path in shells.values())
    with pytest.raises(FileExistsError):
        new_project(tmp_path / "new", meshes)


def test_new_shared_interface_project(tmp_path):
    points = np.array([[0, 0, 0], [10, 0, 0], [0, 10, 0], [0, 0, 10]])
    faces = np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]])
    first = tmp_path / "skin.stl"
    second = tmp_path / "muscle.stl"
    vedo.Mesh([points, faces]).write(str(first))
    other_points = points.copy()
    other_points[3, 2] = -10
    vedo.Mesh([other_points, faces[:, ::-1]]).write(str(second))

    project, problems = new_project(
        tmp_path / "shared", [first, second], skin="skin", shared_interfaces=True
    )
    assert problems == []
    loaded = Project.load(project.root)
    assert loaded.deduplicate_interfaces
    assert loaded.skin == "skin"
    shells = read_index(loaded.index_path)
    assert all(row[1] == "FreeSpace" for row in shells.values())
    assert shells["skin"][0] == 0.148297
    assert shells["muscle"][0] == 0.461008
    model = loaded.model()
    assert model.num_facets == 7
    assert np.count_nonzero(model.interface[:, 0] != model.interface[:, 1]) == 1
    loaded.smooth_nonmanifold = True
    smoothed = loaded.model()
    np.testing.assert_array_equal(smoothed.t, model.t)
    np.testing.assert_array_equal(smoothed.interface, model.interface)
    np.testing.assert_array_equal(smoothed.condin, model.condin)
    np.testing.assert_array_equal(smoothed.condout, model.condout)
    with pytest.raises(ValueError, match="Select a skin"):
        new_project(tmp_path / "bad", [first, second], shared_interfaces=True)


def test_shared_transforms_persist_without_changing_original_meshes(tmp_path):
    points = np.array([[0, 0, 0], [10, 0, 0], [0, 10, 0], [0, 0, 10]])
    faces = np.array([[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]])
    paths = [tmp_path / "skin.stl", tmp_path / "muscle.stl"]
    vedo.Mesh([points, faces]).write(str(paths[0]))
    points[3, 2] *= -1
    vedo.Mesh([points, faces[:, ::-1]]).write(str(paths[1]))
    project, _ = new_project(
        tmp_path / "project", paths, skin="skin", shared_interfaces=True
    )
    before = project.model()
    files = {path: path.read_bytes() for path in before.files}
    matrix = np.eye(4)
    matrix[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    matrix[:3, 3] = [0.02, 0.03, -0.01]
    project.transforms = {"skin": matrix.tolist()}
    with pytest.raises(ValueError, match="split a welded interface"):
        project.model()
    project.transforms["muscle"] = matrix.tolist()
    project.save()
    loaded = Project.load(project.root)
    after = loaded.model()
    np.testing.assert_allclose(after.P, before.P @ matrix[:3, :3].T + matrix[:3, 3])
    np.testing.assert_array_equal(after.t, before.t)
    assert after.fingerprint() != before.fingerprint()
    assert all(path.read_bytes() == contents for path, contents in files.items())
    copied = copy_project(loaded, tmp_path / "copy")
    np.testing.assert_allclose(copied.model().P, after.P)


def test_project_rejects_non_rigid_transform(tmp_path):
    import yaml

    transform = np.eye(4)
    transform[0, 0] = 1.000001
    (tmp_path / PROJECT_FILE).write_text(
        yaml.safe_dump({"transforms": {"skin": transform.tolist()}})
    )
    with pytest.raises(ValueError, match="rigid"):
        Project.load(tmp_path)


@pytest.mark.parametrize(
    "groups", [{"": ["skin"]}, {"group": []}, {"group": ["skin", "skin"]}, ["skin"]]
)
def test_project_rejects_invalid_tissue_groups(tmp_path, groups):
    import yaml

    (tmp_path / PROJECT_FILE).write_text(yaml.safe_dump({"tissue_groups": groups}))
    with pytest.raises(ValueError, match="tissue_groups"):
        Project.load(tmp_path)


def test_copy_project(tmp_path):
    source = sphere_project()
    assert Project.for_index(source.index_path).name == "Four layer sphere"
    (tmp_path / "busy").mkdir()
    (tmp_path / "busy" / "file").touch()
    with pytest.raises(FileExistsError):
        copy_project(source, tmp_path / "busy")

    copy = copy_project(source, tmp_path / "copy")
    assert (copy.name, copy.read_only, copy.problems()) == (
        "Four layer sphere copy",
        False,
        [],
    )
    assert Project.for_index(copy.index_path).root == tmp_path / "copy"
    assert list(read_index(copy.index_path)) == list(read_index(source.index_path))

    copy.flip_xy = True
    copy.deduplicate_interfaces = True
    copy.tissue_colors = {"skin": [1.0, 1.0, 1.0]}
    copy.smooth_nonmanifold = True
    copy.save()
    copy2 = copy_project(copy, tmp_path / "copy-with-options")
    assert copy2.flip_xy and copy2.deduplicate_interfaces and copy2.smooth_nonmanifold
    assert copy2.tissue_colors == copy.tissue_colors


def test_gui_sets_up_opengl_before_vtk():
    # on Windows the software opengl32.dll has to be loaded before vtk, or vtk
    # keeps the system one. Checked in a fresh process, this one has vtk
    script = """
import sys
from bemfmm import softgl
from bemfmm.cli import app

def setup():
    print(any(name.startswith("vtkmodules") for name in sys.modules))
    raise SystemExit(0)

softgl.setup = setup
app(sys.argv[1:])
"""
    project = str(sphere_project().root)
    for args in (["gui"], ["gui", "--project", project]):
        out = subprocess.run(
            [sys.executable, "-c", script, *args], capture_output=True, text=True
        )
        assert out.stdout.strip() == "False", (args, out.stderr)


def test_output_path_gitignore(tmp_path):
    output_dir = output_path(tmp_path / "run")
    assert (output_dir / ".gitignore").read_text() == "*\n"
    # a .gitignore already there is kept
    (output_dir / ".gitignore").write_text("*.npz\n")
    output_path(output_dir)
    assert (output_dir / ".gitignore").read_text() == "*.npz\n"
