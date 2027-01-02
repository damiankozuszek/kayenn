# KAYENN

**English** | [Polski](README.pl.md)

<p align="center"><img src="branding/kayenn_wordmark.svg" alt="KAYENN" width="520"></p>

> [!WARNING]
> ⚠️ **Under heavy development** ⚠️
>
> KAYENN is being developed continuously – new features arrive often, and with them errors may appear,
> **including serious ones, also in the calculations**. Check every result against the design code and your own
> experience before using it in a project. The program is an auxiliary tool and does not replace the designer's
> responsibility.
>
> ⚠️ Please report any error you find in [Issues](../../issues) – it is the fastest way to get it fixed. ⚠️

**KAYENN** is a finite element package for structural engineers. It calculates bars, shells and 3D solids in one model –
from a simple beam to yielding, contact, large displacements, construction stages, wind simulation, heat flow and soil.

Everything is kept in one **project**: the calculations, the snow, wind and imposed loads to the design codes, your own
loads, and a printout of all of them.

> [!NOTE]
> The finite element calculations are new in version 0.3.0 and still being tested – compare important results with
> another program or a hand calculation. The interface is in **English** (the default) and **Polish** – menu *Language*.
> The code parts follow the Polish editions of the Eurocodes with the National Annexes (PN-EN).

## Finite element calculations

### Model

- Bars, shells and 3D solids joined in one mesh; ribs under slabs, hinges, elastic supports.
- Draw it in the program or load it from AutoCAD (DXF; DWG needs AutoCAD or the free ODA File Converter).
- KAYENN's own mesher: quadrilaterals and triangles on shells, second-order tetrahedra in solids, local refinement.
- Steel, concrete, timber and soils from a database, standard steel sections or your own.

### Analyses

| | |
|---|---|
| **Statics** | linear, or nonlinear with the load increased up to the collapse |
| **Material** | yielding of solids, shells and bars, soils (Mohr–Coulomb), cracking of concrete |
| **Contact** | parts that press, slide with friction and lift off – e.g. a footing on soil |
| **Bars in solids** | slip of reinforcement in concrete, of piles and nails in soil |
| **Large displacements** | cables, buckling and snap-through of slender structures |
| **Stability** | linear buckling of bars, shells and solids |
| **Vibrations** | natural frequencies and mode shapes |
| **Construction stages** | parts, supports, tensioned cables and loads that come and go |
| **Heat** | steady and transient flow, thermal stresses |
| **Water in soil** | seepage with the free surface found by the program |

### Loads on the model

- Typed in, taken from the snow and wind cases of the project, or **computed**: a simulation of the air flow around the
  actual shape of the building and of drifting snow.
- Combinations to PN-EN 1990, imposed loads arranged in zones, envelopes of the results.

### Add-ons

- **Concrete slabs and walls** – required reinforcement, crack width, deflection, shear, punching at columns, walls and concentrated
  loads, studs laid by the program where the concrete is not enough, redistribution of moments, buckling of walls, anchorage and laps to PN-EN 1992-1-1, fire resistance to PN-EN 1992-1-2.
- **Concrete beams and columns** – longitudinal bars and stirrups, biaxial bending with an axial force, shear, torsion, slender
  columns, crack width and deflection to PN-EN 1992-1-1.
- **Steel bars** – classes of sections, resistance, buckling, lateral-torsional buckling, deflection and the choice of a profile to
  PN-EN 1993-1-1; cold-formed channels, angles and Z sections to PN-EN 1993-1-3. Buckling lengths from the buckling of the whole
  structure.
- **Timber bars** – resistance, stability, instantaneous and final deflection of solid timber and glulam to PN-EN 1995-1-1, fire
  resistance to PN-EN 1995-1-2.
- **Slope stability** – strength reduction checked by Bishop's method, ground water, nails, anchors and geosynthetics,
  PN-EN 1997-1.

### Results

- Maps, deformed shapes and animations on the 3D model, sections through plates and solids with the results in their plane, diagrams along bars, readings at a point.
- Several windows of one calculation, each with its own quantity, combination and view.
- **21 example projects** come with the program – *File → Examples* (also in the folder [`examples/`](examples/)); open one and press *Calculate*.

## Loads

- **Snow, wind and imposed loads** to PN-EN 1991-1-1, 1991-1-3 and 1991-1-4 – buildings, canopies, free-standing walls,
  signboards, chimneys, lattices and more, on a 3D model, each value with its clause, table or formula.
- **Zone map** – pick the location; the program sets the snow and wind zones and the altitude.
- **Own loads** – from a material database with over two thousand steel sections, or from formulas with units, written as
  mathematics.
- **Validated against the codes** – 635 comparisons with hand calculations, all in agreement:
  [validation document (Polish)](validation/walidacja_pl.md). The calculation modules are compared with hand calculations by other methods:
  [validation of the FEM module](validation/validation_fem_en.md).

These are always **characteristic values**; the factors γ and ψ appear only in the combinations of the structural model.

## Project and printout

- Loads and calculations in one `.kayenn` file: a list you group, order and duplicate.
- A printout with the results, their basis and 3D drawings, also as a document for a text editor.
- Undo and redo everywhere, and a console with a command for every function.

## Installation

Download the package for your system from [Releases](../../releases):

| System | File | How to install |
|---|---|---|
| **Windows** 10 / 11 | `…-windows-x64-setup.exe` | run the installer |
| | `…-windows-x64.zip` | portable version – unzip and run `KAYENN.exe` |
| **macOS** 12 or newer | `…-macos-arm64.dmg` (Apple Silicon: M1, M2…) or `…-macos-x64.dmg` (Intel) | open it and drag KAYENN to Applications |
| **Linux** (Ubuntu, Debian, Mint…) | `…_amd64.deb` | `sudo apt install ./kayenn_<version>_amd64.deb` |
| **Linux** (other) | `…-linux-x86_64.tar.gz` | unpack and run `KAYENN/KAYENN` |

The program is not digitally signed yet, so on the first start your system may warn about an unknown publisher:

- **Windows** – in the SmartScreen window click “More info” and then “Run anyway”.
- **macOS** – right-click the program and choose “Open”.

The program works and looks the same on Windows, macOS and Linux.

## Licence and support

KAYENN is free and open source software under the [MIT licence](LICENSE); third-party components are listed
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The software is provided “as is”, without warranty – the
results must be verified against the design codes.

Want to help? Test the program and [report problems](../../issues/new/choose); see [CONTRIBUTING.md](CONTRIBUTING.md).
If you think the project is worth developing, you can also support it financially – use the **Sponsor** button
of the repository.

---

Information for developers (running from source, tests, building packages): [DEVELOPMENT.md](DEVELOPMENT.md).
