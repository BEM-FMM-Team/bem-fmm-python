"""
fmm3dpyfast and cbemfmm both run OpenMP loops, and on macOS each wheel bundles
a libomp. Two copies in one process crashed or hung cbemfmm's loops, so the
wheels give theirs one install id and dyld loads it once. Runs in a
subprocess so a hang fails here instead of stalling the run
"""

import subprocess
import sys
import textwrap

SCRIPT = textwrap.dedent(
    # python
    """
    import ctypes
    import os
    import sys

    import numpy as np
    from cbemfmm import potint
    from fmm3dpy import l3ddir, lfmm3d

    rng = np.random.default_rng(0)
    sources = rng.uniform(0, 1, (3, 20000))
    charges = rng.uniform(0, 1, 20000)
    r1 = np.array([0.010, 0.020, 0.030])
    r2 = np.array([0.0127, 0.0208, 0.0302])
    r3 = np.array([0.0109, 0.0231, 0.0297])
    normal = np.cross(r2 - r1, r3 - r1)
    normal /= np.linalg.norm(normal)
    obs = rng.uniform(0, 0.05, (20000, 3))
    exact = l3ddir(sources=sources, targets=sources[:, :20], charges=charges, pgt=1)

    # twice, the second round enters each runtime after the other one ran
    for _ in range(2):
        out = lfmm3d(eps=1e-6, sources=sources, charges=charges, pg=1)
        np.testing.assert_allclose(out.pot[:20], exact.pottarg, rtol=1e-5)
        I, Irho = potint(r1, r2, r3, normal, obs)
        assert np.all(np.isfinite(I)) and np.all(np.isfinite(Irho))

    if sys.platform == "darwin":
        dyld = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        dyld._dyld_get_image_name.argtypes = [ctypes.c_uint32]
        dyld._dyld_get_image_name.restype = ctypes.c_char_p
        images = [
            os.fsdecode(dyld._dyld_get_image_name(i))
            for i in range(dyld._dyld_image_count())
        ]
        runtimes = [p for p in images if os.path.basename(p) == "libomp.dylib"]
        assert len(runtimes) == 1, runtimes
    """
)


def test_fmm3d_and_cbemfmm_share_one_openmp_runtime():
    subprocess.run([sys.executable, "-c", SCRIPT], check=True, timeout=300)
