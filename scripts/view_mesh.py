#!/usr/bin/env python3
"""View one surface mesh without starting the BEM-FMM GUI."""

import argparse
import sys
from pathlib import Path

from bemfmm import softgl

MESH_SUFFIXES = {".stl", ".obj", ".ply", ".vtk", ".vtp"}


def load_mesh(path):
    import vedo

    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Mesh file not found: {path}")
    if path.suffix.lower() not in MESH_SUFFIXES:
        raise ValueError(f"Unsupported mesh format: {path.suffix}")
    mesh = vedo.Mesh(str(path))
    if not mesh.npoints or not mesh.ncells:
        raise ValueError(f"No surface mesh found in {path}")
    return mesh


def choose_file():
    from PySide6.QtWidgets import QApplication, QFileDialog

    app = QApplication.instance() or QApplication(sys.argv[:1])
    path, _ = QFileDialog.getOpenFileName(
        None,
        "Open mesh",
        "",
        "Surface meshes (*.stl *.obj *.ply *.vtk *.vtp);;All files (*)",
    )
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesh", nargs="?", help="Mesh file; omit to choose a file")
    args = parser.parse_args()
    if not softgl.setup():
        sys.exit("view_mesh: no usable OpenGL")
    path = args.mesh or choose_file()
    if not path:
        return
    try:
        mesh = load_mesh(path)
    except (OSError, ValueError) as error:
        sys.exit(f"view_mesh: {error}")

    import vedo

    print("Drag to rotate, scroll to zoom, press w for wireframe, q to quit.")
    vedo.show(mesh, axes=1, title=f"Mesh viewer: {Path(path).name}")


if __name__ == "__main__":
    main()
