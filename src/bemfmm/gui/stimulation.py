from copy import deepcopy

import numpy as np
from sklearn.neighbors import NearestNeighbors

from bemfmm.coils.rotation import (
    axis_twist,
    flip_quaternion,
    twisted,
    xyz_to_quat,
)
from bemfmm.electrode import Electrode, electrode_outline_mesh, imprint_patch
from bemfmm.mesh import mesh_normals, mesh_ray, mesh_tricenter
from bemfmm.planes import default_planes

from .viewport import COIL_COLOR, SELECTED_COLOR, electrode_color

UNDO_LIMIT = 50
START_POINT = np.array([0.0, 0.0, 0.100])  # new items snap below this point


class Surface:
    """
    Facet centers and normals of one tissue with a nearest facet lookup
    """

    def __init__(self, P, t):
        P, t = np.asarray(P), np.asarray(t)
        self.P, self.t = P, t
        self.normals = mesh_normals(P, t)
        self.centers = mesh_tricenter(P, t)
        self.nn = NearestNeighbors(n_neighbors=1).fit(self.centers)
        e1 = P[t[:, 1]] - P[t[:, 0]]
        e2 = P[t[:, 2]] - P[t[:, 0]]
        self.longest_edge = np.linalg.norm(
            np.concatenate((e1, e2, e2 - e1)), axis=1
        ).max()

    def nearest(self, xyz):
        distances, indices = self.nn.kneighbors(np.reshape(xyz, (1, -1)))
        idx = indices[0, 0]
        return distances[0, 0], self.centers[idx].copy(), self.normals[idx].copy()

    def first_hit(self, origin, direction):
        return mesh_ray(self.P, self.t, origin, direction)

    def imprint(self, center, radius, outline, normal, circular):
        return imprint_patch(
            self.P,
            self.t,
            self.normals,
            center,
            radius,
            self.longest_edge,
            outline=outline,
            normal=normal,
            circular=circular,
        )


class Stimulation:
    """
    Coils and electrodes placed on the model with undo, everything snaps to
    the placement surface. Coils are oriented along the normal of the align
    surface, the placement surface unless set_align picks another tissue
    """

    def __init__(self, viewport):
        self.viewport = viewport
        self.coils = {}
        self.electrodes = {}
        self.planes = default_planes()
        self.next_id = 0
        self.on_coils_changed = None

        self.undo_stack = []
        self.redo_stack = []

        self.coil_alpha = 1.0
        self.electrode_alpha = 1.0
        self.selected = None

        self.surface = None
        self.align = None
        self.drag_facing = None

    def set_surface(self, P, t):
        self.surface = Surface(P, t)

    def set_align(self, P=None, t=None):
        # None aligns coils to the placement surface itself
        self.align = None if P is None else Surface(P, t)

    def nearest(self, xyz):
        return self.surface.nearest(xyz)

    def coil_facing(self, coil):
        _, _, normal = self.nearest(coil.com)
        axis = coil.centerline[0] - coil.centerline[1]
        return -1 if np.dot(axis, normal) < 0 else 1

    def aligned_axis(self, normal, position, facing):
        _, _, skin_normal = self.nearest(position)
        sign = -1 if np.dot(normal, skin_normal) < 0 else 1
        return normal * (facing * sign)

    def aligned_pose(self, xyz, distance, bottom_to_com):
        """
        Center and axis of a coil distance above the placement surface, along
        the normal of the align surface at the point nearest to xyz
        """
        _, anchor, normal = self.align.nearest(xyz)
        hit = self.surface.first_hit(anchor, normal)
        if hit is None:
            # the normal never crosses the placement surface, stay above anchor
            hit = self.surface.nearest(anchor)[1]
        return hit + normal * (distance + bottom_to_com), normal

    # undo
    def state(self):
        return {
            "coils": deepcopy(self.coils),
            "electrodes": deepcopy(self.electrodes),
            "planes": self.planes,
        }

    def snapshot(self):
        self.undo_stack.append(self.state())
        self.redo_stack.clear()
        if len(self.undo_stack) > UNDO_LIMIT:
            self.undo_stack.pop(0)

    def restore(self, state):
        self.coils = state["coils"]
        self.electrodes = state["electrodes"]
        self.planes = state["planes"]
        self.redraw()

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.state())
        self.restore(self.undo_stack.pop())
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.state())
        self.restore(self.redo_stack.pop())
        return True

    def clear(self):
        self.coils = {}
        self.electrodes = {}
        self.planes = default_planes()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.redraw()

    def new_id(self):
        self.next_id += 1
        return str(self.next_id - 1)

    # drawing
    def redraw(self):
        self.drag_facing = None
        self.selected = None
        self.viewport.clear_meshes()
        for coil in self.coils.values():
            self.draw_coil(coil, new=True)
        for electrode in self.electrodes.values():
            self.draw_electrode(electrode, new=True)
        if self.on_coils_changed:
            self.on_coils_changed()

    def draw_coil(self, coil, new=False):
        key = f"coil:{coil.id}"
        if new:
            self.viewport.add_mesh(
                key, coil.cad_P, coil.t, COIL_COLOR, self.coil_alpha, coil.centerline
            )
        else:
            self.viewport.update_mesh(key, coil.cad_P, coil.centerline)
        if self.on_coils_changed:
            self.on_coils_changed()

    def draw_electrode(self, electrode, new=False):
        # the skin the solver will imprint, the disk if no facet is inside
        key = f"electrode:{electrode.id}"
        circular = all(
            item.shape["name"].casefold() == "circle"
            and np.isclose(item.scale_x, item.scale_y)
            for item in self.electrodes.values()
        )
        patch = self.surface.imprint(
            electrode.center,
            electrode.effective_radius,
            electrode.outline,
            electrode.normal,
            circular,
        )
        P, t = (
            patch
            if patch is not None
            else electrode_outline_mesh(
                electrode.center, electrode.normal, electrode.outline
            )
        )
        if new:
            color = electrode_color(electrode.voltage)
            if key == self.selected:
                color = SELECTED_COLOR
            self.viewport.add_mesh(key, P, t, color, self.electrode_alpha, edges=True)
        else:
            self.viewport.update_mesh(key, P, t=t)

    def select(self, key):
        if self.selected is not None:
            self.viewport.set_color(self.selected, self.base_color(self.selected))
        self.selected = key
        if key is not None:
            self.viewport.set_color(key, SELECTED_COLOR)

    def base_color(self, key):
        kind, id = key.split(":", 1)
        if kind == "coil":
            return COIL_COLOR
        return electrode_color(self.electrodes[id].voltage)

    def set_coil_alpha(self, alpha):
        self.coil_alpha = alpha
        self.viewport.set_alpha([f"coil:{i}" for i in self.coils], alpha)

    def set_electrode_alpha(self, alpha):
        self.electrode_alpha = alpha
        self.viewport.set_alpha([f"electrode:{i}" for i in self.electrodes], alpha)

    # coils
    def add_coil(self, coil):
        self.snapshot()
        coil.id = self.new_id()
        coil.place(START_POINT)
        self.coils[coil.id] = coil
        self.draw_coil(coil, new=True)
        return coil.id

    def insert_coil(self, coil):
        # keeps the pose the coil already has, for loaded setups
        coil.id = self.new_id()
        self.coils[coil.id] = coil
        self.draw_coil(coil, new=True)
        return coil.id

    def move_coil(self, id, xyz):
        coil = self.coils[id]
        coil.place(xyz)
        coil.distance = self.nearest(coil.com)[0] - coil.bottom_to_com
        self.draw_coil(coil)

    def rotate_coil(self, id, rxryrz):
        coil = self.coils[id]
        coil.place(coil.com, xyz_to_quat(rxryrz))
        self.draw_coil(coil)

    def twist_coil(self, id, twist):
        # turns the coil about its own axis to twist degrees
        coil = self.coils[id]
        axis, _ = axis_twist(coil.rot)
        coil.place(coil.com, twisted(axis, twist))
        self.draw_coil(coil)

    def auto_orient(self, id, facing=None):
        # points the axis along the surface normal, keeping facing and twist
        coil = self.coils[id]
        if facing is None:
            facing = self.coil_facing(coil)
        _, twist = axis_twist(coil.rot)
        if self.align is not None:
            com, normal = self.aligned_pose(coil.com, coil.distance, coil.bottom_to_com)
            hit = com - normal * (coil.distance + coil.bottom_to_com)
            coil.place(com, twisted(self.aligned_axis(normal, hit, facing), twist))
            self.draw_coil(coil)
            return
        _, _, normal = self.nearest(coil.com)
        coil.place(coil.com, twisted(normal * facing, twist))
        self.draw_coil(coil)

    def flip_coil(self, id):
        coil = self.coils[id]
        coil.place(coil.com, flip_quaternion(coil.rot))
        self.draw_coil(coil)

    def set_distance(self, id, distance, facing=None):
        # sits the coil bottom distance above the nearest surface point
        coil = self.coils[id]
        if facing is None:
            facing = self.coil_facing(coil)
        coil.distance = distance
        if self.align is not None:
            # slide along the coil axis, a new anchor could jump to another fold
            axis = coil.centerline[0] - coil.centerline[1]
            axis /= np.linalg.norm(axis)
            axis *= facing
            hit = self.surface.first_hit(coil.com, -axis)
            if hit is None:
                hit = self.nearest(coil.com)[1]
            coil.place(hit + axis * (distance + coil.bottom_to_com))
            self.draw_coil(coil)
            return
        _, point, normal = self.nearest(coil.com)
        coil.place(point + normal * (distance + coil.bottom_to_com))
        self.auto_orient(id, facing)

    def begin_coil_drag(self, id):
        self.drag_facing = (id, self.coil_facing(self.coils[id]))

    def end_coil_drag(self):
        self.drag_facing = None

    def drag_coil(self, id, point):
        coil = self.coils[id]
        facing = (
            self.drag_facing[1]
            if self.drag_facing is not None and self.drag_facing[0] == id
            else self.coil_facing(coil)
        )
        if self.align is not None:
            self.aim_coil(id, point, coil.distance, facing)
            return
        coil.place(point)
        self.set_distance(id, coil.distance, facing)

    def aim_coil(self, id, target, distance, facing=None):
        # above the surface point closest to a target inside the head
        coil = self.coils[id]
        if facing is None:
            facing = self.coil_facing(coil)
        if self.align is not None:
            coil.distance = distance
            com, normal = self.aligned_pose(target, distance, coil.bottom_to_com)
            hit = com - normal * (distance + coil.bottom_to_com)
            axis = self.aligned_axis(normal, hit, facing)
            coil.place(com, twisted(axis, axis_twist(coil.rot)[1]))
            self.draw_coil(coil)
            return
        coil.place(target)
        self.set_distance(id, distance, facing)

    def delete_coil(self, id):
        self.snapshot()
        del self.coils[id]
        if self.drag_facing is not None and self.drag_facing[0] == id:
            self.end_coil_drag()
        self.viewport.remove_mesh(f"coil:{id}")
        if self.selected == f"coil:{id}":
            self.selected = None
        if self.on_coils_changed:
            self.on_coils_changed()

    # electrodes
    def add_electrode(self, radius=0.005, voltage=None, xyz=None):
        self.snapshot()
        if voltage is None:
            # alternate anode and cathode
            anodes = sum(e.voltage > 0 for e in self.electrodes.values())
            cathodes = sum(e.voltage < 0 for e in self.electrodes.values())
            voltage = 1.0 if anodes <= cathodes else -1.0

        electrode = Electrode(radius=radius, voltage=voltage)
        electrode.id = self.new_id()
        electrode.name = f"E{electrode.id}"
        self.snap_electrode(electrode, START_POINT if xyz is None else xyz)
        self.electrodes[electrode.id] = electrode
        self.draw_electrode(electrode, new=True)
        return electrode.id

    def insert_electrode(self, electrode):
        electrode.id = self.new_id()
        self.snap_electrode(electrode, electrode.center)
        self.electrodes[electrode.id] = electrode
        for item in self.electrodes.values():
            self.draw_electrode(item, new=item.id == electrode.id)
        return electrode.id

    def snap_electrode(self, electrode, xyz):
        _, electrode.center, electrode.normal = self.nearest(xyz)

    def move_electrode(self, id, xyz):
        electrode = self.electrodes[id]
        self.snap_electrode(electrode, xyz)
        self.draw_electrode(electrode)

    def set_radius(self, id, radius):
        electrode = self.electrodes[id]
        electrode.radius = radius
        self.draw_electrode(electrode)

    def set_shape(self, id, shape):
        electrode = self.electrodes[id]
        electrode.set_shape(shape)
        for item in self.electrodes.values():
            self.draw_electrode(item)

    def set_electrode_transform(
        self, id, scale=None, rotation_deg=None, scale_x=None, scale_y=None
    ):
        electrode = self.electrodes[id]
        electrode.set_transform(
            scale=scale,
            rotation_deg=rotation_deg,
            scale_x=scale_x,
            scale_y=scale_y,
        )
        self.draw_electrode(electrode)

    def set_voltage(self, id, voltage):
        electrode = self.electrodes[id]
        electrode.voltage = voltage
        if self.selected != f"electrode:{id}":
            self.viewport.set_color(f"electrode:{id}", electrode_color(voltage))

    def delete_electrode(self, id):
        self.snapshot()
        del self.electrodes[id]
        self.viewport.remove_mesh(f"electrode:{id}")
        for electrode in self.electrodes.values():
            self.draw_electrode(electrode)
        if self.selected == f"electrode:{id}":
            self.selected = None
