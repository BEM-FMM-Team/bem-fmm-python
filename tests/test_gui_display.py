import time
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QGridLayout, QWidget

from bemfmm.gui.dialogs import SettingsDialog, TissueDisplayDialog
from bemfmm.gui.field_display import (
    AUTO_COLOR_PERCENTILES,
    charge_density_display_scale,
    compute_incident_fields,
    percentile_color_limits,
    run_incident_request,
    save_incident_request,
    selected_result_values,
)
from bemfmm.gui.main_window import MainWindow
from bemfmm.gui.settings import Settings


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


def test_incident_preview_matches_solver_rhs_for_multiple_coils(sphere, tmp_path):
    from bemfmm.coils import default_coil
    from bemfmm.solvers.tms import coil_rhs

    first, second = default_coil(), default_coil()
    second.dIdt *= -0.35
    second.place(second.com + np.array([0.01, 0, 0]))
    coils = [first, second]
    _, incident = coil_rhs(sphere, coils)
    surfaces = {name: sphere.surface(name) for name in ("skin", "brain")}
    request, response = tmp_path / "input.npz", tmp_path / "output.npz"
    save_incident_request(request, list(surfaces.values()), coils)
    run_incident_request(request, response)
    with np.load(response) as result:
        values = [result[f"field{i}"] for i in range(len(surfaces))]
    for name, value in zip(surfaces, values):
        # FMM's approximation depends on the set of target vertices.
        np.testing.assert_allclose(
            value, np.linalg.norm(incident[sphere.facets(name)], axis=1), rtol=0.05
        )


def test_incident_field_sums_vectors_before_taking_magnitude(monkeypatch):
    from bemfmm.solvers import tms

    fields = {
        1: np.array([[3.0, 0, 0], [0, 3.0, 0], [0, 0, 3.0]]),
        2: np.array([[-3.0, 0, 0], [0, -3.0, 0], [0, 0, -3.0]]),
    }
    monkeypatch.setattr(
        tms, "inc_field_electric", lambda coil, P, dIdt, prec: fields[coil.dIdt]
    )
    coils = [SimpleNamespace(dIdt=1), SimpleNamespace(dIdt=2)]
    values = compute_incident_fields([(np.eye(3), np.array([[0, 1, 2]]))], coils)
    np.testing.assert_array_equal(values[0], [0.0])


def test_incident_preview_discards_old_model_and_schedules_latest():
    current_model, old_model = object(), object()
    coil = object()
    window = SimpleNamespace(
        incident_job=SimpleNamespace(coil_ids=(id(coil),)),
        incident_generation=2,
        model=current_model,
        stim=SimpleNamespace(coils={"0": coil}),
        display={"skin": (SimpleNamespace(isChecked=lambda: True), None)},
        viewport=Mock(),
        incident_timer=Mock(),
        incident_field_active=lambda: True,
        incident_drag_deferred=lambda: False,
        settings={"incident_live_drag": True},
    )

    MainWindow.incident_field_finished(window, 1, old_model, {"skin": [1]}, None)

    window.viewport.show_incident_field.assert_not_called()
    window.incident_timer.start.assert_called_once_with(0)


def test_incident_preview_does_not_postpone_updates_during_drag():
    timer = Mock()
    timer.isActive.return_value = True
    window = SimpleNamespace(
        incident_generation=1,
        incident_job=None,
        incident_timer=timer,
        incident_field_active=lambda: True,
        incident_drag_deferred=lambda: False,
        statusBar=lambda: Mock(),
    )

    MainWindow.request_incident_field(window)

    timer.start.assert_not_called()
    assert window.incident_generation == 2


def test_incident_preview_failure_disables_preview_and_reports_error(monkeypatch):
    warning = Mock()
    monkeypatch.setattr("bemfmm.gui.main_window.QMessageBox.warning", warning)
    window = SimpleNamespace(
        incident_job=SimpleNamespace(coil_ids=()),
        incident_generation=1,
        incident_field_active=lambda: True,
        ui=SimpleNamespace(incidentFieldCheck=Mock()),
        statusBar=lambda: Mock(),
    )

    MainWindow.incident_field_finished(window, 1, object(), None, "worker failed")

    window.ui.incidentFieldCheck.setChecked.assert_called_once_with(False)
    warning.assert_called_once_with(
        window, "Incident E-field preview failed", "worker failed"
    )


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


def test_incident_preview_updates_while_a_previous_job_runs(tmp_path, app):
    from bemfmm.coils import default_coil

    class Controller(QObject):
        incident_field_active = MainWindow.incident_field_active
        incident_drag_deferred = MainWindow.incident_drag_deferred
        request_incident_field = MainWindow.request_incident_field
        start_incident_field = MainWindow.start_incident_field
        incident_field_finished = MainWindow.incident_field_finished
        incident_process_finished = MainWindow.incident_process_finished
        incident_process_error = MainWindow.incident_process_error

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
    window.model = SimpleNamespace(surface=lambda name: (points, triangles))
    coil = default_coil()
    initial_didt = coil.dIdt
    window.stim = SimpleNamespace(coils={"0": coil})
    window.display = {"skin": (SimpleNamespace(isChecked=lambda: True), None)}
    window.viewport = Mock(available=True)
    window.settings = {"incident_live_drag": True}
    window.incident_coil_dragging = False
    window.status = Mock()
    window.incident_generation = 0
    window.incident_job = None
    window.temp_dir = tmp_path
    window.incident_timer = QTimer()
    window.incident_timer.setSingleShot(True)
    window.incident_timer.timeout.connect(window.start_incident_field)

    window.request_incident_field()
    deadline = time.monotonic() + 30
    while window.incident_job is None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert window.incident_job is not None
    coil.dIdt = initial_didt * 2
    window.request_incident_field()
    while (
        window.viewport.show_incident_field.call_count < 2
        and time.monotonic() < deadline
    ):
        app.processEvents()
        time.sleep(0.005)
    assert window.viewport.show_incident_field.call_count == 2
    first = window.viewport.show_incident_field.call_args_list[0].args[0]["skin"]
    second = window.viewport.show_incident_field.call_args_list[1].args[0]["skin"]
    np.testing.assert_allclose(second, 2 * first)


def test_drag_completion_defers_preview_even_if_old_job_finishes():
    coil = object()
    timer = Mock()
    timer.isActive.return_value = False
    status = Mock()
    window = SimpleNamespace(
        incident_generation=1,
        incident_job=SimpleNamespace(coil_ids=(id(coil),)),
        incident_coil_dragging=False,
        settings={"incident_live_drag": False},
        incident_timer=timer,
        incident_field_active=lambda: True,
        viewport=Mock(drag_key="coil:0"),
        stim=SimpleNamespace(
            coils={"0": coil}, begin_coil_drag=Mock(), end_coil_drag=Mock()
        ),
        display={"skin": (SimpleNamespace(isChecked=lambda: True), None)},
        ui=SimpleNamespace(
            coilEditor=Mock(),
            electrodeEditor=Mock(),
            coilList=Mock(),
            electrodeList=Mock(),
        ),
        discrete_edit=Mock(),
        current_id=Mock(return_value=None),
        refresh_coil_editor=Mock(),
        refresh_electrode_editor=Mock(),
        statusBar=lambda: status,
    )
    window.incident_drag_deferred = lambda: MainWindow.incident_drag_deferred(window)
    window.request_incident_field = lambda: MainWindow.request_incident_field(window)

    MainWindow.drag_begin(window)
    window.stim.begin_coil_drag.assert_called_once_with("0")
    window.request_incident_field()
    window.request_incident_field()
    MainWindow.incident_field_finished(window, 1, object(), {"skin": [1]}, None)

    window.viewport.show_incident_field.assert_not_called()
    timer.start.assert_not_called()

    MainWindow.drag_end(window)

    window.stim.end_coil_drag.assert_called_once_with()
    timer.start.assert_called_once_with(50)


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
