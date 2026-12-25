# KAYENN – roadmap

Development directions of KAYENN, ordered from tasks
that can be done soon to long-term plans. The order of the stages is not fixed – tasks may be worked on
in parallel.

KAYENN is a single program – loads and finite element (FEM) analysis. The user sees only the name KAYENN;
the division into parts below is internal and serves the development of the code:

| Part | Scope |
|---|---|
| **KAYENN Manager** | main window, the core module: project, calculation report, printout; the other modules branch off from it |
| **KAYENN Codes** | loads per design codes: snow, wind, imposed loads |
| **KAYENN Lab** | own loads and loads determined with engineering methods |
| **KAYENN FEM** | finite element analysis: the calculation window (since 0.3.0) |

---

## Stage 1. Foundations of the open-source project

### 1.1. Licence and formal matters
- Choose an open-source licence and add it to the repository.
- A clear disclaimer: the program is an auxiliary tool, developed as a hobby, provided without any warranty.
  Calculation results must be verified by a suitably qualified user.
- Contribution guidelines for the community (`CONTRIBUTING.md`): bug reports, change proposals, required tests.
- Make the repository public.

### 1.2. Protecting the name and mark
- Check the availability of the KAYENN name, wordmark and icon in trademark registers (EUIPO, UPRP) and of the
  project domain.
- Preferably before a wider release – renaming later hurts recognition and requires changes in repositories,
  packages and app stores.

### 1.3. Voluntary financial support
- The project is and will stay non-commercial – the program is 100% free, and the only form of payment
  is a voluntary donation.
- Enable voluntary support (e.g. GitHub Sponsors) for people who want to appreciate the project and contribute
  to its development.
- Community support translates directly into the time the author can devote to the project – in the long run
  possibly even full-time work on it.

---

## Stage 2. Multi-platform

The goal is a program running natively on Linux, Windows and macOS – as simple to start as possible on each.

- Linux: distribution through app stores (e.g. Flathub) or AppImage.
- Packages without a digital signature (signing involves fixed costs – see 7.2): Windows SmartScreen
  and macOS Gatekeeper show a warning on the first start.
- Multi-platform support is a permanent rule: every new feature should work on all systems.

---

## Stage 3. Common project file format

KAYENN Manager (the main window) is the core module from which the other parts of the program branch off
(Codes, Lab and FEM) – each adds elements to the project.

- Define a common, documented `.kayenn` project file format supporting entries from the various parts of the
  program (code loads, engineering loads, FEM model) – with a format version number and reading of files saved
  by earlier versions.

---

## Stage 4. Full compliance of KAYENN Codes with PN-EN 1991-1-1/-3/-4

Buildings and canopies are covered completely (orography, cscd, friction, parapets, multi-skin walls, multispan
configuration c, cylindrical walls of domes; snow guards, B3(2), B4(5); forklifts, transport vehicles, barriers).
Structures other than buildings – on the Wind tab, chosen in the Budowla (Structure) list together with the building shapes, with a 3D model of the load: free-standing walls and fences, signboards
(7.4), structural elements of rectangular, sharp-edged and polygonal sections, circular cylinders, spheres, lattice
structures, flags (7.6–7.13); the terrain options of Annex A: NA.16 (A.2), A.4, A.5. Still outside the scope:
- wind: scaffolding (PN-EN 12811-1, NA.13), bridges (8), vortex shedding and aeroelastic instability (Annex E).

---

## Stage 5. KAYENN Lab – engineering loads

A part of the program with tools for determining loads by engineering methods – complementing KAYENN Codes,
which follows the code approach entirely. Opened from the main window, like the code loads.

Own loads are available; further tools will be added as users need them.

---

## Stage 6. Languages and foreign codes

- Further interface and report languages (English and Polish are available; Polish is the source language of the
  texts, translations in `kayenn_lang_<code>.json`).
- Extension to countries using Eurocode EN 1991-1 – by supporting their National Annexes (nationally determined
  parameters, load zone maps). The common code basis makes this a fairly natural direction.
- Codes outside the Eurocode system – a long-term direction, depending on interest and help from the community.

---

## Stage 7. Long-term directions

### 7.1. FEM analysis – KAYENN FEM
- Available since version 0.3.0: a model of bars, plates and solids, loads taken from the other parts of the program,
  linear and nonlinear analysis, construction stages, heat flow and seepage.
- The direction: a general simulator of physics on one common solver. The design of elements to the codes (concrete
  plates, slope stability) is added as optional add-ons.

### 7.2. Professional distribution
If community support covers the fixed costs and there is demand, the project will use paid external services
that make it a full-fledged program:
- digitally signed installers for Windows (code signing certificate) and macOS (Apple Developer Program,
  notarisation) – installation without unknown-publisher warnings,
- presence in the official app stores (Microsoft Store, Mac App Store),
- own domain and project website with documentation,
- other services of this kind, as users need them.

The costs of these services are covered by the project from voluntary support. **For users the program stays
completely free** – there will be no paid versions, features or subscriptions.

---

## The idea

The project is developed as a hobby, in the author's free time outside professional work. Its goal is to give
structural engineers the tools the author missed in everyday work – free, open and developed together with the
community. Any help – a bug report, a change proposal, code or voluntary support – is very welcome and is an
important motivation for the author.
