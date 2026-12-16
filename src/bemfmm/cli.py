import os
import sys
from pathlib import Path
from time import perf_counter
from typing import Literal, Optional

import typer

from bemfmm import softgl

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Charge based BEM-FMM for TMS and TES",
)

SaveFormat = Literal["none", "csv", "mat", "npz", "pkl"]
# tdcs is the old name of tes
Mode = Literal["tms", "tes", "tdcs"]


def load_project(project):
    from bemfmm.project import Project

    if project is None:
        return None
    try:
        return Project.load(project)
    except (OSError, ValueError) as error:
        typer.echo(f"error: {error}", err=True)
        raise typer.Exit(1)


def resolve_setup(setup, project):
    # a setup name that is not a file is looked up in the project's setups
    if setup and project is not None and not Path(setup).exists():
        path = project.setups_dir / Path(setup).with_suffix(".json").name
        if path.is_file():
            return path
    if setup and not Path(setup).is_file():
        typer.echo(f"error: setup not found: {setup}", err=True)
        raise typer.Exit(1)
    return setup


def resolve_index(tissue_index, scene, project=None):
    from bemfmm.model import default_index

    if tissue_index:
        return Path(tissue_index)
    if project is not None:
        return project.index_path
    if scene is not None and scene.tissue_index:
        return Path(scene.tissue_index)
    return default_index()


def output_path(output_dir):
    if output_dir is None:
        output_dir = Path(os.getcwd()) / "__output__"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    # keep run output out of git, a .gitignore already there is left alone
    gitignore = output_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n")
    return output_dir


def run_output(output_dir, project, kind):
    # a writable project keeps its runs, one folder each
    if output_dir is None and project is not None and not project.read_only:
        output_dir = project.run_dir(kind)
    return output_path(output_dir)


def progress_printer(enabled):
    # machine readable progress for the gui, one line per update
    if not enabled:
        return None

    def progress(stage, done, total, residual=None):
        # float first, the repr of a numpy float is np.float64(...)
        extra = "" if residual is None else f" {float(residual)!r}"
        print(f"@progress {stage} {done} {total}{extra}", flush=True)

    return progress


def save_fields(result, output_dir, save_format, save):
    if save_format == "none":
        return
    names = []
    for name in save:
        if name not in result.fields:
            print(f"{name} is not a field of this result, skipping")
            continue
        names.append(name)
    # per facet values are written as columns, like the matlab code
    for name, path in zip(names, result.export(output_dir, names, save_format)):
        print(f"Saved {name} to {path}")


def write_slices(result, output_dir, planes, coils=(), progress=None):
    from bemfmm.planes import default_planes
    from bemfmm.plot.results import coil_planes, compute_slices
    from bemfmm.plot.slice import save_slices

    if planes is None:
        planes = coil_planes(result, coils) if coils else default_planes()
    start = perf_counter()
    slices = compute_slices(result, planes, "gm", coils, progress)
    path = save_slices(
        output_dir / "slices.npz",
        planes,
        slices,
        result.tissues,
        result.info.get("created", ""),
        result.info.get("tissue_colors", {}),
    )
    print(f"Saved slices to {path} in {perf_counter() - start:.1f}s")
    return slices


def saved_slices(directory, result):
    # slices.npz from `bemfmm slices` or --slices, if it belongs to this result
    from bemfmm.plot.slice import load_slices

    path = Path(directory) / "slices.npz"
    if not path.is_file():
        return None
    data = load_slices(path)
    if data["created"] != result.info.get("created", ""):
        return None
    return data


@app.command()
def gui(
    project: Optional[str] = typer.Option(
        None, help="Project folder to open, without it the gui asks"
    ),
    tissue_index: Optional[str] = typer.Option(None, help="Tissue index to open"),
    setup: Optional[str] = typer.Option(None, help="Setup (.json) to open"),
    mode: Optional[Mode] = typer.Option(
        None, help="Start in TMS or TES mode, the last one used by default"
    ),
    no_3d: bool = typer.Option(
        False, "--no-3d", help="Run without the 3D view, for remote desktops"
    ),
):
    """Open the graphical interface."""
    from bemfmm.gui.app import run

    # the gui keeps the mode as tms or tdcs
    mode = "tdcs" if mode == "tes" else mode
    # the project is read in run, loading it here would load vtk before the
    # software OpenGL is set up
    sys.exit(run(tissue_index, setup, no_3d, mode, project))


@app.command()
def tms(
    setup: Optional[str] = typer.Option(
        None, help="Setup (.json) with coils, or the name of one in the project"
    ),
    project: Optional[str] = typer.Option(
        None, help="Project folder, for its model and runs folder"
    ),
    tissue_index: Optional[str] = None,
    num_neighbors: int = 4,
    iter: int = 40,
    relres: float = 1e-4,
    weight: float = 0.5,
    output_dir: Optional[str] = None,
    save_format: SaveFormat = "none",
    save: list[str] = typer.Option(["E", "c", "En"], "--save", "-s"),
    plot_tissue: str = "wm",
    slices: bool = typer.Option(False, help="Also save E-field slices"),
    plot: bool = True,
    progress: bool = typer.Option(False, hidden=True),
):
    """Solve TMS for the coils in a setup, or the default coil."""
    if plot:
        softgl.setup()
    from bemfmm.coils import default_coil
    from bemfmm.plot.results import show_tms
    from bemfmm.project import Project
    from bemfmm.scene import Scene
    from bemfmm.solvers.tms import TMSOptions, solve

    project = load_project(project)
    setup = resolve_setup(setup, project)
    scene = Scene.load(setup) if setup else None
    index_path = resolve_index(tissue_index, scene, project)
    model_project = Project.for_index(index_path)
    model = model_project.model(index_path=index_path)

    if scene is None:
        coils, planes = [default_coil()], None
        print("Using Default coil")
    else:
        coils, planes = scene.coils, scene.planes
        print(f"Using coils from {setup}")

    start = perf_counter()
    result = solve(
        model,
        coils,
        TMSOptions(num_neighbors, iter, relres, weight),
        progress_printer(progress),
    )
    result.info["tissue_colors"] = model_project.tissue_colors
    print(f"Solved in {perf_counter() - start:.1f}s")

    output_dir = run_output(output_dir, project, "tms")
    print(f"Saved result to {result.save(output_dir)}")
    save_fields(result, output_dir, save_format, save)
    slice_data = None
    if slices:
        slice_data = write_slices(
            result, output_dir, planes, coils, progress_printer(progress)
        )

    if plot:
        show_tms(result, coils, planes, plot_tissue, slices=slice_data)
        print("Close all plot windows to exit")


@app.command()
def tes(
    setup: Optional[str] = typer.Option(
        None, help="Setup (.json) with electrodes, or the name of one in the project"
    ),
    project: Optional[str] = typer.Option(
        None, help="Project folder, for its model and runs folder"
    ),
    tissue_index: Optional[str] = None,
    skin: Optional[str] = typer.Option(
        None, help="Tissue the electrodes sit on, from the setup, project or skin"
    ),
    num_neighbors: int = 64,
    num_neighbors_p: int = 512,
    iter: int = 80,
    relres: float = 1e-5,
    weight: float = 0.5,
    output_dir: Optional[str] = None,
    save_format: SaveFormat = "none",
    save: list[str] = typer.Option(["E", "c", "En"], "--save", "-s"),
    plot_tissue: str = "gm",
    slices: bool = typer.Option(False, help="Also save E-field slices"),
    plot: bool = True,
    progress: bool = typer.Option(False, hidden=True),
):
    """Solve TES for the electrodes in a setup, or the default montage."""
    if plot:
        softgl.setup()
    from bemfmm.electrode import montage_problem
    from bemfmm.plot.results import show_tdcs
    from bemfmm.project import Project
    from bemfmm.scene import Scene
    from bemfmm.solvers.tdcs import TDCSOptions, default_electrodes, solve

    project = load_project(project)
    setup = resolve_setup(setup, project)
    scene = Scene.load(setup) if setup else None
    if scene is None:
        electrodes, planes = default_electrodes(), None
        print("Using Default electrodes")
    else:
        electrodes, planes = scene.electrodes, scene.planes
        print(f"Using electrodes from {setup}")
    problem = montage_problem(electrodes)
    if problem:
        typer.echo(f"error: {problem}", err=True)
        raise typer.Exit(1)

    index_path = resolve_index(tissue_index, scene, project)
    model_project = Project.for_index(index_path)
    model = model_project.model(index_path=index_path)
    skin = (
        skin
        or (scene.skin if scene else "")
        or (project and project.skin)
        or model_project.skin
    )
    skin = skin or "skin"

    start = perf_counter()
    result = solve(
        model,
        electrodes,
        TDCSOptions(num_neighbors, num_neighbors_p, iter, relres, weight, skin),
        progress_printer(progress),
    )
    result.info["tissue_colors"] = model_project.tissue_colors
    print(f"Solved in {perf_counter() - start:.1f}s")

    info = result.info
    print("\nElectrode      Set [V]   Solved [V]   Current [mA]")
    for e in info["electrodes"]:
        print(
            f"{e['name']:<12} {e['voltage']:>9.4f} {e['solved_voltage']:>12.4f} {e['current'] * 1e3:>14.4f}"
        )
    print(f"""Total current (should be ~0): {info['total_current'] * 1e3:.4e} mA
Power loss: {info['power']:.4e} W""")

    output_dir = run_output(output_dir, project, "tes")
    print(f"Saved result to {result.save(output_dir)}")
    save_fields(result, output_dir, save_format, save)
    slice_data = None
    if slices:
        slice_data = write_slices(
            result, output_dir, planes, progress=progress_printer(progress)
        )

    if plot:
        show_tdcs(result, planes, plot_tissue, skin, slice_data)
        print("Close all plot windows to exit")


# the old name, kept for scripts
app.command("tdcs", hidden=True)(tes)


@app.command()
def sphere(
    num_neighbors: int = typer.Option(0, help="0 skips the neighbor integrals"),
    output_dir: Optional[str] = None,
    plot: bool = True,
    progress: bool = typer.Option(False, hidden=True),
):
    """Four-tissue sphere in a uniform field, a check of the charge engine."""
    if plot:
        softgl.setup()
    from bemfmm.model import HeadModel, sphere_index
    from bemfmm.plot.results import show_uniform
    from bemfmm.solvers.uniform import UniformOptions, solve

    model = HeadModel.load(sphere_index())
    result = solve(
        model, UniformOptions(num_neighbors=num_neighbors), progress_printer(progress)
    )

    output_dir = output_path(output_dir)
    print(f"Saved result to {result.save(output_dir)}")

    if plot:
        show_uniform(result)
        print("Close all plot windows to exit")


@app.command()
def show(
    result: str = typer.Argument(..., help="Result folder or its result.json"),
    plot_tissue: Optional[str] = None,
):
    """Open the plot windows for a saved result."""
    softgl.setup()
    from bemfmm.coils import Coil
    from bemfmm.plot.results import show_tdcs, show_tms, show_uniform
    from bemfmm.results import Result
    from bemfmm.scene import Scene

    path = Path(result)
    directory = path if path.is_dir() else path.parent
    res = Result.load(directory)

    setup = directory / "setup.json"
    planes = Scene.load(setup).planes if setup.is_file() else None
    saved = saved_slices(directory, res)
    slices = None
    if saved is not None:
        slices, planes = saved["slices"], saved["planes"]

    if res.kind == "tms":
        coils = [Coil.from_dict(d) for d in res.info["coils"]]
        show_tms(res, coils, planes, plot_tissue or "wm", slices=slices)
    elif res.kind == "tdcs":
        skin = res.info["options"]["skin"]
        show_tdcs(res, planes, plot_tissue or "gm", skin, slices)
    else:
        show_uniform(res, plot_tissue or "gm")
    # the plot windows are non-daemon processes, python waits for them on exit
    print("Close all plot windows to exit")


@app.command("slices")
def slices_command(
    result: str = typer.Argument(..., help="Result folder or its result.json"),
    planes: Optional[tuple[float, float, float]] = typer.Option(
        None, help="x y z in mm, the three axis planes through that point"
    ),
    plane: Optional[list[str]] = typer.Option(
        None,
        help="'nx,ny,nz,px,py,pz', a plane by its normal and a point on it in "
        "mm, can be given more than once",
    ),
    progress: bool = typer.Option(False, hidden=True),
):
    """Compute E-field slices for a saved result, saved next to it.

    The planes are --plane, else --planes, else the ones in the run's setup.
    """
    from bemfmm.coils import Coil
    from bemfmm.planes import axis_planes, parse_plane
    from bemfmm.results import Result
    from bemfmm.scene import Scene

    try:
        plane = [parse_plane(p) for p in plane or []]
    except ValueError as e:
        typer.echo(f"error: --plane {e}", err=True)
        raise typer.Exit(1)

    path = Path(result)
    directory = path if path.is_dir() else path.parent
    res = Result.load(directory)
    coils = [Coil.from_dict(d) for d in res.info.get("coils", [])]

    if plane:
        planes = plane
    elif planes:
        planes = axis_planes([p * 1e-3 for p in planes])
    elif (directory / "setup.json").is_file():
        planes = Scene.load(directory / "setup.json").planes
    else:
        planes = None
    write_slices(res, directory, planes, coils, progress_printer(progress))


@app.command()
def dipole():
    """Primary field of a current dipole on a skull surface."""
    from bemfmm.examples.dipole import run

    run()


@app.command()
def opengl():
    """Say which OpenGL the 3D view uses, setting up Mesa on Windows when needed."""
    if not softgl.setup():
        sys.exit("no usable OpenGL, the 3D view will not open")
    print(f"3D view uses {os.environ.get(softgl.ENV) or 'the system OpenGL'}")
    print(softgl.opengl_works(os.environ.get(softgl.ENV))[1])


@app.command("export-matlab")
def export_matlab(
    project: Optional[str] = typer.Option(None, help="Project folder"),
    tissue_index: Optional[str] = None,
    out: str = typer.Option("CombinedMesh.mat", help="Output .mat file"),
):
    """Write a tissue index as CombinedMesh.mat for the matlab scripts."""
    from bemfmm.export import export_matlab as export
    from bemfmm.project import Project

    index_path = resolve_index(tissue_index, None, load_project(project))
    model = Project.for_index(index_path).model(index_path=index_path)
    export(model, out)
    print(f"Saved {out}")


project_app = typer.Typer(no_args_is_help=True, help="Projects: a model and its work")
app.add_typer(project_app, name="project")


@project_app.command("info")
def project_info(folder: str = typer.Argument(".", help="Project folder")):
    """Show a project: its model, setups and runs."""
    from bemfmm.model import read_index

    project = load_project(folder)
    print(f"{project.name}  ({project.root})")
    if project.read_only:
        print("read only, runs go to the output folder")
    problems = project.problems()
    for problem in problems:
        print(f"problem: {problem}")
    if not problems:
        shells = read_index(project.index_path)
        print(f"tissues: {', '.join(shells)}, skin is {project.skin}")
    setups = ", ".join(path.stem for path in project.setups()) or "none"
    print(f"setups: {setups}")
    print(f"runs: {len(project.runs())}")
    if problems:
        raise typer.Exit(1)


@project_app.command("new")
def project_new(
    folder: str = typer.Argument(..., help="New project folder"),
    meshes: list[str] = typer.Argument(..., help="Closed surfaces, in mm"),
    name: Optional[str] = typer.Option(None, help="Name, the folder name by default"),
    skin: Optional[str] = typer.Option(
        None, help="Tissue coils and electrodes sit on, the outermost by default"
    ),
):
    """Make a project from surface meshes, with the tissues nested by containment."""
    from bemfmm.model import read_index
    from bemfmm.project import new_project

    try:
        project, problems = new_project(folder, meshes, name or "", skin or "")
    except (OSError, ValueError) as error:
        typer.echo(f"error: {error}", err=True)
        raise typer.Exit(1)

    shells = read_index(project.index_path)
    width = max(len(t) for t in shells)
    print(f"{'tissue':<{width}}  S/m     outside")
    for tissue, (cond, outside, _) in shells.items():
        print(f"{tissue:<{width}}  {cond:<6.4g}  {outside}")
    print(f"Saved {project.root}, skin is {project.skin}")
    for problem in problems:
        print(f"problem: {problem}")
    if problems:
        print("Fix the surfaces, or the tissue index by hand, before solving.")


@project_app.command("init")
def project_init(
    folder: str = typer.Argument(".", help="Folder with a tissue index"),
    name: Optional[str] = typer.Option(None, help="Name, the folder name by default"),
    skin: str = typer.Option("skin", help="Tissue coils and electrodes sit on"),
):
    """Make a folder with a tissue index a project, by writing project.yaml."""
    from bemfmm.project import PROJECT_FILE, Project

    project = Project(Path(folder), name=name or "", skin=skin)
    if (project.root / PROJECT_FILE).exists():
        typer.echo(f"error: {project.root / PROJECT_FILE} already exists", err=True)
        raise typer.Exit(1)
    problems = project.problems()
    if problems:
        typer.echo(f"error: {problems[0]}", err=True)
        raise typer.Exit(1)
    project.save()
    print(f"Saved {project.root / PROJECT_FILE}")
