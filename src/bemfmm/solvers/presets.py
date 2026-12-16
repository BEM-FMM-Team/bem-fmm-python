from .tdcs import TDCSOptions
from .tms import TMSOptions

# solver presets per mode: neighbor integrals, potential integrals (TES
# only), max iterations and tolerance. Default is the command line default
SOLVER_PRESETS = {
    "tms": {
        "Default": (TMSOptions.num_neighbors, None, TMSOptions.iter, TMSOptions.relres),
        "Accurate": (64, None, 80, 1e-6),
        "Fast": (4, None, 20, 1e-3),
    },
    "tdcs": {
        "Default": (
            TDCSOptions.num_neighbors,
            TDCSOptions.num_neighbors_p,
            TDCSOptions.iter,
            TDCSOptions.relres,
        ),
        "Accurate": (512, 512, 80, 1e-6),
        "Fast": (4, 32, 20, 1e-3),
    },
}
