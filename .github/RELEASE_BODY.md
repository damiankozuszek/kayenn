# KAYENN 0.4.0 – design of concrete, steel and timber bars, corrected wind simulation

KAYENN is a program for structural engineers for determining building loads and calculating structures, released under
the open source **MIT** licence.

> [!IMPORTANT]
> **Corrected error of the simulated wind (Wind CFD), present in 0.3.0 and 0.3.1.** Depending on where a wall lay in the grid of
> the simulation, the pressure on it could come out up to about twice too high; thin closed parts of a building could be
> treated as free-standing plates, which made the load on their walls too small. Run the simulations of **wind and snow** in existing
> projects again. The wind to the tables of PN-EN 1991-1-4 was not affected.

## What's new in 0.4.0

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
- Ten **example projects** – in the folder [`przyklady/`](https://github.com/damiankozuszek/kayenn/tree/main/przyklady) of the repository.

**Other changes:** a frame on the case card shows the part of the 3D view that goes to the printout; **Recently added**
adds exactly the clicked case.

> [!WARNING]
> **The calculations are new and have not been tested by many users yet.** They were checked against hand calculations and
> published solutions, but compare every result with another program or a hand calculation before using it. The report
> marks the assumptions that do not come from the codes. Among others, connections of steel and timber bars, joints and laps of
> concrete bars, fire of steel and of concrete bars, and the vibrations of floors are **not** checked.

> [!IMPORTANT]
> Projects with calculations saved in 0.4.0 may not open correctly in older versions of the program.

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
| Windows 10 / 11 | `KAYENN-0.4.0-windows-x64-setup.exe` (installer) or `…-windows-x64.zip` (portable) |
| macOS 12+ | `KAYENN-0.4.0-macos-arm64.dmg` (Apple Silicon) or `…-macos-x64.dmg` (Intel) |
| Linux | `kayenn_0.4.0_amd64.deb` or `KAYENN-0.4.0-linux-x86_64.tar.gz` |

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
