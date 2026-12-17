from typing import Any

import numpy as np

from bemfmm.charge.fmm3d import lfmm3d


def surface_field_potential_accurate(
    c: np.ndarray[tuple[Any, ...], np.dtype[np.float64]],
    center: np.ndarray[tuple[Any, ...], np.dtype[np.float64]],
    area: np.ndarray[tuple[Any, ...], np.dtype[np.float64]],
    prec: float = 1e-2,
):
    """
     This function computes CONTINUOUS electric field and the full potential
     on a surface facet due to charges on ALL OTHER facets including
     accurate neighbor integrals. Self-terms causing discontinuity may not
     be included for electric field
    To obtain the true field/potential, divide the result(s) by eps0;
     Copyright SNM 2018-2020

    FMM 2019
    Potentials of surface charges
    FMM plus correction

    SP 2026
    """

    pg = 1
    #   only potential here
    sources = center.T
    charges = c.reshape(-1, 1) * area
    U = lfmm3d(eps=prec, sources=sources, charges=charges, pg=pg)
    Potential = U.pot.T

    return Potential
