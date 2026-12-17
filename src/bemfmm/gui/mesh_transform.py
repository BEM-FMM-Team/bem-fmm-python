import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)
from scipy.spatial.transform import Rotation


def connected_unselected(model, names):
    selected = np.array([name in names for name in model.names])
    vertices = model.vertex_membership[:, selected].any(axis=1)
    return [
        name
        for i, name in enumerate(model.names)
        if not selected[i] and np.any(vertices & model.vertex_membership[:, i])
    ]


class MeshTransformDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Move meshes")
        self.resize(360, 420)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select tissues to move together:"))
        self.tissues = QListWidget()
        for name in window.model.names:
            item = QListWidgetItem(name, self.tissues)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
        layout.addWidget(self.tissues)
        selection = QHBoxLayout()
        select_all = QPushButton("Select all")
        select_all.clicked.connect(lambda: self.select_tissues(self.window.model.names))
        selection.addWidget(select_all)
        select_none = QPushButton("Clear")
        select_none.clicked.connect(lambda: self.select_tissues([]))
        selection.addWidget(select_none)
        self.group = QComboBox()
        self.group.addItem("Select group...", None)
        for name, members in window.project.tissue_groups.items():
            self.group.addItem(name, members)
        self.group.activated.connect(self.select_group)
        selection.addWidget(self.group)
        layout.addLayout(selection)

        self.enabled = QCheckBox("Enable moving meshes")
        layout.addWidget(self.enabled)
        row = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItems(["Translate", "Rotate"])
        row.addWidget(self.mode)
        self.boxes = []
        for axis in "XYZ":
            row.addWidget(QLabel(axis))
            box = QDoubleSpinBox()
            box.setRange(-360000, 360000)
            box.setDecimals(3)
            box.setKeyboardTracking(False)
            row.addWidget(box)
            self.boxes.append(box)
        layout.addLayout(row)
        self.units = QLabel()
        layout.addWidget(self.units)
        self.apply_button = QPushButton("Apply increment")
        layout.addWidget(self.apply_button)
        self.reset_button = QPushButton("Reset selected transforms")
        layout.addWidget(self.reset_button)
        self.export_button = QPushButton("Export selected meshes...")
        layout.addWidget(self.export_button)
        if window.viewport.available:
            layout.addWidget(
                QLabel("Translate by dragging a selected mesh; rotate using the box.")
            )
        self.tissues.itemChanged.connect(self.update_mode)
        self.mode.currentIndexChanged.connect(self.update_mode)
        self.enabled.toggled.connect(self.update_mode)
        self.apply_button.clicked.connect(self.apply_increment)
        self.reset_button.clicked.connect(self.reset_transforms)
        self.export_button.clicked.connect(self.export_meshes)
        self.update_mode()

    def select_tissues(self, names):
        names = set(names)
        self.tissues.blockSignals(True)
        try:
            for i in range(self.tissues.count()):
                item = self.tissues.item(i)
                item.setCheckState(Qt.Checked if item.text() in names else Qt.Unchecked)
        finally:
            self.tissues.blockSignals(False)
        self.update_mode()

    def select_group(self, index):
        names = self.group.itemData(index)
        if names is None:
            return
        missing = sorted(set(names) - set(self.window.model.names))
        if missing:
            QMessageBox.warning(
                self,
                "Tissue group",
                "Tissues missing from this model: " + ", ".join(missing),
            )
            return
        self.select_tissues(names)

    def selected_names(self):
        return [
            self.tissues.item(i).text()
            for i in range(self.tissues.count())
            if self.tissues.item(i).checkState() == Qt.Checked
        ]

    def update_mode(self, *_):
        self.window.viewport.clear_mesh_transform()
        names = self.selected_names()
        enabled = self.enabled.isChecked()
        if enabled and not names:
            QMessageBox.information(self, "Move meshes", "Select at least one tissue.")
            self.enabled.setChecked(False)
            return
        if enabled:
            blocked = connected_unselected(self.window.model, names)
            if blocked:
                QMessageBox.warning(
                    self,
                    "Welded tissues",
                    "These tissues share welded vertices with the selection: "
                    + ", ".join(blocked)
                    + ". Select them too to keep the interfaces intact.",
                )
                self.enabled.setChecked(False)
                return
        rotate = self.mode.currentIndex() == 1
        self.units.setText(
            "Angles in degrees, around the selection centre."
            if rotate
            else "Distances in mm."
        )
        self.mode.setEnabled(enabled)
        for box in self.boxes:
            box.setEnabled(enabled)
        self.apply_button.setEnabled(enabled)
        self.reset_button.setEnabled(enabled)
        self.export_button.setEnabled(bool(names))
        if enabled:
            points = np.vstack([self.window.model.surface(name)[0] for name in names])
            if not len(points):
                QMessageBox.warning(
                    self,
                    "Move meshes",
                    "The selected tissues have no surface vertices.",
                )
                self.enabled.setChecked(False)
                return
            self.window.viewport.set_mesh_transform(
                names, points.min(axis=0), points.max(axis=0), rotate, self.commit
            )

    def apply_increment(self):
        names = self.selected_names()
        values = np.array([box.value() for box in self.boxes])
        delta = np.eye(4)
        if self.mode.currentIndex() == 0:
            delta[:3, 3] = values * 1e-3
        else:
            points = np.vstack([self.window.model.surface(name)[0] for name in names])
            center = (points.min(axis=0) + points.max(axis=0)) / 2
            delta[:3, :3] = Rotation.from_euler("xyz", values, degrees=True).as_matrix()
            delta[:3, 3] = center - delta[:3, :3] @ center
        self.commit(delta)

    def reset_transforms(self):
        names = self.selected_names()
        matrices = [
            np.asarray(self.window.project.transforms.get(name, np.eye(4)))
            for name in names
        ]
        if any(not np.array_equal(matrix, matrices[0]) for matrix in matrices[1:]):
            QMessageBox.information(
                self,
                "Reset transforms",
                "The selected tissues have different transforms. Reset them separately "
                "to preserve their relative positions.",
            )
            return
        self.commit(np.linalg.inv(matrices[0]))

    def export_meshes(self):
        from pathlib import Path

        import vedo

        names = self.selected_names()
        folder = QFileDialog.getExistingDirectory(self, "Export selected meshes")
        if not folder:
            return
        paths = []
        for name in names:
            if name in (".", "..") or "/" in name or "\\" in name:
                QMessageBox.warning(
                    self, "Export meshes", f"Invalid tissue name: {name}"
                )
                return
            path = Path(folder) / f"{name}.stl"
            if path.exists() or path.is_symlink():
                QMessageBox.warning(
                    self, "Export meshes", f"File already exists: {path}"
                )
                return
            paths.append(path)
        try:
            for name, path in zip(names, paths):
                points, faces = self.window.model.surface(name)
                vedo.Mesh([points * 1000, faces]).write(str(path))
                if not path.is_file() or path.stat().st_size == 0:
                    raise OSError(f"Could not write {path}")
        except (OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(
                self,
                "Export meshes",
                f"{error}\nSome files may already have been exported.",
            )
            return
        QMessageBox.information(
            self, "Export meshes", f"Exported {len(paths)} mesh(es)."
        )

    def commit(self, delta):
        if not self.enabled.isChecked():
            return
        if self.window.move_meshes(self.selected_names(), delta):
            for box in self.boxes:
                box.setValue(0)
        self.update_mode()

    def closeEvent(self, event):
        self.enabled.setChecked(False)
        self.window.viewport.clear_mesh_transform()
        super().closeEvent(event)
