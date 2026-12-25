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

**KAYENN** is a program for structural engineers for determining building loads and calculating structures.

You work on a **project**: you add load cases – snow, wind, imposed loads, self-weight – and the program collects
them in one list, with drawings, calculations and a printout. Since version 0.3.0 it also calculates structures by the
finite element method (FEM).

> [!NOTE]
> The program interface is available in **English** (the default) and **Polish** – menu *Language*, the change
> works at once (since version 0.2.0). The load calculations follow the Polish
> editions of the Eurocodes with the Polish National Annexes (PN-EN); the material database stays in Polish.

## What it can do

> [!IMPORTANT]
> All loads of the code loads and own loads are **characteristic values** – without partial factors γ and combination
> factors ψ. Combinations of actions (EN 1990) are made only in the calculation window, for a structural model.

### Code loads

- **Snow** per PN-EN 1991-1-3 with the National Annex – flat, monopitch, duopitch, multispan and cylindrical roofs,
  roofs next to taller buildings and roofs with parapets or obstructions; drifts, snow overhangs and exceptional
  drifts.
- **Wind** per PN-EN 1991-1-4 with the National Annex – buildings with various roofs (flat, monopitch, duopitch,
  hipped, multispan, vaulted, domes) and canopies; all wind directions and pressure/suction variants.
- **Wind on other structures** (Wind tab, the Structure list – together with the building shapes) – free-standing walls and fences, signboards, structural elements
  (rectangular, sharp-edged and polygonal sections, circular cylinders), spheres, lattice structures and flags,
  with the structural factor cₛcd (procedure 1).
- **Terrain** – a smoother terrain upwind (NA.16), a building more than twice as high nearby (A.4) and the
  displacement height in towns (A.5).
- **Imposed loads** per PN-EN 1991-1-1 – area categories A–K and horizontal loads on walls, with the code ranges
  and recommended values.
- **Zone map** for snow and wind – you pick the location on a map (also by cadastral parcel number) and the
  program sets the zone and the altitude above sea level.
- **3D model** of the building or structure with the load distribution – rotate and zoom, a view cube for the
  views from above, from a side or from a corner, with dimensions you can change by clicking them.
- **Validated against the codes** – every kind of object checked against a hand calculation made strictly to the
  code (635 comparisons, all in agreement): [validation document (Polish)](validation/walidacja_pl.md) and the
  scripts in [`validation/`](validation/).

### Own loads

- **Area, line and point loads** entered by hand or derived from the **material database** (unit weight ×
  thickness, width, length), with a multiplier, e.g. a number of pieces.
- **Formulas** in their own window (the **fx** button in the value field, Ctrl+G): a worksheet like in SMath –
  fractions, roots, powers and brackets written as mathematics, variables (`:=`), Greek letters, units after `'`
  (e.g. `25'kN/'m^3`) and comments anywhere on the sheet. The program checks the units (adding metres to
  kilonewtons is an error) and sets the unit of the result itself; the value field shows only the result, and the
  printout shows the whole worksheet.
- The database contains all materials from Annex A of PN-EN 1991-1-1, the weights of over two thousand steel
  sections (from “Tablice do projektowania konstrukcji metalowych”) and many finishing materials. You can extend
  and change it freely, and every item shows its source.
- The program adds the items up and makes sure they all have the same unit.

### Calculations (finite element method)

New in version 0.3.0 and still being tested – compare the results with another program or a hand calculation.

- **Model** of bars, plates and 3D solids, drawn in the program or loaded from AutoCAD (DXF; DWG needs AutoCAD or
  the free ODA File Converter); the program's own mesher; supports, hinges, claddings that pass loads to the bars.
- **Loads** – typed in, taken from the project (snow and wind zones put on the model) or computed: a simulation of the
  wind flow and of snow drifting around the model. Combinations and envelopes to PN-EN 1990, imposed loads in zones.
- **Analyses** – statics, buckling, natural frequencies, construction stages, steady and transient heat flow, seepage
  of water in soil; nonlinear: cables, yielding, cracking, contact of parts, slip of bars in solids, large
  displacements, ultimate resistance.
- **Add-ons** – reinforcement, cracks and deflection of concrete plates (PN-EN 1992-1-1) and slope stability
  (PN-EN 1997-1).
- Example projects: [`przyklady/`](przyklady/).

### Project and printout

- All cases in a single `.kayenn` project file – edit, duplicate and reorder them.
- **Recently added** – a window with the cases added recently (in any project), previewed like in the project
  (3D model, report) and added again with one click.
- Printout with preview: calculations, 3D drawings and the sources of values.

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

## Plans

The next development directions – engineering methods for own loads, a common project format and further
physics in the calculations – are described in [ROADMAP.md](ROADMAP.md).

## Licence and support

KAYENN is free and open source software under the [MIT licence](LICENSE); third-party components are listed
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The software is provided “as is”, without warranty – the
results must be verified against the design codes.

Want to help? Test the program and [report problems](../../issues/new/choose); see [CONTRIBUTING.md](CONTRIBUTING.md).
If you think the project is worth developing, you can also support it financially – use the **Sponsor** button
of the repository.

---

Information for developers (running from source, tests, building packages): [DEVELOPMENT.md](DEVELOPMENT.md).
