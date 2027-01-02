=== calc-window | The calculation window | fem window modes palette toolbar layout panels
> One view of the model with the tools around it: modes on top, drawing tools, the palette on the right, the command line at the bottom.

![The calculation window in the mode Model](fem-model)

## Open a calculation {#open howto calc}
{Obliczenia} in the main window starts an empty one. A calculation saved in the project is opened from its entry with {Otwórz obliczenia}. Several calculations can be open at the same time.

## The modes {#modes where calc}
| Mode | What it is for |
| --- | --- |
| {Model} | drawing, materials, sections, supports, hinges, mesh |
| {Obciążenia} | load cases, loads, combinations |
| {Wyniki} | maps, diagrams, reactions, readings |
| {Zbrojenie}, {Stal}, {Drewno} | the design of concrete, steel and timber – visible after switching on the add-on |

The add-ons are switched on in the menu {Dodatki}. An add-on used by the calculation shows by itself; hiding one keeps its data.

![A hall in the mode {Model}: bars, supports and hinges](hall-model)

## The palette {#palette where calc}
The palette on the right always concerns what is selected: with a bar selected it shows the properties of the bar, with nothing selected the settings of the mode. Ctrl+B hides and shows it; its left edge can be dragged.

With several elements selected a changed property goes to all of them, and a field that differs between them is empty.

![Menus of the calculation window](fem-menus)

## Select elements {#select howto calc draw}
Choose what a click takes: {Elementy}, {Krawędzie}, {Węzły} or {Ściany brył}. Then:

- click – one element; Ctrl+click – adds or removes one,
- Ctrl and dragging around elements – from left to right takes those entirely inside, from right to left also those it crosses,
- {Zaznaczanie → Podobne do zaznaczonych} – all with the same properties, kind, length, direction or layer,
- {Zaznaczanie → Grupa} – a named group you made with {Nowa grupa z zaznaczonych}.

Esc clears the selection.

## Show and hide parts {#visible howto calc results}
The bar beside the command line switches bars, plates, solids, supports and loads, the real sections and thicknesses, local axes and numbers, and transparent solids. {Widoczność…} hides single elements, groups and layers. {Pokaż cały model} brings everything back.

## Save the calculation {#save howto calc files}
{Plik → Dodaj do projektu} puts it into the project as an entry; later the same place saves the changes. The results are kept on this computer, so a saved calculation opens with them; on another computer click {Oblicz}.

=== drawing | Drawing the model | draw line column wall plate coordinates snap grid axes copy mirror rotate offset extrude trim working plane
> Bars, columns, plates and walls drawn directly in the 3D view, with typed lengths, snapping and building axes.

## Draw in the window {#draw way draw}
Choose a tool from the menu {Rysowanie} and click the points in the view; Esc ends. Use it for models made from the beginning in the program.

| Tool | How |
| --- | --- |
| {Pręt} | point after point, a chain of bars |
| {Słup} | one click, the height set in the palette |
| {Płyta}, {Płyta prostokątna} | the corners; two corners for a rectangle |
| {Ściana} | the base line and the height |
| {Okładzina} | a surface that only hands its load to the bars – [Claddings](claddings) |
| {Otwór} | cuts a hole in the plate under it |
| {Linia}, {Punkt} | geometry without a function, for dividing and extruding |
| {Woda}, {Zbrojenie gruntu} | for the [stability of slopes](slope) |

![Axes and storeys as a guide](draw-axes) ![Columns, beams and a slab](draw-model)

## Type exact dimensions {#typing howto draw}
Point the direction with the cursor and type, then press Enter:

| You type | Meaning |
| --- | --- |
| `4.5` | 4.5 m in the direction of the cursor |
| `3;4` or `0;0;3` | a shift from the last point |
| `5<30` | 5 m at 30° |
| `#1;2;3` | coordinates in the global system |

## The working plane {#plane howto draw}
Points clicked in empty space lie on the working plane: horizontal, one of the vertical ones, or the plane of the selected plate ({Rysowanie → Płaszczyzna robocza}). Set its level in the palette.

## Snapping and axes {#snap howto draw}
The cursor catches points, middles, crossings and lines of the model. Dotted lines show that it is level with another point or on the extension of a line. There is also a grid with a step of your choice.

Building axes make work easier: type the distances, for example `3x6 5.4` gives three bays of 6 m and one of 5.4 m. Axes X are numbered, axes Y lettered, and Z are the storeys.

## Change what is drawn {#edit howto draw}
Select elements and choose from the menu {Edycja}: {Przesuń}, {Kopiuj} (several copies at equal distances), {Obróć}, {Lustro}, {Odsuń}, {Wyciągnij} (a point into a column, an edge into a wall), {Utnij}, {Wydłuż}, {Podziel}. Properties, supports and loads go with the copies.

A selected point can be dragged; everything that ends in it follows. {Edycja → Cofnij} takes back any change.

![Copying the selected elements](draw-copy)

## Draw with commands {#commands way draw console}
Every tool has a command, so a model can be typed or pasted line by line: `CALCADD BAR 0;0;0 0;0;3`, `CALCADD PLATE 0;0;3 6;0;3 6;4;3 0;4;3`. It is handy for regular structures. See [Commands](commands).

=== import | Import from AutoCAD | dxf dwg autocad drawing layers import 3dsolid
> Lines, polylines, faces and solids from a DXF or DWG drawing become elements of the model.

## Load a drawing {#load way draw import}
Choose {Plik → Wczytaj rysunek…}, pick the file and check the unit of the drawing. Use it when the geometry already exists in AutoCAD. Another drawing is added to the model, not put in place of the first one.

DXF is read directly. DWG needs AutoCAD or the free ODA File Converter on the computer.

![A loaded drawing before the functions of its lines are chosen](import)

## What becomes what {#kinds ref import}
| In the drawing | In the model |
| --- | --- |
| lines, polylines, arcs | bars, or geometry without a function |
| closed polylines, 3D faces, regions | plates, openings, claddings |
| 3DSOLID, closed meshes | solids |
| points | points |

The program suggests the function from the names of the layers, for example columns, slabs, openings. Change it in the palette; the layers stay available for selecting.

## After changing the drawing {#reload howto import}
{Plik → Wczytaj ponownie} reads the same file again. Elements that did not change keep their properties, supports and loads. An element you changed in the program no longer follows the drawing.

=== elements | Bars, plates and solids | bar beam column plate shell slab wall solid rib eccentricity elements types kinds
> The three kinds of elements can be joined in one model; each is a different way to describe a part of a structure.

## What ways there are to model a part {#kinds concept bar plate solid general}
| Element | For | Results |
| --- | --- | --- |
| {Pręt} | beams, columns, ties, cables, reinforcement, piles | N, V, M, T, stress |
| {Płyta} | slabs, walls, sheets, shells | moments, forces in the plane, shear |
| {Bryła} | blocks, soil, thick footings, details | stresses |

The function of a drawn element is chosen in the palette. Elements that touch or cross are joined by themselves in the mesh; you do not have to divide them by hand.

![Plates and bars with their real thickness and sections](slab-3d)

## Bars {#bars way bar}
A bar has a material, a section, a rotation about its axis and eccentricities ey, ez. Use it where the length is several times greater than the section.

![The palette of a bar](fem-bar)

How a bar works is chosen in the palette:

- {pręt} – carries everything; {przegubowy} – the axial force only,
- {cięgno} – tension only, {ściskany} – compression only,
- strengths can be given, after which the bar breaks or yields – see [Nonlinear calculations](nonlinear).

## Ribs under slabs {#ribs howto bar plate}
Draw the beam in the plane of the slab and switch on {Żebro pod płytą}. The program moves its axis below the slab, so both work together as a T-section through the model itself.

![A slab on beams and columns](slab-beams)

## Plates {#plates way plate}
A plate has a material and a thickness, and works both in bending and in its plane. Use it for slabs, walls and sheets. In the palette you choose how it works in its plane; a vertical section of soil uses plane strain.

![The palette of a plate](fem-plate)

Forces are given in the local axes: switch them on with {Widok → Pokaż} – x red, y green, z blue.

## Solids {#solids way solid}
Solids come from an AutoCAD drawing, or from a plate or face extruded in the program. Use them for massive parts, soil and local details. Their results are stresses in the global axes.

![The palette of a solid](fem-solid)

{Automatyczne podparcie brzegów brył} supports the sides and bottom of a soil block. A bar inside a solid can be joined rigidly or [with a slip](nonlinear#bond). Parts that only touch can be given [contact](nonlinear#contact) instead of being glued.

=== sections | Materials and sections | material section profile steel concrete timber soil E modulus own IPE HEB stiffness
> Materials with their stiffness, standard and own sections, soils from their basic parameters.

## Choose a material {#material howto material}
Select elements and choose the family and the material in the palette: concrete, steel, timber, masonry, soils and others. The program takes the modulus E, Poisson's ratio ν and the weight γ from it, and the strength for the design.

For your own material choose {Własny} and type the values. {Zapisz w bazie} keeps it for other calculations.

## Choose a section {#section howto section bar}
Steel profiles come from the built-in tables (I, channels, angles, tubes, cold-formed sections). Other shapes are given by their dimensions: rectangle, circle, tube, I, T, L, channel, Z. {Własny} takes the area and the moments of inertia directly; such a section has no stresses at its edges and cannot be designed or yield.

![Sections of a hall; the colour tells which profile it is](sections-3d)

![The palette of a bar with the material and the section](section-panel) ![The palette of a soil](soil-panel)

## Soils {#soil howto material solid slope}
Choose the kind of soil and its density index ID or liquidity index IL. The stiffness follows from PN-81/B-03020, and you can type measured values instead. φ, c and the angle of dilation ψ are needed for yielding and for the stability of slopes; values taken from the old code are announced with a warning.

{Poniżej wody gruntowej (γ′ = γ − 10)} gives the soil its weight under water.

## Self weight {#weight way own loads}
The weight of the structure comes from the sections, thicknesses and weights of the materials. It is switched on in one load case and has the factor 1.0; the partial factor comes from the combinations.

=== supports | Supports | support fixed pinned roller elastic spring foundation subgrade uplift
> Points, edges and surfaces can be held, or stand on springs, in any of the six directions.

![Choosing a support](fem-support)

## Support a place {#place way support}
Take the tool {Podpora}, choose the kind and click points, edges or faces. Or select the elements first and use the buttons of the palette: both ends, the whole length, the whole surface.

Ready kinds are {Przegubowa} (no displacement), {Utwierdzenie} (no displacement and rotation) and {Przesuwna} (vertical only). You can make your own in the list.

## Elastic supports {#springs way support}
Give a stiffness instead of a fixed direction: kN/m in a point, kN/m² along an edge, kN/m³ under a surface. A surface support with a vertical stiffness is the subgrade of a slab on the ground (Winkler). It works in tension, too; for a footing that lifts use [contact with the soil](nonlinear#contact).

## One kind in many places {#types concept support}
A kind of support in the list of the model is shared: change its stiffness once and all the places with it change.

## The structure moves away {#mechanism howto support trouble}
When a part can move freely, the calculation stops with a message about a mechanism. Check that every part is held in three directions and against rotation, that bars with hinges at both ends are not free to spin, and that parts which should be joined really touch.

=== hinges | Hinges | hinge release pinned semi-rigid joint connection beam on beam crossing
> Joints between bars, and between plates, that turn freely, turn elastically, or only carry forces.

![Choosing a hinge](fem-hinge)

Without a hinge all the bars meeting in a point are joined rigidly.

## Put a hinge at a node {#place howto hinge bar}
Take the tool {Przegub}, click the bar, and then its node. To do many at once, hold Ctrl and drag around the nodes.

| Kind | What it frees |
| --- | --- |
| {Przegub} | both bending moments |
| {Przegub tylko wokół osi y}, {Przegub tylko wokół osi z} | one of them |
| {Oparcie belki na belce} | carries only forces: a beam lying on another |

## Semi-rigid joints {#springs howto hinge}
Give a rotational stiffness in kNm/rad instead of a free rotation. Own kinds are kept in the list of the model, like the supports; a change applies to all the places where the kind is used.

## A beam lying on another beam {#crossing howto hinge bar}
Two beams that cross are joined rigidly at the crossing. When one lies on the other, choose {Oparcie belki na belce} there: the upper beam goes on without interruption, and only the force passes between them. In a linear calculation this joint holds against lifting, too.

![Rafters resting on girders](roof-3d)

## Hinges of plates {#plates howto hinge plate}
An edge of a plate can get a hinge that lets it turn about the edge, for example a slab resting on a wall.

=== claddings | Claddings | sheeting roof covering load area surface distribute load to beams one way two way
> Surfaces without stiffness that catch the load from an area and hand it over to the bars.

## When to use a cladding {#use way cladding loads snow wind}
Draw a cladding on a skeleton of bars when the load comes as kN/m² but there is no slab: sheeting, glass, membranes. It has no material and no weight, and it is not meshed. Snow and wind from the project or from the simulation can be placed on it directly.

## Make claddings {#make howto cladding}
Draw them with {Rysowanie → Okładzina}, or let the program find the roof and the walls of the skeleton with the automatic buttons in the palette. Cut openings with {Otwór}.

![Claddings of the roof and walls of a hall; the arrows show the direction of transfer](claddings)

## How the load is divided {#ways concept cladding}
- **Two ways** – every place gives its load to the nearest bar, so a square field makes triangles and trapezoids.
- **One way** – the load goes along the chosen direction to the bars on both sides, as in sheeting.

Arrows on the cladding show the direction. You can also choose which bars take the load. {Widok → Pokaż} can show the loads the bars really receive. A loaded cladding that lies on no bar is reported as an error.

![The palette of a cladding](cladding-panel)

![The load the bars receive from the claddings](cladding-loads)

=== mesh | The mesh of finite elements | mesh size refine density elements quad triangle tetrahedron
> The program makes the mesh by itself; you decide how fine it is and where it should be finer.

## Set the size {#size howto mesh}
With nothing selected, the palette of the mode {Model} has the size of the elements. Plates can have their own size. Click {Siatka} to see the mesh before calculating; it is made anyway when you click {Oblicz}.

A good start for slabs is the thickness to twice the thickness, and at least 6–8 elements along a span.

## Make it finer in one place {#refine howto mesh}
Take the tool {Zagęszczenie} and click a point, an edge or a surface. Choose how many times smaller the elements should be and how far this reaches; from there they grow gradually.

![A mesh refined at one column](mesh)

![The palette of a refinement](mesh-panel)

## Is the mesh fine enough? {#check howto mesh results}
Halve the size and compare the results you need. Displacements settle first, moments later, and shear forces and stresses at corners last. A stress at a sharp inner corner or under a point load grows without limit – such a place has no exact value; judge it by the force.

How the mesh is made is described in [The mesher](algo-mesh).
