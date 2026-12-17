from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtWidgets import QApplication
from vtkmodules.vtkRenderingCore import vtkCamera, vtkRenderer, vtkTextActor

from bemfmm.gui import viewport as viewport_module
from bemfmm.gui.viewport import VIEW_PRESETS, Viewport


def test_viewport_registers_camera_readout_without_legacy_renderer_api(monkeypatch):
    import vedo
    import vtkmodules.qt.QVTKRenderWindowInteractor as qt_vtk

    renderer = vtkRenderer()
    renderer_api = SimpleNamespace(AddViewProp=renderer.AddViewProp)
    camera = vtkCamera()
    plotter = Mock()
    plotter.camera = camera
    plotter.renderer = renderer_api
    monkeypatch.setattr(vedo, "Plotter", lambda **kwargs: plotter)
    monkeypatch.setattr(vedo, "settings", SimpleNamespace())
    monkeypatch.setattr(qt_vtk, "QVTKRenderWindowInteractor", lambda parent: Mock())
    monkeypatch.setattr(viewport_module, "QVBoxLayout", lambda parent: Mock())
    monkeypatch.setattr(viewport_module, "MouseFilter", lambda viewport: Mock())

    viewport = Viewport(Mock())

    assert renderer.HasViewProp(viewport.camera_readout)
    assert not viewport.camera_readout.GetVisibility()


def test_mesh_drag_moves_group_and_commits_on_release():
    from vtkmodules.vtkRenderingCore import vtkActor

    app = QApplication.instance() or QApplication([])
    renderer = Mock()
    renderer.GetDisplayPoint.return_value = (0, 0, 0.5)
    renderer.GetWorldPoint.return_value = (0.025, 0.01, 0, 1)
    picker = Mock()
    picker.Pick.return_value = True
    picker.GetPickPosition.return_value = (0, 0, 0)
    actors = [vtkActor(), vtkActor()]
    viewport = Viewport.__new__(Viewport)
    viewport.plt = SimpleNamespace(renderer=renderer)
    viewport.mesh_box = object()
    viewport.mesh_drag = None
    viewport.mesh_drag_picker = picker
    viewport.mesh_drag_commit = Mock()
    viewport.mesh_box_visibility = {"a": True, "b": False}
    viewport.surfaces = {
        "a": SimpleNamespace(actor=actors[0]),
        "b": SimpleNamespace(actor=actors[1]),
    }
    viewport.render = Mock()
    viewport._display = lambda event: event.pos
    press = SimpleNamespace(
        type=lambda: QEvent.MouseButtonPress, button=lambda: Qt.LeftButton, pos=(0, 0)
    )
    move = SimpleNamespace(type=lambda: QEvent.MouseMove, pos=(25, 10))
    release = SimpleNamespace(
        type=lambda: QEvent.MouseButtonRelease,
        button=lambda: Qt.LeftButton,
        pos=(25, 10),
    )
    assert viewport._on_mesh_mouse(press)
    assert viewport._on_mesh_mouse(move)
    assert actors[0].GetUserMatrix().GetElement(0, 3) != 0
    assert actors[0].GetUserMatrix().GetElement(0, 3) == actors[
        1
    ].GetUserMatrix().GetElement(0, 3)
    assert viewport._on_mesh_mouse(release)
    app.processEvents()
    delta = viewport.mesh_drag_commit.call_args.args[0]
    assert delta[0, 3] != 0
    np.testing.assert_allclose(delta[:3, :3], np.eye(3))


@pytest.mark.parametrize(
    ("angle_delta", "pixel_delta", "factor"),
    [(120, 0, 1.1), (-120, 0, 1 / 1.1), (0, 60, 1.1**0.5)],
)
def test_wheel_zoom_uses_qt_scroll_delta(angle_delta, pixel_delta, factor):
    camera = Mock()
    renderer = Mock()
    viewport = Viewport.__new__(Viewport)
    viewport.plt = SimpleNamespace(camera=camera, renderer=renderer)
    viewport.render = Mock()
    event = SimpleNamespace(
        type=lambda: QEvent.Wheel,
        angleDelta=lambda: QPoint(0, angle_delta),
        pixelDelta=lambda: QPoint(0, pixel_delta),
    )

    assert viewport._on_mouse(event)

    camera.Dolly.assert_called_once_with(factor)
    renderer.ResetCameraClippingRange.assert_called_once_with()
    viewport.render.assert_called_once_with()


def test_pick_placement_surface_when_hidden_and_transparent():
    from vtkmodules.vtkRenderingCore import vtkActor

    actor = vtkActor()
    actor.SetVisibility(False)
    actor.GetProperty().SetOpacity(0)
    picker = Mock()

    def pick(*args):
        assert actor.GetVisibility()
        assert actor.GetProperty().GetOpacity() == 1
        return True

    picker.Pick.side_effect = pick
    picker.GetPickPosition.return_value = (1, 2, 3)
    viewport = Viewport.__new__(Viewport)
    viewport.pick_surface = actor
    viewport.picker = picker
    viewport.plt = SimpleNamespace(renderer=Mock())

    np.testing.assert_array_equal(viewport.pick_placement_surface(20, 30), [1, 2, 3])
    assert not actor.GetVisibility()
    assert actor.GetProperty().GetOpacity() == 0


@pytest.mark.parametrize(
    ("name", "position", "up"),
    [(name, *orientation) for name, orientation in VIEW_PRESETS.items()],
)
def test_view_preset_sets_camera_orientation(name, position, up):
    camera = Mock()
    renderer = Mock()
    viewport = Viewport.__new__(Viewport)
    viewport.plt = SimpleNamespace(camera=camera, renderer=renderer)
    viewport.render = Mock()

    viewport.view(name)

    camera.SetFocalPoint.assert_called_once_with(0, 0, 0)
    camera.SetPosition.assert_called_once_with(*position)
    camera.SetViewUp.assert_called_once_with(*up)
    renderer.ResetCamera.assert_called_once_with()
    viewport.render.assert_called_once_with()


@pytest.mark.parametrize(
    ("actor_name", "should_pick"),
    [("tissue:skin", True), ("tissue:brain", False), ("field:Emag", False)],
)
def test_point_pick_can_be_limited_to_a_surface(actor_name, should_pick):
    viewport = Viewport.__new__(Viewport)
    viewport.press2d = (10, 20)
    viewport.mesh_box = None
    viewport.target_surface = None
    viewport.point_pick = True
    viewport.point_pick_surface = "skin"
    viewport.on_point = Mock()
    viewport.on_select = Mock()
    event = SimpleNamespace(
        picked2d=(10, 20),
        picked3d=(1.0, 2.0, 3.0),
        actor=SimpleNamespace(name=actor_name),
    )
    viewport.plt = SimpleNamespace(
        interactor=SimpleNamespace(GetEventPosition=lambda: (10, 20)),
        fill_event=Mock(return_value=event),
    )

    viewport._on_release()

    if should_pick:
        viewport.on_point.assert_called_once()
    else:
        viewport.on_point.assert_not_called()
    viewport.on_select.assert_not_called()


@pytest.mark.parametrize(
    ("azimuth", "altitude", "zoom", "parallel"),
    [
        (35, 40, 2.5, False),
        (-120, -30, 0.4, False),
        (55, 90, 1.2, False),
        (-70, -90, 3, False),
        (10, 25, 2, True),
    ],
)
def test_camera_settings_round_trip(azimuth, altitude, zoom, parallel):
    camera = vtkCamera()
    camera.SetFocalPoint(1, 2, 3)
    camera.SetPosition(1, 2, 7)
    camera.SetParallelProjection(parallel)
    viewport = Viewport.__new__(Viewport)
    viewport.plt = SimpleNamespace(camera=camera, renderer=Mock())
    viewport.reference_distance = 4
    viewport.reference_parallel_scale = 3
    viewport.camera_readout = vtkTextActor()
    viewport.render = Mock()
    camera.AddObserver("ModifiedEvent", viewport._update_camera_readout)

    viewport.set_camera_settings(azimuth, altitude, zoom)

    np.testing.assert_allclose(viewport.camera_settings(), [azimuth, altitude, zoom])
    np.testing.assert_allclose(camera.GetFocalPoint(), [1, 2, 3])
    assert f"Zoom: {zoom:.5f}x" in viewport.camera_readout.GetInput()
    viewport.plt.renderer.ResetCameraClippingRange.assert_called_once()


def test_camera_readout_tracks_camera_changes_and_visibility():
    camera = vtkCamera()
    camera.SetPosition(2, 0, 0)
    viewport = Viewport.__new__(Viewport)
    viewport.plt = SimpleNamespace(camera=camera)
    viewport.reference_distance = 2
    viewport.reference_parallel_scale = 1
    viewport.camera_readout = vtkTextActor()
    viewport.render = Mock()
    camera.AddObserver("ModifiedEvent", viewport._update_camera_readout)

    viewport.show_camera_readout(True)
    camera.SetPosition(0, 1, 0)

    assert viewport.camera_readout.GetVisibility()
    assert "Azimuth: 90.00 deg" in viewport.camera_readout.GetInput()
    assert "Zoom: 2.00000x" in viewport.camera_readout.GetInput()
    viewport.show_camera_readout(False)
    assert not viewport.camera_readout.GetVisibility()


def test_reset_sets_zoom_reference_without_changing_preset_behavior():
    renderer = vtkRenderer()
    camera = renderer.GetActiveCamera()
    viewport = Viewport.__new__(Viewport)
    viewport.plt = SimpleNamespace(camera=camera, renderer=renderer)
    viewport.reference_distance = camera.GetDistance()
    viewport.reference_parallel_scale = camera.GetParallelScale()
    viewport.camera_readout = vtkTextActor()
    viewport.render = Mock()
    camera.AddObserver("ModifiedEvent", viewport._update_camera_readout)

    viewport.reset_view()
    np.testing.assert_allclose(camera.GetFocalPoint(), [0, 0, 0])
    assert viewport.camera_settings()[2] == pytest.approx(1)
    assert "Zoom: 1.00000x" in viewport.camera_readout.GetInput()

    reference = viewport.reference_distance
    viewport.view("front")
    assert viewport.reference_distance == reference
    viewport.set_camera_settings(45, 30, 2)
    np.testing.assert_allclose(viewport.camera_settings(), [45, 30, 2])
    np.testing.assert_allclose(camera.GetFocalPoint(), [0, 0, 0])
