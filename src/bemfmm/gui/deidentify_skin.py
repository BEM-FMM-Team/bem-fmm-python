"""Interactively smooth a selected skin region without moving shared vertices."""

import argparse
import sys
from pathlib import Path

import numpy as np
import vedo
import vtk
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy

from bemfmm.model import MODEL_UNIT_SCALAR, read_index


def mesh_arrays(mesh):
    points = np.asarray(mesh.vertices, dtype=np.float64).copy()
    faces = vtk_to_numpy(mesh.dataset.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    return points, faces.copy()


def shared_vertices(points, other_paths, tolerance=1e-8):
    """Protect vertices matched by the shared-interface combiner's bins."""
    keys, inverse = np.unique(
        np.rint(points * MODEL_UNIT_SCALAR / tolerance), axis=0, return_inverse=True
    )
    tree = cKDTree(keys)
    shared = np.zeros(len(keys), dtype=bool)
    for path in other_paths:
        other = vedo.Mesh(str(path))
        other_keys = np.rint(
            np.asarray(other.vertices, dtype=np.float64) * MODEL_UNIT_SCALAR / tolerance
        )
        distance, indices = tree.query(other_keys, distance_upper_bound=0.5)
        shared[indices[np.isfinite(distance)]] = True
    return shared[inverse]


def smooth_region(points, faces, shared, bounds, iterations, strength):
    """Smooth selected vertices, pinning shared and unselected vertices."""
    selected = np.ones(len(points), dtype=bool)
    for axis in range(3):
        selected &= (points[:, axis] >= bounds[2 * axis]) & (
            points[:, axis] <= bounds[2 * axis + 1]
        )
    selected &= ~shared
    if not selected.any():
        raise ValueError("The box contains no movable skin vertices")
    edges = np.vstack((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]))
    edges = np.vstack((edges, edges[:, ::-1]))
    graph = coo_matrix(
        (np.ones(len(edges)), (edges[:, 0], edges[:, 1])),
        shape=(len(points), len(points)),
    ).tocsr()
    graph.data[:] = 1
    degree = np.asarray(graph.sum(axis=1)).ravel()
    if np.any(degree[selected] == 0):
        raise ValueError("The selected region contains isolated vertices")
    before = np.cross(
        points[faces[:, 1]] - points[faces[:, 0]],
        points[faces[:, 2]] - points[faces[:, 0]],
    )
    original_area = np.linalg.norm(before, axis=1)
    if np.any(original_area == 0):
        raise ValueError("The original skin contains degenerate triangles")
    result = points.copy()
    movable = selected.copy()
    for _ in range(iterations):
        average = graph @ result
        candidate = result.copy()
        candidate[movable] += strength * (
            average[movable] / degree[movable, None] - result[movable]
        )
        while True:
            after = np.cross(
                candidate[faces[:, 1]] - candidate[faces[:, 0]],
                candidate[faces[:, 2]] - candidate[faces[:, 0]],
            )
            bad = (np.einsum("ij,ij->i", before, after) <= 0) | (
                np.linalg.norm(after, axis=1) < original_area * 1e-4
            )
            if not bad.any():
                break
            pinned = np.unique(faces[bad])
            if not movable[pinned].any():
                raise ValueError("Smoothing would invert or degenerate triangles")
            movable[pinned] = False
            candidate[pinned] = result[pinned]
        result = candidate
    if not np.any(result != points):
        raise ValueError("No vertices could be moved without damaging the mesh")
    return result, selected


class DeidentifyDialog(QDialog):
    def __init__(
        self,
        index,
        skin_name,
        mesh_dir=None,
        output=None,
        iterations=100,
        strength=0.3,
        parent=None,
    ):
        super().__init__(parent)
        shells = read_index(index)
        if skin_name not in shells:
            raise ValueError(f"{skin_name} is not in the tissue index")
        paths = {
            name: Path(mesh_dir) / path.name if mesh_dir else path
            for name, (_, _, path) in shells.items()
        }
        for path in paths.values():
            if not path.is_file():
                raise FileNotFoundError(f"Mesh not found: {path}")
        self.skin = vedo.Mesh(str(paths[skin_name]))
        self.points, self.faces = mesh_arrays(self.skin)
        self.shared = shared_vertices(
            self.points, [path for name, path in paths.items() if name != skin_name]
        )
        self.output = Path(output) if output else None
        self.preview_points = None
        self.setWindowTitle("Deidentify skin")
        self.resize(1100, 800)
        layout = QVBoxLayout(self)
        description = QLabel(
            "Drag the box handles around the face. Preview hides the box so the "
            "smoothed skin is visible; use Edit selection to adjust it. "
            "Smoothing does not guarantee anonymity."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        self.widget = QVTKRenderWindowInteractor(self)
        layout.addWidget(self.widget, 1)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Iterations"))
        self.iterations = QSpinBox()
        self.iterations.setRange(1, 2147483647)
        self.iterations.setValue(iterations)
        controls.addWidget(self.iterations)
        controls.addWidget(QLabel("Strength"))
        self.strength = QDoubleSpinBox()
        self.strength.setDecimals(8)
        self.strength.setRange(0.00000001, 1.0)
        self.strength.setSingleStep(0.05)
        self.strength.setValue(strength)
        controls.addWidget(self.strength)
        self.edit_button = QPushButton("Edit selection")
        self.preview_button = QPushButton("Preview")
        self.reset_button = QPushButton("Reset")
        self.save_button = QPushButton("Save as...")
        self.save_button.setEnabled(False)
        for button in (
            self.edit_button,
            self.preview_button,
            self.reset_button,
            self.save_button,
        ):
            controls.addWidget(button)
        layout.addLayout(controls)
        self.status = QLabel(f"{self.shared.sum():,} shared vertices protected.")
        layout.addWidget(self.status)

        self.polydata = self.skin.dataset
        self.normals = vtk.vtkPolyDataNormals()
        self.normals.SetInputData(self.polydata)
        self.normals.SplittingOff()
        self.normals.ConsistencyOff()
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(self.normals.GetOutputPort())
        mapper.ScalarVisibilityOff()
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(0.9, 0.7, 0.6)
        self.renderer = vtk.vtkRenderer()
        self.renderer.AddActor(actor)
        self.renderer.SetBackground(0.15, 0.15, 0.18)
        self.window = self.widget.GetRenderWindow()
        self.window.AddRenderer(self.renderer)
        self.interactor = self.window.GetInteractor()
        self.interactor.SetInteractorStyle(vtk.vtkInteractorStyleTrackballCamera())
        self.box = vtk.vtkBoxWidget()
        self.box.SetInteractor(self.interactor)
        self.box.SetInputData(self.polydata)
        self.box.SetPlaceFactor(1.0)
        self.box.RotationEnabledOff()
        self.box.GetSelectedFaceProperty().SetOpacity(0)
        self.box.PlaceWidget()
        self.box.AddObserver("InteractionEvent", self.invalidate_preview)
        self.renderer.ResetCamera()
        self.widget.Initialize()
        self.box.On()
        self.edit_button.clicked.connect(self.edit_selection)
        self.preview_button.clicked.connect(self.preview)
        self.reset_button.clicked.connect(self.reset)
        self.save_button.clicked.connect(self.save)
        self.iterations.valueChanged.connect(self.invalidate_preview)
        self.strength.valueChanged.connect(self.invalidate_preview)

    def invalidate_preview(self, *args):
        self.save_button.setEnabled(False)
        self.status.setText(
            "Selection or settings changed; preview again before saving."
        )

    def show_points(self, points):
        self.polydata.GetPoints().SetData(numpy_to_vtk(points, deep=True))
        self.polydata.GetPoints().Modified()
        self.polydata.Modified()
        self.window.Render()

    def edit_selection(self):
        self.box.On()
        self.window.Render()

    def preview(self):
        box_shape = vtk.vtkPolyData()
        self.box.GetPolyData(box_shape)
        try:
            self.preview_points, selected = smooth_region(
                self.points,
                self.faces,
                self.shared,
                box_shape.GetBounds(),
                self.iterations.value(),
                self.strength.value(),
            )
        except ValueError as error:
            self.preview_points = None
            self.save_button.setEnabled(False)
            self.show_points(self.points)
            QMessageBox.warning(self, "Could not smooth skin", str(error))
            return
        self.box.Off()
        self.show_points(self.preview_points)
        moved = np.count_nonzero(np.any(self.preview_points != self.points, axis=1))
        self.status.setText(f"{moved:,} of {selected.sum():,} selected vertices moved.")
        self.save_button.setEnabled(True)

    def reset(self):
        self.preview_points = None
        self.save_button.setEnabled(False)
        self.show_points(self.points)
        self.box.On()
        self.status.setText("Original skin restored.")

    def save(self):
        if self.preview_points is None or not self.save_button.isEnabled():
            return
        path = self.output
        if path is None:
            chosen, _ = QFileDialog.getSaveFileName(
                self, "Save smoothed skin", "skin_deidentified.stl", "STL mesh (*.stl)"
            )
            if not chosen:
                return
            path = Path(chosen)
        if path.exists() or path.suffix.lower() != ".stl":
            QMessageBox.warning(
                self,
                "Could not save skin",
                "Choose a new STL filename; existing files are not overwritten.",
            )
            return
        writer = vtk.vtkSTLWriter()
        writer.SetFileName(str(path))
        writer.SetFileTypeToBinary()
        writer.SetInputData(self.polydata)
        if not writer.Write():
            QMessageBox.warning(self, "Could not save skin", f"Failed to write {path}")
            return
        self.status.setText(
            f"Saved {path}. Inspect for remaining identifying features."
        )
        QMessageBox.information(
            self,
            "Skin saved",
            f"Saved {path}. The project was not changed; select this mesh as skin "
            "when creating a new project. Inspect it for remaining identifying features.",
        )
        self.accept()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--index", type=Path, required=True, help="Original tissue index"
    )
    parser.add_argument("--skin", required=True, help="Skin tissue name in the index")
    parser.add_argument(
        "--mesh-dir", type=Path, help="Read mesh filenames from this directory"
    )
    parser.add_argument("--output", type=Path, required=True, help="New skin STL")
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--strength", type=float, default=0.3)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 2147483647 or not 1e-8 <= args.strength <= 1:
        parser.error("iterations must be in [1, 2147483647] and strength in [1e-8, 1]")
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    if args.output.suffix.lower() != ".stl":
        parser.error("output must be an STL file")
    from bemfmm.gui.app import prefer_x11

    prefer_x11()
    app = QApplication.instance() or QApplication(sys.argv[:1])
    try:
        dialog = DeidentifyDialog(
            args.index,
            args.skin,
            args.mesh_dir,
            args.output,
            args.iterations,
            args.strength,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    dialog.exec()


if __name__ == "__main__":
    main()
