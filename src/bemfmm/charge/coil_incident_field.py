import numpy as np

from .inc_field_electric import inc_field_electric


def coil_incident_field(P, t, coils):
    """Sum the coil fields averaged at the vertices of each facet."""
    Einc = np.zeros((len(t), 3))
    for coil in coils:
        EincP = inc_field_electric(coil, P, coil.dIdt, prec=1e-1)
        Einc += 1 / 3 * (EincP[t[:, 0], :] + EincP[t[:, 1], :] + EincP[t[:, 2], :])
    return Einc
