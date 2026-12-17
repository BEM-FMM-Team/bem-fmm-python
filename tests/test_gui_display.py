import time
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from PySide6.QtCore import QObject, QPoint, QPointF, QTimer, Qt
from PySide6.QtGui import QPalette, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QWidget,
)

from bemfmm.gui.dialogs import (
    SettingsDialog,
    SliceTissueDialog,
    TissueDisplayDialog,
    new_project_from_surfaces,
)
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


@pytest.mark.parametrize(
    "kind", ["Nested surfaces", "Non-nested surfaces (shared interfaces)"]
)
def test_new_project_selects_model_type(app, monkeypatch, tmp_path, kind):
    from bemfmm.gui import dialogs

    choices = iter([(kind, True), ("skin", True)])
    monkeypatch.setattr(dialogs.QInputDialog, "getItem", lambda *args: next(choices))
    monkeypatch.setattr(
        dialogs.QFileDialog,
        "getOpenFileNames",
        lambda *args: (["skin.stl", "muscle.stl"], ""),
    )
    monkeypatch.setattr(dialogs, "empty_folder", lambda *args: tmp_path)
    monkeypatch.setattr(dialogs.QMessageBox, "warning", lambda *args: None)
    monkeypatch.setattr(
        dialogs.QMessageBox, "question", lambda *args: dialogs.QMessageBox.Yes
    )
    make = Mock(return_value=("project", []))
    monkeypatch.setattr(dialogs, "new_project", make)
    assert new_project_from_surfaces(None) == "project"
    make.assert_called_once_with(
        tmp_path,
        ["skin.stl", "muscle.stl"],
        skin="skin" if kind.startswith("Non") else "",
        shared_interfaces=kind.startswith("Non"),
        smooth_nonmanifold=True,
    )


def test_slice_tissue_dialog_selects_outlines_and_labels_independently(app):
    dialog = SliceTissueDialog(["skin", "brain"], {"skin"}, {"brain"})
    assert dialog.hidden() == ({"skin"}, {"brain"})
    dialog.controls["skin"][0].setChecked(True)
    dialog.controls["skin"][1].setChecked(False)
    dialog.controls["brain"][0].setChecked(False)
    assert dialog.hidden() == ({"brain"}, {"skin", "brain"})
    dialog.set_all(0, False)
    dialog.set_all(1, True)
    assert dialog.hidden() == ({"skin", "brain"}, set())


def test_default_conductivities_use_historical_defaults_for_shared_projects():
    shells = {
        "snm_Skull_cancellous": (0.01, "FreeSpace", "bone.stl"),
        "Hippocampus": (0.1, "FreeSpace", "brain.stl"),
        "unknown": (0.7, "FreeSpace", "other.stl"),
    }
    status = Mock()
    window = SimpleNamespace(
        project=SimpleNamespace(deduplicate_interfaces=True),
        read_tissue_table=lambda: shells,
        shells=shells,
        commit_tissues=Mock(),
        statusBar=lambda: status,
    )
    MainWindow.default_conductivities(window)
    updated = window.commit_tissues.call_args.args[0]
    assert updated["snm_Skull_cancellous"][0] == 0.0804595
    assert updated["Hippocampus"][0] == 0.419055
    assert updated["unknown"][0] == 0.7
    assert "unknown" in status.showMessage.call_args.args[0]


def test_project_smoothing_persists_and_reloads(app, tmp_path):
    from bemfmm.project import Project, copy_project, sphere_project

    project = copy_project(sphere_project(), tmp_path / "sphere")
    original = project.model()
    window = SimpleNamespace(
        project=project,
        model=original,
        runner=SimpleNamespace(running=False),
        index_dirty=False,
        ui=SimpleNamespace(smoothProjectCheck=Mock()),
        apply_model=Mock(),
        show_project=Mock(),
    )
    MainWindow.set_project_smoothing(window, True)

    assert Project.load(project.root).smooth_nonmanifold
    assert window.project.smooth_nonmanifold
    path = window.apply_model.call_args.args[0]
    smoothed = window.apply_model.call_args.kwargs["model"]
    assert path == original.index_path
    assert smoothed.smooth_nonmanifold
    assert not np.array_equal(smoothed.P, original.P)
    window.model = smoothed
    MainWindow.set_project_smoothing(window, False)
    assert not Project.load(project.root).smooth_nonmanifold
    np.testing.assert_array_equal(
        window.apply_model.call_args.kwargs["model"].P, original.P
    )


def test_project_smoothing_load_failure_preserves_project(app, tmp_path, monkeypatch):
    from bemfmm.project import Project, copy_project, sphere_project

    project = copy_project(sphere_project(), tmp_path / "sphere")
    monkeypatch.setattr(Project, "model", Mock(side_effect=ValueError("failed")))
    warning = Mock()
    monkeypatch.setattr("bemfmm.gui.main_window.QMessageBox.warning", warning)
    window = SimpleNamespace(
        project=project,
        model=SimpleNamespace(index_path=project.index_path),
        runner=SimpleNamespace(running=False),
        index_dirty=False,
        ui=SimpleNamespace(smoothProjectCheck=Mock()),
        apply_model=Mock(),
        show_project=Mock(),
    )
    MainWindow.set_project_smoothing(window, True)
    assert not Project.load(project.root).smooth_nonmanifold
    assert window.project is project
    window.apply_model.assert_not_called()
    warning.assert_called_once()


def test_solver_keeps_project_smoothing_for_saved_external_index(tmp_path):
    from bemfmm.model import read_index, sphere_index
    from bemfmm.project import Project

    run = tmp_path / "run"
    run.mkdir()
    project = Project(tmp_path, smooth_nonmanifold=True)
    window = SimpleNamespace(
        index_file=sphere_index(),
        index_dirty=False,
        project=project,
        applied_shells=read_index(sphere_index()),
    )
    index = MainWindow.solver_index(window, run)
    assert index == str(run / "tissue_index.yaml")
    assert Project.load(run).smooth_nonmanifold


def test_solver_snapshots_transformed_project(tmp_path):
    from bemfmm.model import read_index, sphere_index
    from bemfmm.project import Project

    run = tmp_path / "run"
    run.mkdir()
    matrix = np.eye(4)
    matrix[0, 3] = 0.01
    project = Project(
        sphere_index().parent,
        index=sphere_index().name,
        transforms={"skin": matrix.tolist()},
    )
    window = SimpleNamespace(
        index_file=project.index_path,
        index_dirty=False,
        project=project,
        applied_shells=read_index(project.index_path),
    )
    assert MainWindow.solver_index(window, run) == str(run / "tissue_index.yaml")
    assert Project.load(run).transforms == project.transforms


def test_mesh_transform_dialog_requires_enablement_and_welded_selection(
    app, monkeypatch
):
    from bemfmm.gui.mesh_transform import MeshTransformDialog

    warning = Mock()
    monkeypatch.setattr("bemfmm.gui.mesh_transform.QMessageBox.warning", warning)
    window = QMainWindow()
    window.model = SimpleNamespace(
        names=["a", "b", "c"],
        vertex_membership=np.array([[1, 1, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], bool),
        surface=lambda name: (np.array([[0, 0, 0], [2, 0, 0]]), None),
    )
    window.viewport = Mock()
    window.project = SimpleNamespace(tissue_groups={})
    window.move_meshes = Mock(return_value=True)
    dialog = MeshTransformDialog(window)
    assert not dialog.enabled.isChecked()
    assert not dialog.apply_button.isEnabled()
    dialog.tissues.item(0).setCheckState(Qt.Checked)
    dialog.enabled.setChecked(True)
    assert not dialog.enabled.isChecked()
    warning.assert_called_once()
    dialog.tissues.item(1).setCheckState(Qt.Checked)
    dialog.enabled.setChecked(True)
    assert dialog.apply_button.isEnabled()
    dialog.mode.setCurrentIndex(1)
    dialog.boxes[2].setValue(90)
    dialog.apply_increment()
    names, delta = window.move_meshes.call_args.args
    assert names == ["a", "b"]
    np.testing.assert_allclose(delta @ [1, 0, 0, 1], [1, 0, 0, 1], atol=1e-12)
    np.testing.assert_allclose(delta @ [2, 0, 0, 1], [1, 1, 0, 1], atol=1e-12)
    dialog.close()


def test_mesh_transform_select_all_and_group(app):
    from bemfmm.gui.mesh_transform import MeshTransformDialog

    window = QMainWindow()
    window.model = SimpleNamespace(
        names=["a", "b", "c"],
        vertex_membership=np.eye(3, dtype=bool),
        surface=lambda name: (np.array([[0, 0, 0], [1, 0, 0]]), None),
    )
    window.viewport = Mock()
    window.project = SimpleNamespace(tissue_groups={"pair": ["a", "c"]})
    dialog = MeshTransformDialog(window)
    next(
        button
        for button in dialog.findChildren(QPushButton)
        if button.text() == "Select all"
    ).click()
    assert dialog.selected_names() == ["a", "b", "c"]
    dialog.group.activated.emit(1)
    assert dialog.selected_names() == ["a", "c"]
    dialog.close()


def test_missing_group_members_are_not_partially_selected(app, monkeypatch):
    from bemfmm.gui.mesh_transform import MeshTransformDialog

    window = QMainWindow()
    window.model = SimpleNamespace(names=["skin"])
    window.viewport = Mock()
    window.project = SimpleNamespace(tissue_groups={"old": ["skin", "missing"]})
    warning = Mock()
    monkeypatch.setattr("bemfmm.gui.mesh_transform.QMessageBox.warning", warning)
    dialog = MeshTransformDialog(window)
    dialog.group.activated.emit(1)
    assert dialog.selected_names() == []
    warning.assert_called_once()
    dialog.close()


def test_tissue_groups_persist_copy_and_control_display(app, tmp_path, monkeypatch):
    from bemfmm.gui.tissue_groups import TissueGroupsDialog
    from bemfmm.project import Project, copy_project, sphere_project

    project = copy_project(sphere_project(), tmp_path / "sphere")
    window = QMainWindow()
    window.project = project
    window.model = SimpleNamespace(names=["skin", "bone", "csf", "brain"])
    window.display = {name: (QCheckBox(), None) for name in window.model.names}
    window.tissue_display_dialog = TissueDisplayDialog()
    window.tissue_display_dialog.set_tissues(
        {
            name: (checkbox, QSlider(Qt.Horizontal))
            for name, (checkbox, _) in window.display.items()
        }
    )
    dialog = TissueGroupsDialog(window)
    dialog.name.setText("inside")
    dialog.tissues.item(2).setCheckState(Qt.Checked)
    dialog.tissues.item(3).setCheckState(Qt.Checked)
    dialog.save_group()
    assert Project.load(project.root).tissue_groups == {"inside": ["csf", "brain"]}
    copied = copy_project(window.project, tmp_path / "copy")
    assert Project.load(copied.root).tissue_groups == {"inside": ["csf", "brain"]}
    display = window.tissue_display_dialog
    display.group_combo.setCurrentIndex(1)
    display.show_group(True)
    assert (
        window.display["csf"][0].isChecked() and window.display["brain"][0].isChecked()
    )
    assert not window.display["skin"][0].isChecked()
    dialog.show_selected(False)
    assert not window.display["csf"][0].isChecked()
    assert not window.display["brain"][0].isChecked()
    monkeypatch.setattr(
        "bemfmm.gui.tissue_groups.QMessageBox.question", lambda *args: QMessageBox.Yes
    )
    dialog.delete_group()
    assert Project.load(project.root).tissue_groups == {}
    dialog.close()
    display.close()


def test_tissue_group_save_failure_does_not_change_project(app, tmp_path, monkeypatch):
    from bemfmm.gui.tissue_groups import TissueGroupsDialog
    from bemfmm.project import Project

    project = Project(tmp_path)
    window = QMainWindow()
    window.project = project
    window.model = SimpleNamespace(names=["skin"])
    window.tissue_display_dialog = None
    monkeypatch.setattr(Project, "save", Mock(side_effect=OSError("disk full")))
    warning = Mock()
    monkeypatch.setattr("bemfmm.gui.tissue_groups.QMessageBox.warning", warning)
    dialog = TissueGroupsDialog(window)
    dialog.name.setText("group")
    dialog.tissues.item(0).setCheckState(Qt.Checked)
    dialog.save_group()
    assert window.project is project
    assert not project.tissue_groups
    warning.assert_called_once()
    dialog.close()


def test_moving_mesh_updates_saved_project_and_solver_model(app, tmp_path):
    from bemfmm.project import Project, copy_project, sphere_project

    project = copy_project(sphere_project(), tmp_path / "sphere")
    before = project.model()
    files = {path: path.read_bytes() for path in before.files}
    old_check, old_slider = QCheckBox(), QSlider()
    old_check.setChecked(True)
    old_slider.setValue(42)
    new_check, new_slider = QCheckBox(), QSlider()
    window = SimpleNamespace(
        project=project,
        model=before,
        runner=SimpleNamespace(running=False),
        index_dirty=False,
        index_file=project.index_path,
        display={"brain": (old_check, old_slider)},
        viewport=Mock(),
        apply_model=Mock(),
        show_project=Mock(),
    )
    window.apply_model.side_effect = lambda *args, **kwargs: setattr(
        window, "display", {"brain": (new_check, new_slider)}
    )
    delta = np.eye(4)
    delta[0, 3] = 0.001
    assert MainWindow.move_meshes(window, ["brain"], delta)
    saved = Project.load(project.root)
    np.testing.assert_allclose(saved.transforms["brain"], delta)
    after = saved.model()
    old_points, _ = before.surface("brain")
    new_points, _ = after.surface("brain")
    np.testing.assert_allclose(new_points, old_points + [0.001, 0, 0], atol=1e-12)
    np.testing.assert_allclose(after.surface("skin")[0], before.surface("skin")[0])
    assert all(path.read_bytes() == contents for path, contents in files.items())
    assert new_check.isChecked() and new_slider.value() == 42


def test_mesh_export_uses_model_coordinates_without_overwriting(
    app, monkeypatch, tmp_path
):
    import vedo
    from bemfmm.gui.mesh_transform import MeshTransformDialog

    points = np.array([[0, 0, 0], [0.01, 0, 0], [0, 0.02, 0]])
    faces = np.array([[0, 1, 2]])
    window = QMainWindow()
    window.model = SimpleNamespace(
        names=["skin"],
        vertex_membership=np.ones((3, 1), dtype=bool),
        surface=lambda name: (points, faces),
    )
    window.viewport = Mock()
    window.project = SimpleNamespace(tissue_groups={})
    monkeypatch.setattr(
        "bemfmm.gui.mesh_transform.QFileDialog.getExistingDirectory",
        lambda *args: str(tmp_path),
    )
    monkeypatch.setattr("bemfmm.gui.mesh_transform.QMessageBox.information", Mock())
    warning = Mock()
    monkeypatch.setattr("bemfmm.gui.mesh_transform.QMessageBox.warning", warning)
    dialog = MeshTransformDialog(window)
    dialog.tissues.item(0).setCheckState(Qt.Checked)
    dialog.export_meshes()
    path = tmp_path / "skin.stl"
    contents = path.read_bytes()
    np.testing.assert_allclose(vedo.Mesh(str(path)).vertices.max(axis=0), [10, 20, 0])
    dialog.export_meshes()
    warning.assert_called_once()
    assert path.read_bytes() == contents
    dialog.close()


def test_open_skin_editor_uses_applied_model(app, monkeypatch, tmp_path):
    from bemfmm.gui import deidentify_skin

    dialog = Mock()
    editor = Mock(return_value=dialog)
    monkeypatch.setattr(deidentify_skin, "DeidentifyDialog", editor)
    window = SimpleNamespace(
        project=SimpleNamespace(skin="scalp", transforms={}),
        model=SimpleNamespace(index_path=tmp_path / "applied.yaml"),
    )
    MainWindow.open_deidentify_skin(window)
    editor.assert_called_once_with(tmp_path / "applied.yaml", "scalp", parent=window)
    dialog.exec.assert_called_once()


def test_skin_editor_is_in_edit_model_menu(app):
    from bemfmm.gui.ui_main_window import Ui_MainWindow

    window = QMainWindow()
    ui = Ui_MainWindow()
    ui.setupUi(window)
    assert ui.menuEditModel.menuAction() in ui.menuEdit.actions()
    assert ui.actionDeidentifySkin in ui.menuEditModel.actions()
    assert ui.actionDeidentifySkin not in ui.menuFile.actions()
    assert not ui.actionDeidentifySkin.isEnabled()
    assert window.findChild(QPushButton, "deidentifySkinButton") is None


def test_mesh_transform_is_opened_from_edit_model_menu(app, monkeypatch, tmp_path):
    from bemfmm.project import copy_project, sphere_project

    monkeypatch.setenv("HOME", str(tmp_path))
    project = copy_project(sphere_project(), tmp_path / "sphere")
    window = MainWindow(tissue_index=project.index_path, no_3d=True)
    assert window.ui.menuEditModel.menuAction() in window.ui.menuEdit.actions()
    assert window.ui.actionMoveMeshes in window.ui.menuEditModel.actions()
    assert window.findChild(QPushButton, "moveMeshesButton") is None
    window.ui.sideTabs.setCurrentWidget(window.ui.stimulationTab)
    window.ui.actionMoveMeshes.trigger()
    assert window.ui.sideTabs.currentWidget() is window.ui.modelTab
    assert window.mesh_transform_dialog.isVisible()
    assert not window.mesh_transform_dialog.enabled.isChecked()
    window.mesh_transform_dialog.close()
    window.close()


def test_staged_removal_and_apply_update_display_lists(app, monkeypatch, tmp_path):
    from bemfmm.gui import theme
    from bemfmm.project import copy_project, sphere_project

    monkeypatch.setenv("HOME", str(tmp_path))
    project = copy_project(sphere_project(), tmp_path / "sphere")
    window = MainWindow(tissue_index=project.index_path, no_3d=True)
    window.resize(1100, 900)
    window.ui.sideTabs.setFixedWidth(400)
    window.show()
    app.processEvents()
    table = window.ui.tissueTable

    def remove_brain():
        row = next(
            i for i in range(table.rowCount()) if table.item(i, 0).text() == "brain"
        )
        table.selectRow(row)
        window.ui.removeTissueButton.click()

    assert window.ui.displayPendingLabel.isHidden()
    assert not window.ui.applyIndexButton.isEnabled()
    remove_brain()
    window.show_tissue_display()
    app.processEvents()
    assert window.index_dirty
    assert "brain" not in window.shells
    assert "brain" in window.model.names and "brain" in window.display
    assert "brain" in window.tissue_display_dialog.controls
    assert not window.ui.displayPendingLabel.isHidden()
    assert not window.tissue_display_dialog.pending_label.isHidden()
    assert window.ui.applyIndexButton.isEnabled()

    try:
        for name in ("light", "dark"):
            theme.apply(app, name)
            app.processEvents()
            assert (
                window.ui.applyIndexButton.palette().color(QPalette.Button).name()
                == theme.COLORS[name]["accent"]
            )
            for button in (
                window.ui.addTissueButton,
                window.ui.removeTissueButton,
                window.ui.defaultConductivityButton,
                window.ui.saveIndexButton,
                window.ui.applyIndexButton,
            ):
                assert button.width() >= button.sizeHint().width()
    finally:
        theme.apply(app, window.theme)

    window.undo_tissues(window.tissue_undo, window.tissue_redo)
    assert not window.index_dirty
    assert window.ui.displayPendingLabel.isHidden()
    assert window.tissue_display_dialog.pending_label.isHidden()
    assert not window.ui.applyIndexButton.isEnabled()
    remove_brain()
    window.ui.applyIndexButton.click()
    app.processEvents()
    assert "brain" not in window.model.names
    assert "brain" not in window.display
    assert "brain" not in window.tissue_display_dialog.controls
    assert window.ui.displayPendingLabel.isHidden()
    assert window.tissue_display_dialog.pending_label.isHidden()
    assert (project.root / "brain.stl").is_file()
    window.tissue_display_dialog.close()
    window.close()


def test_model_lists_have_room_and_project_details_expand(app, monkeypatch, tmp_path):
    from bemfmm.project import copy_project, sphere_project

    monkeypatch.setenv("HOME", str(tmp_path))
    project = copy_project(sphere_project(), tmp_path / "sphere")
    window = MainWindow(tissue_index=project.index_path, no_3d=True)
    window.resize(1100, 720)
    window.ui.sideTabs.setFixedWidth(400)
    window.show()
    app.processEvents()
    ui = window.ui
    assert ui.projectGroup.isHidden()
    assert ui.indexGroup.isHidden()
    assert ui.compactProjectName.text() == project.name
    assert ui.tissueTable.viewport().height() >= 120
    assert ui.displayScroll.viewport().height() >= 120
    ui.projectDetailsButton.click()
    app.processEvents()
    assert not ui.projectGroup.isHidden()
    assert not ui.indexGroup.isHidden()
    ui.projectDetailsButton.click()
    assert ui.projectGroup.isHidden()
    window.close()


def test_tissue_editor_shares_staged_edits_and_restores_table(
    app, monkeypatch, tmp_path
):
    from bemfmm.project import copy_project, sphere_project

    monkeypatch.setenv("HOME", str(tmp_path))
    project = copy_project(sphere_project(), tmp_path / "sphere")
    window = MainWindow(tissue_index=project.index_path, no_3d=True)
    window.show()
    app.processEvents()
    ui = window.ui
    table = ui.tissueTable
    initial_count = table.rowCount()
    observed = {}

    def edit_in_dialog():
        dialog = QApplication.activeModalWidget()
        observed["dialog"] = isinstance(dialog, QDialog)
        observed["table_height"] = table.viewport().height()
        table.selectRow(0)
        ui.removeTissueButton.click()
        observed["removed"] = table.rowCount()
        table.setFocus()
        app.processEvents()
        QTest.keyClick(table, Qt.Key_Z, Qt.ControlModifier)
        observed["undone"] = table.rowCount()
        QTest.keyClick(table, Qt.Key_Y, Qt.ControlModifier)
        observed["redone"] = table.rowCount()
        dialog.reject()

    assert ui.actionEditTissues in ui.menuEditModel.actions()
    ui.sideTabs.setCurrentWidget(ui.stimulationTab)
    QTimer.singleShot(0, edit_in_dialog)
    ui.actionEditTissues.trigger()
    app.processEvents()
    assert observed == {
        "dialog": True,
        "table_height": observed["table_height"],
        "removed": initial_count - 1,
        "undone": initial_count,
        "redone": initial_count - 1,
    }
    assert observed["table_height"] >= 350
    assert ui.sideTabs.currentWidget() is ui.modelTab
    assert ui.modelLayout.indexOf(ui.tissueGroup) >= 0
    assert not ui.tissueGroup.isHidden()
    assert window.index_dirty
    window.undo()
    assert table.rowCount() == initial_count
    assert not window.index_dirty

    def apply_in_dialog():
        dialog = QApplication.activeModalWidget()
        row = next(
            i for i in range(table.rowCount()) if table.item(i, 0).text() == "brain"
        )
        table.selectRow(row)
        ui.removeTissueButton.click()
        ui.applyIndexButton.click()
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close).click()

    QTimer.singleShot(0, apply_in_dialog)
    ui.actionEditTissues.trigger()
    assert "brain" not in window.model.names
    assert "brain" not in window.display
    assert not window.index_dirty
    assert ui.modelLayout.indexOf(ui.tissueGroup) >= 0
    window.close()


def test_conductivity_only_changes_by_typing(app, monkeypatch, tmp_path):
    from bemfmm.project import copy_project, sphere_project

    monkeypatch.setenv("HOME", str(tmp_path))
    project = copy_project(sphere_project(), tmp_path / "sphere")
    window = MainWindow(tissue_index=project.index_path, no_3d=True)
    window.show()
    app.processEvents()
    table = window.ui.tissueTable
    box = table.cellWidget(0, 1)
    original = box.value()
    for key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown):
        QTest.keyClick(box, key)
    row_count = table.rowCount()
    table.setRowCount(30)
    app.processEvents()
    wheel = QWheelEvent(
        QPointF(2, 2),
        QPointF(box.mapToGlobal(QPoint(2, 2))),
        QPoint(),
        QPoint(0, -120),
        Qt.NoButton,
        Qt.NoModifier,
        Qt.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(box, wheel)
    assert box.value() == original
    assert table.verticalScrollBar().value() > 0
    table.setRowCount(row_count)
    table.verticalScrollBar().setValue(0)
    assert not window.index_dirty
    box.lineEdit().selectAll()
    QTest.keyClicks(box.lineEdit(), "0.1234")
    QTest.keyClick(box.lineEdit(), Qt.Key_Return)
    assert box.value() == pytest.approx(0.1234)
    assert window.index_dirty
    window.close()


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
        project=SimpleNamespace(tissue_groups={}),
        index_dirty=False,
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
