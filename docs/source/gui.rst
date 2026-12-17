The graphical interface
=======================

Start it with ``bemfmm gui``. Options::

    bemfmm gui --project my_head                    open a project, without asking
    bemfmm gui --mode tes                           start in TES mode
    bemfmm gui --tissue-index my_model/tissue_index.yaml
    bemfmm gui --setup study/setup.json             open a saved setup
    bemfmm gui --no-3d                              no 3D view, for remote desktops

The window has a side panel with five tabs on the left and the result views on
the right.

Projects
--------

The program works in a project: a folder with a head model, its setups and its
runs (see :doc:`files`). At start it asks which one to open: the bundled
default head and four-layer sphere, the recent projects (the last one
selected), **Open folder...** for any other and **New from surfaces...** to
make one. Untick **Ask at startup** to open the last project directly, File >
Open project brings the dialog back. ``--project``, ``--tissue-index`` and
``--setup`` skip it.

The Project box at the top of the Model tab names the open project, with
**Open**, **New** and **Copy**, also in the File menu:

- **New** asks for nested or non-nested shared-interface surfaces, closed
  meshes (in mm), and an empty folder. Nested surfaces are placed inside the
  smallest surface that contains them. For non-nested models, choose the skin
  tissue; coincident triangles are merged and unmatched faces are treated as
  exposed to air. Shared faces must have matching triangles and vertices.
  Conductivities are estimated from file names; check them before solving.
  Problems with the surfaces are listed.
- **Copy** copies the model and the setups, not the runs, to an empty folder
  and opens the copy.
- **Setups** lists the setups saved in the project, **Open** opens one.

**Smooth model on load** applies Taubin smoothing after combining the mesh,
without changing the original files. Shared interfaces remain welded.
The option is saved with the project; copy a read-only project to change it.
You can also choose smoothing when making a new project.

**Edit > Model > Deidentify skin...** opens an interactive editor for the project's skin.
Drag the box around the face, adjust the iterations and strength, and use
**Preview**. The box is hidden during preview; **Edit selection** brings it
back. **Save as...** writes a separate STL and does not change the project.
Inspect the result: smoothing does not guarantee anonymity.

Runs go into the project's ``runs`` folder. The bundled projects are read
only, their runs go to the output folder of the Settings. Copy one to keep its
work together. Opening another project starts an empty setup, and coils and
electrodes sit on the project's skin tissue.

TMS or TES
-----------

The program is always in one of two modes, and the mode is shown in four
places: the two buttons at the left of the toolbar, the window title, the badge
in the status bar and the name of the second tab (**Coils** or **Electrodes**).
The run button says **Run TMS** or **Run TES**.

Switch with the toolbar buttons, the Mode menu, or Ctrl+1 and Ctrl+2. Coils and
electrodes are both kept while switching. Only the ones of the current mode are
shown and only those are solved. Without ``--mode`` the program starts in the
mode used last, which Settings can change.

Model tab
---------

Opens a tissue index and shows it as a table. **Project details** expands the
project and tissue-index controls. The Model panel scrolls when space is limited.
**Edit > Model > Tissues...** opens the same editor in a larger window; edits
remain staged when the window is closed.

- **Tissue**: the name, double click to rename it. Other rows that point at it
  follow the new name.
- **S/m**: conductivity inside the surface. Type values directly; scrolling
  and arrow keys do not change them.
- **Outside**: the tissue just outside the surface, ``FreeSpace`` for air.
- **Mesh file**: the surface mesh (``.stl``, ``.obj``, ``.ply`` or ``.vtk``, in mm).

**Add** reads more surfaces, named after their files and with the default
conductivity when the name is in the list (see :doc:`files`, ``scalp.stl``
gets 0.148297 S/m), else 0.3 S/m. **Remove** deletes the selected row (whatever
was inside it moves to its outside). **Defaults** sets every tissue to its
global default conductivity; the status bar names unknown tissues. Existing
project conductivities do not change unless edited or reset with **Defaults**.
**Apply** checks
the table and reloads the model with it, **Save as** writes it to a new tissue
index. A run with applied but unsaved edits writes the edited index into the
run folder, so the run can always be repeated. Until **Apply** is pressed,
display controls continue to show the applied model, including any tissues
staged for removal. **Apply** is highlighted while edits are pending; Undo
reverts staged edits.

While the Model tab or the tissue editor is open, Undo and Redo step through the table edits. Undoing
back to the loaded model clears the edited state, so Apply is not needed.
Project mesh processing options are stored in ``project.yaml``.

**Edit > Model > Move / rotate meshes...** opens an optional mesh-movement panel.
Check the tissues to move together, use **Select all**, or choose a saved group,
then enable movement. In Translate mode, drag a selected mesh in the 3D view;
in Rotate mode, drag the box outline. Alternatively, enter increments in mm or
degrees and press **Apply increment**.
Rotations use the centre of the selection's bounding box; the axes are shown
in rotation mode. Selected tissues move rigidly together. A tissue sharing
even one welded vertex with the selection must also be selected. This prevents
splitting welded interfaces, but does not check for intersections or nesting
violations after moving.

Changes are saved in the project without modifying the source meshes. Copy a
read-only project first, and apply or undo tissue edits before moving.
**Reset selected transforms** restores a group with identical transforms;
groups with different transforms must be reset separately. **Export selected
meshes...** writes new STL files in mm using the displayed model coordinates
(including any X/Y flip and smoothing). Existing files are not overwritten.
Reset a tissue's transform before renaming or removing it. The skin editor uses
original mesh coordinates, without project transforms or model smoothing.

**Edit > Model > Tissue groups...** creates, edits, renames and deletes named
groups of tissues. Groups are saved with the project, may overlap, and do not
change the model geometry. Select a group and use **Show selected** or **Hide
selected** to change its members' visibility; the tissue-display window also
offers **Show group** and **Hide group**. Groups can be selected in the mesh
movement panel, where welded-interface restrictions still apply. Copy a
read-only project to edit groups. If tissues are renamed or removed, update
their groups; missing members are reported when a group is selected.

When another model is loaded, electrodes are moved onto its surface (one undo
step). Coils keep their pose, and a message lists every coil whose height above
its surface changed by more than 5 mm.

**Display** turns tissues on and off in the 3D view and sets their opacity.
For models with shared interfaces, the outside value is used only when a facet
has no matching neighboring tissue surface; shared-face conductivities come
from the two tissue entries.

Choose **View > Show normal orientation** to color faces by the sign of their
normal dotted with the radial direction from the origin. Outward faces are
light orange and inward faces are pink. Use **Display** to show one shell at a
time when inspecting nested models.

Choose **View > Show triangle edges** to overlay each visible surface's
triangle edges. It can be combined with the normal-orientation colors.

Coils tab (TMS)
---------------

**Placement**

- **Place on**: the surface coils sit above and are dragged over. The skin
  tissue by default.
- **Align to**: the tissue whose surface normal sets the coil axis. It starts
  on the same tissue as Place on, which points the coil along the skin normal.
  Picking another tissue, for example ``gm``, points the coil along the normal
  of that tissue instead. The coil is then moved along that normal until it is
  the set distance above the Place on surface.

**Adding coils**: pick a type and press **Add coil**. The types are

- ``default (bundled coil)``: the coil and pose used by ``bemfmm tms``
  without a setup
- the coil generators (Ring, Figure-eight, MagVenture models and others).
  Adding one opens its parameters: sizes in mm, the number of edges the wire
  is modeled with, the **Wire cross-section** (elliptical or rectangular) and
  the **Current distribution** (skin effect, the current near the wire
  surface, or uniform as in Litz wire). Hover over a parameter for what it
  sets
- ``template: <name>`` for the templates in ``src/bemfmm/coils/templates``,
  and **Template file...** for any other strcoil ``.mat`` file

The list holds the coils of the setup. Double click to rename. Delete (or
Backspace) removes the selected one while this tab is open or after a click in
the 3D view. Clicking a coil in the 3D view selects it, clicking empty
space in the view or the list, or pressing Esc, clears the selection.

**Tissue display...** opens a resizable window to choose the surfaces shown in
the 3D view and their opacity. It can stay open while placing coils, and its
controls mirror **Display** on the Model tab. Lower the opacity of an outer
tissue or hide it to see an inner one. These controls do not change the Place
on or Align to surfaces: coil placement and automatic orientation remain on
the configured surfaces, even when those surfaces are hidden.

**Show incident E-field** previews the magnitude of the combined primary
electric field of all placed coils on the visible tissue surfaces, in V/m.
It updates after a coil is released by default, or while dragging if enabled in
Settings, without running GMRES. Other coil and tissue changes update the
preview when made. Updates run in the background; the previous preview remains
visible while a new one is being calculated. The field is averaged over each
triangle's vertices, as in the TMS solver. This is the coil field alone, not the total
field after the head's response. A displayed solution takes precedence over
the preview. **Colormap** changes its colors without recalculating the field;
the color range uses the 0.5th to 99.5th percentiles over the visible surfaces.
Small differences from the solver's incident field can occur because the FMM
approximation depends on the set of vertices evaluated.

**Selected coil**

- **Position** (mm) and **Rotation** (degrees, x y z) of the coil center
- **Twist**: rotation about the coil axis, in degrees. It is part of the pose,
  so moving the coil, changing Distance, Auto orient, dragging and Aim at keep
  it
- **Distance**: from the bottom of the coil to the surface, in mm
- **dI/dt** in A/us
- **Auto orient**: points the axis along the Align to normal, keeping the twist
- **Flip**: turns the coil over
- **Dragging**: press on the coil in the 3D view, move the mouse and release.
  The coil follows the Place on surface under the mouse, the same way Aim at
  and Auto orient place it. Its axis stays on the same inward- or outward-facing
  side of the placement surface, including when it has been flipped
- **Aim at**: pick a tissue, press **Pick target**, click a point on that
  tissue and press **Place coil**. The coil goes the set distance above the
  Place on surface, oriented as described under Align to. Selecting another
  coil, undo or switching mode before **Place coil** cancels the pick

Electrodes tab (TES)
---------------------

- **Place on**: the surface the electrodes are imprinted on, where current
  enters and leaves the head. It assumes the skin tissue (``skin``, or the name
  set in Settings) and can be changed to any tissue. Changing it moves the
  existing electrodes onto the new surface.
- **Add electrode** waits for a click on the placement surface, then adds a
  circle electrode there; press **Esc** to cancel. New ones alternate between
  +1 V and -1 V. Select an electrode's **Footprint** from the built-in shapes
  (including heart and star) or saved custom polygons. **Design...** opens a
  separate polygon editor; custom shapes are saved to the user's personal
  library and are available in later setups. Self-intersecting outlines are
  rejected. The 3D view draws the skin facets the solver will imprint for it,
  so on curved or folded skin it shows the exact patch that carries current.
- **Selected electrode**: position (snapped to the surface), footprint scale
  radius in mm, independent **Scale X (%)** and **Scale Y (%)**, in-plane
  **Rotation (deg)** and voltage.
  The radius control applies to built-in presets; custom polygon dimensions
  come from the designer. Scale and rotation are always available outside the
  designer. Drag the electrode in the 3D view like a coil.

The separate polygon designer creates regular polygons with 3-64 sides. Set
width and height in millimetres, and optionally round the corners with a
specified radius. The custom shape's dimensions are scaled and rotated by the
selected-electrode controls in the main window, where different X and Y scales
can also turn a circle into an ellipse. New shapes default to a
width and height equal to 10% of the smallest active-surface span, clamped to
5-10 mm. Designer dimensions in millimetres are converted to the model's
metre-based coordinates for preview and solving.

A run needs at least two electrodes at different voltages, the current enters
through some and leaves through the others. The Solve tab says what is missing
and Run refuses until it is fixed.

Anodes are drawn red, cathodes blue, the selected item cyan. Electrodes are
selected and deselected in the 3D view the same way as coils.

Planes tab
----------

The slice planes. The 3D view switches to show them while this tab is open. By
default they are the planes through the origin normal to x, y and z.

- The list names every plane, for example ``XY at z = 20.0 mm``. The selected
  plane is drawn cyan, the others grey.
- **Add** copies the selected plane, **Remove** (or Delete) removes it and
  **Defaults** puts back the three axis planes through the center of the model.
- **Orientation** turns the selected plane normal to x, y or z.
- **Normal** is the plane's normal, of any length, so ``1, -1, 0`` is the plane
  y = x.
- **Position** moves the plane along its normal: drag the slider across the
  model or type the signed distance from the origin in mm.
- **Through a picked point**: click a point on a surface in the 3D view to put
  the plane through it. Esc cancels.
- In the 3D view the selected plane has an arrow at its edge. Drag the arrow to
  move the plane along its normal. Dragging anywhere else turns the camera.

A plane normal to an axis is plotted in the other two world coordinates, any
other plane in in-plane coordinates u (horizontal) and v (up where the plane
allows). Undo and Redo include the planes, a slider or arrow drag is one step,
and the planes are saved with the setup. When the planes no longer match the
computed slices the tab says so, and **Compute slices** here or in the Slices
view brings them up to date. **Show the planes on the other tabs** keeps them in
the 3D view after leaving the tab.

Solve tab
---------

Solver settings:

- **Preset** fills in the settings below:

  ========= ========================== ==================================
  Preset    TMS                        TES
  ========= ========================== ==================================
  Default   4, 20 iterations, 1e-4     4, 512, 50 iterations, 1e-6
  Accurate  64, 50 iterations, 1e-6    64, 512, 50 iterations, 1e-6
  Fast      4, 20 iterations, 1e-3     4, 32, 20 iterations, 1e-3
  ========= ========================== ==================================

  The numbers are the neighbor integrals, the potential integrals (TES),
  the max iterations and the tolerance. Default is what the command line
  uses, Fast is for benchmarking and quick checks. Changing any of them
  shows **Custom**.
- **Neighbor integrals**: nearest facets integrated exactly for the E-field (4)
- **Potential integrals**: TES only, nearest facets integrated exactly for the
  potential on the electrodes (512)
- **Max iterations** and **Tolerance**: when GMRES stops. The defaults are
  20 and 1e-4 for TMS, 50 and 1e-6 for TES. Each mode keeps its own
  settings while switching. Tolerance is typed and shown in
  scientific notation (``1e-6``, ``2.5e-7``), the arrows step by a factor of
  ten

Output:

- **Folder** where the run folders are made, the project's ``runs`` folder
  unless the project is read only
- **Also export** writes the ticked quantities as ``mat``, ``npz``, ``csv`` or
  ``pkl`` files next to the result
- **Compute E-field slices** also computes the slices after the solve

The solver runs in a separate process, so the window stays responsive and a
crash in the solver cannot close it. **Cancel** stops the run.

Results tab
-----------

Shows the run (type, model, date, convergence and folder) and controls what the
3D view shows. Each mode keeps its own last result: switching between TMS and
TES shows that mode's result, or none, and opening a TMS or TES result
switches to its mode.

- **Quantity** and **Tissue**: any stored quantity (E-field, normal E-field,
  normal current density, charge, potential) on any tissue. Results open on
  the tissue picked last, ``gm`` at first
- **Colormap** and **Range** (automatic at the 0.5th and 99.5th percentiles, or
  manual percentile limits from 0 to 100). The actual values for both limits
  are shown beside the percentile controls.
- Only the selected percentile limits and their corresponding values are shown;
  min, median and max are omitted
- Charge density is displayed with an SI prefix chosen from its magnitude
- **Show in 3D view** switches between the result and the setup. It is ticked
  for every new result and keeps its state when switching tabs. On the
  Coils/Electrodes tab the view always shows the setup, since placing needs
  the surfaces the result hides
- **Show coils** (**Show electrodes** in TES mode) draws them over the
  result. Untick it to see the solution under them, they are always shown while
  placing

For TES results the table lists the set and solved voltage and the current of
every electrode, with the current balance (should be close to zero) and the
power.

**Export results...** writes chosen quantities, for all facets or one tissue, as
``mat``, ``npz`` or ``csv``, optionally with the mesh. **Open in separate
windows** opens the result in the plot windows of ``bemfmm show``, outside the
main window. They show the same plots as the result tabs, which can also be
popped out one by one. **Open folder** opens the run folder.

Result views
------------

The tabs on the right:

- **3D view**: the model, coils, electrodes and a quantity on a tissue.
  **Snapshot** in the toolbar (File > Save 3D view image) saves it as an image.
- **Convergence**: relative residual per GMRES iteration, with the tolerance.
- **Slices**: the total E-field on the slice planes with the tissue outlines,
  one plane or all of them. **Compute slices** computes them for the planes set
  in the Planes tab, when the run did not or after the planes were changed.
  **Colormap** picks the colors, ``viridis`` by default. Outside the head
  only TMS has a field worth seeing, the coil's own: **Show outside the
  head**, ticked by default, draws it, TES slices always leave the air black
  **Show labels** toggles the side legend; **Tissues...** chooses which
  outlines and labels are shown independently. These controls do not change
  the field or require recomputing slices.

  Below them, how the field is drawn, all without computing again:

  - **Scale**: **Log** (the default) spreads out the low values with the
    log-modulus transform, **Linear** shows the field as it is.
  - **Log factor**: values below about this fraction of the highest one are
    spread out, smaller spreads out more. 0.01 by default.
  - **Range**: with **Auto** each slice uses the range of the field on the
    tissue the slices were computed for. Untick it to set the lowest and
    highest value in V/m for all slices at once, which makes them comparable.
- **Electrodes**: TES only, the current of every electrode.

Every plot has the matplotlib toolbar: home, back and forward, pan, zoom,
subplot spacing, axis settings and save (png, pdf, svg and more). **Pop out**
moves the plot into its own window, which can be resized or put on a second
screen. Closing that window, or pressing **Dock**, puts it back.

3D view mouse and keys
----------------------

- **Left click** selects a coil or electrode; clicking empty space clears the
  selection.
- **Drag a coil or electrode** to move it over the surface.
- **Esc** leaves Pick target, or otherwise clears the selection.
- **Delete** or **Backspace** removes the selected coil or electrode.
- **Left drag** rotates turntable-style: horizontal motion changes azimuth,
  vertical motion changes elevation, and the view-up direction stays natural.
- **Shift + left drag** constrains rotation to the dominant axis.
- **Middle drag** pans; **right drag** or scrolling zooms.
- **r** resets the camera; **w** and **s** toggle wireframe and surface;
  **f** flies to the point under the mouse.

The Top, Bottom, Front, Back, Left, Right and Reset buttons in the toolbar set
the camera. Top/Bottom look from +Z/-Z, Front/Back from +Y/-Y, and Right/Left
from +X/-X.

In **View > Set camera view...**, enter azimuth and altitude in degrees and
zoom relative to the most recent Reset view (1x). Azimuth runs from +X toward
+Y; altitude is measured above the XY plane. **View > Show camera values**
displays the current values in the 3D view as the camera moves. Applying values
keeps the current pan but resets camera roll; restore the same pan separately
when reproducing a view. Resetting the view or loading a different model
establishes a new zoom reference.

Setups
------

File > Save setup writes a ``.json`` file with the coils, electrodes, slice
planes, the mode, the Place on surface and the tissue index. Opening it restores
all of these. Save and Open start in the project's ``setups`` folder, and the
Project box lists the setups in it to open with one click. Opening a setup
made on another project's model opens that project. Undo and Redo (Ctrl+Z, Ctrl+Shift+Z) cover every change to coils,
electrodes and planes, and on the Model tab the tissue table.

The setup points to the tissue index of the model in use. When that model was
built from applied tissue edits that are in no file, saving the setup offers
**Save tissue index...** first, next to the setup by default, so the setup can
point to it. **Save setup only** saves it without a tissue index. Edits in the
tissue table that were not applied are not part of the model, so they are not
saved with the setup.

New, Open and closing the window ask to save when the coils, electrodes or
planes differ from the saved setup. Undoing back to the saved setup does not
count as a change.

Settings
--------

Edit > Settings (Ctrl+,):

- **Theme**: System, Light or Dark. System follows the desktop and changes
  with it.
- **Skin tissue**: the default Place on surface for projects whose skin
  tissue is not in their model. ``skin`` unless your models call it something
  else.
- **Start in**: the last used mode, TMS or TES.
- **Update while dragging coils**: update the incident-field preview during a
  drag. Off by default, so it updates after release instead.
- **Output folder**: where runs on read only projects go, ``__output__`` in
  the working folder when empty.
- **Compute E-field slices after each run**: the default for the checkbox in
  the Solve tab. The slices add from a few seconds (sphere) to about a minute
  (full head) to a run.

Remote desktops
---------------

The 3D view needs OpenGL, which remote desktop sessions often do not have. On a
Windows server with a GPU, enable the group policy "Use hardware graphics
adapters for all Remote Desktop Services sessions". Otherwise start with
``--no-3d`` (``run_no3d.bat``). Everything except dragging and picking in the
3D view still works, including all result plots. ``run.bat`` and
``run.command`` do this by themselves when the window fails to open.
