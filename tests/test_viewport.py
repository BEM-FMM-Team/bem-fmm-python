from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint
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
