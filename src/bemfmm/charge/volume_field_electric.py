from itertools import chain

import numpy as np

# pyrefly: ignore [missing-import]
from cbemfmm import volume_near_ints
from scipy.spatial import cKDTree

from bemfmm.charge.fmm3d import lfmm3d

# points whose near facets are held at once, a head slice has about 300 each
CHUNK = 20000


def volume_field_electric(Points, c, P, t, Center, Area, normals, R, prec):
    """
    E-field of the surface charges c at Points. The FMM takes every facet as a
    point charge at its center, then the facets with their center within R mean
    facet sizes of a point are replaced by their exact integrals. One call for
    many points is much faster than many calls, the FMM goes over all facets
    each time
    """
    c = np.ravel(c)
    Area = np.ravel(Area)
    U = lfmm3d(eps=prec, sources=Center.T, charges=c * Area, targets=Points.T, pgt=2)
    E = -U.gradtarg.T

    radius = R * np.mean(np.sqrt(Area))
    tree = cKDTree(Center)
    for start in range(0, len(Points), CHUNK):
        points = Points[start : start + CHUNK]
        near = tree.query_ball_point(points, radius, workers=-1)
        ptr = np.zeros(len(points) + 1, dtype=np.int64)
        np.cumsum([len(facets) for facets in near], out=ptr[1:])
        idx = np.fromiter(chain.from_iterable(near), np.int64, ptr[-1])
        E[start : start + CHUNK] += volume_near_ints(
            points, ptr, idx, P, t, normals, Center, Area, c
        )
    return E
