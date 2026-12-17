"""
3D view used by the main window. Everything the gui draws goes through these
methods, NullViewport keeps the gui usable where OpenGL is not available
"""

import numpy as np
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout

from bemfmm.mesh.mesh_orientation import mesh_radial_alignment

TISSUE_COLORS = {
    "skin": "#e8c4a8",
    "bone": "#ede4cf",
    "skull": "#ede4cf",
    "csf": "#a9c8e8",
    "brain": "#9a9a9a",
    "gm": "#9a9a9a",
    "wm": "#f2f0ea",
    "cerebellum": "#b58f8f",
    "ventricles": "#6f9fd8",
}
FALLBACK_COLORS = ["#c7a17a", "#8fb3a3", "#b39ddb", "#e0b060", "#90a4ae"]

COIL_COLOR = "orange"

# pixels the mouse may move between press and release for a click, more is a
# camera drag
CLICK_TOLERANCE = 4
SELECTED_COLOR = "cyan"
NORMAL_INWARD_COLOR = "#e8b3c2"
NORMAL_OUTWARD_COLOR = "#f4c18b"
VIEW_EDGE_COLORS = {
    "light": (0.46, 0.43, 0.42),
    "dark": (0.68, 0.71, 0.74),
}

# background gradient and text color of the 3D view
VIEW_COLORS = {
    "light": ("#fbfcfc", "#d9dee2", "#1c2226"),
    "dark": ("#2b3137", "#15181b", "#d8dde1"),
}

VIEW_PRESETS = {
    "top": ((0, 0, 1), (0, 1, 0)),
    "bottom": ((0, 0, -1), (0, -1, 0)),
    "front": ((0, 1, 0), (0, 0, 1)),
    "back": ((0, -1, 0), (0, 0, 1)),
    "left": ((-1, 0, 0), (0, 0, 1)),
    "right": ((1, 0, 0), (0, 0, 1)),
}


def electrode_color(voltage):
    if voltage > 0:
        return "#c8372d"
    if voltage < 0:
        return "#2f5da8"
    return "grey"


class NullViewport:
    available = False

    def __init__(self, container, message=""):
        layout = QVBoxLayout(container)
        label = QLabel(message)
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
        label.setObjectName("noViewportLabel")
        layout.addWidget(label)

    def __getattr__(self, name):
        # every drawing call is a no-op
        return lambda *args, **kwargs: None


class Viewport:
    available = True

    def __init__(self, container):
        from vedo import Plotter, settings
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        from vtkmodules.vtkRenderingCore import vtkCellPicker, vtkTextActor

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        self.widget = QVTKRenderWindowInteractor(container)
        layout.addWidget(self.widget)

        top, bottom, self.text_color = VIEW_COLORS["light"]
        self.edge_color = VIEW_EDGE_COLORS["light"]
        self.plt = Plotter(qt_widget=self.widget, bg=top, bg2=bottom)
        settings.enable_default_keyboard_callbacks = False

        self.surfaces = {}
        self.surface_colors = {}
        self.surface_normal_outward = {}
        self.normal_orientation = False
        self.triangle_edges = False
        self.actors = {}
        self.arrows = {}
        self.hidden = set()  # kinds of meshes not shown, "coil" or "electrode"
        self.planes = []
        self.axes = None
        self.half = 0.1
        self.field = None
        self.scalar_bar = None
        self.incident_values = {}
        self.incident_bar = None
        self.incident_cmap = "viridis"
        self.size = 0.2
        self.mesh_box = None
        self.mesh_axes = None
        self.mesh_box_visibility = {}
        self.mesh_drag = None
        self.mesh_drag_picker = None
        self.mesh_drag_commit = None

        self.picker = vtkCellPicker()
        self.picker.PickFromListOn()
        self.pick_surface = None

        self.drag_key = None  # item being moved
        self.grab = None  # (key, x, y) of a press on an item
        self.target_surface = None
        self.target_marker = None

        self.on_drag_begin = None
        self.on_drag = None
        self.on_drag_end = None
        self.on_target = None
        self.on_select = None
        self.press2d = None

        self.handle = None  # arrow that drags the selected slice plane
        self.handle_length = 0.0
        self.handle_picker = vtkCellPicker()
        self.handle_picker.PickFromListOn()
        self.plane_grab = None  # (press position, handle direction on screen)
        self.point_pick = False
        self.point_pick_surface = None
        self.on_plane_drag_begin = None
        self.on_plane_drag = None
        self.on_plane_drag_end = None
        self.on_point = None

        self.plt.add_callback("LeftButtonPress", self._on_click)
        self.plt.show(interactive=False)
        self.reference_distance = self.plt.camera.GetDistance()
        self.reference_parallel_scale = self.plt.camera.GetParallelScale()
        self.camera_readout = vtkTextActor()
        self.camera_readout.SetPosition(10, 10)
        self.camera_readout.GetTextProperty().SetFontSize(16)
        self.camera_readout.GetTextProperty().SetColor(0.11, 0.13, 0.15)
        self.camera_readout.SetVisibility(False)
        self.plt.renderer.AddViewProp(self.camera_readout)
        self.plt.camera.AddObserver("ModifiedEvent", self._update_camera_readout)
        # Azimuth/elevation rotation keeps the view-up direction natural.
        self.plt.user_mode("Terrain")
        # presses on coils and electrodes are handled before vtk sees them
        self.mouse_filter = MouseFilter(self)
        self.widget.installEventFilter(self.mouse_filter)
        # the camera style grabs the mouse on press, so the button release only
        # reaches it and shows up here as the end of its interaction
        style = self.plt.interactor.GetInteractorStyle()
        style.AddObserver("EndInteractionEvent", self._on_release)

    def render(self):
        self.plt.render()

    def set_theme(self, name):
        top, bottom, self.text_color = VIEW_COLORS[name]
        self.edge_color = VIEW_EDGE_COLORS[name]
        self.plt.background(top, bottom)
        self.camera_readout.GetTextProperty().SetColor(
            *((0.11, 0.13, 0.15) if name == "light" else (0.85, 0.87, 0.88))
        )
        if self.surfaces:
            self._set_axes()
        if self.triangle_edges:
            for mesh in self.surfaces.values():
                self._set_triangle_edges(mesh)
        for arrow in self.arrows.values():
            arrow.color(self.text_color)
        self.render()

    def save_image(self, path):
        self.plt.screenshot(str(path))

    # head model
    def set_surfaces(self, surfaces, visible=(), colors=None):
        from vedo import Mesh

        colors = colors or {}
        self.clear_incident_field()
        for mesh in self.surfaces.values():
            self.plt.remove(mesh)
        self.clear_field()

        self.surfaces = {}
        self.surface_colors = {}
        self.surface_normal_outward = {}
        for i, (name, (P, t)) in enumerate(surfaces.items()):
            color = colors.get(
                name,
                TISSUE_COLORS.get(
                    name.lower(), FALLBACK_COLORS[i % len(FALLBACK_COLORS)]
                ),
            )
            if isinstance(color, list):
                color = tuple(color)
            mesh = Mesh([P, t]).color(color).lighting("default")
            mesh.name = f"tissue:{name}"
            mesh.actor.SetVisibility(name in visible)
            if self.triangle_edges:
                self._set_triangle_edges(mesh)
            self.surfaces[name] = mesh
            self.surface_colors[name] = color
            self.plt.add(mesh)

        if self.normal_orientation:
            self._apply_normal_orientation()

        P = np.vstack([P for P, _ in surfaces.values()])
        half = np.max(np.abs(P)) if len(P) else 0.1
        # round up to 20 mm so the ticks land on whole 10 mm steps
        self.half = np.ceil(half * 50) / 50
        self.size = 2.5 * self.half
        self._set_axes()
        self.reset_view()

    def clear_mesh_transform(self):
        if self.mesh_box is None:
            return
        self.mesh_box.Off()
        self.mesh_box = None
        self.mesh_drag = None
        self.mesh_drag_picker = None
        self.mesh_drag_commit = None
        if self.mesh_axes is not None:
            self.plt.renderer.RemoveActor(self.mesh_axes)
            self.mesh_axes = None
        for name, visible in self.mesh_box_visibility.items():
            if name in self.surfaces:
                self.surfaces[name].actor.SetUserMatrix(None)
                self.surfaces[name].actor.SetVisibility(visible)
        self.mesh_box_visibility = {}
        self.render()

    def set_mesh_transform(self, names, minimum, maximum, rotate, on_commit):
        from PySide6.QtCore import QTimer
        from vtkmodules.vtkCommonTransforms import vtkTransform
        from vtkmodules.vtkInteractionWidgets import vtkBoxWidget
        from vtkmodules.vtkRenderingAnnotation import vtkAxesActor
        from vtkmodules.vtkRenderingCore import vtkCellPicker

        self.clear_mesh_transform()
        self.mesh_box_visibility = {
            name: self.surfaces[name].actor.GetVisibility() for name in names
        }
        for name in names:
            self.surfaces[name].actor.SetVisibility(True)
        box = vtkBoxWidget()
        self.mesh_box = box
        box.SetInteractor(self.plt.interactor)
        box.SetCurrentRenderer(self.plt.renderer)
        box.SetPlaceFactor(1)
        box.SetTranslationEnabled(not rotate)
        box.SetRotationEnabled(rotate)
        box.ScalingEnabledOff()
        if not rotate:
            self.mesh_drag_picker = vtkCellPicker()
            self.mesh_drag_picker.PickFromListOn()
            for name in names:
                self.mesh_drag_picker.AddPickList(self.surfaces[name].actor)
            self.mesh_drag_commit = on_commit
        bounds = tuple(v for pair in zip(minimum, maximum) for v in pair)
        box.PlaceWidget(*bounds)
        if rotate:
            axes = vtkAxesActor()
            axes.SetPosition(*((minimum + maximum) / 2))
            length = max(float(np.max(maximum - minimum)) * 0.3, 0.005)
            axes.SetTotalLength(length, length, length)
            axes.PickableOff()
            self.mesh_axes = axes
            self.plt.renderer.AddActor(axes)

        def transformed(widget, _event):
            transform = vtkTransform()
            widget.GetTransform(transform)
            for name in names:
                self.surfaces[name].actor.SetUserMatrix(transform.GetMatrix())
            self.render()

        def finished(widget, _event):
            transform = vtkTransform()
            widget.GetTransform(transform)
            matrix = transform.GetMatrix()
            delta = np.array(
                [[matrix.GetElement(i, j) for j in range(4)] for i in range(4)]
            )

            def commit():
                if self.mesh_box is box:
                    on_commit(delta)

            QTimer.singleShot(0, commit)

        box.AddObserver("InteractionEvent", transformed)
        box.AddObserver("EndInteractionEvent", finished)
        box.On()
        self.render()

    def set_normal_orientation(self, visible):
        self.normal_orientation = bool(visible)
        self._apply_normal_orientation()
        if self.incident_values:
            self.show_incident_field(self.incident_values)
        self.render()

    def _apply_normal_orientation(self):
        for name, mesh in self.surfaces.items():
            if self.normal_orientation:
                if name not in self.surface_normal_outward:
                    alignment = mesh_radial_alignment(mesh.vertices, mesh.cells)
                    self.surface_normal_outward[name] = (alignment > 0).astype(np.uint8)
                mesh.celldata["normal_outward"] = self.surface_normal_outward[name]
                mesh.cmap(
                    [NORMAL_INWARD_COLOR, NORMAL_OUTWARD_COLOR],
                    "normal_outward",
                    on="cells",
                    vmin=0,
                    vmax=1,
                )
            else:
                mesh.actor.GetMapper().ScalarVisibilityOff()
                mesh.color(self.surface_colors[name])

    def set_triangle_edges(self, visible):
        self.triangle_edges = bool(visible)
        for mesh in self.surfaces.values():
            self._set_triangle_edges(mesh)
        self.render()

    def _set_triangle_edges(self, mesh):
        prop = mesh.actor.GetProperty()
        if self.triangle_edges:
            prop.SetEdgeColor(*self.edge_color)
            prop.SetLineWidth(1.0)
            prop.EdgeVisibilityOn()
        else:
            prop.EdgeVisibilityOff()

    def _set_axes(self):
        from vedo import Axes

        if self.axes is not None:
            self.plt.remove(self.axes)
        half = self.half
        ticks_m = np.round(np.linspace(-half, half, 5), decimals=3)
        ticks_mm = np.round(ticks_m * 1000).astype(int)
        self.axes = Axes(
            xtitle="X (mm)",
            ytitle="Y (mm)",
            ztitle="Z (mm)",
            xrange=[-half, half],
            yrange=[-half, half],
            zrange=[-half, half],
            x_values_and_labels=list(zip(ticks_m, ticks_mm)),
            y_values_and_labels=list(zip(ticks_m, ticks_mm)),
            z_values_and_labels=list(zip(ticks_m, ticks_mm)),
            c=self.text_color,
        )
        self.plt.add(self.axes)

    def set_surface_style(self, name, visible, alpha):
        mesh = self.surfaces[name]
        mesh.actor.SetVisibility(visible and self.field is None)
        mesh.alpha(alpha)
        self.render()

    def set_pick_surface(self, name):
        self.picker.InitializePickList()
        self.pick_surface = self.surfaces[name].actor if name in self.surfaces else None
        if self.pick_surface is not None:
            self.picker.AddPickList(self.pick_surface)

    def pick_placement_surface(self, x, y):
        actor = self.pick_surface
        if actor is None:
            return None
        visible = actor.GetVisibility()
        prop = actor.GetProperty()
        opacity = prop.GetOpacity()
        try:
            if not visible:
                actor.SetVisibility(True)
            if opacity == 0:
                prop.SetOpacity(1)
            if self.picker.Pick(x, y, 0, self.plt.renderer):
                return np.array(self.picker.GetPickPosition())
        finally:
            if not visible:
                actor.SetVisibility(False)
            if opacity == 0:
                prop.SetOpacity(opacity)
        return None

    # coils and electrodes
    def add_mesh(self, key, P, t, color, alpha=1.0, arrow=None, edges=False):
        from vedo import Mesh

        mesh = Mesh([P, t]).color(color).alpha(alpha)
        if edges:
            mesh.linewidth(0.3).linecolor("black")
        mesh.name = key
        self.actors[key] = mesh
        self.plt.add(mesh)
        if arrow is not None:
            self._set_arrow(key, arrow)
        self._apply_hidden(key)
        self.render()

    def show_kind(self, kind, visible):
        if visible:
            self.hidden.discard(kind)
        else:
            self.hidden.add(kind)
        for key in self.actors:
            self._apply_hidden(key)
        self.render()

    def _apply_hidden(self, key):
        visible = key.split(":", 1)[0] not in self.hidden
        self.actors[key].actor.SetVisibility(visible)
        if key in self.arrows:
            self.arrows[key].actor.SetVisibility(visible)

    def update_mesh(self, key, P, arrow=None, t=None):
        from vedo import Mesh

        if t is None:
            self.actors[key].points = P
        else:
            # new topology, the actor keeps its name, color and alpha
            self.actors[key]._update(Mesh([P, t]).dataset)
        if arrow is not None:
            self._set_arrow(key, arrow)
        self.render()

    def _set_arrow(self, key, arrow):
        from vedo import Arrow

        if key in self.arrows:
            self.plt.remove(self.arrows[key])
        self.arrows[key] = Arrow(arrow[0], arrow[1], s=0.1 * 1e-3, c=self.text_color)
        self.arrows[key].name = key
        self.plt.add(self.arrows[key])
        if key.split(":", 1)[0] in self.hidden:
            self.arrows[key].actor.SetVisibility(False)

    def remove_mesh(self, key):
        self.plt.remove(self.actors.pop(key, None))
        self.plt.remove(self.arrows.pop(key, None))
        if self.grab is not None and self.grab[0] == key:
            self.grab = self.drag_key = None
        self.render()

    def clear_meshes(self):
        for key in list(self.actors):
            self.remove_mesh(key)

    def set_color(self, key, color):
        if key in self.actors:
            self.actors[key].color(color)
            self.render()

    def set_alpha(self, keys, alpha):
        for key in keys:
            if key in self.actors:
                self.actors[key].alpha(alpha)
        self.render()

    # interaction
    def start_target_pick(self, name):
        self.target_surface = name
        for surface_name, mesh in self.surfaces.items():
            mesh.actor.SetVisibility(surface_name == name)
        self.render()

    def stop_target_pick(self):
        self.target_surface = None
        self.plt.remove(self.target_marker)
        self.target_marker = None

    def _on_click(self, event):
        from vedo import Sphere

        if self.mesh_box is not None:
            return
        name = getattr(event.actor, "name", None)
        self.press2d = event.picked2d
        if self.target_surface is not None:
            if name != f"tissue:{self.target_surface}":
                return
            point = np.array(event.picked3d)
            self.plt.remove(self.target_marker)
            self.target_marker = Sphere(pos=point, r=0.001, c="red")
            self.plt.add(self.target_marker)
            self.render()
            if self.on_target:
                self.on_target(point)

    def _on_release(self, *_):
        # a click on empty space or a tissue clears the selection, target
        # picking uses the clicks itself
        press, self.press2d = self.press2d, None
        if self.mesh_box is not None:
            return
        if press is None or self.target_surface:
            return
        event = self.plt.fill_event(pos=self.plt.interactor.GetEventPosition())
        (x0, y0), (x1, y1) = press, event.picked2d
        if abs(x1 - x0) + abs(y1 - y0) > CLICK_TOLERANCE:
            return
        name = getattr(event.actor, "name", None)
        kind = name.split(":", 1)[0] if isinstance(name, str) else ""
        if self.point_pick:
            on_pick_surface = (
                self.point_pick_surface is None
                or name == f"tissue:{self.point_pick_surface}"
            )
            if kind in ("tissue", "field") and on_pick_surface and self.on_point:
                self.on_point(np.array(event.picked3d))
            return
        if self.on_select:
            self.on_select(name if kind in ("coil", "electrode") else None)

    def _display(self, event):
        # qt widget coordinates to vtk display coordinates
        scale = self.widget.devicePixelRatioF()
        pos = event.position()
        iren = self.plt.interactor
        iren.SetEventInformationFlipY(round(pos.x() * scale), round(pos.y() * scale))
        return iren.GetEventPosition()

    def _on_mouse(self, event):
        # press on a coil or electrode selects it, moving with the button down
        # drags it over the pick surface, release drops it. Returns True for
        # the events it used, those never reach vtk and so never turn the camera
        kind = event.type()
        if kind == QEvent.Wheel:
            return self._on_wheel(event)
        if self.mesh_box is not None:
            return self._on_mesh_mouse(event)
        if self.plane_grab is not None:
            return self._on_plane_mouse(event)
        if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            if self.target_surface is not None or self.point_pick:
                return False

            x, y = self._display(event)
            if self._grab_handle(x, y):
                return True
            name = getattr(self.plt.fill_event(pos=(x, y)).actor, "name", None)
            if not isinstance(name, str) or name.split(":")[0] not in (
                "coil",
                "electrode",
            ):
                return False
            if self.on_select:
                self.on_select(name)
            self.grab = (name, x, y)
            return True
        if self.grab is None:
            return False
        if kind == QEvent.MouseMove:
            key, x0, y0 = self.grab
            x, y = self._display(event)
            if self.drag_key is None:
                if abs(x - x0) + abs(y - y0) <= CLICK_TOLERANCE:
                    return True
                self.drag_key = key
                if self.on_drag_begin:
                    self.on_drag_begin()
            point = self.pick_placement_surface(x, y)
            if point is not None and self.on_drag:
                self.on_drag(point)
            return True
        if kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            if self.drag_key is not None and self.on_drag_end:
                self.on_drag_end()
            self.grab = self.drag_key = None
            return True
        return False

    def _on_mesh_mouse(self, event):
        from PySide6.QtCore import QTimer
        from vtkmodules.vtkCommonMath import vtkMatrix4x4

        kind = event.type()
        if (
            self.mesh_drag is None
            and self.mesh_drag_picker is not None
            and kind == QEvent.MouseButtonPress
            and event.button() == Qt.LeftButton
        ):
            x, y = self._display(event)
            renderer = self.plt.renderer
            if not self.mesh_drag_picker.Pick(x, y, 0, renderer):
                return False
            point = self.mesh_drag_picker.GetPickPosition()
            renderer.SetWorldPoint(*point, 1)
            renderer.WorldToDisplay()
            depth = renderer.GetDisplayPoint()[2]
            self.mesh_drag = (np.array(point), depth, (x, y))
            return True
        if self.mesh_drag is None:
            return False
        if kind == QEvent.MouseMove:
            start, depth, _ = self.mesh_drag
            x, y = self._display(event)
            renderer = self.plt.renderer
            renderer.SetDisplayPoint(x, y, depth)
            renderer.DisplayToWorld()
            world = np.array(renderer.GetWorldPoint())
            if world[3] == 0:
                return True
            delta = world[:3] / world[3] - start
            matrix = vtkMatrix4x4()
            for i in range(3):
                matrix.SetElement(i, 3, delta[i])
            for name in self.mesh_box_visibility:
                self.surfaces[name].actor.SetUserMatrix(matrix)
            self.render()
            return True
        if kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            start, depth, (x0, y0) = self.mesh_drag
            self.mesh_drag = None
            x, y = self._display(event)
            delta = np.eye(4)
            if abs(x - x0) + abs(y - y0) > CLICK_TOLERANCE:
                renderer = self.plt.renderer
                renderer.SetDisplayPoint(x, y, depth)
                renderer.DisplayToWorld()
                world = np.array(renderer.GetWorldPoint())
                if world[3] != 0:
                    delta[:3, 3] = world[:3] / world[3] - start
            box, commit = self.mesh_box, self.mesh_drag_commit
            QTimer.singleShot(
                0, lambda: commit(delta) if self.mesh_box is box else None
            )
            return True
        return False

    def _on_wheel(self, event):
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if not delta:
            return False
        self.plt.camera.Dolly(1.1 ** (delta / 120))
        self.plt.renderer.ResetCameraClippingRange()
        self.render()
        return True

    def _on_plane_mouse(self, event):
        start, axis = self.plane_grab
        kind = event.type()
        if kind == QEvent.MouseMove:
            # mouse travel along the handle, as a distance along the normal
            moved = np.array(self._display(event), dtype=float) - start
            distance = np.dot(moved, axis) / np.dot(axis, axis) * self.handle_length
            if self.on_plane_drag:
                self.on_plane_drag(distance)
            return True
        if kind == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
            self.plane_grab = None
            if self.on_plane_drag_end:
                self.on_plane_drag_end()
            return True
        return False

    # slice planes
    def set_planes(self, planes, center=(0, 0, 0), selected=None, handle=False):
        """
        Draws planes as squares around the point of each plane closest to
        center, the selected one highlighted. With handle the selected plane
        gets an arrow along its normal that drags it
        """
        from vedo import Arrow, Plane, Sphere

        for actor in self.planes:
            self.plt.remove(actor)
        self.planes = []
        self.handle = None
        center = np.asarray(center, dtype=float)
        s = (self.size, self.size)
        for i, plane in enumerate(planes or []):
            n = plane.unit_normal()
            pos = center - (np.dot(n, center) - plane.offset()) * n
            actor = Plane(pos=pos, normal=n, s=s)
            if i == selected:
                actor.alpha(0.45).color("cyan")
            else:
                actor.alpha(0.2).color("grey")
            # clicks go through the planes to what is behind them
            actor.actor.PickableOff()
            self.planes.append(actor)
            if i == selected and handle:
                # an arrow along the normal with a ball at its tip to grab, at
                # the edge of the plane so the head does not hide it
                _, e1, _, _ = plane.frame()
                length = 0.3 * self.size
                base = pos + 0.45 * self.size * e1
                tip = base + length * n
                self.handle = Arrow(base, tip, c="cyan")
                ball = Sphere(tip, r=0.04 * length, c="cyan")
                self.handle_length = length
                self.planes += [self.handle, ball]
        self.handle_picker.InitializePickList()
        for actor in self.planes:
            self.plt.add(actor)
        if self.handle is not None:
            # vedo arrows are not pickable by default
            for actor in self.planes[-2:]:
                actor.actor.PickableOn()
                self.handle_picker.AddPickList(actor.actor)
        self.render()

    def start_point_pick(self, surface=None):
        self.point_pick = True
        self.point_pick_surface = surface

    def stop_point_pick(self):
        self.point_pick = False
        self.point_pick_surface = None

    def _to_display(self, point):
        renderer = self.plt.renderer
        renderer.SetWorldPoint(*point, 1.0)
        renderer.WorldToDisplay()
        return np.array(renderer.GetDisplayPoint()[:2])

    def _grab_handle(self, x, y):
        # press on the plane handle, the drag moves along the handle's screen
        # direction, which is lost when the normal points at the camera
        if self.handle is None or not self.handle_picker.Pick(
            x, y, 0, self.plt.renderer
        ):
            return False
        base, tip = self.handle.base, self.handle.top
        axis = self._to_display(tip) - self._to_display(base)
        if np.dot(axis, axis) < 25:
            return False
        self.plane_grab = (np.array([x, y], dtype=float), axis)
        if self.on_plane_drag_begin:
            self.on_plane_drag_begin()
        return True

    # results
    def set_incident_colormap(self, cmap):
        self.incident_cmap = cmap
        if self.incident_values:
            self.show_incident_field(self.incident_values)

    def show_incident_field(self, values):
        from vedo import ScalarBar

        self.clear_incident_field()
        if not values:
            self.render()
            return
        combined = np.concatenate(list(values.values()))
        low, high = np.percentile(combined, [0.5, 99.5])
        self.incident_values = values
        for name, field in values.items():
            mesh = self.surfaces[name]
            mesh.celldata["incident_E"] = field
            mesh.cmap(self.incident_cmap, "incident_E", on="cells", vmin=low, vmax=high)
        mesh = self.surfaces[next(iter(values))]
        self.incident_bar = ScalarBar(
            mesh, title="Incident E-field (V/m)", c=self.text_color, font_size=18
        )
        self.plt.add(self.incident_bar)
        self.render()

    def clear_incident_field(self):
        cleared = bool(self.incident_values) or self.incident_bar is not None
        if self.incident_bar is not None:
            self.plt.remove(self.incident_bar)
            self.incident_bar = None
        if self.incident_values:
            self.incident_values = {}
            self._apply_normal_orientation()
        return cleared

    def show_field(self, P, fields, cmap, vmin, vmax, label):
        from vedo import Mesh, ScalarBar

        self.clear_field()
        self.field = []
        for i, (triangles, values, opacity) in enumerate(fields):
            mesh = Mesh([P, triangles])
            mesh.name = f"field:{i}"
            mesh.celldata["values"] = values
            mesh.cmap(cmap, "values", on="cells", vmin=vmin, vmax=vmax)
            mesh.alpha(opacity)
            self.field.append(mesh)
            self.plt.add(mesh)

        self.scalar_bar = ScalarBar(
            self.field[0], title=label, c=self.text_color, font_size=18
        )
        for surface in self.surfaces.values():
            surface.actor.SetVisibility(False)
        self.plt.add(self.scalar_bar)
        self.render()

    def clear_field(self):
        if self.field is not None:
            for mesh in self.field:
                self.plt.remove(mesh)
            self.plt.remove(self.scalar_bar)
        self.field = None
        self.scalar_bar = None

    # camera
    def camera_settings(self):
        camera = self.plt.camera
        direction = np.asarray(camera.GetPosition()) - camera.GetFocalPoint()
        horizontal = np.hypot(direction[0], direction[1])
        altitude = np.degrees(np.arctan2(direction[2], horizontal))
        if horizontal < np.linalg.norm(direction) * 1e-12:
            up = camera.GetViewUp()
            sign = -1 if altitude > 0 else 1
            azimuth = np.degrees(np.arctan2(sign * up[1], sign * up[0]))
        else:
            azimuth = np.degrees(np.arctan2(direction[1], direction[0]))
        if camera.GetParallelProjection():
            zoom = self.reference_parallel_scale / camera.GetParallelScale()
        else:
            zoom = self.reference_distance / camera.GetDistance()
        return azimuth, altitude, zoom

    def set_camera_settings(self, azimuth, altitude, zoom):
        camera = self.plt.camera
        azimuth, altitude = np.radians([azimuth, altitude])
        direction = np.array(
            [
                np.cos(altitude) * np.cos(azimuth),
                np.cos(altitude) * np.sin(azimuth),
                np.sin(altitude),
            ]
        )
        up = (
            -np.sin(altitude) * np.cos(azimuth),
            -np.sin(altitude) * np.sin(azimuth),
            np.cos(altitude),
        )
        focal = np.asarray(camera.GetFocalPoint())
        distance = (
            camera.GetDistance()
            if camera.GetParallelProjection()
            else self.reference_distance / zoom
        )
        camera.SetPosition(*(focal + direction * distance))
        camera.SetViewUp(*up)
        if camera.GetParallelProjection():
            camera.SetParallelScale(self.reference_parallel_scale / zoom)
        self.plt.renderer.ResetCameraClippingRange()
        self.render()

    def _update_camera_readout(self, *_):
        azimuth, altitude, zoom = self.camera_settings()
        self.camera_readout.SetInput(
            f"Azimuth: {azimuth:.2f} deg\n"
            f"Altitude: {altitude:.2f} deg\nZoom: {zoom:.5f}x"
        )

    def show_camera_readout(self, visible):
        self._update_camera_readout()
        self.camera_readout.SetVisibility(visible)
        self.render()

    def view(self, flag):
        position, up = VIEW_PRESETS[flag]
        camera = self.plt.camera
        camera.SetFocalPoint(0, 0, 0)
        camera.SetPosition(*position)
        camera.SetViewUp(*up)
        self.plt.renderer.ResetCamera()
        self.render()

    def reset_view(self):
        camera = self.plt.camera
        camera.SetFocalPoint(0, 0, 0)
        camera.SetPosition(1, -1.2, 0.6)
        camera.SetViewUp(0, 0, 1)
        self.plt.renderer.ResetCamera()
        self.reference_distance = camera.GetDistance()
        self.reference_parallel_scale = camera.GetParallelScale()
        self._update_camera_readout()
        self.render()

    def close(self):
        self.plt.close()


class MouseFilter(QObject):
    # Viewport is not a QObject, this passes the 3D widget's mouse events to it
    def __init__(self, viewport):
        super().__init__(viewport.widget)
        self.viewport = viewport

    def eventFilter(self, watched, event):
        return self.viewport._on_mouse(event)
