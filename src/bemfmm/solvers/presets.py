from .tdcs import TDCSOptions
from .tms import TMSOptions

# solver presets per mode: neighbor integrals, potential integrals (TES
# only), max iterations and tolerance. Default is the command line default
SOLVER_PRESETS = {
    "tms": {
        "Default": (TMSOptions.num_neighbors, None, TMSOptions.iter, TMSOptions.relres),
        "Accurate": (128, None, 80, 1e-6),
        "Fast": (16, None, 80, 1e-6),
    },
    "tdcs": {
        "Default": (
            TDCSOptions.num_neighbors,
            TDCSOptions.num_neighbors_p,
            TDCSOptions.iter,
            TDCSOptions.relres,
        ),
        "Accurate": (128, 64, 80, 1e-6),
        "Fast": (16, 4, 80, 1e-6),
    },
}
