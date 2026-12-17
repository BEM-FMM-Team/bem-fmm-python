import shutil
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import QEvent, QProcess, QTimer, Qt, QUrl
from PySide6.QtGui import (
    QDesktopServices,
    QGuiApplication,
    QKeySequence,
    QShortcut,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QSlider,
    QStyle,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from bemfmm.coils import (
    COIL_LABELS,
    COIL_TYPES,
    default_coil,
    list_templates,
    load_template,
    make_coil,
)
from bemfmm.coils.rotation import axis_twist, quat_to_xyz
from bemfmm.conductivity import conductivity, find_conductivity
from bemfmm.constants import eps0
from bemfmm.electrode import montage_problem
from bemfmm.electrode_shapes import (
    builtin_shapes,
    default_polygon_size_mm,
    load_personal_shapes,
    save_personal_shape,
)
from bemfmm.export import export_matlab
from bemfmm.model import check_shells, default_index, read_index, write_index
from bemfmm.planes import Plane, axis_planes, same_planes
from bemfmm.plot.slice import LOG_FACTOR, load_slices
from bemfmm.project import Project, copy_project
from bemfmm.results import FIELD_LABELS, Result, package_version
from bemfmm.scene import Scene
from bemfmm.solvers.presets import SOLVER_PRESETS

from . import plots, theme
from .dialogs import (
    MESH_FILTER,
    CameraDialog,
    CoilParamsDialog,
    ExportDialog,
    ProjectDialog,
    SettingsDialog,
    SliceTissueDialog,
    TissueDisplayDialog,
    empty_folder,
    last_project,
    new_project_from_surfaces,
    open_project_folder,
)
from .electrode_shape_dialog import ElectrodeShapeDialog
from .field_display import (
    AUTO_COLOR_PERCENTILES,
    charge_density_display_scale,
    percentile_color_limits,
    save_incident_request,
    selected_result_values,
)
from .plots import PlotPanel
from .settings import Settings
from .solve_runner import STAGES, SolveRunner
from .stimulation import Stimulation, Surface
from .ui_main_window import Ui_MainWindow
from .viewport import NullViewport, Viewport

SETUP_FILTER = "Setup (*.json);;All Files (*)"
INDEX_FILTER = "Tissue index (*.yaml *.yml);;All Files (*)"
RESULT_FILTER = "Result (result.json);;All Files (*)"
TEMPLATE_FILTER = "Coil template (*.mat);;All Files (*)"
MATLAB_FILTER = "MATLAB (*.mat);;All Files (*)"
IMAGE_FILTER = "PNG image (*.png);;JPEG image (*.jpg);;All Files (*)"

# "tdcs" stays the key in setups, results and settings, TES is shown
MODE_NAMES = {"tms": "TMS", "tdcs": "TES"}

# a coil whose height above its surface changes more than this when another
# model is loaded is reported
COIL_MOVED = 5e-3  # m

CUSTOM_PRESET = "Custom"

OTHER_TEMPLATE = "Template file..."
DEFAULT_COIL = "default (bundled coil)"

NO_3D_MESSAGE = (
    "The 3D view is off.\n\n"
    "Coils and electrodes can still be placed with the position boxes, "
    "and runs can be solved and inspected from the side panel."
)

VIEWER_KEYS = """Left click        select a coil or electrode
Drag an item      move it over the surface
Left drag         turntable rotate (horizontal: azimuth, vertical: elevation)
Shift + left drag constrain rotation to the dominant axis
Middle drag       pan
Right drag        zoom
Scroll            zoom

With the view focused:
r     reset the camera
w     wireframe
s     surface
f     fly to the point under the mouse
"""


@contextmanager
def busy():
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        yield
    finally:
        QApplication.restoreOverrideCursor()


def model_name(index_path):
    # the name of the project a tissue index belongs to
    index_path = Path(index_path)
    try:
        return Project.for_index(index_path).name
    except (OSError, ValueError):
        return index_path.parent.name


def spin(box, low, high, decimals, step):
    box.setRange(low, high)
    box.setDecimals(decimals)
    box.setSingleStep(step)
    box.setKeyboardTracking(False)


class ConductivitySpinBox(QDoubleSpinBox):
    def __init__(self):
        super().__init__()
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)

    def stepBy(self, steps):
        # Conductivities change only through numeric input.
        pass

    def wheelEvent(self, event):
        viewport = self.parentWidget()
        if viewport is None:
            event.ignore()
            return
        forwarded = QWheelEvent(
            viewport.mapFromGlobal(event.globalPosition()),
            event.globalPosition(),
            event.pixelDelta(),
            event.angleDelta(),
            event.buttons(),
            event.modifiers(),
            event.phase(),
            event.inverted(),
            event.source(),
            event.pointingDevice(),
        )
        QApplication.sendEvent(viewport, forwarded)
        event.setAccepted(forwarded.isAccepted())


def setup_items(scene):
    # the parts of a setup that edits change, to tell if it needs saving
    d = scene.to_dict()
    return {key: d[key] for key in ("coils", "electrodes", "planes")}


def preset_text(values):
    num_neighbors, num_neighbors_p, iterations, relres = values
    text = f"{num_neighbors} neighbor integrals"
    if num_neighbors_p is not None:
        text += f", {num_neighbors_p} potential integrals"
    return f"{text}, {iterations} iterations, tolerance {relres:g}"


def same_settings(a, b):
    # tolerances compare by value, the box rounds them
    return a[:3] == b[:3] and np.isclose(a[3], b[3], rtol=1e-9, atol=0)


class MainWindow(QMainWindow):
    def __init__(
        self, tissue_index=None, setup=None, no_3d=False, mode=None, project=None
    ):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.settings = Settings()
        self.theme = "light"

        self.model = None
        self.shells = {}  # what the tissue table shows
        self.applied_shells = {}  # what the loaded model was built from
        self.tissue_undo = []
        self.tissue_redo = []
        self.project = None  # the project of the loaded tissue index
        self.index_file = None  # saved index the model came from
        self.index_dirty = False
        self.temp_dir = Path(tempfile.mkdtemp(prefix="bemfmm-"))

        self.set_model_box(np.full(3, -0.1), np.full(3, 0.1))
        self.drag_plane = None  # plane as it was when its handle was grabbed

        self.setup_path = None
        self.setup_dirty = False
        self.saved_items = setup_items(Scene())  # as last saved or opened

        self.result = None
        self.result_dir = None
        self.mode_results = {}  # result folder last shown in each mode
        self.slices = None
        self.slice_hidden_outlines = set()
        self.slice_hidden_labels = set()

        self.updating = False
        self.edit_session = None
        self.electrode_shape_path = Path.home() / ".bemfmm" / "electrode_shapes.json"
        self.electrode_shapes = builtin_shapes()
        try:
            personal = load_personal_shapes(self.electrode_shape_path)
        except (OSError, ValueError) as error:
            # a broken shapes file costs the custom shapes, not the start
            QMessageBox.warning(
                self,
                "Electrode shapes",
                f"Skipped {self.electrode_shape_path}: {error}",
            )
            personal = {}
        self.electrode_shapes.update(personal)
        self.target_point = None
        self.aim_id = None  # coil the picked target is for
        self.placing_electrode = False
        self.display = {}
        self.tissue_display_dialog = None
        self.mesh_transform_dialog = None
        self.transforming_meshes = False
        self.run_started = datetime.now()
        self.solver_settings = {m: p["Default"] for m, p in SOLVER_PRESETS.items()}
        self.field_drawn = False
        self.incident_generation = 0
        self.incident_job = None
        self.incident_coil_dragging = False
        self.incident_timer = QTimer(self)
        self.incident_timer.setSingleShot(True)
        self.incident_timer.timeout.connect(self.start_incident_field)
        self.result_tissue = "gm"  # tissue results open on, the last one picked
        self.result_tissue_controls = {}
        self.solver_mode = None  # mode the solver boxes currently hold

        if no_3d:
            self.viewport = NullViewport(self.ui.viewPort, NO_3D_MESSAGE)
        else:
            self.viewport = Viewport(self.ui.viewPort)
        self.viewport.on_drag_begin = self.drag_begin
        self.viewport.on_drag = self.drag_move
        self.viewport.on_drag_end = self.drag_end
        self.viewport.on_target = self.target_picked
        self.viewport.on_select = self.item_clicked
        self.viewport.on_plane_drag_begin = self.plane_drag_begin
        self.viewport.on_plane_drag = self.plane_drag
        self.viewport.on_plane_drag_end = self.plane_drag_end
        self.viewport.on_point = self.plane_point_picked

        self.stim = Stimulation(self.viewport)
        self.stim.on_coils_changed = self.request_incident_field
        self.runner = SolveRunner(self)
        self.runner.progress.connect(self.solve_progress)
        self.runner.output.connect(self.solve_output)
        self.runner.finished.connect(self.solve_finished)

        self.mode_label = QLabel()
        self.mode_label.setObjectName("modeBadge")
        self.model_label = QLabel()
        self.ui.statusbar.addPermanentWidget(self.model_label)
        self.ui.statusbar.addPermanentWidget(self.mode_label)

        self.plots = {
            "convergence": PlotPanel(
                self.ui.convergencePlot, "Convergence", self.draw_convergence
            ),
            "slices": PlotPanel(self.ui.slicesPlot, "Slices", self.draw_slices),
            "electrodes": PlotPanel(
                self.ui.electrodesPlot, "Electrode currents", self.draw_currents
            ),
        }

        self.setup_widgets()
        self.connect_signals()
        self.apply_theme()

        if mode is None:
            start = self.settings["start_mode"]
            mode = self.settings["mode"] if start == "last" else start
        self.ui.actionModeTDCS.setChecked(mode == "tdcs")
        self.ui.actionModeTMS.setChecked(mode != "tdcs")
        self.set_mode(mode != "tdcs")

        if setup:
            scene = Scene.load(setup)
            if not tissue_index and scene.tissue_index:
                tissue_index = scene.tissue_index
        if not tissue_index and not setup:
            # the project asked for, else the last one
            project = project or last_project(self.settings)
            tissue_index = project.index_path
        if not self.load_index(tissue_index) and tissue_index:
            self.load_index(None)
        self.settings.add_recent_project(self.project.root)
        if setup and self.model is not None:
            self.open_setup(setup)
        self.update_title()

    # setup
    def setup_widgets(self):
        ui = self.ui
        ui.splitter.setStretchFactor(1, 1)
        ui.splitter.setSizes([440, 1000])
        ui.modelLayout.setStretchFactor(ui.tissueGroup, 3)
        ui.modelLayout.setStretchFactor(ui.displayGroup, 2)

        style = self.style()
        ui.actionOpenSetup.setIcon(style.standardIcon(QStyle.SP_DialogOpenButton))
        ui.actionSaveSetup.setIcon(style.standardIcon(QStyle.SP_DialogSaveButton))
        ui.actionUndo.setIcon(style.standardIcon(QStyle.SP_ArrowBack))
        ui.actionRedo.setIcon(style.standardIcon(QStyle.SP_ArrowForward))
        ui.actionRun.setIcon(style.standardIcon(QStyle.SP_MediaPlay))
        ui.actionRedo.setShortcuts(
            [QKeySequence("Ctrl+Shift+Z"), QKeySequence("Ctrl+Y")]
        )
        for action in (ui.actionModeTMS, ui.actionModeTDCS):
            ui.mainToolBar.widgetForAction(action).setObjectName("modeButton")

        for box in (ui.coilX, ui.coilY, ui.coilZ):
            spin(box, -300.0, 300.0, 2, 0.5)
        for box in (ui.coilRX, ui.coilRY, ui.coilRZ, ui.coilTwist):
            spin(box, -180.0, 180.0, 2, 1.0)
            box.setWrapping(True)
        spin(ui.coilDistance, 0.0, 150.0, 2, 0.5)
        spin(ui.coilDIdt, 0.0, 10000.0, 3, 1.0)

        for box in (ui.electrodeX, ui.electrodeY, ui.electrodeZ):
            spin(box, -300.0, 300.0, 2, 0.5)
        spin(ui.electrodeRadius, 0.5, 50.0, 2, 0.5)
        for box in (ui.electrodeScaleX, ui.electrodeScaleY):
            spin(box, 10.0, 500.0, 0, 10.0)
            box.setSuffix("%")
        spin(ui.electrodeRotation, -180.0, 180.0, 1, 5.0)
        ui.electrodeRotation.setSuffix(" deg")
        ui.electrodeRotation.setWrapping(True)
        spin(ui.electrodeVoltage, -100.0, 100.0, 3, 0.1)
        for shape in self.electrode_shapes.values():
            ui.electrodeShape.addItem(shape["name"], shape)

        for box in (ui.planeNx, ui.planeNy, ui.planeNz):
            spin(box, -100.0, 100.0, 3, 0.1)
        spin(ui.planeOffset, -1000.0, 1000.0, 1, 1.0)

        for box in (ui.rangeLowPercentile, ui.rangeHighPercentile):
            spin(box, 0.0, 100.0, 1, 1.0)
            box.setSuffix("%")
            box.setButtonSymbols(QAbstractSpinBox.NoButtons)
        ui.rangeLowPercentile.setValue(AUTO_COLOR_PERCENTILES[0])
        ui.rangeHighPercentile.setValue(AUTO_COLOR_PERCENTILES[1])
        ui.rangeLowPercentile.setMaximum(ui.rangeHighPercentile.value())
        ui.rangeHighPercentile.setMinimum(ui.rangeLowPercentile.value())

        for box in (ui.sliceMin, ui.sliceMax):
            spin(box, -1e12, 1e12, 4, 1.0)
            box.setButtonSymbols(QAbstractSpinBox.NoButtons)
        spin(ui.sliceLogFactor, 0.0001, 1.0, 4, 0.005)
        ui.sliceLogFactor.setValue(LOG_FACTOR)

        # shown by name, the item data is what add_coil builds
        ui.coilTypeCombo.addItem(DEFAULT_COIL, DEFAULT_COIL)
        for coil_type in COIL_TYPES:
            ui.coilTypeCombo.addItem(COIL_LABELS[coil_type], coil_type)
        for name in list_templates():
            ui.coilTypeCombo.addItem(f"template: {name}", f"template: {name}")
        ui.coilTypeCombo.addItem(OTHER_TEMPLATE, OTHER_TEMPLATE)

        header = ui.tissueTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        ui.electrodeTable.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        ui.electrodeTable.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        ui.outputDir.setText(self.output_dir())
        ui.computeSlices.setChecked(self.settings["slices"])
        ui.logView.setMaximumBlockCount(5000)
        ui.progressBar.setTextVisible(False)
        ui.electrodeResultGroup.setVisible(False)
        ui.viewTabs.setTabVisible(ui.viewTabs.indexOf(ui.electrodesTab), False)

        if not self.viewport.available:
            for widget in (
                ui.aimButton,
                ui.showResultButton,
                ui.addElectrodeButton,
            ):
                widget.setEnabled(False)
                widget.setToolTip("Needs the 3D view")
            for action in (
                ui.actionViewTop,
                ui.actionViewBottom,
                ui.actionViewFront,
                ui.actionViewBack,
                ui.actionViewLeft,
                ui.actionViewRight,
                ui.actionResetView,
                ui.actionNormalOrientation,
                ui.actionTriangleEdges,
                ui.actionSetCameraView,
                ui.actionShowCameraReadout,
                ui.actionSaveImage,
            ):
                action.setEnabled(False)

    def connect_signals(self):
        ui = self.ui

        ui.actionNewSetup.triggered.connect(self.new_setup)
        ui.actionOpenProject.triggered.connect(self.open_project_dialog)
        ui.actionNewProject.triggered.connect(self.new_project)
        ui.actionCopyProject.triggered.connect(self.copy_project_dialog)
        ui.openProjectButton.clicked.connect(self.open_project_dialog)
        ui.newProjectButton.clicked.connect(self.new_project)
        ui.copyProjectButton.clicked.connect(self.copy_project_dialog)
        ui.smoothProjectCheck.toggled.connect(self.set_project_smoothing)
        ui.projectDetailsButton.toggled.connect(self.show_project_details)
        ui.actionDeidentifySkin.triggered.connect(self.open_deidentify_skin)
        ui.openProjectSetupButton.clicked.connect(self.open_project_setup)
        ui.actionOpenSetup.triggered.connect(self.open_setup_dialog)
        ui.actionSaveSetup.triggered.connect(self.save_setup)
        ui.actionSaveSetupAs.triggered.connect(self.save_setup_as)
        ui.actionOpenIndex.triggered.connect(self.open_index_dialog)
        ui.actionSaveIndexAs.triggered.connect(self.save_index_as)
        ui.actionOpenResult.triggered.connect(self.open_result_dialog)
        ui.actionExportFields.triggered.connect(self.export_fields)
        ui.actionSaveImage.triggered.connect(self.save_image)
        ui.actionExportMatlab.triggered.connect(self.export_matlab)
        ui.actionQuit.triggered.connect(self.close)
        ui.actionUndo.triggered.connect(self.undo)
        ui.actionRedo.triggered.connect(self.redo)
        ui.actionSettings.triggered.connect(self.open_settings)
        ui.actionModeTMS.toggled.connect(self.set_mode)
        ui.actionViewTop.triggered.connect(lambda: self.viewport.view("top"))
        ui.actionViewBottom.triggered.connect(lambda: self.viewport.view("bottom"))
        ui.actionViewFront.triggered.connect(lambda: self.viewport.view("front"))
        ui.actionViewBack.triggered.connect(lambda: self.viewport.view("back"))
        ui.actionViewLeft.triggered.connect(lambda: self.viewport.view("left"))
        ui.actionViewRight.triggered.connect(lambda: self.viewport.view("right"))
        ui.actionResetView.triggered.connect(self.viewport.reset_view)
        ui.actionNormalOrientation.toggled.connect(self.viewport.set_normal_orientation)
        ui.actionTriangleEdges.toggled.connect(self.viewport.set_triangle_edges)
        ui.actionSetCameraView.triggered.connect(self.set_camera_view)
        ui.actionShowCameraReadout.toggled.connect(self.viewport.show_camera_readout)
        ui.actionRun.triggered.connect(self.run)
        ui.actionSphere.triggered.connect(self.run_sphere)
        ui.actionDipole.triggered.connect(self.run_dipole)
        ui.actionViewerHelp.triggered.connect(self.viewer_help)
        ui.actionAbout.triggered.connect(self.about)

        # model
        ui.openIndexButton.clicked.connect(self.open_index_dialog)
        ui.addTissueButton.clicked.connect(self.add_tissue)
        ui.removeTissueButton.clicked.connect(self.remove_tissue)
        ui.actionMoveMeshes.triggered.connect(self.open_mesh_transform)
        ui.actionTissueGroups.triggered.connect(self.open_tissue_groups)
        ui.actionEditTissues.triggered.connect(self.open_tissue_editor)
        ui.defaultConductivityButton.clicked.connect(self.default_conductivities)
        ui.saveIndexButton.clicked.connect(self.save_index_as)
        ui.applyIndexButton.clicked.connect(self.apply_index)
        ui.tissueTable.itemChanged.connect(self.tissue_name_edited)

        # stimulation
        ui.coilSurfaceCombo.currentTextChanged.connect(
            lambda name: self.surface_changed("tms", name)
        )
        ui.electrodeSurfaceCombo.currentTextChanged.connect(
            lambda name: self.surface_changed("tdcs", name)
        )
        ui.alignCombo.currentTextChanged.connect(self.align_changed)

        ui.addCoilButton.clicked.connect(self.add_coil)
        ui.deleteCoilButton.clicked.connect(self.delete_coil)
        ui.coilList.currentRowChanged.connect(self.coil_selected)
        ui.coilList.itemChanged.connect(self.coil_renamed)
        ui.coilAlpha.valueChanged.connect(lambda v: self.stim.set_coil_alpha(v / 100.0))
        for box in (ui.coilX, ui.coilY, ui.coilZ):
            box.valueChanged.connect(self.coil_position_edited)
        for box in (ui.coilRX, ui.coilRY, ui.coilRZ):
            box.valueChanged.connect(self.coil_rotation_edited)
        ui.coilTwist.valueChanged.connect(self.coil_twist_edited)
        ui.coilDistance.valueChanged.connect(self.coil_distance_edited)
        ui.coilDIdt.valueChanged.connect(self.coil_dIdt_edited)
        ui.coilDisplayButton.clicked.connect(self.show_tissue_display)
        ui.incidentFieldCheck.toggled.connect(self.request_incident_field)
        ui.incidentColormap.currentTextChanged.connect(
            self.viewport.set_incident_colormap
        )
        ui.incidentFieldCheck.setEnabled(self.viewport.available)
        ui.autoOrientButton.clicked.connect(self.auto_orient)
        ui.flipButton.clicked.connect(self.flip_coil)
        ui.aimButton.toggled.connect(self.aim_toggled)

        ui.addElectrodeButton.clicked.connect(self.add_electrode)
        ui.deleteElectrodeButton.clicked.connect(self.delete_electrode)
        ui.electrodeList.currentRowChanged.connect(self.electrode_selected)
        ui.electrodeList.itemChanged.connect(self.electrode_renamed)
        ui.electrodeAlpha.valueChanged.connect(
            lambda v: self.stim.set_electrode_alpha(v / 100.0)
        )
        for box in (ui.electrodeX, ui.electrodeY, ui.electrodeZ):
            box.valueChanged.connect(self.electrode_position_edited)
        ui.electrodeRadius.valueChanged.connect(self.electrode_radius_edited)
        ui.electrodeScaleX.valueChanged.connect(self.electrode_transform_edited)
        ui.electrodeScaleY.valueChanged.connect(self.electrode_transform_edited)
        ui.electrodeRotation.valueChanged.connect(self.electrode_transform_edited)
        ui.electrodeVoltage.valueChanged.connect(self.electrode_voltage_edited)
        ui.electrodeShape.currentIndexChanged.connect(self.electrode_shape_edited)
        ui.designElectrodeShape.clicked.connect(self.design_electrode_shape)

        ui.planeList.currentRowChanged.connect(self.plane_selected)
        ui.addPlaneButton.clicked.connect(self.add_plane)
        ui.removePlaneButton.clicked.connect(self.remove_plane)
        ui.resetPlanesButton.clicked.connect(self.reset_planes)
        for button, axis in (
            (ui.planeYZButton, 0),
            (ui.planeXZButton, 1),
            (ui.planeXYButton, 2),
        ):
            button.clicked.connect(lambda _, axis=axis: self.plane_to_axis(axis))
        for box in (ui.planeNx, ui.planeNy, ui.planeNz):
            box.valueChanged.connect(self.plane_normal_edited)
        ui.planeOffsetSlider.valueChanged.connect(self.plane_offset_slid)
        ui.planeOffsetSlider.sliderReleased.connect(self.plane_slide_end)
        ui.planeOffset.valueChanged.connect(self.plane_offset_edited)
        ui.pickPlaneButton.toggled.connect(self.pick_plane_toggled)
        ui.planeComputeButton.clicked.connect(self.compute_slices)
        ui.showPlanes.toggled.connect(self.show_planes)

        # Backspace is the delete key on Mac keyboards, text fields keep both
        for key in (QKeySequence.Delete, QKeySequence(Qt.Key_Backspace)):
            QShortcut(key, self).activated.connect(self.delete_selected)

        # a click on empty space in a list clears its selection
        for widget in (ui.coilList, ui.electrodeList):
            widget.viewport().installEventFilter(self)
        QShortcut(QKeySequence(Qt.Key_Escape), self).activated.connect(self.escape)

        ui.sideTabs.currentChanged.connect(self.tab_changed)

        # solve
        ui.browseOutputButton.clicked.connect(self.browse_output)
        ui.presetCombo.activated.connect(self.preset_picked)
        for box in (ui.numNeighbors, ui.numNeighborsP, ui.iterations, ui.relres):
            box.valueChanged.connect(self.solver_edited)
        ui.runButton.clicked.connect(self.run)
        ui.cancelButton.clicked.connect(self.runner.cancel)

        # results
        ui.resultField.currentIndexChanged.connect(self.result_selection_changed)
        ui.resultColormap.currentIndexChanged.connect(self.update_result_view)
        ui.autoRange.toggled.connect(self.auto_range_toggled)
        ui.rangeLowPercentile.valueChanged.connect(self.range_percentile_changed)
        ui.rangeHighPercentile.valueChanged.connect(self.range_percentile_changed)
        ui.showResultButton.toggled.connect(self.show_result_toggled)
        ui.showItemsCheck.toggled.connect(self.show_items)
        ui.exportFieldsButton.clicked.connect(self.export_fields)
        ui.plotWindowsButton.clicked.connect(self.open_plot_windows)
        ui.openFolderButton.clicked.connect(self.open_result_folder)
        ui.computeSlicesButton.clicked.connect(self.compute_slices)
        ui.slicePlane.currentIndexChanged.connect(self.plots["slices"].refresh)
        ui.sliceColormap.currentIndexChanged.connect(self.plots["slices"].refresh)
        ui.sliceOutside.toggled.connect(self.plots["slices"].refresh)
        ui.sliceScale.currentIndexChanged.connect(self.slice_scale_changed)
        ui.sliceShowLabels.toggled.connect(lambda: self.plots["slices"].refresh())
        ui.sliceTissuesButton.clicked.connect(self.choose_slice_tissues)
        ui.sliceLogFactor.valueChanged.connect(self.plots["slices"].refresh)
        ui.sliceAutoRange.toggled.connect(self.slice_auto_range_toggled)
        ui.sliceMin.valueChanged.connect(self.slice_range_changed)
        ui.sliceMax.valueChanged.connect(self.slice_range_changed)

        QGuiApplication.styleHints().colorSchemeChanged.connect(
            self.system_theme_changed
        )

    # model
    def load_index(self, path=None):
        path = Path(path) if path else default_index()
        try:
            shells = read_index(path)
            project = Project.for_index(path)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Tissue index", str(error))
            return False

        # before the model, which takes its skin from the project
        previous = self.project
        self.project = project
        if not self.apply_model(path):
            self.project = previous
            return False
        self.shells = shells
        self.fill_tissue_table()
        # as the table rounds them, so an untouched table compares equal
        self.shells = self.applied_shells = self.read_tissue_table()
        self.tissue_undo.clear()
        self.tissue_redo.clear()
        self.index_file = path
        self.index_dirty = False
        self.update_index_label()
        self.show_project()
        return True

    # project
    def show_project_details(self, visible):
        self.ui.projectGroup.setVisible(visible)
        self.ui.indexGroup.setVisible(visible)
        self.ui.projectDetailsButton.setArrowType(
            Qt.DownArrow if visible else Qt.RightArrow
        )

    def show_project(self):
        project, ui = self.project, self.ui
        text = f"<b>{project.name}</b><br>{project.root}"
        if project.read_only:
            text += (
                "<br>Read only: runs go to the output folder of the Settings. "
                "Copy it to keep setups and runs in the project."
            )
        ui.smoothProjectCheck.blockSignals(True)
        ui.smoothProjectCheck.setChecked(project.smooth_nonmanifold)
        ui.smoothProjectCheck.blockSignals(False)
        ui.smoothProjectCheck.setEnabled(not project.read_only)
        ui.actionDeidentifySkin.setEnabled(self.viewport.available)
        ui.smoothProjectCheck.setToolTip(
            "Copy this read-only project to change smoothing."
            if project.read_only
            else "Apply Taubin smoothing after combining the mesh; shared interfaces remain welded."
        )
        ui.projectName.setText(text)
        ui.compactProjectName.setText(
            project.name + (" (read only)" if project.read_only else "")
        )
        ui.compactProjectName.setToolTip(str(project.root))
        if project.deduplicate_interfaces:
            ui.tissueHint.setText(
                "Shared triangles are merged into one interface. The Outside "
                "column applies only to facets without a matching tissue surface."
            )
        else:
            ui.tissueHint.setText(
                "Each tissue is a closed surface. Outside is the tissue just "
                "beyond that surface, FreeSpace for air."
            )
        if project.smooth_nonmanifold:
            ui.tissueHint.setText(
                ui.tissueHint.text() + " Non-manifold Taubin smoothing is enabled."
            )
        ui.copyProjectButton.setEnabled(project.index_path.is_file())
        self.ui.outputDir.setText(self.output_dir())
        self.fill_project_setups()
        self.update_title()

    def fill_project_setups(self):
        combo = self.ui.projectSetups
        combo.clear()
        for path in self.project.setups():
            combo.addItem(path.stem, str(path))
            if self.setup_path and path.resolve() == self.setup_path.resolve():
                combo.setCurrentIndex(combo.count() - 1)
        if not combo.count():
            combo.addItem("none saved")
        has_setups = bool(self.project.setups())
        combo.setEnabled(has_setups)
        self.ui.openProjectSetupButton.setEnabled(has_setups)

    def open_project_setup(self):
        path = self.ui.projectSetups.currentData()
        if path and self.confirm_discard():
            self.open_setup(path)

    def setup_folder(self):
        # where the setup dialogs start: the project's setups when it has them
        project = self.project
        if project is None or project.read_only:
            return ""
        project.setups_dir.mkdir(parents=True, exist_ok=True)
        return str(project.setups_dir)

    def output_dir(self):
        # a project keeps its runs, unless it is read only
        if self.project is not None and not self.project.read_only:
            return str(self.project.runs_dir)
        return self.settings.output_dir()

    def open_project(self, project):
        if project is None or not self.confirm_discard():
            return False
        if not self.load_index(project.index_path):
            return False
        # a new project starts with an empty setup
        self.stop_modes()
        self.stim.clear()
        self.refresh_lists()
        self.refresh_planes()
        self.show_planes()
        self.setup_saved(None)
        self.settings.add_recent_project(project.root)
        self.statusBar().showMessage(f"Opened {project.name}", 5000)
        return True

    def open_project_dialog(self):
        dialog = ProjectDialog(self.settings, self)
        if dialog.exec() == QDialog.Accepted:
            self.open_project(dialog.project)

    def new_project(self):
        self.open_project(new_project_from_surfaces(self))

    def copy_project_dialog(self):
        folder = empty_folder(self, "Folder for the copy of the project")
        if folder is None:
            return
        try:
            with busy():
                copy = copy_project(self.project, folder)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Copy project", str(error))
            return
        self.open_project(copy)

    def open_deidentify_skin(self):
        if self.project is None or self.model is None:
            return
        if self.project.transforms:
            QMessageBox.information(
                self,
                "Skin editor",
                "The skin editor shows the original mesh coordinates, without the "
                "project's transforms or model smoothing. Its output is a separate mesh.",
            )
        from .deidentify_skin import DeidentifyDialog

        try:
            with busy():
                dialog = DeidentifyDialog(
                    self.model.index_path, self.project.skin, parent=self
                )
        except (OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(self, "Could not open skin editor", str(error))
            return
        dialog.exec()

    def set_project_smoothing(self, enabled):
        if self.project is None or self.model is None:
            return
        if self.runner.running or self.index_dirty:
            QMessageBox.information(
                self,
                "Model smoothing",
                "Finish the running solve and apply or undo tissue edits before changing smoothing.",
            )
            self.show_project()
            return
        candidate = replace(self.project, smooth_nonmanifold=enabled)
        index_path = self.model.index_path
        self.ui.smoothProjectCheck.setEnabled(False)
        try:
            with busy():
                model = candidate.model(index_path=index_path)
                candidate.save()
        except (OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(self, "Could not change smoothing", str(error))
            self.show_project()
            return
        self.project = candidate
        self.apply_model(index_path, model=model)
        self.show_project()

    def apply_model(self, index_path, model=None):
        start = datetime.now()
        heights = self.coil_heights() if self.model is not None else {}
        try:
            with busy():
                self.statusBar().showMessage(f"Loading {index_path}")
                QApplication.processEvents()
                if model is None:
                    project = self.project or Project.for_index(index_path)
                    model = project.model(index_path=index_path, verbose=False)
        except (OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(self, "Could not load the model", str(error))
            self.statusBar().clearMessage()
            return False

        if self.mesh_transform_dialog is not None and not self.transforming_meshes:
            self.mesh_transform_dialog.close()
            self.mesh_transform_dialog = None
        self.model = model
        names = model.names
        ui = self.ui
        P = np.vstack([model.surface(name)[0] for name in names])
        self.set_model_box(P.min(axis=0), P.max(axis=0))

        skin = self.project.skin if self.project else self.settings["skin"]
        if skin not in names:
            skin = self.settings["skin"]
        if skin not in names:
            outer = [n for n, o in zip(names, model.outside) if o == "FreeSpace"]
            skin = (outer or names)[0]
        target = ui.targetCombo.currentText()
        if target not in names:
            target = next(
                (t for t in ("wm", "gm", "Cerebrum_grey_matter") if t in names),
                names[-1],
            )

        # combos keep their tissue when the new model has it
        values = {}
        for combo in (ui.coilSurfaceCombo, ui.electrodeSurfaceCombo, ui.alignCombo):
            value = combo.currentText()
            values[combo] = value if value in names else skin
        values[ui.targetCombo] = target

        with busy():
            self.viewport.set_surfaces(
                {name: model.surface(name) for name in names},
                visible=[values[self.placement_combo()]],
                colors=model.tissue_colors,
            )

        self.updating = True
        for combo, value in values.items():
            combo.clear()
            combo.addItems(names)
            combo.setCurrentText(value)
        self.updating = False

        self.fill_display(self.surface)
        self.apply_surfaces()
        self.stim.redraw()
        self.snap_electrodes()
        self.refresh_lists()
        self.refresh_planes()
        self.show_planes()
        self.check_coils(heights)

        seconds = (datetime.now() - start).total_seconds()
        summary = f"{len(names)} tissues, {model.num_facets:,} facets"
        self.ui.modelSummary.setText(summary)
        self.model_label.setText(f"{self.project.name}: {summary}")
        self.statusBar().showMessage(f"Model loaded in {seconds:.1f} s", 5000)
        self.update_solve_summary()
        return True

    def coil_heights(self):
        # signed distance of every coil center above its placement surface
        if not self.stim.coils:
            return {}
        surface = Surface(
            *self.placement_surface(self.ui.coilSurfaceCombo.currentText())
        )
        heights = {}
        for id, coil in self.stim.coils.items():
            _, center, normal = surface.nearest(coil.com)
            heights[id] = float(np.dot(coil.com - center, normal))
        return heights

    def snap_electrodes(self):
        # electrode centers from another model are put back on the surface
        if not self.stim.electrodes:
            return
        name = self.ui.electrodeSurfaceCombo.currentText()
        self.stim.set_surface(*self.placement_surface(name))
        moved = [
            id
            for id, electrode in self.stim.electrodes.items()
            if not np.allclose(self.stim.nearest(electrode.center)[1], electrode.center)
        ]
        if moved:
            self.discrete_edit()
            for id in moved:
                self.stim.move_electrode(id, self.stim.electrodes[id].center)
        self.apply_surfaces()

    def check_coils(self, before):
        after = self.coil_heights()
        moved = [
            f"{self.stim.coils[id].name}: {1000 * before[id]:.0f} mm, "
            f"now {1000 * after[id]:.0f} mm"
            for id in before
            if id in after and abs(after[id] - before[id]) > COIL_MOVED
        ]
        if moved:
            QMessageBox.information(
                self,
                "Coils",
                "The height of these coils above "
                f"{self.ui.coilSurfaceCombo.currentText()} changed with the new "
                "model:\n\n" + "\n".join(moved) + "\n\nSet their Distance or "
                "press Auto orient to seat them on the new surface.",
            )

    def update_index_label(self):
        if self.index_dirty:
            text = "edited, press Apply to reload the model"
        elif self.index_file is None:
            text = "edited and applied, not saved"
        else:
            text = str(self.index_file)
        self.ui.indexPath.setText(text)
        self.ui.applyIndexButton.setEnabled(self.index_dirty)
        self.ui.displayPendingLabel.setVisible(self.index_dirty)
        if self.tissue_display_dialog is not None:
            self.tissue_display_dialog.set_pending(self.index_dirty)

    def fill_tissue_table(self):
        table = self.ui.tissueTable
        self.updating = True
        table.setRowCount(0)
        names = list(self.shells)
        for row, (name, (cond, outside, path)) in enumerate(self.shells.items()):
            table.insertRow(row)

            item = QTableWidgetItem(name)
            item.setData(Qt.UserRole, name)
            table.setItem(row, 0, item)

            box = ConductivitySpinBox()
            spin(box, 0.0, 1000.0, 8, 0.00001)
            box.setValue(cond)
            box.setFrame(False)
            box.valueChanged.connect(self.tissue_edited)
            table.setCellWidget(row, 1, box)

            combo = QComboBox()
            combo.addItems(["FreeSpace"] + [n for n in names if n != name])
            combo.setCurrentText(outside)
            combo.setFrame(False)
            combo.currentTextChanged.connect(self.tissue_edited)
            table.setCellWidget(row, 2, combo)

            item = QTableWidgetItem(Path(path).name)
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(str(path))
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            table.setItem(row, 3, item)
        self.updating = False

    def read_tissue_table(self):
        table = self.ui.tissueTable
        shells = {}
        for row in range(table.rowCount()):
            name = table.item(row, 0).text().strip()
            cond = table.cellWidget(row, 1).value()
            outside = table.cellWidget(row, 2).currentText()
            path = Path(table.item(row, 3).data(Qt.UserRole))
            shells[name] = (cond, outside, path)
        return shells

    def tissue_edited(self):
        # conductivity or outside changed in place
        if self.updating:
            return
        self.commit_tissues(self.read_tissue_table())

    def commit_tissues(self, shells, refill=False):
        # one undo step per edit of the tissue table
        self.tissue_undo.append(self.shells)
        self.tissue_redo.clear()
        self.set_tissues(shells, refill)

    def set_tissues(self, shells, refill=True):
        self.shells = shells
        if refill:
            self.fill_tissue_table()
        self.index_dirty = shells != self.applied_shells
        self.update_index_label()

    def undo_tissues(self, stack, other):
        if not stack:
            return
        other.append(self.shells)
        self.set_tissues(stack.pop())

    def tissue_name_edited(self, item):
        if self.updating or item.column() != 0:
            return
        old, new = item.data(Qt.UserRole), item.text().strip()
        if old == new:
            return
        shells = {}
        for name, (cond, outside, path) in self.read_tissue_table().items():
            shells[name] = (cond, new if outside == old else outside, path)
        self.commit_tissues(shells, refill=True)

    def add_tissue(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Add tissue surfaces", "", MESH_FILTER
        )
        if not paths:
            return
        shells = self.read_tissue_table()
        for path in paths:
            name = Path(path).stem
            while name in shells:
                name += "_2"
            outside = list(shells)[-1] if shells else "FreeSpace"
            shells[name] = (conductivity(name), outside, Path(path))
        self.commit_tissues(shells, refill=True)

    def default_conductivities(self):
        # one undo step, tissues not in the list keep their value
        shells, unknown = {}, []
        for name, (cond, outside, path) in self.read_tissue_table().items():
            entry = find_conductivity(name)
            default = entry.value if entry else None
            if default is None:
                unknown.append(name)
                default = cond
            shells[name] = (default, outside, path)
        if shells != self.shells:
            self.commit_tissues(shells, refill=True)
        message = "Conductivities set from the default list"
        if unknown:
            message += f", not in it: {', '.join(unknown)}"
        self.statusBar().showMessage(message, 8000)

    def remove_tissue(self):
        row = self.ui.tissueTable.currentRow()
        if row < 0:
            return
        shells = self.read_tissue_table()
        removed = list(shells)[row]
        _, removed_outside, _ = shells.pop(removed)
        # whatever was inside the removed tissue now sits in its outside
        shells = {
            name: (cond, removed_outside if outside == removed else outside, path)
            for name, (cond, outside, path) in shells.items()
        }
        self.commit_tissues(shells, refill=True)

    def open_tissue_editor(self):
        ui = self.ui
        ui.sideTabs.setCurrentWidget(ui.modelTab)
        group = ui.tissueGroup
        position = ui.modelLayout.indexOf(group)
        stretch = ui.modelLayout.stretch(position)
        dialog = QDialog(self)
        dialog.setWindowTitle("Tissues")
        dialog.resize(850, 600)
        layout = QVBoxLayout(dialog)
        layout.addWidget(group)
        buttons = QDialogButtonBox(QDialogButtonBox.Close, parent=dialog)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        QShortcut(QKeySequence.Undo, dialog).activated.connect(self.undo)
        for key in ("Ctrl+Shift+Z", "Ctrl+Y"):
            QShortcut(QKeySequence(key), dialog).activated.connect(self.redo)
        try:
            dialog.exec()
        finally:
            ui.modelLayout.insertWidget(position, group, stretch)
            group.show()
            dialog.deleteLater()

    def open_mesh_transform(self):
        if self.project is None or self.model is None:
            return
        if self.project.read_only:
            QMessageBox.information(
                self, "Move meshes", "Copy this read-only project before moving meshes."
            )
            return
        if (
            self.runner.running
            or self.index_dirty
            or self.index_file is None
            or self.index_file.resolve() != self.project.index_path.resolve()
        ):
            QMessageBox.information(
                self,
                "Move meshes",
                "Finish the solve and open a saved project index without unapplied tissue edits before moving meshes.",
            )
            return
        from .mesh_transform import MeshTransformDialog

        self.ui.sideTabs.setCurrentWidget(self.ui.modelTab)
        if self.mesh_transform_dialog is None:
            self.mesh_transform_dialog = MeshTransformDialog(self)
        self.mesh_transform_dialog.show()
        self.mesh_transform_dialog.raise_()
        self.mesh_transform_dialog.activateWindow()

    def open_tissue_groups(self):
        if self.project is None or self.model is None:
            return
        from .tissue_groups import TissueGroupsDialog

        if self.mesh_transform_dialog is not None:
            self.mesh_transform_dialog.close()
            self.mesh_transform_dialog = None
        TissueGroupsDialog(self).exec()

    def move_meshes(self, names, delta):
        from .mesh_transform import connected_unselected
        from bemfmm.model import validate_transforms

        if (
            self.runner.running
            or self.index_dirty
            or self.index_file is None
            or self.index_file.resolve() != self.project.index_path.resolve()
            or self.project.read_only
        ):
            QMessageBox.warning(
                self, "Move meshes", "The project is not ready to be changed."
            )
            return False
        try:
            validate_transforms({"increment": delta}, ["increment"])
            if not names or not set(names).issubset(self.model.names):
                raise ValueError("Select valid tissues to move.")
            blocked = connected_unselected(self.model, names)
            if blocked:
                raise ValueError("Select all tissues connected by welded vertices.")
            if np.allclose(delta, np.eye(4), atol=1e-12, rtol=0):
                return True
            transforms = dict(self.project.transforms)
            for name in names:
                previous = np.asarray(transforms.get(name, np.eye(4)))
                combined = delta @ previous
                if np.allclose(combined, np.eye(4), atol=1e-12, rtol=0):
                    transforms.pop(name, None)
                else:
                    transforms[name] = combined.tolist()
            candidate = replace(self.project, transforms=transforms)
            with busy():
                model = candidate.model(index_path=self.model.index_path)
                candidate.save()
        except (OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(self, "Could not move meshes", str(error))
            return False
        display = {
            name: (checkbox.isChecked(), slider.value())
            for name, (checkbox, slider) in self.display.items()
        }
        self.project = candidate
        self.viewport.clear_mesh_transform()
        self.transforming_meshes = True
        try:
            self.apply_model(model.index_path, model=model)
            for name, (visible, opacity) in display.items():
                if name in self.display:
                    checkbox, slider = self.display[name]
                    checkbox.setChecked(visible)
                    slider.setValue(opacity)
        finally:
            self.transforming_meshes = False
        self.show_project()
        return True

    def apply_index(self):
        shells = self.read_tissue_table()
        problems = check_shells(shells)
        if problems:
            QMessageBox.warning(self, "Tissue index", "\n".join(problems))
            return
        path = self.temp_dir / "tissue_index.yaml"
        write_index(path, shells)
        if self.apply_model(path):
            self.shells = self.applied_shells = shells
            self.index_file = None
            self.index_dirty = False
            self.update_index_label()

    def save_index_as(self):
        shells = self.read_tissue_table()
        problems = check_shells(shells)
        if problems:
            QMessageBox.warning(self, "Tissue index", "\n".join(problems))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save tissue index", "tissue_index.yaml", INDEX_FILTER
        )
        if not path:
            return
        try:
            write_index(path, shells)
        except OSError as error:
            QMessageBox.warning(self, "Could not save the tissue index", str(error))
            return
        if not self.index_dirty:
            self.index_file = Path(path)
        self.update_index_label()
        self.statusBar().showMessage(f"Saved {path}", 5000)

    def open_index_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open tissue index", "", INDEX_FILTER
        )
        if path:
            self.load_index(path)

    def fill_display(self, surface):
        layout = self.ui.displayLayout
        while layout.count():
            widget = layout.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self.display = {}
        for row, name in enumerate(self.model.names):
            checkbox = QCheckBox(name)
            checkbox.setChecked(name == surface)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(100)
            checkbox.toggled.connect(self.apply_display)
            slider.valueChanged.connect(self.apply_surface_styles)
            layout.addWidget(checkbox, row, 0)
            layout.addWidget(slider, row, 1)
            self.display[name] = (checkbox, slider)
        layout.setColumnStretch(1, 1)
        layout.setRowStretch(len(self.model.names), 1)
        self.ui.coilDisplayButton.setEnabled(bool(self.display))
        if self.tissue_display_dialog is not None:
            self.tissue_display_dialog.set_tissues(self.display)
            self.tissue_display_dialog.set_groups(self.project.tissue_groups)
            self.tissue_display_dialog.set_pending(self.index_dirty)

    def show_tissue_display(self):
        if self.tissue_display_dialog is None:
            self.tissue_display_dialog = TissueDisplayDialog(self)
            self.tissue_display_dialog.set_tissues(self.display)
        self.tissue_display_dialog.set_groups(self.project.tissue_groups)
        self.tissue_display_dialog.set_pending(self.index_dirty)
        self.tissue_display_dialog.show()
        self.tissue_display_dialog.raise_()
        self.tissue_display_dialog.activateWindow()

    def apply_surface_styles(self):
        for name, (checkbox, slider) in self.display.items():
            self.viewport.set_surface_style(
                name, checkbox.isChecked(), slider.value() / 100.0
            )

    def apply_display(self):
        self.apply_surface_styles()
        self.request_incident_field()

    def incident_field_active(self):
        return (
            self.viewport.available
            and self.ui.incidentFieldCheck.isChecked()
            and self.tms
            and self.model is not None
            and bool(self.stim.coils)
            and any(checkbox.isChecked() for checkbox, _ in self.display.values())
            and not (self.result is not None and self.field_shown())
        )

    def incident_drag_deferred(self):
        return (
            self.incident_coil_dragging
            and self.viewport.drag_key is not None
            and not self.settings["incident_live_drag"]
        )

    def request_incident_field(self, *_):
        self.incident_generation += 1
        if not self.incident_field_active():
            self.incident_timer.stop()
            if self.viewport.clear_incident_field():
                self.viewport.render()
            if self.statusBar().currentMessage() in (
                "Updating incident E-field preview...",
                "Incident E-field updates after coil release",
            ):
                self.statusBar().clearMessage()
            return
        if self.incident_drag_deferred():
            self.incident_timer.stop()
            self.statusBar().showMessage("Incident E-field updates after coil release")
            return
        self.statusBar().showMessage("Updating incident E-field preview...")
        if self.incident_job is None and not self.incident_timer.isActive():
            self.incident_timer.start(50)

    def start_incident_field(self):
        if (
            self.incident_job is not None
            or not self.incident_field_active()
            or self.incident_drag_deferred()
        ):
            return
        names = [
            name for name, (checkbox, _) in self.display.items() if checkbox.isChecked()
        ]
        coils = list(self.stim.coils.values())
        input_path = self.temp_dir / "incident-input.npz"
        output_path = self.temp_dir / "incident-output.npz"
        try:
            save_incident_request(
                input_path, [self.model.surface(name) for name in names], coils
            )
        except (OSError, ValueError) as error:
            self.ui.incidentFieldCheck.setChecked(False)
            QMessageBox.warning(self, "Incident E-field preview failed", str(error))
            return
        process = QProcess(self)
        process.setProcessChannelMode(QProcess.MergedChannels)
        job = SimpleNamespace(
            generation=self.incident_generation,
            model=self.model,
            coil_ids=tuple(id(coil) for coil in coils),
            names=names,
            output_path=output_path,
            process=process,
        )
        self.incident_job = job
        process.finished.connect(self.incident_process_finished)
        process.errorOccurred.connect(self.incident_process_error)
        process.start(
            sys.executable,
            ["-m", "bemfmm.gui.field_display", str(input_path), str(output_path)],
        )

    def incident_process_error(self, error):
        if error == QProcess.FailedToStart:
            job = self.incident_job
            message = job.process.errorString()
            job.process.deleteLater()
            self.incident_field_finished(job.generation, job.model, None, message)

    def incident_process_finished(self, code, status):
        job = self.incident_job
        output = bytes(job.process.readAllStandardOutput()).decode(errors="replace")
        job.process.deleteLater()
        values, error = None, None
        if status != QProcess.NormalExit or code != 0:
            error = output.strip() or f"Preview process exited with code {code}."
        else:
            try:
                with np.load(job.output_path) as data:
                    values = {
                        name: data[f"field{i}"] for i, name in enumerate(job.names)
                    }
            except (OSError, ValueError, KeyError) as exc:
                error = str(exc)
        self.incident_field_finished(job.generation, job.model, values, error)

    def incident_field_finished(self, generation, model, values, error):
        coil_ids = self.incident_job.coil_ids
        self.incident_job = None
        current = generation == self.incident_generation
        if error is not None and current and self.incident_field_active():
            self.ui.incidentFieldCheck.setChecked(False)
            QMessageBox.warning(self, "Incident E-field preview failed", str(error))
            self.statusBar().clearMessage()
            return
        visible = {
            name for name, (checkbox, _) in self.display.items() if checkbox.isChecked()
        }
        if (
            error is None
            and self.incident_field_active()
            and not self.incident_drag_deferred()
            and (current or self.settings["incident_live_drag"])
            and model is self.model
            and coil_ids == tuple(id(coil) for coil in self.stim.coils.values())
            and set(values) == visible
        ):
            self.viewport.show_incident_field(values)
            if current:
                self.statusBar().showMessage("Incident E-field preview (V/m)", 5000)
        if (
            not current
            and self.incident_field_active()
            and not self.incident_drag_deferred()
        ):
            self.incident_timer.start(0)

    # stimulation
    def set_mode(self, tms):
        # the gui is for one kind of study at a time, TMS or TES
        ui = self.ui
        mode = "tms" if tms else "tdcs"
        label = MODE_NAMES[mode]
        self.stop_modes()

        ui.stimStack.setCurrentWidget(ui.coilPage if tms else ui.electrodePage)
        ui.sideTabs.setTabText(
            ui.sideTabs.indexOf(ui.stimulationTab), "Coils" if tms else "Electrodes"
        )
        ui.numNeighborsP.setVisible(not tms)
        ui.numNeighborsPLabel.setVisible(not tms)
        # each mode keeps its own solver settings and presets
        if self.solver_mode is not None:
            self.solver_settings[self.solver_mode] = self.solver_values()
        self.solver_mode = mode
        self.updating = True
        ui.presetCombo.clear()
        for name, values in SOLVER_PRESETS[mode].items():
            ui.presetCombo.addItem(name)
            ui.presetCombo.setItemData(
                ui.presetCombo.count() - 1, preset_text(values), Qt.ToolTipRole
            )
        ui.presetCombo.addItem(CUSTOM_PRESET)
        self.updating = False
        self.set_solver_values(self.solver_settings[mode])
        ui.runButton.setText(f"Run {label}")
        ui.actionRun.setText(f"Run {label}")
        ui.actionRun.setIconText(f"Run {label}")
        self.mode_label.setText(f"{label} mode")

        ui.showItemsCheck.setText("Show coils" if tms else "Show electrodes")
        self.show_items()
        self.settings["mode"] = mode
        self.apply_surfaces()
        self.update_solve_summary()
        self.update_title()
        self.show_mode_result(mode)
        self.request_incident_field()

    def show_mode_result(self, mode):
        # each mode shows its own last result, or none
        path = self.mode_results.get(mode)
        if path == self.result_dir:
            return
        if path is not None and path.is_dir():
            self.load_result(path)
        else:
            self.clear_result()

    def solver_values(self):
        ui = self.ui
        return (
            ui.numNeighbors.value(),
            None if self.solver_mode == "tms" else ui.numNeighborsP.value(),
            ui.iterations.value(),
            ui.relres.value(),
        )

    def set_solver_values(self, values):
        ui = self.ui
        num_neighbors, num_neighbors_p, iterations, relres = values
        self.updating = True
        ui.numNeighbors.setValue(num_neighbors)
        if num_neighbors_p is not None:
            ui.numNeighborsP.setValue(num_neighbors_p)
        ui.iterations.setValue(iterations)
        ui.relres.setValue(relres)
        self.updating = False
        self.solver_edited()

    def preset_picked(self, index):
        name = self.ui.presetCombo.itemText(index)
        presets = SOLVER_PRESETS[self.solver_mode]
        if not self.updating and name in presets:
            self.set_solver_values(presets[name])

    def solver_edited(self, *_):
        # the preset the boxes hold, Custom when they match none
        if self.updating:
            return
        values = self.solver_values()
        name = next(
            (
                name
                for name, preset in SOLVER_PRESETS[self.solver_mode].items()
                if same_settings(values, preset)
            ),
            CUSTOM_PRESET,
        )
        self.updating = True
        self.ui.presetCombo.setCurrentText(name)
        self.updating = False

    @property
    def mode(self):
        return "tms" if self.ui.actionModeTMS.isChecked() else "tdcs"

    @property
    def tms(self):
        return self.mode == "tms"

    def placement_combo(self, mode=None):
        if (mode or self.mode) == "tms":
            return self.ui.coilSurfaceCombo
        return self.ui.electrodeSurfaceCombo

    @property
    def surface(self):
        # what coils or electrodes of the current mode sit on
        return self.placement_combo().currentText()

    def placement_surface(self, name):
        skin = self.project.skin if self.project else self.settings["skin"]
        if (
            name == skin
            and self.model.outside[self.model.tissue_id(name)] == "FreeSpace"
        ):
            return self.model.surface_air(name)
        return self.model.surface(name)

    def apply_surfaces(self):
        if self.model is None or self.surface not in self.model.names:
            return
        name = self.surface
        self.stim.set_surface(*self.placement_surface(name))
        self.viewport.set_pick_surface(name)
        if name in self.display:
            self.display[name][0].setChecked(True)
        self.align_changed()

    def surface_changed(self, mode, name):
        if self.updating or self.model is None or name not in self.model.names:
            return
        if mode != self.mode:
            return
        self.apply_surfaces()
        if mode == "tdcs" and self.stim.electrodes:
            # electrodes stay imprinted on their surface
            self.discrete_edit()
            for id, electrode in self.stim.electrodes.items():
                self.stim.move_electrode(id, electrode.center)
            self.refresh_electrode_editor()
        self.update_solve_summary()

    def align_changed(self, *args):
        if self.updating or self.model is None:
            return
        align = self.ui.alignCombo.currentText()
        if (
            align in self.model.names
            and align != self.ui.coilSurfaceCombo.currentText()
        ):
            self.stim.set_align(*self.placement_surface(align))
        else:
            self.stim.set_align()

    def begin_edit(self, key):
        # continuous edits of one item share a single undo step
        if self.edit_session != key:
            self.stim.snapshot()
            self.edit_session = key
        self.mark_dirty()

    def discrete_edit(self):
        self.stim.snapshot()
        self.edit_session = None
        self.mark_dirty()

    def undo(self):
        # on the Model tab undo is for the tissue table, elsewhere for the setup
        if self.ui.sideTabs.currentWidget() is self.ui.modelTab:
            return self.undo_tissues(self.tissue_undo, self.tissue_redo)
        self.stop_modes()
        if self.stim.undo():
            self.after_restore()

    def redo(self):
        if self.ui.sideTabs.currentWidget() is self.ui.modelTab:
            return self.undo_tissues(self.tissue_redo, self.tissue_undo)
        self.stop_modes()
        if self.stim.redo():
            self.after_restore()

    def after_restore(self):
        self.edit_session = None
        self.refresh_lists()
        self.refresh_planes()
        self.show_planes()
        # undone back to the saved setup is not an unsaved change
        self.setup_dirty = self.setup_changed()
        self.update_title()

    def refresh_lists(self):
        self.updating = True
        for widget, items in (
            (self.ui.coilList, self.stim.coils),
            (self.ui.electrodeList, self.stim.electrodes),
        ):
            widget.clear()
            for id, item in items.items():
                entry = QListWidgetItem(item.name)
                entry.setData(Qt.UserRole, id)
                entry.setFlags(entry.flags() | Qt.ItemIsEditable)
                widget.addItem(entry)
        self.updating = False
        self.coil_selected()
        self.electrode_selected()
        self.update_solve_summary()

    def current_id(self, widget):
        item = widget.currentItem()
        return None if item is None else item.data(Qt.UserRole)

    def stim_list(self):
        return self.ui.coilList if self.tms else self.ui.electrodeList

    def item_clicked(self, key):
        # a click in the 3D view, key is None for anything but a coil or electrode
        widget = self.stim_list()
        if key is None:
            widget.setCurrentRow(-1)
            return
        kind, id = key.split(":", 1)
        if (kind == "coil") != self.tms:
            return
        for row in range(widget.count()):
            if widget.item(row).data(Qt.UserRole) == id:
                widget.setCurrentRow(row)

    def delete_selected(self):
        # the selected plane on the Planes tab, else the selected coil or
        # electrode on its tab or after a click in the 3D view
        if self.ui.sideTabs.currentWidget() is self.ui.planesTab:
            return self.remove_plane()
        focus = QApplication.focusWidget()
        in_view = focus is not None and self.ui.viewPort.isAncestorOf(focus)
        if in_view or self.ui.sideTabs.currentWidget() is self.ui.stimulationTab:
            if self.tms:
                self.delete_coil()
            else:
                self.delete_electrode()

    def escape(self):
        # leaves target or point picking first, then clears the selection
        if (
            self.ui.aimButton.isChecked()
            or self.ui.pickPlaneButton.isChecked()
            or self.placing_electrode
        ):
            self.stop_modes()
        else:
            self.stim_list().setCurrentRow(-1)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.MouseButtonPress:
            for widget in (self.ui.coilList, self.ui.electrodeList):
                if watched is widget.viewport() and widget.itemAt(event.pos()) is None:
                    widget.setCurrentRow(-1)
        return super().eventFilter(watched, event)

    def stop_modes(self):
        # Cancel any in-progress target or surface-pick interaction.
        self.target_point = None
        if self.placing_electrode:
            self.placing_electrode = False
            self.viewport.stop_point_pick()
            self.statusBar().clearMessage()
        if self.ui.aimButton.isChecked():
            self.ui.aimButton.setChecked(False)
        self.ui.pickPlaneButton.setChecked(False)

    # coils
    def add_coil(self):
        if self.model is None:
            return
        name = self.ui.coilTypeCombo.currentData()
        try:
            if name == DEFAULT_COIL:
                coil = default_coil()
            elif name == OTHER_TEMPLATE:
                path, _ = QFileDialog.getOpenFileName(
                    self, "Coil template (strcoil)", "", TEMPLATE_FILTER
                )
                if not path:
                    return
                coil = load_template(path)
            elif name.startswith("template: "):
                coil = load_template(name[len("template: ") :])
            else:
                dialog = CoilParamsDialog(name, self)
                if dialog.exec() != QDialog.Accepted:
                    return
                with busy():
                    coil = make_coil(name, dialog.values())
        except (OSError, KeyError, ValueError) as error:
            QMessageBox.warning(self, "Could not create the coil", str(error))
            return

        self.stop_modes()
        coil.name = f"{coil.name} {len(self.stim.coils) + 1}"
        if coil.type == "default":
            # keeps the pose `bemfmm tms` uses
            self.stim.snapshot()
            self.stim.insert_coil(coil)
        else:
            self.stim.add_coil(coil)
        self.edit_session = None
        self.mark_dirty()
        self.refresh_lists()
        self.ui.coilList.setCurrentRow(self.ui.coilList.count() - 1)

    def delete_coil(self):
        id = self.current_id(self.ui.coilList)
        if id is None:
            return
        self.stop_modes()
        self.stim.delete_coil(id)
        self.edit_session = None
        self.mark_dirty()
        self.refresh_lists()

    def coil_renamed(self, item):
        if self.updating:
            return
        self.discrete_edit()
        self.stim.coils[item.data(Qt.UserRole)].name = item.text()

    def coil_selected(self):
        if self.updating:
            return
        self.stop_modes()
        self.edit_session = None
        id = self.current_id(self.ui.coilList)
        self.ui.coilEditor.setEnabled(id is not None)
        if id is None:
            if self.stim.selected and self.stim.selected.startswith("coil:"):
                self.stim.select(None)
            return
        self.stim.select(f"coil:{id}")
        self.refresh_coil_editor()

    def refresh_coil_editor(self, twist=True):
        id = self.current_id(self.ui.coilList)
        if id is None:
            return
        coil = self.stim.coils[id]
        ui = self.ui
        self.updating = True
        ui.coilX.setValue(coil.com[0] * 1000)
        ui.coilY.setValue(coil.com[1] * 1000)
        ui.coilZ.setValue(coil.com[2] * 1000)
        rx, ry, rz = quat_to_xyz(coil.rot)
        ui.coilRX.setValue(rx)
        ui.coilRY.setValue(ry)
        ui.coilRZ.setValue(rz)
        if twist:
            ui.coilTwist.setValue(axis_twist(coil.rot)[1])
        ui.coilDistance.setValue(coil.distance * 1000)
        ui.coilDIdt.setValue(coil.dIdt * 1e-6)
        self.updating = False

    def coil_position_edited(self):
        id = self.current_id(self.ui.coilList)
        if self.updating or id is None:
            return
        self.begin_edit(f"coil:{id}")
        ui = self.ui
        xyz = np.array([ui.coilX.value(), ui.coilY.value(), ui.coilZ.value()])
        self.stim.move_coil(id, xyz / 1000)
        self.refresh_coil_editor()

    def coil_rotation_edited(self):
        id = self.current_id(self.ui.coilList)
        if self.updating or id is None:
            return
        self.begin_edit(f"coil:{id}")
        ui = self.ui
        self.stim.rotate_coil(
            id, np.array([ui.coilRX.value(), ui.coilRY.value(), ui.coilRZ.value()])
        )
        self.refresh_coil_editor()

    def coil_twist_edited(self):
        id = self.current_id(self.ui.coilList)
        if self.updating or id is None:
            return
        self.begin_edit(f"coil:{id}")
        self.stim.twist_coil(id, self.ui.coilTwist.value())
        self.refresh_coil_editor(twist=False)

    def coil_distance_edited(self):
        id = self.current_id(self.ui.coilList)
        if self.updating or id is None:
            return
        self.begin_edit(f"coil:{id}")
        self.stim.set_distance(id, self.ui.coilDistance.value() / 1000)
        self.refresh_coil_editor()

    def coil_dIdt_edited(self):
        id = self.current_id(self.ui.coilList)
        if self.updating or id is None:
            return
        self.begin_edit(f"coil:{id}")
        # shown in A/us, stored in A/s
        self.stim.coils[id].dIdt = self.ui.coilDIdt.value() * 1e6
        self.request_incident_field()

    def auto_orient(self):
        id = self.current_id(self.ui.coilList)
        if id is None:
            return
        self.discrete_edit()
        self.stim.auto_orient(id)
        self.refresh_coil_editor()

    def flip_coil(self):
        id = self.current_id(self.ui.coilList)
        if id is None:
            return
        self.discrete_edit()
        self.stim.flip_coil(id)
        self.refresh_coil_editor()

    def aim_toggled(self, checked):
        ui = self.ui
        if checked:
            self.target_point = None
            self.aim_id = self.current_id(ui.coilList)
            self.viewport.start_target_pick(ui.targetCombo.currentText())
            ui.aimButton.setText("Place coil")
            self.statusBar().showMessage(
                f"Click a point on {ui.targetCombo.currentText()} for "
                f"{self.aim_coil_name()}, then press Place coil to set it along "
                f"the {ui.alignCombo.currentText()} normal"
            )
            return

        ui.aimButton.setText("Pick target")
        self.viewport.stop_target_pick()
        self.apply_display()
        self.statusBar().clearMessage()
        id, point = self.aim_id, self.target_point
        self.aim_id = self.target_point = None
        if point is None or id not in self.stim.coils:
            return
        self.discrete_edit()
        self.stim.aim_coil(id, point, ui.coilDistance.value() / 1000)
        self.refresh_coil_editor()

    def aim_coil_name(self):
        coil = self.stim.coils.get(self.aim_id)
        return coil.name if coil else "the coil"

    def target_picked(self, point):
        self.target_point = point
        self.statusBar().showMessage(
            "Target {:.1f}, {:.1f}, {:.1f} mm, press Place coil to move {}".format(
                *point * 1000, self.aim_coil_name()
            )
        )

    # electrodes
    def add_electrode(self):
        if self.model is None or not self.viewport.available:
            return
        self.stop_modes()
        self.edit_session = None
        surface = self.ui.electrodeSurfaceCombo.currentText()
        self.placing_electrode = True
        self.viewport.start_point_pick(surface)
        self.statusBar().showMessage(
            f"Click on {surface} to place the electrode. Press Esc to cancel."
        )

    def place_electrode(self, point):
        self.placing_electrode = False
        self.viewport.stop_point_pick()
        self.statusBar().clearMessage()
        self.stim.add_electrode(xyz=point)
        self.edit_session = None
        self.mark_dirty()
        self.refresh_lists()
        self.ui.electrodeList.setCurrentRow(self.ui.electrodeList.count() - 1)

    def delete_electrode(self):
        id = self.current_id(self.ui.electrodeList)
        if id is None:
            return
        self.stop_modes()
        self.stim.delete_electrode(id)
        self.edit_session = None
        self.mark_dirty()
        self.refresh_lists()

    def electrode_renamed(self, item):
        if self.updating:
            return
        self.discrete_edit()
        self.stim.electrodes[item.data(Qt.UserRole)].name = item.text()

    def electrode_selected(self):
        if self.updating:
            return
        self.stop_modes()
        self.edit_session = None
        id = self.current_id(self.ui.electrodeList)
        self.ui.electrodeEditor.setEnabled(id is not None)
        if id is None:
            if self.stim.selected and self.stim.selected.startswith("electrode:"):
                self.stim.select(None)
            return
        self.stim.select(f"electrode:{id}")
        self.refresh_electrode_editor()

    def refresh_electrode_editor(self):
        id = self.current_id(self.ui.electrodeList)
        if id is None:
            return
        electrode = self.stim.electrodes[id]
        ui = self.ui
        self.updating = True
        ui.electrodeX.setValue(electrode.center[0] * 1000)
        ui.electrodeY.setValue(electrode.center[1] * 1000)
        ui.electrodeZ.setValue(electrode.center[2] * 1000)
        ui.electrodeRadius.setValue(electrode.radius * 1000)
        ui.electrodeScaleX.setValue(electrode.scale_x * 100)
        ui.electrodeScaleY.setValue(electrode.scale_y * 100)
        ui.electrodeRotation.setValue(electrode.rotation_deg)
        ui.electrodeVoltage.setValue(electrode.voltage)
        shape_index = next(
            (
                index
                for index in range(ui.electrodeShape.count())
                if ui.electrodeShape.itemData(index)["name"].casefold()
                == electrode.shape["name"].casefold()
            ),
            -1,
        )
        if shape_index < 0:
            ui.electrodeShape.addItem(electrode.shape["name"], electrode.shape)
            shape_index = ui.electrodeShape.count() - 1
        else:
            ui.electrodeShape.setItemData(shape_index, electrode.shape)
        ui.electrodeShape.setCurrentIndex(shape_index)
        ui.electrodeRadius.setEnabled("base_radius" not in electrode.shape)
        self.updating = False

    def electrode_position_edited(self):
        id = self.current_id(self.ui.electrodeList)
        if self.updating or id is None:
            return
        self.begin_edit(f"electrode:{id}")
        ui = self.ui
        xyz = np.array(
            [ui.electrodeX.value(), ui.electrodeY.value(), ui.electrodeZ.value()]
        )
        self.stim.move_electrode(id, xyz / 1000)
        self.refresh_electrode_editor()

    def electrode_radius_edited(self):
        id = self.current_id(self.ui.electrodeList)
        if self.updating or id is None:
            return
        self.begin_edit(f"electrode:{id}")
        self.stim.set_radius(id, self.ui.electrodeRadius.value() / 1000)

    def electrode_transform_edited(self, *args):
        id = self.current_id(self.ui.electrodeList)
        if self.updating or id is None:
            return
        self.begin_edit(f"electrode:{id}")
        self.stim.set_electrode_transform(
            id,
            scale_x=self.ui.electrodeScaleX.value() / 100,
            scale_y=self.ui.electrodeScaleY.value() / 100,
            rotation_deg=self.ui.electrodeRotation.value(),
        )

    def electrode_shape_edited(self, index):
        id = self.current_id(self.ui.electrodeList)
        if self.updating or id is None or index < 0:
            return
        shape = self.ui.electrodeShape.itemData(index)
        if shape == self.stim.electrodes[id].shape:
            return
        self.begin_edit(f"electrode:{id}")
        self.stim.set_shape(id, shape)
        self.ui.electrodeRadius.setEnabled("base_radius" not in shape)

    def design_electrode_shape(self):
        id = self.current_id(self.ui.electrodeList)
        if id is None:
            return
        electrode = self.stim.electrodes[id]
        default_size_mm = (
            default_polygon_size_mm(self.stim.surface.P)
            if self.stim.surface is not None
            else 10.0
        )
        dialog = ElectrodeShapeDialog(
            electrode.shape, self, default_size_mm=default_size_mm
        )
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            shape = save_personal_shape(self.electrode_shape_path, dialog.shape)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Electrode footprint", str(error))
            return
        self.electrode_shapes[shape["name"]] = shape
        index = next(
            (
                index
                for index in range(self.ui.electrodeShape.count())
                if self.ui.electrodeShape.itemData(index)["name"].casefold()
                == shape["name"].casefold()
            ),
            -1,
        )
        if index < 0:
            self.ui.electrodeShape.addItem(shape["name"], shape)
            index = self.ui.electrodeShape.count() - 1
        else:
            self.ui.electrodeShape.setItemText(index, shape["name"])
            self.ui.electrodeShape.setItemData(index, shape)
        self.ui.electrodeShape.setCurrentIndex(index)
        self.electrode_shape_edited(index)

    def electrode_voltage_edited(self):
        id = self.current_id(self.ui.electrodeList)
        if self.updating or id is None:
            return
        self.begin_edit(f"electrode:{id}")
        self.stim.set_voltage(id, self.ui.electrodeVoltage.value())
        self.update_solve_summary()

    # dragging, done in the 3D view
    def drag_begin(self):
        self.discrete_edit()
        self.incident_coil_dragging = self.viewport.drag_key.startswith("coil:")
        if self.incident_coil_dragging:
            self.stim.begin_coil_drag(self.viewport.drag_key.split(":", 1)[1])
        if self.incident_drag_deferred():
            self.request_incident_field()
        self.ui.coilEditor.setEnabled(False)
        self.ui.electrodeEditor.setEnabled(False)

    def drag_move(self, point):
        key = self.viewport.drag_key
        if key is None:
            return
        kind, id = key.split(":", 1)
        if kind == "coil":
            self.stim.drag_coil(id, point)
        else:
            self.stim.move_electrode(id, point)

    def drag_end(self):
        deferred = self.incident_drag_deferred()
        self.incident_coil_dragging = False
        self.stim.end_coil_drag()
        ui = self.ui
        ui.coilEditor.setEnabled(self.current_id(ui.coilList) is not None)
        ui.electrodeEditor.setEnabled(self.current_id(ui.electrodeList) is not None)
        self.refresh_coil_editor()
        self.refresh_electrode_editor()
        if deferred:
            self.request_incident_field()

    # planes
    def set_model_box(self, low, high):
        # the model's bounding box, the planes are centered in it and move
        # across it
        self.model_center = (low + high) / 2
        self.model_corners = np.array(
            [
                (x, y, z)
                for x in (low[0], high[0])
                for y in (low[1], high[1])
                for z in (low[2], high[2])
            ]
        )

    def current_plane(self):
        row = self.ui.planeList.currentRow()
        return row if 0 <= row < len(self.stim.planes) else None

    def set_planes(self, planes, row=None, continuous=False):
        # one undo step per change, a slider or handle drag is a single one
        if continuous:
            self.begin_edit(("plane", row))
        else:
            self.discrete_edit()
        self.stim.planes = planes
        self.refresh_planes(row)
        self.show_planes()

    def replace_plane(self, plane, continuous=False):
        row = self.current_plane()
        if row is None:
            return
        planes = list(self.stim.planes)
        planes[row] = plane
        self.set_planes(planes, row, continuous)

    def add_plane(self):
        # a copy of the selected plane to move, or the XY plane through the
        # model center
        row = self.current_plane()
        planes = list(self.stim.planes)
        if row is None:
            planes.append(Plane((0, 0, 1), self.model_center))
        else:
            planes.append(planes[row])
        self.set_planes(planes, len(planes) - 1)

    def remove_plane(self):
        row = self.current_plane()
        if row is None:
            return
        planes = list(self.stim.planes)
        del planes[row]
        self.set_planes(planes, min(row, len(planes) - 1))

    def reset_planes(self):
        self.set_planes(axis_planes(self.model_center), 0)

    def plane_to_axis(self, axis):
        # normal to x, y or z, through the same point
        row = self.current_plane()
        if row is not None:
            self.replace_plane(Plane(np.eye(3)[axis], self.stim.planes[row].point))

    def plane_normal_edited(self):
        row = self.current_plane()
        if self.updating or row is None:
            return
        ui = self.ui
        normal = (ui.planeNx.value(), ui.planeNy.value(), ui.planeNz.value())
        if not any(normal):
            self.statusBar().showMessage("The normal of a plane cannot be zero", 5000)
            self.refresh_plane_editor()
            return
        self.replace_plane(Plane(normal, self.stim.planes[row].point))

    def plane_offset_slid(self, value):
        # the slider is in tenths of a mm
        if not self.updating:
            self.move_plane_to(value / 10000, continuous=True)

    def plane_slide_end(self):
        self.edit_session = None

    def plane_offset_edited(self, value):
        if not self.updating:
            self.move_plane_to(value / 1000)

    def move_plane_to(self, offset, continuous=False):
        row = self.current_plane()
        if row is None:
            return
        plane = self.stim.planes[row]
        self.replace_plane(plane.moved(offset - plane.offset()), continuous)

    def plane_drag_begin(self):
        row = self.current_plane()
        self.drag_plane = self.stim.planes[row] if row is not None else None

    def plane_drag(self, distance):
        if self.drag_plane is not None:
            self.replace_plane(self.drag_plane.moved(distance), continuous=True)

    def plane_drag_end(self):
        self.drag_plane = None
        self.edit_session = None

    def pick_plane_toggled(self, checked):
        if checked:
            self.viewport.start_point_pick()
            self.statusBar().showMessage(
                "Click a point on a surface to put the plane through it, Esc cancels"
            )
        else:
            self.viewport.stop_point_pick()
            self.statusBar().clearMessage()

    def plane_point_picked(self, point):
        if self.placing_electrode:
            self.place_electrode(point)
            return
        row = self.current_plane()
        if row is not None:
            self.replace_plane(Plane(self.stim.planes[row].normal, point))
        self.ui.pickPlaneButton.setChecked(False)

    def plane_selected(self, row):
        if self.updating:
            return
        self.edit_session = None
        self.refresh_plane_editor()
        self.show_planes()

    def refresh_planes(self, row=None):
        ui = self.ui
        if row is None:
            row = ui.planeList.currentRow()
        self.updating = True
        ui.planeList.clear()
        ui.planeList.addItems([plane.name() for plane in self.stim.planes])
        ui.planeList.setCurrentRow(min(max(row, 0), len(self.stim.planes) - 1))
        self.updating = False
        self.refresh_plane_editor()
        self.update_slice_info()

    def refresh_plane_editor(self):
        ui = self.ui
        row = self.current_plane()
        ui.planeEditGroup.setEnabled(row is not None)
        ui.removePlaneButton.setEnabled(row is not None)
        if row is None:
            return
        plane = self.stim.planes[row]
        offset = plane.offset()
        low, high = plane.extent(self.model_corners)
        self.updating = True
        for box, value in zip((ui.planeNx, ui.planeNy, ui.planeNz), plane.normal):
            box.setValue(value)
        slider = ui.planeOffsetSlider
        slider.setRange(round(min(low, offset) * 1e4), round(max(high, offset) * 1e4))
        slider.setSingleStep(10)
        slider.setPageStep(100)
        slider.setValue(round(offset * 1e4))
        ui.planeOffset.setValue(offset * 1e3)
        self.updating = False

    def show_planes(self, *_):
        # always on the Planes tab, elsewhere when asked for
        on_tab = self.ui.sideTabs.currentWidget() is self.ui.planesTab
        shown = on_tab or self.ui.showPlanes.isChecked()
        self.viewport.set_planes(
            self.stim.planes if shown else None,
            self.model_center,
            self.current_plane(),
            handle=on_tab,
        )

    # setup files
    def mark_dirty(self):
        self.setup_dirty = True
        self.update_title()

    def update_title(self):
        name = self.setup_path.name if self.setup_path else "untitled"
        dirty = "*" if self.setup_dirty else ""
        project = f"{self.project.name} - " if self.project else ""
        title = f"{name}{dirty} - {project}{MODE_NAMES[self.mode]} - BEM-FMM"
        self.setWindowTitle(title)

    def setup_changed(self):
        return setup_items(self.scene()) != self.saved_items

    def setup_saved(self, path):
        # the setup on screen is now the one in path, None for a new one
        self.setup_path = Path(path) if path else None
        self.saved_items = setup_items(self.scene())
        self.setup_dirty = False
        if self.project is not None:
            self.fill_project_setups()
        self.update_title()

    def confirm_discard(self):
        # coils, electrodes or planes that differ from the saved setup
        if not self.setup_changed():
            return True
        reply = QMessageBox.question(
            self,
            "Unsaved setup",
            "Save the current setup first?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if reply == QMessageBox.Save:
            return self.save_setup()
        return reply == QMessageBox.Discard

    def scene(self):
        # the model in use, tissue edits not yet applied are not part of it
        index = self.index_file
        return Scene(
            coils=list(self.stim.coils.values()),
            electrodes=list(self.stim.electrodes.values()),
            planes=self.stim.planes,
            tissue_index=str(index) if index else "",
            mode=self.mode,
            skin=self.surface,
        )

    def new_setup(self):
        if not self.confirm_discard():
            return
        self.stop_modes()
        self.stim.clear()
        self.refresh_lists()
        self.refresh_planes()
        self.show_planes()
        self.setup_saved(None)

    def open_setup_dialog(self):
        if not self.confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open setup", self.setup_folder(), SETUP_FILTER
        )
        if path:
            self.open_setup(path)

    def open_setup(self, path):
        try:
            with busy():
                scene = Scene.load(path)
        except (OSError, ValueError, KeyError) as error:
            QMessageBox.warning(self, "Could not open the setup", str(error))
            return

        # the items of the old setup are not carried over to the setup's model
        self.stim.clear()
        index = Path(scene.tissue_index) if scene.tissue_index else None
        if index is not None and index != self.index_file:
            if index.is_file():
                self.load_index(index)
            else:
                QMessageBox.information(
                    self,
                    "Tissue index",
                    f"The setup was made on {index}, which was not found. "
                    "It is opened on the current model.",
                )

        mode = scene.mode
        if mode not in MODE_NAMES:
            mode = "tdcs" if scene.electrodes and not scene.coils else "tms"
        self.stop_modes()
        self.ui.actionModeTDCS.setChecked(mode == "tdcs")
        self.ui.actionModeTMS.setChecked(mode == "tms")
        if scene.skin in self.model.names:
            self.updating = True
            self.placement_combo(mode).setCurrentText(scene.skin)
            self.updating = False
            self.apply_surfaces()

        for coil in scene.coils:
            self.stim.insert_coil(coil)
        electrode_surface = self.ui.electrodeSurfaceCombo.currentText()
        if scene.electrodes and electrode_surface != self.surface:
            # electrodes snap to their own surface in a TMS setup
            self.stim.set_surface(*self.placement_surface(electrode_surface))
        for electrode in scene.electrodes:
            self.stim.insert_electrode(electrode)
        self.apply_surfaces()
        self.stim.planes = scene.planes

        self.refresh_lists()
        for widget in (self.ui.coilList, self.ui.electrodeList):
            if widget.count():
                widget.setCurrentRow(0)
        self.refresh_planes()
        self.show_planes()
        self.setup_saved(path)

    def save_setup(self):
        if self.setup_path is None:
            return self.save_setup_as()
        return self.write_setup(self.setup_path)

    def save_setup_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save setup",
            str(Path(self.setup_folder()) / "setup.json"),
            SETUP_FILTER,
        )
        if not path:
            return False
        return self.write_setup(Path(path))

    def write_setup(self, path):
        path = Path(path)
        if self.index_file is None and not self.save_applied_index(path.parent):
            return False
        try:
            self.scene().save(path)
        except OSError as error:
            QMessageBox.warning(self, "Could not save the setup", str(error))
            return False
        self.setup_saved(path)
        message = f"Saved {path}"
        if self.index_dirty:
            message += ", the tissue edits not applied are not in it"
        self.statusBar().showMessage(message, 8000)
        return True

    def save_applied_index(self, folder):
        """
        The model was built from applied tissue edits that are in no file, so a
        setup cannot point to it. Offers to save them as a tissue index first.
        False when the user cancels
        """
        box = QMessageBox(
            QMessageBox.Question,
            "Tissue index not saved",
            "The model was built from tissue edits that are not saved in a "
            "tissue index, so the setup cannot point to it. Save the tissue "
            "index first?",
            QMessageBox.Cancel,
            self,
        )
        save = box.addButton("Save tissue index...", QMessageBox.AcceptRole)
        box.addButton("Save setup only", QMessageBox.DestructiveRole)
        box.setDefaultButton(save)
        box.exec()
        if box.clickedButton() is box.button(QMessageBox.Cancel):
            return False
        if box.clickedButton() is not save:
            return True
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save tissue index",
            str(Path(folder) / "tissue_index.yaml"),
            INDEX_FILTER,
        )
        if not path:
            return False
        try:
            write_index(path, self.applied_shells)
        except OSError as error:
            QMessageBox.warning(self, "Could not save the tissue index", str(error))
            return False
        self.index_file = Path(path)
        self.update_index_label()
        return True

    # solve
    def update_solve_summary(self):
        surface = self.surface
        if self.tms:
            n = len(self.stim.coils)
            text = f"TMS with {n} coil{'s' * (n != 1)} over {surface}"
        else:
            electrodes = list(self.stim.electrodes.values())
            n = len(electrodes)
            text = f"TES with {n} electrode{'s' * (n != 1)} on {surface}"
            problem = montage_problem(electrodes) if n else None
            if problem:
                text += f". {problem}"
        self.ui.solveSummary.setText(text)

    def browse_output(self):
        path = QFileDialog.getExistingDirectory(
            self, "Output folder", self.ui.outputDir.text()
        )
        if path:
            self.ui.outputDir.setText(path)

    def solver_index(self, run_dir):
        # the solver reads the index from disk, unsaved edits go with the run
        if (
            self.index_file is not None
            and not self.index_dirty
            and (self.project is None or self.index_file == self.project.index_path)
            and (self.project is None or not self.project.transforms)
        ):
            return str(self.index_file)
        path = run_dir / "tissue_index.yaml"
        write_index(path, self.applied_shells)
        if self.project is not None:
            Project(
                run_dir,
                name=self.project.name,
                skin=self.project.skin,
                flip_xy=self.project.flip_xy,
                deduplicate_interfaces=self.project.deduplicate_interfaces,
                tissue_colors=dict(self.project.tissue_colors),
                smooth_nonmanifold=self.project.smooth_nonmanifold,
                transforms=self.project.transforms,
                tissue_groups=self.project.tissue_groups,
            ).save()
        return str(path)

    def run(self):
        if self.runner.running or self.model is None:
            return
        ui = self.ui
        if self.index_dirty:
            QMessageBox.information(
                self,
                "Tissues edited",
                "Apply or undo the tissue edits in the Model tab before solving.",
            )
            return

        surface = self.surface
        if self.tms:
            kind = "tms"
            if not self.stim.coils:
                QMessageBox.information(self, "Run", "Add a coil first.")
                return
        else:
            kind = "tes"
            problem = montage_problem(list(self.stim.electrodes.values()))
            if problem:
                QMessageBox.information(self, "Run", problem)
                return
            outside = self.model.outside[self.model.tissue_id(surface)]
            if outside != "FreeSpace":
                reply = QMessageBox.question(
                    self,
                    "Electrodes inside the head",
                    f"{surface} is not an outer surface ({outside} is outside "
                    "it). Solve anyway?",
                )
                if reply != QMessageBox.Yes:
                    return

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        run_dir = Path(ui.outputDir.text()) / f"{kind}-{stamp}"
        try:
            run_dir.mkdir(parents=True, exist_ok=True)
            scene = self.scene()
            scene.tissue_index = self.solver_index(run_dir)
            if kind == "tms":
                scene.electrodes = []
            else:
                scene.coils = []
            scene.save(run_dir / "setup.json")
        except OSError as error:
            QMessageBox.warning(self, "Could not start the run", str(error))
            return

        args = [
            kind,
            "--output-dir",
            run_dir,
            "--no-plot",
            "--setup",
            str(run_dir / "setup.json"),
            "--num-neighbors",
            str(ui.numNeighbors.value()),
            "--iter",
            str(ui.iterations.value()),
            "--relres",
            repr(ui.relres.value()),
            "--save-format",
            ui.exportFormat.currentText(),
        ]
        for name, box in (
            ("E", ui.saveE),
            ("Emag", ui.saveEmag),
            ("En", ui.saveEn),
            ("c", ui.saveC),
            ("Jn", ui.saveJn),
            ("Pot", ui.savePot),
        ):
            if box.isChecked():
                args += ["--save", name]
        if kind == "tes":
            args += ["--num-neighbors-p", str(ui.numNeighborsP.value())]
            args += ["--skin", surface]
        if ui.computeSlices.isChecked():
            args += ["--slices"]

        self.start_run(args, run_dir)

    def run_sphere(self):
        if self.runner.running:
            return
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        run_dir = Path(self.ui.outputDir.text()) / f"sphere-{stamp}"
        try:
            run_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.warning(self, "Could not start the run", str(error))
            return
        self.start_run(["sphere", "--output-dir", run_dir, "--no-plot"], run_dir)

    def start_run(self, args, run_dir):
        ui = self.ui
        ui.logView.clear()
        self.set_running(True)
        ui.cancelButton.setEnabled(True)
        ui.progressBar.setRange(0, 0)
        ui.stageLabel.setText("Starting")
        ui.sideTabs.setCurrentWidget(ui.solveTab)
        self.run_started = datetime.now()
        self.runner.start(args, run_dir)

    def set_running(self, running):
        ui = self.ui
        ui.runButton.setEnabled(not running)
        ui.actionRun.setEnabled(not running)
        ui.actionSphere.setEnabled(not running)
        self.enable_compute_slices(not running and self.result is not None)

    def solve_progress(self, stage, done, total):
        ui = self.ui
        label = STAGES.get(stage, stage)
        if self.runner.job == "slices":
            self.set_slice_info(f"Computing slices, {done} of {total} done")
            return
        if total > 0:
            ui.progressBar.setRange(0, total)
            ui.progressBar.setValue(done)
            if stage == "solve":
                label += f" (iteration {done} of at most {total})"
            else:
                label += f" ({done} of {total})"
        else:
            ui.progressBar.setRange(0, 0)
        ui.stageLabel.setText(label)

    def solve_output(self, line):
        self.ui.logView.appendPlainText(line)

    def solve_finished(self, ok, run_dir):
        ui = self.ui
        self.set_running(False)
        if self.runner.job == "slices":
            self.slices_finished(ok)
            return
        ui.cancelButton.setEnabled(False)
        ui.progressBar.setRange(0, 1)
        ui.progressBar.setValue(1 if ok else 0)
        seconds = (datetime.now() - self.run_started).total_seconds()

        if ok:
            ui.stageLabel.setText(f"Finished in {seconds:.0f} s")
            self.load_result(run_dir)
            ui.sideTabs.setCurrentWidget(ui.resultsTab)
        elif self.runner.cancelled:
            ui.stageLabel.setText("Cancelled")
        else:
            ui.stageLabel.setText("Failed, see the log below")
            QMessageBox.warning(
                self,
                "Run failed",
                "The solver stopped with an error. The log in the Solve tab "
                "has the details.",
            )

    # results
    def open_result_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open result", self.ui.outputDir.text(), RESULT_FILTER
        )
        if path:
            self.load_result(path)
            self.ui.sideTabs.setCurrentWidget(self.ui.resultsTab)

    def load_result(self, path):
        path = Path(path)
        try:
            with busy():
                result = Result.load(path)
        except (OSError, ValueError, KeyError) as error:
            QMessageBox.warning(self, "Could not open the result", str(error))
            return

        ui = self.ui
        self.result = result
        self.result_dir = path if path.is_dir() else path.parent
        info = result.info
        # a TMS or TES result belongs to its mode, the sphere check to any
        mode = result.kind if result.kind in MODE_NAMES else self.mode
        self.mode_results[mode] = self.result_dir

        kinds = {**MODE_NAMES, "uniform": "Uniform field"}
        ui.resultKind.setText(
            f"{kinds.get(result.kind, result.kind)} on "
            f"{model_name(info.get('tissue_index', ''))}"
        )
        created = info.get("created", "-").replace("T", " ")
        ui.resultCreated.setText(f"{created}  (version {info.get('version', '-')})")
        ui.resultConvergence.setText(
            f"{info.get('iterations', '-')} iterations, "
            f"relative residual {info.get('relres', float('nan')):.2e}"
        )
        ui.resultFolder.setText(str(self.result_dir))

        self.updating = True
        ui.resultField.clear()
        for name, (label, unit) in FIELD_LABELS.items():
            if name in result.fields:
                if name == "c":
                    _, unit = charge_density_display_scale(result.fields[name] * eps0)
                ui.resultField.addItem(f"{label} ({unit})", name)
        ui.resultTissues.clear()
        self.result_tissue_controls = {}
        selected_tissue = next(
            (
                tissue
                for tissue in (self.result_tissue, "gm", "Cerebrum_grey_matter")
                if tissue in result.tissues
            ),
            result.tissues[-1] if result.tissues else None,
        )
        for tissue in result.tissues:
            row = QWidget(ui.resultTissues)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(2, 0, 2, 0)
            checkbox = QCheckBox(tissue, row)
            checkbox.setChecked(tissue == selected_tissue)
            slider = QSlider(Qt.Orientation.Horizontal, row)
            slider.setRange(0, 100)
            slider.setValue(100)
            slider.setToolTip(f"Opacity for {tissue}")
            opacity_label = QLabel("100%", row)
            opacity_label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            opacity_label.setFixedWidth(36)
            row_layout.addWidget(checkbox)
            row_layout.addWidget(slider, 1)
            row_layout.addWidget(opacity_label)
            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            ui.resultTissues.addItem(item)
            ui.resultTissues.setItemWidget(item, row)
            self.result_tissue_controls[tissue] = (checkbox, slider)
            checkbox.toggled.connect(
                lambda checked, name=tissue: self.result_tissue_toggled(name, checked)
            )
            slider.valueChanged.connect(
                lambda value, label=opacity_label: label.setText(f"{value}%")
            )
            slider.valueChanged.connect(self.update_result_view)
        self.updating = False

        electrodes = info.get("electrodes", [])
        ui.electrodeResultGroup.setVisible(bool(electrodes))
        ui.electrodeTable.setRowCount(len(electrodes))
        for row, e in enumerate(electrodes):
            values = [
                e["name"],
                f"{e['voltage']:.3f}",
                f"{e['solved_voltage']:.4f}",
                f"{e['current'] * 1e3:.4f}",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                ui.electrodeTable.setItem(row, col, item)
        table = ui.electrodeTable
        table.setMaximumHeight(
            table.horizontalHeader().height()
            + sum(table.rowHeight(row) for row in range(table.rowCount()))
            + 2 * table.frameWidth()
        )
        if electrodes:
            ui.electrodeSummary.setText(
                f"Current balance {info['total_current'] * 1e3:.2e} mA, "
                f"power {info['power'] * 1e3:.2f} mW"
            )

        for widget in (
            ui.exportFieldsButton,
            ui.plotWindowsButton,
            ui.openFolderButton,
            ui.actionExportFields,
        ):
            widget.setEnabled(True)
        self.enable_compute_slices(not self.runner.running)
        ui.viewTabs.setTabVisible(
            ui.viewTabs.indexOf(ui.electrodesTab), bool(electrodes)
        )
        ui.showResultButton.setEnabled(self.viewport.available)

        self.slices = self.read_slices()
        ui.sliceOutside.setVisible(result.kind == "tms")
        self.fill_slice_planes()
        self.update_slice_info()
        for panel in self.plots.values():
            panel.refresh()
        self.result_selection_changed()
        if self.viewport.available and not ui.showResultButton.isChecked():
            ui.showResultButton.setChecked(True)
        if mode != self.mode:
            # set_mode finds this result already shown
            (ui.actionModeTMS if mode == "tms" else ui.actionModeTDCS).setChecked(True)
        self.request_incident_field()

    def clear_result(self):
        # no result for this mode, the Results tab and views go back to empty
        ui = self.ui
        self.result = self.result_dir = self.slices = None
        for label in (
            ui.resultKind,
            ui.resultCreated,
            ui.resultConvergence,
            ui.resultFolder,
        ):
            label.setText("-")
        self.updating = True
        ui.resultField.clear()
        ui.resultTissues.clear()
        self.result_tissue_controls = {}
        self.updating = False
        ui.rangeLowValue.setText("")
        ui.rangeHighValue.setText("")
        ui.electrodeResultGroup.setVisible(False)
        ui.viewTabs.setTabVisible(ui.viewTabs.indexOf(ui.electrodesTab), False)
        for widget in (
            ui.exportFieldsButton,
            ui.plotWindowsButton,
            ui.openFolderButton,
            ui.actionExportFields,
            ui.showResultButton,
        ):
            widget.setEnabled(False)
        self.enable_compute_slices(False)
        ui.sliceOutside.setVisible(False)
        if self.field_drawn:
            self.viewport.clear_field()
            self.apply_display()
            self.field_drawn = False
            self.show_items()
        self.fill_slice_planes()
        self.update_slice_info()
        for panel in self.plots.values():
            panel.refresh()
        self.request_incident_field()

    def result_values(self):
        name = self.ui.resultField.currentData()
        tissues = self.selected_result_tissues()
        if self.result is None or name is None:
            return None, None, None
        values = selected_result_values(self.result, name, tissues)
        if values is None:
            return None, None, None
        unit = FIELD_LABELS[name][1]
        if name == "c":
            # c is normalized by eps0; display the physical charge density.
            scale, unit = charge_density_display_scale(self.result.fields[name] * eps0)
            values = values * eps0 * scale
        return name, values, unit

    def selected_result_tissues(self):
        return [
            tissue
            for tissue, (checkbox, _) in self.result_tissue_controls.items()
            if checkbox.isChecked()
        ]

    def result_tissue_toggled(self, tissue, checked):
        if checked:
            self.result_tissue = tissue
        else:
            tissues = self.selected_result_tissues()
            if tissues and self.result_tissue == tissue:
                self.result_tissue = tissues[0]
        self.result_selection_changed()

    def result_selection_changed(self):
        if self.updating:
            return
        tissues = self.selected_result_tissues()
        if tissues and self.result_tissue not in tissues:
            self.result_tissue = tissues[0]
        name, values, unit = self.result_values()
        if values is None:
            self.ui.rangeLowValue.clear()
            self.ui.rangeHighValue.clear()
            self.update_result_view()
            return
        label, _ = FIELD_LABELS[name]
        self.ui.resultField.setItemText(
            self.ui.resultField.currentIndex(), f"{label} ({unit})"
        )
        if self.ui.autoRange.isChecked():
            self.set_range(*AUTO_COLOR_PERCENTILES)
        low, high = percentile_color_limits(
            values,
            self.ui.rangeLowPercentile.value(),
            self.ui.rangeHighPercentile.value(),
        )
        self.ui.rangeLowValue.setText(f"{low:.4g} {unit}")
        self.ui.rangeHighValue.setText(f"{high:.4g} {unit}")
        self.update_result_view()

    def set_range(self, low, high):
        self.updating = True
        self.ui.rangeLowPercentile.setMaximum(100)
        self.ui.rangeHighPercentile.setMinimum(0)
        self.ui.rangeLowPercentile.setValue(low)
        self.ui.rangeHighPercentile.setValue(high)
        self.ui.rangeLowPercentile.setMaximum(high)
        self.ui.rangeHighPercentile.setMinimum(low)
        self.updating = False

    def auto_range_toggled(self, checked):
        self.ui.rangeLowPercentile.setEnabled(not checked)
        self.ui.rangeHighPercentile.setEnabled(not checked)
        self.result_selection_changed()

    def range_percentile_changed(self, *_):
        if self.updating:
            return
        self.ui.rangeLowPercentile.setMaximum(self.ui.rangeHighPercentile.value())
        self.ui.rangeHighPercentile.setMinimum(self.ui.rangeLowPercentile.value())
        self.result_selection_changed()

    def update_result_view(self):
        if self.updating or not self.field_shown():
            return
        name, values, unit = self.result_values()
        if values is None:
            if self.field_drawn:
                self.viewport.clear_field()
                self.apply_display()
                self.field_drawn = False
                self.show_items()
            return
        label, _ = FIELD_LABELS[name]
        tissues = self.selected_result_tissues()
        field_data = []
        scale = 1.0
        if name == "c":
            scale = (
                eps0 * charge_density_display_scale(self.result.fields[name] * eps0)[0]
            )
        for tissue in tissues:
            tissue_values = self.result.on(name, tissue)
            if name == "c":
                tissue_values = tissue_values * scale
            field_data.append(
                (
                    self.result.triangles(tissue),
                    tissue_values,
                    self.result_tissue_controls[tissue][1].value() / 100,
                )
            )
        with busy():
            low, high = percentile_color_limits(
                values,
                self.ui.rangeLowPercentile.value(),
                self.ui.rangeHighPercentile.value(),
            )
            self.viewport.show_field(
                self.result.P,
                field_data,
                self.ui.resultColormap.currentText(),
                low,
                high,
                unit,
            )
        self.field_drawn = True
        self.show_items()
        tissue_label = tissues[0] if len(tissues) == 1 else f"{len(tissues)} tissues"
        self.statusBar().showMessage(f"{label} on {tissue_label}", 5000)

    def show_items(self, *_):
        # the coils or electrodes of the mode, over a result only when asked
        shown = not self.field_drawn or self.ui.showItemsCheck.isChecked()
        self.viewport.show_kind("coil", self.tms and shown)
        self.viewport.show_kind("electrode", not self.tms and shown)

    def field_shown(self):
        # the result is drawn when asked for, except while placing coils or
        # electrodes, which needs the surfaces it hides
        return (
            self.ui.showResultButton.isChecked()
            and self.ui.sideTabs.currentWidget() is not self.ui.stimulationTab
        )

    def tab_changed(self, index):
        ui = self.ui
        if (
            self.mesh_transform_dialog is not None
            and ui.sideTabs.currentWidget() is not ui.modelTab
        ):
            self.mesh_transform_dialog.close()
        planes_tab = ui.sideTabs.currentWidget() is ui.planesTab
        if planes_tab:
            ui.viewTabs.setCurrentWidget(ui.sceneTab)
        else:
            ui.pickPlaneButton.setChecked(False)
        self.show_result_toggled()
        self.show_planes()

    def show_result_toggled(self, *_):
        if self.field_shown():
            self.update_result_view()
        elif self.field_drawn:
            self.viewport.clear_field()
            self.apply_display()
            self.field_drawn = False
            self.show_items()
        self.request_incident_field()

    # result tabs
    def draw_convergence(self, figure):
        plots.draw_convergence(figure, self.result)

    def draw_currents(self, figure):
        electrodes = self.result.info.get("electrodes", []) if self.result else []
        plots.draw_currents(figure, electrodes)

    def draw_slices(self, figure):
        color = theme.COLORS[self.theme]["text"]
        index = self.ui.slicePlane.currentIndex()
        count = len(self.slices["slices"]) if self.slices else 0
        plots.draw_slices(
            figure,
            self.slices,
            index if 0 <= index < count else None,
            color,
            self.ui.sliceColormap.currentText(),
            self.slice_outside(),
            self.slice_scale(),
            hidden_outlines=self.slice_hidden_outlines,
            hidden_labels=self.slice_hidden_labels,
            show_labels=self.ui.sliceShowLabels.isChecked(),
        )

    def choose_slice_tissues(self):
        if not self.slices:
            return
        dialog = SliceTissueDialog(
            self.slices["tissues"],
            self.slice_hidden_outlines,
            self.slice_hidden_labels,
            self,
        )
        if dialog.exec() == QDialog.Accepted:
            self.slice_hidden_outlines, self.slice_hidden_labels = dialog.hidden()
            self.plots["slices"].refresh()

    def slice_scale(self):
        # how the slices are drawn: log or linear, and the range
        ui = self.ui
        limits = None
        if not ui.sliceAutoRange.isChecked():
            limits = (ui.sliceMin.value(), ui.sliceMax.value())
        return {
            "log": ui.sliceScale.currentText() == "Log",
            "factor": ui.sliceLogFactor.value(),
            "limits": limits,
        }

    def slice_scale_changed(self):
        self.ui.sliceLogFactor.setEnabled(self.ui.sliceScale.currentText() == "Log")
        self.plots["slices"].refresh()

    def slice_auto_range_toggled(self, checked):
        self.ui.sliceMin.setEnabled(not checked)
        self.ui.sliceMax.setEnabled(not checked)
        self.set_slice_range()
        self.plots["slices"].refresh()

    def slice_range_changed(self):
        if not self.updating and not self.ui.sliceAutoRange.isChecked():
            self.plots["slices"].refresh()

    def set_slice_range(self):
        # with Auto the boxes show the range over all slices, a start for
        # setting one by hand
        if not self.ui.sliceAutoRange.isChecked() or not self.slices:
            return
        slices = self.slices["slices"]
        self.updating = True
        self.ui.sliceMin.setValue(min(s.th2 for s in slices))
        self.ui.sliceMax.setValue(max(s.th1 for s in slices))
        self.updating = False

    def slice_outside(self):
        # the field in the air is only drawn for TMS, and only when asked
        tms = self.result is not None and self.result.kind == "tms"
        return tms and self.ui.sliceOutside.isChecked()

    def fill_slice_planes(self):
        # one entry per computed slice, then All
        combo = self.ui.slicePlane
        combo.blockSignals(True)
        combo.clear()
        if self.slices:
            combo.addItems([p.name() for p in self.slices["planes"]])
            combo.addItem("All")
            combo.setCurrentIndex(combo.count() - 1)
        combo.blockSignals(False)
        self.set_slice_range()

    def read_slices(self):
        path = self.result_dir / "slices.npz"
        if not path.is_file():
            return None
        try:
            data = load_slices(path)
        except (OSError, KeyError, ValueError) as error:
            self.statusBar().showMessage(f"Could not read {path}: {error}", 5000)
            return None
        # slices of an older run in the same folder
        if data["created"] != self.result.info.get("created", ""):
            return None
        return data

    def set_slice_info(self, text):
        # shown under the plot and on the Planes tab
        self.ui.sliceInfo.setText(text)
        self.ui.planeSliceInfo.setText(text)

    def enable_compute_slices(self, enabled):
        self.ui.computeSlicesButton.setEnabled(enabled)
        self.ui.planeComputeButton.setEnabled(enabled)

    def update_slice_info(self):
        if self.result is None:
            text = ""
        elif self.slices is None:
            text = "Not computed for this result"
        elif not same_planes(self.slices["planes"], self.stim.planes):
            text = "The planes changed since these slices, press Compute slices"
        else:
            n = len(self.slices["planes"])
            text = f"{n} plane{'s' * (n != 1)}"
        self.set_slice_info(text)

    def compute_slices(self):
        if self.result is None or self.runner.running:
            return
        if not self.stim.planes:
            QMessageBox.information(self, "Slices", "Add a slice plane first.")
            return
        args = ["slices", self.result_dir]
        for plane in self.stim.planes:
            point = [1000 * v for v in plane.point]
            args += ["--plane", ",".join(repr(v) for v in (*plane.normal, *point))]
        self.set_slice_info("Computing slices")
        self.set_running(True)
        self.runner.start(args, self.result_dir, job="slices")

    def slices_finished(self, ok):
        if ok and self.result is not None:
            self.slices = self.read_slices()
            self.fill_slice_planes()
            self.update_slice_info()
            self.plots["slices"].refresh()
        else:
            self.set_slice_info("Slices failed, the log is in the Solve tab")

    def export_fields(self):
        if self.result is None:
            return
        dialog = ExportDialog(self.result, self.result_dir, self)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        if not values["names"] and not values["mesh"]:
            QMessageBox.information(self, "Export results", "Nothing was picked.")
            return
        try:
            with busy():
                paths = self.result.export(**values)
        except OSError as error:
            QMessageBox.warning(self, "Could not export", str(error))
            return
        self.statusBar().showMessage(
            f"Exported {len(paths)} files to {values['directory']}", 5000
        )

    def save_image(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save 3D view", "view.png", IMAGE_FILTER
        )
        if path:
            self.viewport.save_image(path)
            self.statusBar().showMessage(f"Saved {path}", 5000)

    def open_plot_windows(self):
        if self.result_dir is not None:
            QProcess.startDetached(
                sys.executable, ["-m", "bemfmm", "show", str(self.result_dir)]
            )
            self.statusBar().showMessage("Opening the plot windows", 5000)

    def open_result_folder(self):
        if self.result_dir is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.result_dir)))

    # settings
    def apply_theme(self, name=None):
        self.theme = theme.apply(
            QApplication.instance(), name or self.settings["theme"]
        )
        self.viewport.set_theme(self.theme)
        style = theme.plot_style(self.theme)
        for panel in self.plots.values():
            panel.set_style(style)
        # the color bar is made with the text color
        self.update_result_view()

    def system_theme_changed(self):
        if self.settings["theme"] == "system":
            self.apply_theme()

    def open_settings(self):
        skin = self.settings["skin"]
        live_drag = self.settings["incident_live_drag"]
        if SettingsDialog(self.settings, self).exec() != QDialog.Accepted:
            return
        self.apply_theme()
        self.ui.outputDir.setText(self.output_dir())
        self.ui.computeSlices.setChecked(self.settings["slices"])
        if self.settings["incident_live_drag"] != live_drag:
            self.request_incident_field()
        new_skin = self.settings["skin"]
        if new_skin != skin and self.model is not None and new_skin in self.model.names:
            for combo in (
                self.ui.coilSurfaceCombo,
                self.ui.electrodeSurfaceCombo,
                self.ui.alignCombo,
            ):
                combo.setCurrentText(new_skin)

    # tools
    def export_matlab(self):
        if self.model is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export model to MATLAB", "CombinedMesh.mat", MATLAB_FILTER
        )
        if not path:
            return
        try:
            with busy():
                export_matlab(self.model, path)
        except OSError as error:
            QMessageBox.warning(self, "Could not export", str(error))
            return
        self.statusBar().showMessage(f"Saved {path}", 5000)

    def run_dipole(self):
        QProcess.startDetached(sys.executable, ["-m", "bemfmm", "dipole"])

    def set_camera_view(self):
        dialog = CameraDialog(self.viewport.camera_settings(), self)
        if dialog.exec() == QDialog.Accepted:
            self.viewport.set_camera_settings(*dialog.values())

    def viewer_help(self):
        box = QMessageBox(self)
        box.setWindowTitle("3D view")
        box.setText(VIEWER_KEYS)
        box.setStyleSheet("QLabel { font-family: monospace; }")
        box.exec()

    def about(self):
        QMessageBox.about(
            self,
            "About BEM-FMM",
            f"<b>BEM-FMM</b> {package_version()}<br><br>"
            "Charge based boundary element fast multipole method for "
            "modeling TMS and TES.<br><br>(c) 2026 The BEM-FMM Team",
        )

    def closeEvent(self, event):
        if self.runner.running:
            reply = QMessageBox.question(
                self, "Run in progress", "A run is still going. Stop it and quit?"
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
            self.runner.cancel()
        if not self.confirm_discard():
            event.ignore()
            return
        for panel in self.plots.values():
            panel.dock()
        self.incident_timer.stop()
        if self.incident_job is not None:
            process = self.incident_job.process
            process.blockSignals(True)
            process.kill()
            process.waitForFinished()
        self.viewport.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        event.accept()
