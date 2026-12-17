#!/usr/bin/env python3
"""Launch the standalone skin deidentification editor."""

if __name__ == "__main__":
    import sys

    from bemfmm import softgl

    if not softgl.setup():
        sys.exit("deidentify_skin: no usable OpenGL")

from bemfmm.gui.deidentify_skin import main, shared_vertices, smooth_region


if __name__ == "__main__":
    main()
