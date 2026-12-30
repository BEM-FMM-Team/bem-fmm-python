"""
TMS fields of a coil that moves. Only the coil field changes between two coil
positions, so the neighbor integrals and the FMM tree are made once, and every
search direction c a solve has tried is kept with A c and its field. A new
position first takes the best combination of all of them, which costs no FMM
call, and then adds directions until it is close enough:

    live = LiveTMS(P, t, normals, condin, condout)
    live.move(coils)
    while live.residual > 1e-2 and live.step():
        pass
    live.magnitude()

This is GCR with the directions of earlier right hand sides recycled, see
https://en.wikipedia.org/wiki/Generalized_conjugate_residual_method
"""

from concurrent.futures import ThreadPoolExecutor
from os import cpu_count

import numpy as np
import psutil

# pyrefly: ignore [missing-import]
import zbemfmm
from scipy.sparse import csr_matrix

from bemfmm.mesh import mesh_neighbors
from bemfmm.model import facet_contrast

from .tms import TMSOptions
from .zig import EPS_SOLVE_TMS, coil_wire

# relative residual a coil position is solved to, and if the field is then
# averaged over every facet as the full solve does
PRECISIONS = {
    "Fast": (3e-2, False),
    "Balanced": (1e-2, False),
    "Fine": (1e-3, True),
}

# search directions kept, fewer when they would take over a quarter of the
# free memory
MAX_DIRECTIONS = 160
MIN_DIRECTIONS = 48

# facets one thread works on at a time
BLOCK = 1 << 15


def direction_limit(num_facets):
    # five float32 for every facet: c, A c and three field components
    room = psutil.virtual_memory().available / 4 / (20 * num_facets)
    return int(np.clip(room, MIN_DIRECTIONS, MAX_DIRECTIONS))


class LiveTMS:
    def __init__(
        self,
        P,
        t,
        normals,
        condin,
        condout,
        options: TMSOptions | None = None,
        max_directions: int | None = None,
    ):
        options = options or TMSOptions()
        self.mesh = zbemfmm.Mesh(P, t, normals, condin, condout)
        self.weight = options.weight
        n = len(self.mesh)
        self.pool = ThreadPoolExecutor(cpu_count())
        self.blocks = [slice(i, min(i + BLOCK, n)) for i in range(0, n, BLOCK)]

        self.normals = self.mesh.normals.astype(np.float32)
        self.contrast2 = 2 * facet_contrast(self.mesh.condin, self.mesh.condout)
        self.total_area = self.mesh.areas.sum()

        neighbors = zbemfmm.nearest(self.mesh.centers, min(options.num_neighbors, n))
        self.near = self.split(
            zbemfmm.field_matrix(self.mesh, neighbors, options.gauss)
        )
        self.plan = zbemfmm.Plan(self.mesh.centers, eps=EPS_SOLVE_TMS)

        rows = np.arange(0, 3 * n + 1, 3)
        thirds = np.full(3 * n, 1 / 3)
        corners = np.ravel(self.mesh.facets).astype(np.int32)
        self.average = self.split(
            csr_matrix((thirds, corners, rows), shape=(n, len(self.mesh.points)))
        )
        self.smooth = self.split(smoothing(self.mesh.facets, self.mesh.areas))

        self.limit = max_directions or direction_limit(n)
        # orthonormal A c, with the c and the field that belong to each
        self.images = np.empty((self.limit, n), np.float32)
        self.densities = np.empty((self.limit, n), np.float32)
        self.fields = np.empty((self.limit, 3 * n), np.float32)
        self.count = 0
        self.past = []  # weights of the directions in every earlier position

        self.coil_field = None
        self.b = None
        self.rest = None
        self.weights = np.zeros(0, np.float32)
        self.scale = 0.0

    # work split over the facets
    def split(self, matrix):
        matrix = matrix.astype(np.float32)
        return [matrix[block] for block in self.blocks]

    def each(self, work):
        list(self.pool.map(work, range(len(self.blocks))))

    def multiply(self, matrix, x):
        out = np.empty((len(self.mesh), *x.shape[1:]), np.float32)

        def part(i):
            out[self.blocks[i]] = matrix[i] @ x

        self.each(part)
        return out

    def apply(self, density):
        """A c and the field of the point charges of c at the facet centers"""
        charges = density * self.mesh.areas
        _, gradient = self.plan.apply(charges=charges, grad=True)
        shift = self.weight * charges.sum() / self.total_area
        image = np.empty_like(density)
        field = np.empty((len(density), 3), np.float32)

        def part(i):
            b = self.blocks[i]
            field[b] = -gradient[b]
            normal = np.einsum("ij,ij->i", self.normals[b], field[b])
            normal += self.near[i] @ density
            image[b] = density[b] - self.contrast2[b] * normal + shift

        self.each(part)
        return image, field.ravel()

    # solve
    @property
    def residual(self):
        return float(np.linalg.norm(self.rest)) / self.scale if self.scale else 0.0

    def move(self, coils):
        """Starts on new coil positions from everything solved so far"""
        self.remember()
        if self.count > self.limit * 3 // 4:
            self.compress()

        wire = coil_wire(coils)
        at_points = zbemfmm.incident(self.mesh.points, *wire, eps=EPS_SOLVE_TMS)
        self.coil_field = self.multiply(self.average, at_points.astype(np.float32))
        b = np.empty(len(self.mesh), np.float32)

        def part(i):
            s = self.blocks[i]
            normal = np.einsum("ij,ij->i", self.normals[s], self.coil_field[s])
            b[s] = self.contrast2[s] * normal

        self.each(part)
        self.b = b
        self.scale = float(np.linalg.norm(b))
        self.project()

    def project(self):
        # the best combination of the directions there are
        self.weights = self.images[: self.count] @ self.b
        self.rest = self.b - self.weights @ self.images[: self.count]

    def step(self):
        """One more direction, an FMM call. False when nothing is left to solve"""
        if self.count == self.limit:
            self.remember()
            self.compress()
            self.project()
        size = np.linalg.norm(self.rest)
        if size == 0:
            return False
        density = self.rest / size
        image, field = self.apply(density)
        k = self.count
        # twice, once leaves too much of the others in single precision
        overlap = np.zeros(k, np.float32)
        for _ in range(2):
            h = self.images[:k] @ image
            image -= h @ self.images[:k]
            overlap += h
        density -= overlap @ self.densities[:k]
        field -= overlap @ self.fields[:k]
        size = np.linalg.norm(image)
        self.images[k] = image / size
        self.densities[k] = density / size
        self.fields[k] = field / size
        self.count += 1
        weight = self.images[k] @ self.rest
        self.rest -= weight * self.images[k]
        self.weights = np.append(self.weights, weight)
        return True

    def remember(self):
        if np.any(self.weights):
            self.past.append(self.weights / np.linalg.norm(self.weights))

    def compress(self):
        """
        Turns the directions into the half as many that matter most in the
        positions so far. A rotation keeps the images orthonormal
        """
        k, keep = self.count, self.limit // 2
        self.past = self.past[-self.limit :]
        past = np.zeros((len(self.past), k), np.float32)
        for row, weights in zip(past, self.past):
            row[: len(weights)] = weights
        _, _, rotation = np.linalg.svd(past.T @ past)
        rotation = rotation[:keep]
        for kept in (self.images, self.densities, self.fields):
            width = kept.shape[1]
            for i in range(0, width, BLOCK):
                kept[:keep, i : i + BLOCK] = rotation @ kept[:k, i : i + BLOCK]
        self.count = keep
        self.past = list(past @ rotation.T)

    # fields
    def density(self):
        c = self.weights @ self.densities[: self.count]
        return self.multiply(self.smooth, c)

    def magnitude(self, averaged=False):
        """
        E-field magnitude just inside every facet. The field of the charges is
        the one at the facet centers, with averaged its mean over each facet,
        which is what the full solve gives and takes an FMM call of nine times
        the size
        """
        density = self.density()
        if averaged:
            field = zbemfmm.averaged_field(self.mesh, density)
        else:
            field = (self.weights @ self.fields[: self.count]).reshape(-1, 3)
        out = np.empty(len(density), np.float32)

        def part(i):
            s = self.blocks[i]
            jump = 0.5 * density[s, None] * self.normals[s]
            total = self.coil_field[s] + field[s] - jump
            out[s] = np.sqrt(np.einsum("ij,ij->i", total, total))

        self.each(part)
        return out


def smoothing(t, area):
    # tms.lowpass as a matrix
    n = len(t)
    columns = np.column_stack((np.arange(n), mesh_neighbors(t)))
    weights = area[columns]
    weights /= weights.sum(axis=1, keepdims=True)
    rows = np.arange(0, 4 * n + 1, 4)
    return csr_matrix((weights.ravel(), columns.ravel(), rows), shape=(n, n))
