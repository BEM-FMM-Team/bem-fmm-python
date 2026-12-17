Files
=====

Project
-------

A project is a folder with a head model and the work done on it:

::

    my_head/
      project.yaml        name, tissue index and skin tissue
      tissue_index.yaml
      skin.stl, ...
      setups/             setup files
      runs/               one folder per run

``project.yaml``:

.. code-block:: yaml

    version: 1
    name: Subject 01
    index: tissue_index.yaml
    skin: skin
    flip_xy: true
    deduplicate_interfaces: true
    smooth_nonmanifold: true
    tissue_colors:
      skin: [1.0, 1.0, 1.0]

``index`` is relative to the project folder, ``skin`` is the tissue coils and
electrodes sit on. All keys but ``version`` may be left out, and so may the
whole file: a folder with a ``tissue_index.yaml`` is a project named after the
folder. The default head and the sphere that ship with the package are
projects too, read only, so their runs go to the output folder.

``flip_xy`` applies the X/Y coordinate flip used by the Sim4Life mesh source.
``deduplicate_interfaces`` welds vertices across tissue meshes and merges
coincident triangles, assigning each shared face the conductivity of its
neighboring tissue. ``smooth_nonmanifold`` applies the prototype's pinned
Taubin smoothing to the combined mesh after interface merging. These three
processing options are off by default. ``tissue_colors`` maps
tissue names to RGB triplets in the range 0 to 1 or ``#RRGGBB`` values; it is
used for model surfaces and tissue outlines in slice plots.

``transforms`` optionally maps tissue names to rigid 4x4 homogeneous matrices.
Their translations are in meters, in model coordinates after ``flip_xy``.
They are applied to the combined mesh before smoothing; tissues sharing a
welded vertex must have identical transforms. The original mesh files remain
unchanged. Transformed runs include a project snapshot in the run folder.

``tissue_groups`` optionally maps named groups to lists of tissue names.
Groups are for organization and display or movement selection; they do not
change geometry or conductivities. They are copied with a project.

Tissue index
------------

A ``.yaml`` file that lists the tissues of a model, one closed surface each:

.. code-block:: yaml

    shells:
      skin : [0.4650, "FreeSpace", "skin.stl"]
      bone : [0.010,  "skin",      "bone.stl"]
      gm   : [0.2750, "bone",      "gm.stl"]

Each row is ``name : [conductivity inside in S/m, tissue outside, mesh file]``.
For ordinary nested models, the outside tissue must be another row or
``FreeSpace`` (air). Mesh paths are relative to the index file and the meshes
are in mm. Normals must point out of the tissue. With
``deduplicate_interfaces`` enabled, coincident faces are treated as shared
interfaces and the outside value applies only to faces without a matching
neighboring surface.

External models and mesh tools
------------------------------

The #184-S40 model is kept separately and is not included as a preset. After
downloading it, open its project folder with **Open folder...** or use
``bemfmm gui --project path/to/model``.

To make a modified skin for a shared-interface model, the interactive script
preserves vertices shared with the other indexed tissues. For example:

.. code-block:: sh

    .venv/bin/python scripts/deidentify_skin.py --index path/to/model/tissue_index.yaml --skin skin --output path/to/skin-smoothed.stl

Drag the box handles around the face, set the iterations and strength, and use
**Preview**, **Edit selection**, **Reset**, and **Save as...**. The box is
hidden in preview so the surface remains visible. ``--iterations`` and
``--strength`` set the initial controls. Select the resulting skin instead of the original when
creating the non-nested project. Inspect the result: smoothing does not
guarantee that identifying features have been removed.

To view one mesh without opening the main GUI, run
``.venv/bin/python scripts/view_mesh.py path/to/mesh.stl``. Omit the path to
choose a file. Drag to rotate, scroll to zoom, press **w** for wireframe, and
**q** to quit.

Default conductivities
----------------------

New tissues and **Defaults** use ``assets/conductivities.yaml``. Its
assignments reproduce the IT'IS low-frequency database values in https://itis.swiss/virtual-population/tissue-properties/database/low-frequency-conductivity, including
multiple tissues sharing a value. Its index does not record the frequency;
verify suitability for your simulation.
Existing projects keep their stored values unless edited or **Defaults** is
pressed. Unknown tissues use 0.3 S/m on creation; **Defaults** leaves their
current values unchanged and reports them. The previous SimNIBS values and
their citations are retained as comments in the YAML file.

Names and aliases can appear in filenames, for example ``sub01_scalp.stl``.
The longest matching name takes precedence, so ``skull_cortical`` is not
mistaken for generic ``skull``. The original model distinguished cortical
and cancellous bone, and grey and white cerebellum. For ambiguous ``bone`` /
``skull`` and ``cerebellum`` labels, the previous SimNIBS defaults are retained;
choose a more specific name or enter the intended value manually.

=============== ======================================================================
S/m             Tissue names (IT'IS low-frequency database)
=============== ======================================================================
0.148297        Skin
0               Air_internal
0.0776213       Other_tissues
0.006302        Skull_cortical, Vertebrae_cortical
0.0804595       Skull_cancellous, Vertebrae_cancellous
0.06            Dura
1.879           Cerebrospinal_fluid, Ventricles
0.419055        Cerebrum_grey_matter, Cerebellum_grey_matter, Hippocampus,
                Amygdala, Caudate_nucleus, Globus_pallidus, Midbrain_ventral,
                Nucleus_accumbens, Putamen
0.347954        Cerebrum_white_matter, Cerebellum_white_matter, Nerve_cranial_II_optic
2.16            Eyes
0.461008        Mucosa, Muscle_ocular, Muscle, Tongue
0.610954        Spinal_cord
0.66246         Artery, Vein
0.475           Thalamus
0.357           Brainstem
0.73926         Cartilage, Intervertebral_disc, Nasal_septum
0.5586          Parotid_gland, Sublingual_gland, Submandibular_gland
0.367577        Tendon_galea_aponeurotica, Tendon_temporalis
=============== ======================================================================

Setup
-----

A ``.json`` file written by the gui (File > Save setup) and read by
``bemfmm tms --setup`` and ``bemfmm tes --setup``:

.. code-block:: json

    {
      "version": 2,
      "tissue_index": "C:/models/subject01/tissue_index.yaml",
      "mode": "tdcs",
      "skin": "skin",
      "planes": [
        {"normal": [0.0, 0.0, 1.0], "point": [0.0, 0.0, 0.01]},
        {"normal": [1.0, -1.0, 0.0], "point": [0.0, 0.0, 0.0]}
      ],
      "coils": [
        {"name": "figure_eight 1", "type": "figure_eight", "params": {"...": "..."},
         "com": [0.046, -0.012, 0.083], "rot": [0.13, 0.13, 0.39, 0.90],
         "distance": 0.01, "dIdt": 9.4e7}
      ],
      "electrodes": [
        {"name": "E0", "center": [0.0, 0.0, 0.042], "normal": [0.0, 0.0, 1.0],
         "radius": 0.008, "voltage": 1.0,
         "shape": {"name": "Custom", "vertices":
           [[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]]}
      ]
    }

Lengths are in meters, ``rot`` is a quaternion (x, y, z, w) and ``dIdt`` is in
A/s. ``tissue_index`` is relative to the setup when the setup is inside the
index's project folder (``../tissue_index.yaml`` for ``setups/``), so a
project can be moved or copied with its setups, and absolute otherwise. An
absolute path into ``bemfmm/assets`` that is not found, from a setup made on
another computer, opens the bundled model installed here. ``mode`` is the kind of study the setup was made for, ``tms`` or ``tdcs``
(TES, the key keeps its old name), and ``skin`` the
surface the coils and electrodes sit on, both may be missing in older setups.
``planes`` are the slice planes, each a normal and a point on it. Setups before
version 2 stored the x, y, z of the three axis planes, they still open.
``shape`` is optional and stores a normalized two-dimensional polygon outline;
setups without it continue to open as circles. ``radius`` remains the size for
built-in and legacy shapes; custom polygons store their base size with the
shape. New setups store ``scale_x`` and ``scale_y`` (multipliers, default 1)
and ``rotation_deg`` (the in-plane angle, default 0). Older setups with a
uniform ``scale`` use that value for both axes; setups without scale or
rotation retain their original size and orientation. Regular custom polygons
store their side count, corner settings, width, height and unscaled radius with
the shape.
Coils are stored by type and parameters and rebuilt when the setup is read, a
``template`` coil stores the path of its ``.mat`` file.

Run folder
----------

Each run from the gui gets its own folder:

======================= ======================================================
``setup.json``          exactly what was solved
``tissue_index.yaml``   only when the tissues were edited but not saved
``result.json``         run information
``result.npz``          mesh and per facet quantities
``slices.npz``          E-field slices, when they were computed
``*.mat`` and others    quantities exported with Also export or Export results
======================= ======================================================

``result.json`` holds the kind of run, the tissue names, the solver options,
the number of iterations and final residual, timings per stage, the date, the
package version and git commit, and the fingerprint of the model it was solved
on. TES results also list every electrode with its facets, set and solved
voltage and current, the total current and the power. TMS results list the
coils and how far the solved charge is from adding up to zero
(``conservation_law_error``, the total charge over the total of its absolute
value, taken before the charge is smoothed).

``result.npz`` holds ``P`` and ``t`` (the combined mesh, 0 based), ``normals``,
``interface`` (inside and outside tissue of every facet), ``resvec`` and one
``field_<name>`` array per quantity:

=========== =========================================================
``c``       surface charge density divided by eps0 (V/m)
``E``       E-field just inside the surface, averaged over the facet, N x 3 (V/m)
``Emag``    magnitude of ``E`` (V/m)
``En``      normal component of the continuous E-field (V/m)
``Jn``      outward normal current density just inside the surface (A/m^2)
``Pot``     surface potential, TES only (V)
=========== =========================================================

TES results also store ``electrodes``, the electrode number of every facet
(0 for none).

Slices
------

``slices.npz`` holds ``planes``, one row per plane with its normal and a point
on it in meters (N x 6), and for plane number ``i`` the grid axes ``s<i>_u``
and ``s<i>_v``, the E-field magnitude on the grid in V/m (``s<i>_E_mag``),
which grid points are inside the head (``s<i>_mask``), the color range
``s<i>_range`` (lowest and highest value in V/m) and the tissue outlines
(``s<i>_points_2d``, ``s<i>_edges``, ``s<i>_ci``). The grid and outlines are in
the plane's own coordinates. The log scale is applied when the slices are
drawn. ``tissues`` has the tissue names and ``created`` the date of the result
the slices belong to. Load it with ``bemfmm.plot.slice.load_slices``, which
also reads older files: keyed ``XY``, ``XZ`` and ``YZ``, and with log scaled
limits (``_limits``) instead of ``_range``. Their mask marks every point as
inside, so the field outside the head is always drawn for them.

Exported quantities
-------------------

One file per quantity, named after it (``En.mat``, ``E_gm.mat`` when only one
tissue was exported). Scalars are one column, ``E`` three. With the mesh
included, ``P`` is in meters and ``t`` counts from 1 in ``.mat`` files, from 0
otherwise.

MATLAB model
------------

``bemfmm export-matlab`` writes ``CombinedMesh.mat`` with the combined mesh in
mm and 1 based indices, for the MATLAB scripts.
