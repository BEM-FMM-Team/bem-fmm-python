import signal
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import psutil
import pytest
from PySide6.QtCore import QObject, QProcess, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QGridLayout, QWidget

from bemfmm.cli import progress_printer
from bemfmm.gui.dialogs import SettingsDialog, TissueDisplayDialog
from bemfmm.gui.field_display import (
    AUTO_COLOR_PERCENTILES,
    charge_density_display_scale,
    percentile_color_limits,
    selected_result_values,
)
from bemfmm.gui.incident_worker import (
    coil_arrays,
    incident_field,
    load_coils,
    load_model,
    save_coils,
    save_model,
)
from bemfmm.gui.main_window import MainWindow
from bemfmm.gui.settings import Settings
from bemfmm.gui.solve_runner import SolveRunner, crash_text
from bemfmm.plot.slice import save_slices


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_charge_density_display_scale_uses_prefix_for_magnitude():
    scale, unit = charge_density_display_scale(np.array([-2e-10, 5e-10]))

    assert scale == 1e12
    assert unit == "pC/m^2"


def test_charge_density_display_scale_keeps_zero_in_base_units():
    scale, unit = charge_density_display_scale(np.zeros(3))

    assert scale == 1
    assert unit == "C/m^2"


def test_percentile_color_limits_use_requested_percentiles():
    low, high = percentile_color_limits(np.arange(100), 5, 95)

    np.testing.assert_allclose([low, high], [4.95, 94.05])


def test_auto_color_limits_use_half_and_ninety_nine_and_a_half_percentiles():
    low, high = percentile_color_limits(np.arange(100), *AUTO_COLOR_PERCENTILES)

    np.testing.assert_allclose([low, high], [0.495, 98.505])


def test_manual_percentile_color_limits():
    low, high = percentile_color_limits(np.arange(100), 10, 90)

    np.testing.assert_allclose([low, high], [9.9, 89.1])


def test_selected_result_values_combines_checked_tissues():
    class Result:
        tissue_values = {
            "gm": np.array([1.0, 2.0]),
            "wm": np.array([3.0]),
        }

        def on(self, name, tissue):
            return self.tissue_values[tissue]

    values = selected_result_values(Result(), "E", ["gm", "wm"])

    np.testing.assert_array_equal(values, [1.0, 2.0, 3.0])


def test_selected_result_values_is_empty_when_none_checked():
    class Result:
        def on(self, name, tissue):
            raise AssertionError("no tissues were selected")

    assert selected_result_values(Result(), "E", []) is None


def test_slices_of_a_run_without_planes_count_as_none(tmp_path):
    # a run with no planes and slices on writes a slices file with none in it
    save_slices(tmp_path / "slices.npz", [], [], ["skin"], "stamp")
    window = SimpleNamespace(
        result_dir=tmp_path, result=SimpleNamespace(info={"created": "stamp"})
    )

    assert MainWindow.read_slices(window) is None


@pytest.mark.parametrize("kept", [0, 0.5])
def test_cut_off_slices_count_as_none(tmp_path, kept):
    # a slices job cancelled while writing
    path = save_slices(tmp_path / "slices.npz", [], [], ["skin"], "stamp")
    data = path.read_bytes()
    path.write_bytes(data[: int(len(data) * kept)])
    window = SimpleNamespace(
        result_dir=tmp_path,
        result=SimpleNamespace(info={"created": "stamp"}),
        statusBar=Mock,
    )

    assert MainWindow.read_slices(window) is None


def test_runner_reads_the_residual_the_cli_prints(capsys):
    progress = progress_printer(True)
    progress("solve", 0, 80)
    print("@progress solve 1 80 not-a-number")
    progress("solve", 3, 80, np.float64(1 / 3))
    runner = SolveRunner()
    runner.process = SimpleNamespace(
        readAllStandardOutput=lambda: capsys.readouterr().out.encode()
    )
    steps, residuals = [], []
    runner.progress.connect(lambda *step: steps.append(step))
    runner.residual.connect(lambda *residual: residuals.append(residual))
    lines = []
    runner.output.connect(lines.append)
    runner.read_output()

    assert steps == [("solve", 0, 80), ("solve", 3, 80)]
    assert residuals == [(3, 1 / 3)]
    assert lines == ["@progress solve 1 80 not-a-number"]


def test_incident_preview_matches_solver_rhs_for_multiple_coils(sphere, tmp_path):
    from bemfmm.coils import default_coil
    from bemfmm.solvers.tms import coil_rhs

    first, second = default_coil(), default_coil()
    second.dIdt *= -0.35
    second.place(second.com + np.array([0.01, 0, 0]))
    coils = [first, second]
    _, incident = coil_rhs(sphere, coils)
    save_model(tmp_path / "model.npz", sphere.P, sphere.t)
    save_coils(tmp_path / "coils.npz", coil_arrays(coils))
    P, t = load_model(tmp_path / "model.npz")
    field = incident_field(P, t, load_coils(tmp_path / "coils.npz"))
    for name in ("skin", "brain"):
        np.testing.assert_allclose(
            field[sphere.facets(name)],
            np.linalg.norm(incident[sphere.facets(name)], axis=1),
            rtol=1e-12,
        )


def test_incident_field_sums_vectors_before_taking_magnitude(monkeypatch):
    module = sys.modules["bemfmm.charge.coil_incident_field"]

    fields = {
        1: np.array([[3.0, 0, 0], [0, 3.0, 0], [0, 0, 3.0]]),
        2: np.array([[-3.0, 0, 0], [0, -3.0, 0], [0, 0, -3.0]]),
    }
    monkeypatch.setattr(
        module, "inc_field_electric", lambda coil, P, dIdt, prec: fields[coil.dIdt]
    )
    coils = [SimpleNamespace(dIdt=1), SimpleNamespace(dIdt=2)]
    values = incident_field(np.eye(3), np.array([[0, 1, 2]]), coils)
    np.testing.assert_array_equal(values, [0.0])


def test_coil_move_and_delete_request_preview_updates():
    from bemfmm.coils import default_coil
    from bemfmm.gui.stimulation import Stimulation

    stim = Stimulation(Mock())
    stim.on_coils_changed = Mock()
    stim.nearest = lambda xyz: (0.02, xyz, np.array([0, 0, 1]))
    coil = default_coil()
    coil_id = stim.insert_coil(coil)
    stim.move_coil(coil_id, coil.com + np.array([0.001, 0, 0]))
    stim.delete_coil(coil_id)

    assert stim.on_coils_changed.call_count == 3


def test_incident_preview_keeps_one_worker_and_reuses_field(tmp_path, app):
    from bemfmm.coils import default_coil

    class Controller(QObject):
        incident_field_active = MainWindow.incident_field_active
        preview_possible = MainWindow.preview_possible
        incident_drag_deferred = MainWindow.incident_drag_deferred
        request_incident_field = MainWindow.request_incident_field
        incident_current = MainWindow.incident_current
        show_incident_field = MainWindow.show_incident_field
        start_incident_field = MainWindow.start_incident_field
        start_incident_worker = MainWindow.start_incident_worker
        stop_incident_worker = MainWindow.stop_incident_worker
        read_incident_output = MainWindow.read_incident_output
        incident_worker_output = MainWindow.incident_worker_output
        incident_worker_error = MainWindow.incident_worker_error
        incident_worker_exited = MainWindow.incident_worker_exited
        incident_failed = MainWindow.incident_failed
        incident_field_finished = MainWindow.incident_field_finished

        def statusBar(self):
            return self.status

    window = Controller()
    window.tms = True
    window.result = None
    window.ui = SimpleNamespace(
        incidentFieldCheck=SimpleNamespace(isChecked=lambda: True)
    )
    points = np.array([[0.01, 0, 0], [0, 0.01, 0], [0, 0, 0.01]])
    triangles = np.array([[0, 1, 2]])
    window.model = SimpleNamespace(
        P=points, t=triangles, facets=lambda name: np.array([True])
    )
    coil = default_coil()
    window.stim = SimpleNamespace(coils={"0": coil})
    window.display = {"skin": (SimpleNamespace(isChecked=lambda: True), None)}
    window.viewport = Mock(available=True)
    window.settings = {"incident_live_drag": True}
    window.incident_coil_dragging = False
    window.status = Mock()
    window.incident_worker = None
    window.incident_model = None
    window.incident_output = ""
    window.incident_job = None
    window.incident_field = None
    window.temp_dir = tmp_path
    window.incident_timer = QTimer()
    window.incident_timer.setSingleShot(True)
    window.incident_timer.timeout.connect(window.start_incident_field)

    window.request_incident_field()
    deadline = time.monotonic() + 30
    while window.incident_job is None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    worker = window.incident_worker
    coil.dIdt *= 2
    window.request_incident_field()
    while (
        not window.viewport.show_incident_field.called and time.monotonic() < deadline
    ):
        app.processEvents()
        time.sleep(0.005)

    # the first field was stale when it landed, the same worker ran the second
    assert window.incident_worker is worker
    pid = worker.processId()
    window.viewport.show_incident_field.assert_called_once()
    shown = window.viewport.show_incident_field.call_args.args[0]["skin"]
    np.testing.assert_allclose(shown, incident_field(points, triangles, [coil]))

    window.request_incident_field()

    assert window.incident_job is None and not window.incident_timer.isActive()
    assert window.viewport.show_incident_field.call_count == 2

    window.stop_incident_worker()

    assert not psutil.pid_exists(pid)


def test_incident_preview_settings_default_persist_and_restore(app):
    settings = Settings.DEFAULTS.copy()
    dialog = SettingsDialog(settings)
    assert not dialog.ui.incidentLiveDragCheck.isChecked()
    dialog.ui.incidentLiveDragCheck.setChecked(True)
    dialog.accept()
    assert settings["incident_live_drag"] is True
    dialog = SettingsDialog(settings)
    assert dialog.ui.incidentLiveDragCheck.isChecked()
    dialog.ui.buttonBox.button(QDialogButtonBox.RestoreDefaults).click()
    assert not dialog.ui.incidentLiveDragCheck.isChecked()
    dialog.accept()
    assert settings["incident_live_drag"] is False


def test_coil_tissue_controls_mirror_model_without_changing_placement(app):
    model_widget = QWidget()
    model_layout = QGridLayout(model_widget)
    dialog = TissueDisplayDialog()
    window = SimpleNamespace(
        ui=SimpleNamespace(displayLayout=model_layout, coilDisplayButton=Mock()),
        model=SimpleNamespace(names=["skin", "brain"]),
        tissue_display_dialog=dialog,
        apply_display=Mock(),
        apply_surface_styles=Mock(),
        apply_surfaces=Mock(),
    )
    MainWindow.fill_display(window, "skin")
    model_check, model_slider = window.display["brain"]
    coil_check, coil_slider = dialog.controls["brain"]

    MainWindow.show_tissue_display(window)
    app.processEvents()
    assert dialog.isVisible() and not dialog.isModal()
    initial_width = coil_slider.width()
    dialog.resize(760, 450)
    app.processEvents()
    assert coil_slider.width() > initial_width

    coil_check.setChecked(True)
    coil_slider.setValue(30)
    assert model_check.isChecked() and model_slider.value() == 30
    model_check.setChecked(False)
    model_slider.setValue(60)
    assert not coil_check.isChecked() and coil_slider.value() == 60
    assert window.apply_display.call_count == 2
    assert window.apply_surface_styles.call_count == 2
    window.apply_surfaces.assert_not_called()
    dialog.close()
    MainWindow.show_tissue_display(window)
    assert dialog.isVisible() and dialog.controls["brain"][1].value() == 60

    window.model.names = ["skin", "csf"]
    MainWindow.fill_display(window, "skin")
    assert dialog.isVisible()
    assert list(dialog.controls) == ["skin", "csf"]
    dialog.controls["csf"][0].setChecked(True)
    assert window.display["csf"][0].isChecked()
    dialog.close()


def test_incident_preview_preserves_pickable_surfaces():
    from vedo import Mesh

    from bemfmm.gui.viewport import Viewport

    mesh = Mesh([np.eye(3), np.array([[0, 1, 2]])]).color("#888888")
    viewport = object.__new__(Viewport)
    viewport.surfaces = {"skin": mesh}
    viewport.surface_colors = {"skin": "#888888"}
    viewport.surface_normal_outward = {}
    viewport.normal_orientation = False
    viewport.incident_values = {}
    viewport.incident_bar = None
    viewport.incident_cmap = "viridis"
    viewport.text_color = "black"
    viewport.plt = Mock()
    viewport.render = Mock()

    viewport.show_incident_field({"skin": np.array([2.0])})

    assert viewport.surfaces["skin"] is mesh
    assert mesh.actor.GetVisibility()
    assert mesh.actor.GetMapper().GetScalarVisibility()
    np.testing.assert_array_equal(mesh.celldata["incident_E"], [2.0])

    before = mesh.actor.GetMapper().GetLookupTable().GetTableValue(0)
    viewport.set_incident_colormap("plasma")
    after = mesh.actor.GetMapper().GetLookupTable().GetTableValue(0)
    assert before != after
    np.testing.assert_array_equal(viewport.incident_values["skin"], [2.0])

    viewport.clear_incident_field()

    assert not mesh.actor.GetMapper().GetScalarVisibility()


def test_viewport_toggles_normal_orientation_colors():
    from vedo import Mesh

    from bemfmm.gui.viewport import Viewport

    points = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])
    faces = np.array([[0, 1, 2], [0, 2, 1]])
    mesh = Mesh([points, faces]).color("#888888")

    viewport = object.__new__(Viewport)
    viewport.surfaces = {"sphere": mesh}
    viewport.surface_colors = {"sphere": "#888888"}
    viewport.surface_normal_outward = {}
    viewport.normal_orientation = False
    viewport.incident_values = {}
    viewport.render = lambda: None

    viewport.set_normal_orientation(True)

    np.testing.assert_array_equal(mesh.celldata["normal_outward"], [1, 0])
    assert mesh.actor.GetMapper().GetScalarVisibility()

    viewport.set_normal_orientation(False)

    assert not mesh.actor.GetMapper().GetScalarVisibility()


def test_viewport_toggles_triangle_edges():
    from vedo import Mesh

    from bemfmm.gui.viewport import Viewport

    mesh = Mesh([np.eye(3), np.array([[0, 1, 2]])])
    viewport = object.__new__(Viewport)
    viewport.surfaces = {"sphere": mesh}
    viewport.triangle_edges = False
    viewport.edge_color = (0.46, 0.43, 0.42)
    viewport.render = lambda: None

    viewport.set_triangle_edges(True)

    prop = mesh.actor.GetProperty()
    assert prop.GetEdgeVisibility()
    assert tuple(prop.GetEdgeColor()) == viewport.edge_color
    assert prop.GetLineWidth() == 1.0

    viewport.set_triangle_edges(False)

    assert not prop.GetEdgeVisibility()


def test_runner_names_the_signal_that_killed_the_solver():
    runner = SolveRunner()
    runner.process = SimpleNamespace(deleteLater=lambda: None)
    runner.run_dir = "run"
    lines, results = [], []
    runner.output.connect(lines.append)
    runner.finished.connect(lambda *result: results.append(result))
    runner.on_finished(int(signal.SIGSEGV), QProcess.CrashExit)

    assert lines == ["The solver process crashed (SIGSEGV)"]
    assert results == [(False, "run")]
    assert crash_text(0xC0000005) == "code 0xc0000005"
