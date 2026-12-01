from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)

from bemfmm.electrode_shapes import (
    BUILTIN_SHAPE_NAMES,
    make_regular_polygon_shape,
)


class ElectrodeShapeDialog(QDialog):
    """Separate polygon editor for reusable TES electrode footprints."""

    def __init__(self, shape, parent=None, default_size_mm=10.0):
        super().__init__(parent)
        self.setWindowTitle("Electrode footprint designer")
        self.resize(380, 300)
        self.shape = None

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Create a regular polygon footprint. Set its dimensions here; "
                "rotation and overall scale are controlled on the electrode."
            )
        )
        is_builtin = shape["name"].casefold() in {
            name.casefold() for name in BUILTIN_SHAPE_NAMES
        }
        has_polygon_parameters = "sides" in shape
        default_name = (
            shape["name"]
            if has_polygon_parameters or not is_builtin
            else "Custom polygon"
        )
        self.name = QLineEdit(default_name)
        self.sides = QSpinBox()
        self.sides.setRange(3, 64)
        self.sides.setValue(shape.get("sides", 6))
        self.rounded = QCheckBox("Round corners")
        self.rounded.setChecked(shape.get("rounded", False))
        self.corner_radius = self._dimension_spin(0, 1000, 2, 0.5, " mm")
        self.corner_radius.setValue(
            shape.get("corner_radius", max(0.5, default_size_mm * 0.1))
        )
        self.width = self._dimension_spin(0.5, 1000, 1, 1.0, " mm")
        self.width.setValue(shape.get("width", default_size_mm))
        self.height = self._dimension_spin(0.5, 1000, 1, 1.0, " mm")
        self.height.setValue(shape.get("height", default_size_mm))

        form = QFormLayout()
        form.addRow("Shape name", self.name)
        form.addRow("Number of sides", self.sides)
        form.addRow(self.rounded)
        form.addRow("Corner radius", self.corner_radius)
        form.addRow("Width", self.width)
        form.addRow("Height", self.height)
        layout.addLayout(form)
        self.rounded.toggled.connect(self.corner_radius.setEnabled)
        self.corner_radius.setEnabled(self.rounded.isChecked())

        self.button_box = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        self.button_box.accepted.connect(self._accept_shape)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    @staticmethod
    def _dimension_spin(minimum, maximum, decimals, step, suffix):
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setSingleStep(step)
        spin.setSuffix(suffix)
        return spin

    def _accept_shape(self):
        try:
            self.shape = make_regular_polygon_shape(
                self.name.text(),
                self.sides.value(),
                self.rounded.isChecked(),
                self.corner_radius.value(),
                self.width.value(),
                self.height.value(),
            )
        except ValueError as error:
            QMessageBox.warning(self, "Invalid footprint", str(error))
            return
        self.accept()
