import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from bemfmm import softgl


def run(tissue_index=None, setup=None, no_3d=False, mode=None, project=None):
    # before anything imports vtk, bemfmm.project and bemfmm.lib do too
    if not no_3d:
        no_3d = not softgl.setup()

    from bemfmm.lib import get_asset_path
    from bemfmm.project import Project

    if project is not None:
        try:
            project = Project.load(project)
        except (OSError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1

    if not no_3d:
        prefer_x11()
    windows_app_id()
    app = QApplication.instance() or QApplication(sys.argv)
    platform = app.platformName()
    if not no_3d and sys.platform.startswith("linux") and platform != "xcb":
        # the qt window is not an X window, vtk ends the process on it
        print(
            f"-- qt runs on {platform}, vtk needs an X window, "
            "starting without the 3D view --"
        )
        if platform.startswith("wayland") and os.environ.get("DISPLAY"):
            print("qt's xcb plugin is missing a library, usually libxcb-cursor0,")
            print("QT_DEBUG_PLUGINS=1 shows which")
        no_3d = True
    app.setApplicationName("BEM-FMM")
    app.setOrganizationName("BEM-FMM Team")
    app.setWindowIcon(QIcon(str(get_asset_path("icon.png"))))
    app.setStyle("Fusion")

    from .main_window import MainWindow

    if project is None and not tissue_index and not setup:
        project = ask_project()
    window = MainWindow(tissue_index, setup, no_3d, mode, project)
    window.show()

    # the run scripts start again without the 3D view when this file is
    # missing after a failed start
    ready_file = os.environ.get("BEMFMM_READY_FILE")
    if ready_file:
        QTimer.singleShot(0, lambda: mark_ready(window, ready_file))

    return app.exec()


def prefer_x11():
    # vtk draws into an X window on linux. On a wayland session qt makes
    # wayland windows, also when QT_QPA_PLATFORM asks for wayland or
    # wayland-egl, so it is pointed at XWayland and only falls back to wayland
    # when its xcb plugin cannot load. Other QT_QPA_PLATFORM values are kept
    if not sys.platform.startswith("linux") or not os.environ.get("DISPLAY"):
        return
    if os.environ.get("QT_QPA_PLATFORM", "wayland").startswith("wayland"):
        os.environ["QT_QPA_PLATFORM"] = "xcb;wayland"


def windows_app_id() -> None:
    # without an app id of its own windows shows the taskbar button with
    # python's icon instead of the window icon
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BEM-FMM")


def ask_project():
    # the project to start with, None for the last one
    from .dialogs import ProjectDialog
    from .settings import Settings

    settings = Settings()
    if not settings["ask_project"]:
        return None
    dialog = ProjectDialog(settings)
    return dialog.project if dialog.exec() else None


def mark_ready(window, path):
    # one render of the shown window first, that is where a broken OpenGL fails
    window.viewport.render()
    Path(path).touch()
