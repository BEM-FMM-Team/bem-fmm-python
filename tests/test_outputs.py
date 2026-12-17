"""
Files written for a result: exported fields and E-field slices
"""

from types import SimpleNamespace

import numpy as np
import pytest
from matplotlib.figure import Figure
from scipy.io import loadmat

from bemfmm.mesh import meshplaneint_axis_nonmanifold
from bemfmm.model import HeadModel, sphere_index
from bemfmm.my_types import EfieldSlice
from bemfmm.planes import Plane, axis_planes, default_planes
from bemfmm.plot.compute_efield_overlay import _ray_cast_inside
from bemfmm.plot.results import coil_planes
from bemfmm.plot.slice import (
    SLICE_ARRAYS,
    draw_efield_slice,
    load_slices,
    log_modulus,
    save_slices,
    slice_image,
)
from bemfmm.results import Result


def two_facet_result():
    P = np.array([[0.0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]) * 1e-3
    return Result(
        kind="tdcs",
        tissues=["skin", "gm"],
        P=P,
        t=np.array([[0, 1, 2], [0, 2, 3]]),
        normals=np.array([[0.0, 0, 1], [0, 0, 1]]),
        interface=np.array([[0, -1], [1, 0]]),
        fields={"E": np.arange(6.0).reshape(2, 3), "En": np.array([1.0, 2.0])},
    )


def test_export_one_tissue(tmp_path):
    result = two_facet_result()
    paths = result.export(tmp_path, ["E", "En"], "mat", tissue="gm", mesh=True)

    assert sorted(p.name for p in paths) == [
        "E_gm.mat",
        "En_gm.mat",
        "P_gm.mat",
        "t_gm.mat",
    ]
    np.testing.assert_array_equal(loadmat(tmp_path / "E_gm.mat")["E"], [[3, 4, 5]])
    np.testing.assert_array_equal(loadmat(tmp_path / "En_gm.mat")["En"], [[2]])
    # matlab numbering
    np.testing.assert_array_equal(loadmat(tmp_path / "t_gm.mat")["t"], [[1, 3, 4]])


def test_export_all_facets_csv(tmp_path):
    result = two_facet_result()
    (path,) = result.export(tmp_path, ["En"], "csv")
    assert path.name == "En.csv"
    np.testing.assert_array_equal(np.loadtxt(path, delimiter=","), [1.0, 2.0])


def fake_slice(plane, seed=1):
    rng = np.random.default_rng(seed)
    E_mag = rng.random(64) * 10
    return EfieldSlice(
        E_mag=E_mag,
        mask=np.arange(64) % 3 > 0,
        u=np.linspace(-0.04, 0.04, 8),
        v=np.linspace(-0.04, 0.04, 8),
        th1=float(E_mag.max()),
        th2=float(E_mag.min()),
        points_2d=rng.random((4, 2)) * 0.02,
        edges=np.array([[0, 1], [1, 2], [2, 3]]),
        ci=np.array([0, 0, 1]),
        plane=plane.name(),
        cfg=plane.labels(),
    )


def test_slices_roundtrip(tmp_path):
    planes = [Plane((0, 1, 0), (0, 0.01, 0)), Plane((1, -1, 0), (0, 0, 0.002))]
    slices = [fake_slice(p, seed) for seed, p in enumerate(planes)]
    path = tmp_path / "slices.npz"
    save_slices(path, planes, slices, ["skin", "gm"], "stamp")
    again = load_slices(path)

    assert again["planes"] == planes
    assert again["tissues"] == ["skin", "gm"]
    assert again["created"] == "stamp"
    for loaded, data in zip(again["slices"], slices):
        for name in SLICE_ARRAYS:
            np.testing.assert_array_equal(getattr(loaded, name), getattr(data, name))
        assert (loaded.th1, loaded.th2) == (data.th1, data.th2)
        assert (loaded.plane, loaded.cfg) == (data.plane, data.cfg)
    assert again["slices"][0].cfg == {"xlabel": "x, mm", "ylabel": "z, mm"}
    assert again["slices"][1].cfg == {"xlabel": "u, mm", "ylabel": "v, mm"}

    figure = Figure()
    ax = figure.add_subplot()
    draw_efield_slice(figure, ax, again["slices"][0], again["tissues"], levels=20)
    assert ax.get_title() == "Total E-field [V/m]\nXZ at y = 10.0 mm"
    assert len(ax.collections) >= 2  # contours and the tissue outlines

    # without the outside, the grid points outside the head are left empty
    grid, *_ = slice_image(again["slices"][0], outside=False)
    assert np.all(np.isnan(grid.ravel()[~slices[0].mask]))
    assert np.all(np.isfinite(grid.ravel()[slices[0].mask]))

    # linear with a range set by hand, values outside it are clipped
    grid, low, high, to_field = slice_image(slices[0], log=False, limits=(2, 5))
    assert (low, high) == (2, 5) and grid.min() >= 2 and grid.max() <= 5
    assert to_field(3.0) == 3.0
    # on the log scale the colorbar labels map back to the range in V/m
    grid, low, high, to_field = slice_image(slices[0], limits=(2, 5), factor=0.1)
    np.testing.assert_allclose(to_field(np.array([low, high])), [2, 5])


def test_slice_outlines_and_side_labels_are_independent():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.collections import LineCollection

    from bemfmm.gui.plots import draw_slices

    plane = Plane((0, 1, 0), (0, 0, 0))
    data = {
        "slices": [fake_slice(plane)],
        "tissues": ["skin", "gm"],
        "tissue_colors": {},
    }
    figure = Figure(figsize=(10, 6), layout="constrained")
    canvas = FigureCanvasAgg(figure)
    draw_slices(
        figure,
        data,
        None,
        "black",
        "viridis",
        True,
        {"log": False},
        hidden_outlines={"skin"},
        hidden_labels={"gm"},
    )
    canvas.draw()
    ax = figure.axes[0]
    outlines = [item for item in ax.collections if isinstance(item, LineCollection)]
    assert len(outlines) == 1
    assert [text.get_text() for text in figure.legends[0].get_texts()] == ["skin"]
    assert figure.legends[0].get_window_extent().x0 > ax.get_window_extent().x1

    figure.clear()
    draw_slices(
        figure,
        data,
        None,
        "black",
        "viridis",
        True,
        {"log": False},
        show_labels=False,
    )
    assert not figure.legends
    assert (
        len(
            [
                item
                for item in figure.axes[0].collections
                if isinstance(item, LineCollection)
            ]
        )
        == 2
    )


@pytest.mark.parametrize("size", [(8, 6), (6, 4)])
def test_many_slice_labels_fit_beside_plots(size):
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    from bemfmm.gui.plots import draw_slices

    plane = Plane((0, 1, 0), (0, 0, 0))
    data_slice = fake_slice(plane)
    data_slice.edges = np.tile(data_slice.edges[:1], (40, 1))
    data_slice.ci = np.arange(40)
    data = {
        "slices": [data_slice] * 3,
        "tissues": [f"Cerebellum_white_matter_{i:02}" for i in range(40)],
    }
    figure = Figure(figsize=size, layout="constrained")
    canvas = FigureCanvasAgg(figure)
    draw_slices(figure, data, None, "black", "viridis", True, {"log": False})
    canvas.draw()
    legend = figure.legends[0].get_window_extent()
    axes = [ax for ax in figure.axes if ax.get_title()]
    assert legend.x0 >= max(ax.get_window_extent().x1 for ax in axes)
    assert 0 <= legend.y0 and legend.y1 <= figure.bbox.y1


def test_old_slices_file(tmp_path):
    # slices.npz from before arbitrary planes: x, y, z and one key set per
    # plane, with the log scaled grid and limits and no mask
    data = fake_slice(Plane((0, 1, 0), (0, 0.01, 0)))
    arrays = {f"XZ_{name}": getattr(data, name) for name in SLICE_ARRAYS}
    arrays["XZ_mask"] = np.ones(64, dtype=bool)
    grid, th1l, th2l, scale = log_modulus(data.E_mag, data.th1, data.th2)
    arrays["XZ_E_grid"] = grid
    arrays["XZ_limits"] = np.array([th1l, th2l, scale])
    path = tmp_path / "slices.npz"
    np.savez(
        path,
        planes=np.array([0.0, 0.01, 0.0]),
        tissues=np.array(["skin", "gm"]),
        created=np.array("stamp"),
        **arrays,
    )
    again = load_slices(path)
    assert again["planes"] == [axis_planes((0.0, 0.01, 0.0))[1]]
    loaded = again["slices"][0]
    np.testing.assert_allclose([loaded.th1, loaded.th2], [data.th1, data.th2])
    np.testing.assert_allclose(slice_image(loaded)[0].ravel(), grid)


def test_tilted_plane_frame():
    # drawn like the nearest axis plane (YZ: y to the right, z up), whichever
    # way the normal points
    for normal in [(-1.4, 0, 1), (1.4, 0, -1)]:
        _, e1, e2, n = Plane(normal, (0, 0, 0.05)).frame()
        np.testing.assert_allclose(e1, [0, 1, 0], atol=1e-12)
        assert e2[2] > 0.8 and np.allclose(np.cross(e1, e2), n)


def test_cut_through_mesh_edges():
    # an octahedron cut at its equator, four mesh edges lie in the plane and
    # must each give one segment, else the inside test flips. The cut stays at
    # the plane, moving it off the vertices fails on a dense head mesh
    P = np.array(
        [[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float
    )
    ring = [(0, 1), (1, 2), (2, 3), (3, 0)]
    t = np.array([[a, b, 4] for a, b in ring] + [[b, a, 5] for a, b in ring])
    Pi, edges, *_, val = meshplaneint_axis_nonmanifold(P, t, axis=2, val=0.0)
    assert val == 0.0 and np.all(Pi[:, 2] == 0)
    assert len(edges) == 4
    assert np.all(np.bincount(edges.ravel()) == 2)
    inside = _ray_cast_inside(np.array([[0.0, 0.0], [0.2, 0.3], [2.0, 0.0]]), Pi, edges)
    assert list(inside) == [True, True, False]


def test_coil_planes_miss():
    model = HeadModel.load(sphere_index(), verbose=False)
    result = Result(
        kind="tms",
        tissues=list(model.names),
        P=model.P,
        t=model.t,
        normals=model.normals,
        interface=model.interface,
        fields={},
    )
    # a coil axis pointing away from the head, the planes go through the
    # origin like tes and not half a metre out in the air
    coil = SimpleNamespace(centerline=np.array([[0, 0, 0.1], [0, 0, 0.2]]))
    assert coil_planes(result, [coil]) == default_planes()

    # pointing at the head, through the top of the brain however far away it
    # is, the sphere has no wm so the planes fall back to its innermost tissue
    coil = SimpleNamespace(centerline=np.array([[0, 0, 0.1], [0, 0, 0.075]]))
    top = model.P[np.unique(model.t[model.facets("brain")])][:, 2].max()
    xy, yz, z = coil_planes(result, [coil])
    assert np.allclose(z.point, (0, 0, top))
