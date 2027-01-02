=== start | KAYENN documentation | manual help guide knowledge base about what is kayenn
> This page describes the purpose and structure of the program, the standards it follows, the conventions used, and the arrangement of the documentation.

KAYENN is a finite element package for structural engineers. One project holds everything that belongs to one structure: the calculations, the loads to the design codes, own loads, and the printout of all of them.

![The main window with the cases of a project](main)

## Location of the functions {#map where general}
The main window lists everything in the project; every other window is opened from its menu.

| To do this | Open |
| --- | --- |
| Find the snow, wind or imposed load to the code | {Obciążenia → Obciążenia normowe} – [Code loads](code-loads) |
| Add up the weight of layers and equipment | {Obciążenia → Obciążenia własne} – [Own loads](own-loads) |
| Model a structure and calculate it | {Obliczenia} – [The calculation window](calc-window) |
| Design concrete, steel or timber members | the calculation window, menu {Dodatki} – [Concrete slabs and walls](rc-plates), [Steel bars](steel), [Timber bars](timber) |
| Set the site and its load zones | {Plik → Informacje o projekcie…} – [Location](location) |
| Print or edit the report | {Plik → Drukuj…}, {Plik → Otwórz w edytorze tekstu} – [Report](report) |

## How to use this documentation {#use concept general}
The tree on the left goes from general to detailed. The first parts describe the operation of the program, and the part „How it is calculated” the methods, formulas and assumptions on which every value is based.

The search field takes single words and whole questions, for example „what ways do I have to define a snow load?” or „how is the deflection of a cracked slab calculated?”. The search runs in the browser; the text typed is not sent anywhere.

## Which codes the program follows {#codes concept codes}
The parts that follow design codes use the Polish editions of the Eurocodes with the Polish National Annexes (PN-EN).

| Topic | Code |
| --- | --- |
| Combinations of actions | PN-EN 1990 |
| Imposed loads | PN-EN 1991-1-1 |
| Snow | PN-EN 1991-1-3 |
| Wind | PN-EN 1991-1-4 |
| Concrete, fire of concrete | PN-EN 1992-1-1, PN-EN 1992-1-2 |
| Steel, thin-walled and plated steel | PN-EN 1993-1-1, 1993-1-3, 1993-1-5 |
| Timber, fire of timber | PN-EN 1995-1-1, PN-EN 1995-1-2 |
| Stability of slopes | PN-EN 1997-1 |

The finite element calculations themselves are not tied to any country.

> The program is a calculation aid. Check the results against the code and engineering experience; the responsibility for the design stays with the designer. See [Validation](validation) and [What the program does not do](limits).

## Typical course of work {#workflow concept general}
^ Stages of work on a structure
| Stage | Activity | Described in |
| --- | --- | --- |
| 1 | location and load zones | [Location](location) |
| 2 | characteristic loads to the codes and permanent loads | [Code loads](code-loads), [Own loads](own-loads) |
| 3 | geometry, materials, supports, mesh | [Drawing](drawing), [Elements](elements), [Mesh](mesh) |
| 4 | loads on the model and combinations | [Loads](loads), [Combinations](combinations) |
| 5 | analysis and verification of the results | [Analyses](analyses), [Results](results) |
| 6 | design of concrete, steel or timber | [Slabs](rc-plates), [Steel](steel), [Timber](timber) |
| 7 | report | [Report](report) |

The stages are independent: the program can be used only to determine code loads, or only for a finite element calculation.

## Conventions {#conventions ref general}
^ Units and signs used throughout the program and the documentation
| Quantity | Convention |
| --- | --- |
| length, displacement | m in the model, mm in sections and results |
| force, moment | kN, kNm; per unit width of a plate kN/m, kNm/m |
| stress, strength | MPa; soil and contact kPa |
| temperature | °C |
| global axes | right-handed, Z vertical, upwards |
| axial force and stress | positive in tension |
| loads | components along the global axes, so gravity is negative |
| characteristic and design values | index k and index d, as in the Eurocodes |

Numbers in square brackets refer to the bibliography at the bottom of the page. Equations, figures and tables are numbered within each page.

=== install | Installation and updates | download setup windows macos linux uninstall version license price free
> KAYENN is free and open source and runs on Windows, macOS and Linux; updates are found and installed from inside the program.

## Install the program {#install howto install}
The package for the operating system is downloaded from [kayenn.org](/) or from the releases page on GitHub; no account is needed.

- **Windows** – run the installer. It also connects `.kayenn` files with the program, so a double click opens a project.
- **macOS** – open the `.dmg` and move KAYENN to Applications. There are separate packages for Apple silicon and Intel.
- **Linux** – the `.deb` package for Debian and Ubuntu, or the `.tar.gz` folder for other distributions.

The packages contain everything that is needed, also the fonts and the database of materials. Loading DWG drawings additionally needs AutoCAD or the free ODA File Converter; DXF needs nothing.

## Update the program {#update howto update}
Open {O programie} and click {Sprawdź aktualizacje}. When there is a newer version, {Instaluj} downloads it, checks its checksum, closes the program with the usual question about unsaved changes, installs the update and starts the program again.

With {Sprawdzaj automatycznie} switched on the program looks for a new version at the start, at most once a day. A copy run from a folder without write access opens the download page instead.

![The window {O programie} with the version and updates](about)

## Location of the program files {#folders where files}
The settings, the shortcut file, the user's database of materials and the stored results are in one folder:

| System | Folder |
| --- | --- |
| Windows | `%APPDATA%\KAYENN` |
| macOS | `~/Library/Application Support/KAYENN` |
| Linux | `~/.config/KAYENN` |

Unexpected errors are written there to `errors.log` ; it is advisable to attach it to a report of a problem.

## Internet connection {#internet concept install location}
The program works without the internet. The connection is used only for the map, the search of addresses and plots, the altitude of the site, and the check for updates.

## Hardware requirements {#requirements ref install}
^ Guidance on the computer
| Component | Significance |
| --- | --- |
| processor | 64-bit; the matrix factorisation, the mesh generator and the flow simulation use all the cores |
| memory | decides the largest possible model, particularly with solids; a slab or a frame needs little |
| graphics card | OpenGL 3.2 for the main drawing engine; a simpler engine is available without it |
| disk | results kept on the computer take up to 2 GB |

The factorisation of the stiffness matrix is the most demanding step. In a model of solids the time grows faster than the number of unknowns, so halving the element size increases it many times over.

=== first-steps | The first calculation | tutorial quick start beginner example slab beam
> The complete calculation of a simply supported steel beam in ten steps, together with the verification of the result by hand.

## Calculate a beam {#beam howto draw bar}
The example is a beam of 6 m under 10 kN/m; the bending moment should be $q L^2 / 8 = 45$ kNm plus the self weight.

1. In the main window click {Obliczenia}. An empty calculation opens in the mode {Model}.
2. Set the vertical working plane: {Rysowanie → Płaszczyzna robocza → Pionowa XZ}.
3. Choose {Rysowanie → Pręt}. Click the origin, move the cursor to the right, type `6` and press Enter. End with Esc.
4. Click the beam. In the palette on the right choose the material and the section, for example steel S355 and IPE 300.
5. Choose the tool {Podpora}, take {Przegubowa} and click both ends of the beam.
6. Switch to the mode {Obciążenia}. Add a load case, for example „Imposed”.
7. Select the beam and type the load along the axis z: −10 kN/m. Minus means downwards.
8. Check which case holds the self weight of the structure: it is switched on in exactly one case.
9. Click {Oblicz}. The program makes the mesh and solves every load case.
10. In the mode {Wyniki} choose the case and the quantity {Pręty – moment zginający My}.

![The beam after step 4](step-bar) ![Supports, step 5](step-supports)

![The load, step 7](step-load) ![The result: 45 kNm in the middle](step-result)

## Further steps {#next concept general}
Save the calculation in the project with {Plik → Dodaj do projektu}, and put the present view into the printout with {Plik → Dodaj do raportu}. Then read [The model and its elements](elements), [Loads on the model](loads) and [Results](results).

The quickest way to see the other possibilities is to open one of the [examples](examples).

## Verification by hand {#verify concept results validation}
For a simply supported beam with a uniform load the largest moment, shear force and deflection are
$$M = \frac{q L^2}{8}, \quad V = \frac{q L}{2}, \quad w = \frac{5 q L^4}{384 E I} + \frac{q L^2}{8 G A_s}$$ {beam}
The second term of the deflection results from shear deformation, which the bar element takes into account.

^ Comparison for IPE 300, $q$ = 10 kN/m, $L$ = 6 m, $I$ = 8364 cm⁴
| Quantity | By (@beam) | Program |
| --- | --- | --- |
| bending moment | 45.0 kNm | 45.00 kNm |
| reaction of each support | 30.0 kN | 30.00 kN |
| deflection without shear | 9.61 mm | – |
| deflection with shear | 9.87 mm | 9.869 mm |

The self weight of the profile, 0.42 kN/m, adds a further 1.9 kNm in its own load case. Such a comparison with a simple scheme is recommended for every new model.

=== examples | Examples | sample demo ready models
> Twenty-one ready projects come with the program; each opens as a new project, so the original never changes.

## Open an example {#open howto examples}
Choose {Plik → Przykłady} in the main window and pick one. Its calculation opens at once; click {Oblicz} to get the results. The command `EXAMPLES` does the same.

## What the examples show {#list ref examples}
| Example | What to look at |
| --- | --- |
| {Strop żelbetowy} | plates, ribs, imposed loads, reinforcement |
| {Strop płaski – zbrojenie i przebicie} | slab on columns, punching, studs |
| {Rama żelbetowa – zbrojenie belek i słupów} | longitudinal bars and stirrups |
| {Tarcza żelbetowa – zarysowanie betonu} | cracks in a deep beam with real bars |
| {Hala stalowa – obciążenia normowe, wymiarowanie} | snow and wind from the project on a hall, design of steel |
| {Blachownica – wyboczenie} | buckling of a plate girder |
| {Wspornik stalowy – nośność graniczna} | yielding up to the collapse |
| {Dach drewniany – belki na belkach, pożar} | beams resting on beams, timber, fire |
| {Siatka cięgnowa – duże przemieszczenia} | cables |
| {Kopuła prętowa – przeskok} | snap-through of a shallow dome |
| {Most podwieszony – etapy budowy} | construction stages, tensioned stays |
| {Kładka – drgania własne} | natural frequencies |
| {Fundament – odrywanie od gruntu} | contact with friction and lifting |
| {Pal w glinie – tarcie na pobocznicy} | slip of a pile in soil |
| {Skarpa z gwoździami gruntowymi} | factor of safety of a slope |
| {Zapora ziemna – filtracja wody} | seepage with a free surface |
| {Balkon – mostek cieplny} | heat flow |
| {Zbiornik na wodę – parcie i temperatura} | water pressure, temperature |
| {Wiatr na budynku (CFD)}, {Zaspy przy wyższym budynku (CFD)} | loads from the simulated air flow |
| {Zestawienie obciążeń domu} | code loads and own loads without a model |

![{Strop żelbetowy}](ex-01) ![{Strop płaski – zbrojenie i przebicie}](ex-14) ![{Rama żelbetowa – zbrojenie belek i słupów}](ex-13) ![{Tarcza żelbetowa – zarysowanie betonu}](ex-16) ![{Hala stalowa – obciążenia normowe, wymiarowanie}](ex-11) ![{Blachownica – wyboczenie}](ex-15) ![{Wspornik stalowy – nośność graniczna}](ex-03) ![{Dach drewniany – belki na belkach, pożar}](ex-12) ![{Siatka cięgnowa – duże przemieszczenia}](ex-18) ![{Kopuła prętowa – przeskok}](ex-08) ![{Most podwieszony – etapy budowy}](ex-07) ![{Kładka – drgania własne}](ex-10) ![{Fundament – odrywanie od gruntu}](ex-09) ![{Pal w glinie – tarcie na pobocznicy}](ex-17) ![{Skarpa z gwoździami gruntowymi}](ex-04) ![{Zapora ziemna – filtracja wody}](ex-05) ![{Balkon – mostek cieplny}](ex-06) ![{Zbiornik na wodę – parcie i temperatura}](ex-19) ![{Wiatr na budynku (CFD)}](ex-02) ![{Zaspy przy wyższym budynku (CFD)}](ex-20) ![{Zestawienie obciążeń domu}](ex-21)
