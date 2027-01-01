# KAYENN 0.5.2 – corrected wind and snow loads, validation of the calculations, examples

KAYENN is a program for structural engineers for determining building loads and calculating structures, released under
the open source **MIT** licence.

> [!IMPORTANT]
> **Coming from 0.3.0 or 0.3.1?** Run the simulations of **wind and snow** (Wind CFD, Snow CFD) in existing projects again: the pressures
> of the simulated wind could come out too high or too low before 0.4.0. The wind to the tables of PN-EN 1991-1-4 was not affected.

## What's new in 0.5.2

**Corrected – please check existing projects**

- **Wind, vault roof:** the wind along the vault (θ = 90°) can now be chosen; before, only θ = 0° was calculated. The walls follow
  7.2.2. The code gives no values for the roof in this direction, so the program uses those of a duopitch roof – an assumption of the
  program, marked in the report ([issue 7](https://github.com/damiankozuszek/kayenn/issues/7)).
- **Wind, vertical elements above the ground** (a mast or a post on a roof): cₛcd is calculated from the height of the element itself,
  not from the ground. The reference height is an assumption of the program, marked in the report
  ([issue 8](https://github.com/damiankozuszek/kayenn/issues/8)).
- **Snow overhanging the edge of a roof** (6.3) is calculated for every roof shape – before, it was left out for cylindrical roofs,
  roofs next to a taller building and roofs with an obstruction ([issue 9](https://github.com/damiankozuszek/kayenn/issues/9)).
- **Crack width of concrete plates** came out about 7 % too small in the example checked, which is on the unsafe side.
- **Steel columns** of doubly symmetric sections: the utilisation came out up to about 8 % too high, which is on the safe side.

Many thanks to the author of the three issues for the thorough reports.

**New**

- **21 example projects** in the program – **File → Examples**.
- **Validation of the calculations:** 48 examples calculated by hand and by the program, in the folder
  [`validation/`](https://github.com/damiankozuszek/kayenn/tree/main/validation). Three of the 148 comparisons, all of the simulated wind,
  are beyond the tolerance; the document describes them.
- The **height of the diagrams** can be set with a slider below the view.

## New in 0.5.1

**Reactions of the supports**

- A new group of results, **Support reactions**: a line support has a diagram, an area support a map (also as a surface), a point support
  arrows; the resultant of every support is written on the view, in the table and in the report.
- **Reactions at nodes** – an arrow with its value at every supported node instead.
- At a common edge of two area supports the program divides the reaction of the node between them; this division is an assumption of the
  program, the sum at the node is exact.

**Loads on the view**

- Loads of surfaces are drawn as **a map of colours** and loads of lines as **diagrams**, each with a legend of the load case shown.
  Loads that overlap are added up.
- Loads can be given **perpendicular to the surface** (plus presses, minus pulls off), also on sloped plates – handy for the wind.

**Hinges**

- Hinges have their own tool and panel, with a list of named kinds: ready ones, springs, and your own.
- **Beam resting on a beam** – crossing beams that pass forces to each other, but no moments. The connection is linear: it also holds
  against uplift.

**Also new**

- The simulated wind (Wind CFD) is calculated from **eight directions** by default, for a stronger wind acting obliquely; the step can be
  chosen. The calculation takes longer than from four.
- Bars are coloured by their section, with a legend.

**Corrected**

- Surfaces and diagrams lying in one plane no longer flicker or mix while the model is turned; the edge of a covered diagram is drawn
  dashed.
- Drawing with snapping to points is much faster in large models.
- Bars with a value near zero are visible again on the white background.

## New in 0.5.0

**Results of the calculations**

- **New colours of the maps:** zero is white, positive values are shades of red, negative ones shades of blue – the same shade means
  the same distance from zero. The former rainbow can be chosen in **File → Options** or
  **View → Map colours**.
- **The animation shows the values too:** colours, diagrams, labels and readings grow from zero together with the deformation
  (can be switched off in the same place).
- **Results in the plane of a section:** diagrams across plates and maps on cut solids; the plane can be typed as a coordinate or dragged.
- **Values of plates as a surface** – like the diagram of a bar, stretched over the slab.
- **More windows of one calculation:** the last button of the bar below the view opens another view of the same model – with its own
  quantity, combination and camera.
- **View of the sections:** bars and plates drawn translucent with their real thickness and eccentricity.
- Bars joined with plates (ribs, beams under a slab): the diagrams follow the equilibrium of the bar, without the former teeth.

**Reinforcement**

- **Bars and stirrups on a part of a beam** are shown with two clicks on the view and corrected by dragging or by typing the dimensions;
  the program can also propose the stirrups. The areas of own bars in plates can be changed in the same way.
- The design of plates is calculated again **only when you click the button**, so it does not interrupt the work.
- Three recommendations of PN-EN 1992-1-1 on detailing (9.2.2(8), 9.2.3(3), 9.5.3(4)) can be switched off; the report says so.

**Modelling:** lining up with the points of the model while drawing, the Tab key between the fields, buttons for the visibility of the
parts of the model beside the command line, only the quantities that exist for the calculation in the lists.

**Corrected**

- A support given to a bar on the edge of a plate stayed on the plate after the bar had been deleted. Check the supports of models in
  which you deleted such bars.
- “Largest displacement” in the panel of the results was the largest of the components ux, uy, uz, not the resultant displacement.
- An unexpected error is now written to the console and to the file `errors.log` in the settings folder – please attach it to a report.

## New in 0.4.0

**New add-ons of the calculations** (menu **Add-ons** of the calculation window):

- **Concrete beams and columns** to PN-EN 1992-1-1 – longitudinal bars and stirrups, biaxial bending with an axial force, shear,
  torsion, slender columns, cracks and deflection.
- **Steel bars** to PN-EN 1993-1-1 – classes of sections, resistance, buckling, lateral-torsional buckling, deflection, the choice
  of a profile; cold-formed channels, angles and Z sections to PN-EN 1993-1-3.
- **Timber bars** to PN-EN 1995-1-1 – resistance, stability, instantaneous and final deflection; fire to PN-EN 1995-1-2.
- **Buckling lengths** of steel and timber bars from the buckling of the whole structure under every combination, instead of
  assumed non-sway joints.

**Concrete plates:** punching at columns, walls and concentrated loads, shear outside punching, averaging and
redistribution of moments, buckling of walls, anchorage and laps, hooks at edges, fire resistance, and a list of all the checks
with the worst place of every plate. The new shift of the tensile force and averaging of moments change the reinforcement of
existing projects a little.

**Wind and snow simulation:** the maps of the wind are as detailed as those of the snow (the calculation takes longer); snow
drifts behind edges, ridges and parapets are reworked; a new, finest level of accuracy.

**Results:** a new quantity – the normal stress of bars, shown as colours on the structure.

## New in 0.3.0

**A new part of the program: calculations by the finite element method** (menu **Calculations**).

- **Model** of bars, plates and 3D solids – drawn in the program or loaded from an AutoCAD drawing (DXF; DWG needs
  AutoCAD or the free ODA File Converter). Meshing and all the numerics are the program's own code.
- **Loads from the project** – the snow and wind zones of the code loads put on the model, claddings that pass loads to the
  bars, and – as an alternative to the code tables – a computed wind flow and snow drifting around the model.
- **Combinations and envelopes** to PN-EN 1990 with the Polish National Annex; imposed loads in mutually exclusive zones.
- **Analyses:** statics, buckling, natural frequencies, construction stages, heat flow, seepage of water in soil.
- **Nonlinear analysis:** cables, yielding, cracking, contact of parts, slip of bars in solids, large displacements,
  ultimate resistance.
- **Add-ons** (off by default, menu **Add-ons** of the calculation window): reinforcement, cracks and deflection of concrete
  plates to PN-EN 1992-1-1, slope stability with the check to PN-EN 1997-1.
- Ten **example projects** (now 21, in the folder [`examples/`](https://github.com/damiankozuszek/kayenn/tree/main/examples)).

**Other changes:** a frame on the case card shows the part of the 3D view that goes to the printout; **Recently added**
adds exactly the clicked case.

> [!WARNING]
> **The calculations are new and have not been tested by many users yet.** They were checked against hand calculations and
> published solutions, but compare every result with another program or a hand calculation before using it. The report
> marks the assumptions that do not come from the codes. Among others, connections of steel and timber bars, joints and laps of
> concrete bars, fire of steel and of concrete bars, and the vibrations of floors are **not** checked.

> [!IMPORTANT]
> Projects with calculations saved in 0.5.2 may not open correctly in older versions of the program.

> [!NOTE]
> **Updating:** from 0.2.3 use **About → Check for updates → Install**; from older versions download the package
> for your system below. Your settings, keyboard shortcuts and material databases are kept.

## What it does

- **Code loads:** snow (PN-EN 1991-1-3 + NA), wind (PN-EN 1991-1-4 + NA), imposed loads (PN-EN 1991-1-1),
  with a zone map and a 3D model showing the load distribution.
- **Own loads** with a material database (Annex A of PN-EN 1991-1-1, over two thousand steel sections).
- **A project** in a single `.kayenn` file: load cases, groups, undo / redo, printout with preview, command console.
- **Calculations** by the finite element method, linear and nonlinear (new).
- **English and Polish interface** (menu **Language**). The load calculations follow the Polish editions of the
  Eurocodes with the Polish National Annexes (PN-EN); the material database is in Polish.
- Windows, macOS and Linux.

## A testing release – your help is needed

**One person cannot catch everything** – please **test the program and report problems** in
[Issues](https://github.com/damiankozuszek/kayenn/issues/new/choose). Reports of wrong calculation results (with the
clause of the code), crashes, unclear behaviour and awkward English wording are especially valuable.

> [!WARNING]
> The program is an auxiliary tool. The code loads and own loads are **characteristic values**, and the results must be verified
> against the code – the responsibility for the design rests with the designer. The software is provided
> “as is”, without warranty (see [LICENSE](https://github.com/damiankozuszek/kayenn/blob/main/LICENSE)).

## Download

| System | File |
|---|---|
| Windows 10 / 11 | `KAYENN-0.5.2-windows-x64-setup.exe` (installer) or `…-windows-x64.zip` (portable) |
| macOS 12+ | `KAYENN-0.5.2-macos-arm64.dmg` (Apple Silicon) or `…-macos-x64.dmg` (Intel) |
| Linux | `kayenn_0.5.2_amd64.deb` or `KAYENN-0.5.2-linux-x86_64.tar.gz` |

The program is not digitally signed yet – on the first start the system may warn about an unknown publisher
(Windows: “More info” → “Run anyway”; macOS: right click → “Open”).

## Licence

[MIT](https://github.com/damiankozuszek/kayenn/blob/main/LICENSE). Third-party components (Qt/PySide6, VTK, Noto
fonts, OpenStreetMap data) – see [THIRD_PARTY_NOTICES.md](https://github.com/damiankozuszek/kayenn/blob/main/THIRD_PARTY_NOTICES.md).
Want to help with the code? See [CONTRIBUTING.md](https://github.com/damiankozuszek/kayenn/blob/main/CONTRIBUTING.md).

---

If you think this project is worth developing and you would like it to become something really good, you can
support it financially.

- ❤️ [GitHub Sponsors](https://github.com/sponsors/damiankozuszek)
- ☕ [Buy Me a Coffee](https://buymeacoffee.com/damiankozu1)
