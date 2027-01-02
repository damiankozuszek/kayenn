# KAYENN – information for developers

The project language (code, comments, documentation, commit messages) is **English**. The program interface,
reports and printouts are available in **English** (the default after installation) and **Polish** (menu
Language / the command `LANGUAGE`, the change works at once). The texts in the code are written in Polish – the
source language; the English translations are in `kayenn_lang_en.json` (Polish text → English; a key with `{}` is a
pattern). They are applied where the texts reach Qt, so the program logic and the `.kayenn` files always keep the
Polish texts. **A new interface text needs its English entry in `kayenn_lang_en.json`** – `test_language` in the
tests looks for Polish texts left in the English interface. The material database stays in Polish.

## Running from source

Python 3 and PySide6 are required; VTK draws the 3D models on the graphics card. The calculation module also needs
NumPy, SciPy, ezdxf and the Rust module `kayenn_mesh` (see below). The versions used in the packages:

```
py -m pip install -r packaging/requirements.txt
py kayenn.pyw
```

On Windows a double-click on `kayenn.pyw` is enough (macOS / Linux: `python3 kayenn.pyw`). When
PySide6 is missing, the program offers to install it on the first start. Without VTK (or without OpenGL 3.2, e.g. in
a virtual machine) the models are drawn by the basic renderer – the program works the same.

## The Rust module `kayenn_mesh`

The mesher and all the numerics of the calculation module (element matrices, solvers, nonlinear analysis, flow of air,
heat and water) are the Rust module `kayenn_mesh` in `mesher/` (MIT, like the program). Building it needs Rust
(<https://rustup.rs>) and maturin:

```
py -m pip install maturin
py -m maturin build --release -m mesher/Cargo.toml -o mesher/wheels
py -m pip install --no-deps --force-reinstall mesher/wheels/kayenn_mesh-0.1.0-cp39-abi3-win_amd64.whl
```

(one wheel for every Python ≥ 3.9 of the system). Without the module the loads work, but the calculations do not.
The packages build it on every system (`.github/workflows/packages.yml`).

## 3D models

`Canvas3D` paints a list of items with QPainter. The faces of a scene (ground or terrain, building, load layers)
go into one `scene3d` item that `VtkScene` renders with VTK off screen (parallel camera = the program's projection,
lighting, depth peeling for the translucent layers) – one shared off-screen window for the 3D window, the card
previews and the printout. Dimensions, labels, arrows and the legend are painted over it, as before. The engine is
chosen in Plik → Opcje (the console: `RENDERER VTK|BASIC`, the environment: `KAYENN_RENDERER=basic`); when VTK fails
the same faces are painted by QPainter. The calculation view (meshes, result maps) uses VTK too.

## Checks

The trial run of the built program (`python packaging/build.py`, `--autotest`) checks fonts, scaling, the material
database, the map widget and TLS. The maintainer's internal test suite is not part of the repository.

## Installation packages

GitHub Actions (`.github/workflows/packages.yml`) builds the packages on Windows, macOS and Linux: tests,
PyInstaller, a trial run of the built program (window screenshots as the `screenshots-<system>` artifact), package.

- Locally: `python packaging/build.py` (requires `pip install -r packaging/requirements.txt`; Windows – Inno Setup 6).
- New release: change `APP_VERSION` in `kayenn.pyw` and push a `v<version>` tag – the packages go to a draft
  release in the Releases tab.

## Look on different systems

The program uses its own fonts (Noto, `fonts/` folder), the Fusion style, its own light palette and font sizes
computed as at 96 dpi – so it looks the same on every system.

## Structure

The part names are internal – the user sees only the name **KAYENN**.

| Part | Scope |
|---|---|
| **KAYENN Manager** | main window: project, list of cases, printout, language menu |
| **KAYENN Codes** | code loads: imposed, snow, wind |
| **KAYENN Lab** | own loads, material database (`kayenn_materials_pl.txt`) |
| **KAYENN FEM** | finite element analysis: the calculation window |

| Folder / file | Contents |
|---|---|
| `kayenn.pyw` | the program: windows, loads, reports, commands |
| `kayenn_fem.py` | the core of the calculations: from the model to the results |
| `kayenn_model.py`, `kayenn_mats.py`, `kayenn_brep.py` | the model of objects, materials and soils, solids of a drawing |
| `kayenn_combos.py`, `kayenn_pattern.py` | combinations to PN-EN 1990, imposed loads in zones |
| `kayenn_react.py` | the reactions of the single supports |
| `kayenn_loadmap.py` | the loads of surfaces as a map of colours, of lines as diagrams: overlapping loads added up, the scale |
| `kayenn_cfd.py`, `kayenn_envelope.py`, `kayenn_clad.py`, `kayenn_windbar.py` | computed wind and snow, claddings, wind on bars |
| `kayenn_field.py`, `kayenn_rc.py`, `kayenn_rcforce.py`, `kayenn_punch.py`, `kayenn_rcshear.py`, `kayenn_rcstud.py`, `kayenn_crackline.py`, `kayenn_rcdetail.py`, `kayenn_rcverdict.py`, `kayenn_slope.py` | heat and water, concrete plates, slope stability |
| `kayenn_rcbar.py`, `kayenn_bars.py`, `kayenn_lcr.py`, `kayenn_steel.py`, `kayenn_cold.py`, `kayenn_timber.py` | bars of concrete, what steel and timber have in common, buckling lengths from the whole structure, steel, cold-formed steel, timber |
| `mesher/` | the Rust module: meshing and numerics |
| `kayenn_lang_en.json` | English translations |
| `examples/` | example projects – in the packages, opened from File → Examples (names of the menu: `EXAMPLES` in `kayenn.pyw`) |
| `kayenn_materials_pl.txt` | bundled material database (Polish, user-editable) |
| `fonts/` | bundled Noto fonts (OFL) |
| `branding/` | wordmark and icon, generated by `branding/branding.py` |
| `packaging/` | PyInstaller spec, Inno Setup script, build script |
