=== calc-window | The calculation window | fem window modes palette toolbar layout panels
> The calculation window contains the model with its loads, results and design. This page describes its modes, the palette, selection and visibility.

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

The add-ons are switched on in the menu {Dodatki}. An add-on used by the calculation is shown automatically; hiding one retains its data.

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
- {Zaznaczanie → Grupa} – a named group created with {Nowa grupa z zaznaczonych}.

Esc clears the selection.

## Show and hide parts {#visible howto calc results}
The bar beside the command line switches bars, plates, solids, supports and loads, the real sections and thicknesses, local axes and numbers, and transparent solids. {Widoczność…} hides single elements, groups and layers. {Pokaż cały model} restores the whole model.

## Save the calculation {#save howto calc files}
{Plik → Dodaj do projektu} puts it into the project as an entry; later the same place saves the changes. The results are kept on this computer, so a saved calculation opens with them; on another computer click {Oblicz}.

## Course of a calculation {#workflow howto calc}
^ From an empty window to the design
| Step | Mode | Activity |
| --- | --- | --- |
| 1 | {Model} | geometry: drawing or import |
| 2 | {Model} | materials, sections, thicknesses |
| 3 | {Model} | supports, hinges, size of the mesh |
| 4 | {Obciążenia} | load cases with their kinds, self weight in one of them |
| 5 | {Obciążenia} | loads, combinations |
| 6 | {Wyniki} | choice of the analysis, {Oblicz}, [verification](analyses#verify) |
| 7 | {Zbrojenie}, {Stal}, {Drewno} | design of the selected elements |

After a change of the model the results are out of date and the calculation has to be repeated.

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
The cursor snaps to points, middles, crossings and lines of the model. Dotted lines show that it is level with another point or on the extension of a line. A grid with any step is also available.

Building axes make work easier: type the distances, for example `3x6 5.4` gives three bays of 6 m and one of 5.4 m. Axes X are numbered, axes Y lettered, and Z are the storeys.

## Editing of the drawn model {#edit howto draw}
Select elements and choose from the menu {Edycja}: {Przesuń}, {Kopiuj} (several copies at equal distances), {Obróć}, {Lustro}, {Odsuń}, {Wyciągnij} (a point into a column, an edge into a wall), {Utnij}, {Wydłuż}, {Podziel}. Properties, supports and loads go with the copies.

A selected point can be dragged; everything that ends in it follows. {Edycja → Cofnij} takes back any change.

![Copying the selected elements](draw-copy)

## Draw with commands {#commands way draw console}
Every tool has a command, so a model can be typed or pasted line by line: `CALCADD BAR 0;0;0 0;0;3`, `CALCADD PLATE 0;0;3 6;0;3 6;4;3 0;4;3`. It is handy for regular structures. See [Commands](commands).

## Principles of idealisation {#advice concept draw elements}
- Plates are drawn at their middle surface and bars at their axes. Differences of level are introduced by eccentricities, not by short additional bars.
- Axes of walls and columns should meet the plate at one point. Shifts of a few centimetres, irrelevant to the behaviour of the structure, create very small elements and are better removed.
- Small openings, smaller than about the thickness of the slab, can usually be omitted in the global model.
- Parts of a structure separated by an expansion joint require separate elements with a gap, not a common edge.
- Symmetry can be used to reduce the model only if the loads are symmetrical, too.

Elements that are to work together must share a point, an edge or a surface. The mesh shows whether this is the case: in connected elements the nodes coincide.

=== import | Import from AutoCAD | dxf dwg autocad drawing layers import 3dsolid
> Lines, polylines, faces and solids from a DXF or DWG drawing become elements of the model.

## Load a drawing {#load way draw import}
Choose {Plik → Wczytaj rysunek…}, pick the file and check the unit of the drawing. Use it when the geometry already exists in AutoCAD. Another drawing is added to the model, not put in place of the first one.

DXF is read directly. DWG needs AutoCAD or the free ODA File Converter on the computer.

![A loaded drawing before the functions of its lines are chosen](import)

## Assignment of functions to elements {#kinds ref import}
| In the drawing | In the model |
| --- | --- |
| lines, polylines, arcs | bars, or geometry without a function |
| closed polylines, 3D faces, regions | plates, openings, claddings |
| 3DSOLID, closed meshes | solids |
| points | points |

The program suggests the function from the names of the layers, for example columns, slabs, openings. Change it in the palette; the layers stay available for selecting.

## After changing the drawing {#reload howto import}
{Plik → Wczytaj ponownie} reads the same file again. Elements that did not change keep their properties, supports and loads. An element changed in the program no longer follows the drawing.

## Preparation of the drawing {#prepare howto import}
^ Recommended state of the drawing before loading
| Subject | Recommendation |
| --- | --- |
| layers | separate layers for columns, beams, slabs, walls, openings |
| lines | structural axes only, without hatching, dimensions and descriptions |
| slabs | closed polylines |
| openings | closed polylines on their own layer or inside the outline of the slab |
| ends of lines | meeting exactly; the tolerance of joining can be set |
| solids | faces flat or cylindrical |
| origin | near the structure; very large coordinates reduce accuracy |

The unit of the drawing should be checked at once by measuring a known dimension with {Pomiar odległości}.

=== elements | Bars, plates and solids | bar beam column plate shell slab wall solid rib eccentricity elements types kinds
> Structures are modelled with bars, plates and solids, which can be combined in one model. This page gives their properties and the criteria for choosing between them.

## Ways of modelling a part {#kinds concept bar plate solid general}
| Element | For | Results |
| --- | --- | --- |
| {Pręt} | beams, columns, ties, cables, reinforcement, piles | N, V, M, T, stress |
| {Płyta} | slabs, walls, sheets, shells | moments, forces in the plane, shear |
| {Bryła} | blocks, soil, thick footings, details | stresses |

The function of a drawn element is chosen in the palette. Elements that touch or cross are joined automatically in the mesh, without manual division.

![Plates and bars with their real thickness and sections](slab-3d)

## Bars {#bars way bar}
A bar has a material, a section, a rotation about its axis and eccentricities ey, ez. Use it where the length is several times greater than the section.

![The palette of a bar](fem-bar)

How a bar works is chosen in the palette:

- {pręt} – carries all internal forces; {przegubowy} – the axial force only,
- {cięgno} – tension only, {ściskany} – compression only,
- strengths can be given, after which the bar breaks or yields – see [Nonlinear calculations](nonlinear).

## Ribs under slabs {#ribs howto bar plate}
Draw the beam in the plane of the slab and switch on {Żebro pod płytą}. The program moves its axis below the slab, so that both act together as a T-section.

![A slab on beams and columns](slab-beams)

## Plates {#plates way plate}
A plate has a material and a thickness, and works both in bending and in its plane. Use it for slabs, walls and sheets. Its behaviour in the plane is chosen in the palette; a vertical section of soil uses plane strain.

![The palette of a plate](fem-plate)

Forces are given in the local axes: switch them on with {Widok → Pokaż} – x red, y green, z blue.

## Solids {#solids way solid}
Solids come from an AutoCAD drawing, or from a plate or face extruded in the program. Use them for massive parts, soil and local details. Their results are stresses in the global axes.

![The palette of a solid](fem-solid)

{Automatyczne podparcie brzegów brył} supports the sides and bottom of a soil block. A bar inside a solid can be joined rigidly or [with a slip](nonlinear#bond). Parts that only touch can be given [contact](nonlinear#contact) instead of being glued.

## Criteria for the choice of an element {#choice concept bar plate solid general}
The choice depends on the proportions of the part and on the results required.

^ Approximate limits of applicability
| Part | Proportions | Element |
| --- | --- | --- |
| beam, column | length at least 3 times the depth | bar |
| deep beam, wall | length less than 3 times the depth | plate |
| slab, shell | thickness not greater than 1/5 of the span | plate |
| block, foundation, joint detail | dimensions of the same order | solid |

A bar assumes that plane sections remain plane, and a plate that the normal to the middle surface remains straight. Both assumptions fail near supports, concentrated forces and abrupt changes of section, in a zone with a length approximately equal to the depth. Solids have no such limitation, but they require many more unknowns and do not give internal forces directly, which makes design to the code more difficult.

Bars, plates and solids differ in their degrees of freedom: a solid has no rotations. A bar ending on a solid at one node therefore forms a hinge; to fix it, it must extend into the solid. The formulation of the elements is described in [Finite elements](algo-elements).

=== sections | Materials and sections | material section profile steel concrete timber soil E modulus own IPE HEB stiffness
> Materials with their stiffness, standard and own sections, soils from their basic parameters.

## Choose a material {#material howto material}
Select elements and choose the family and the material in the palette: concrete, steel, timber, masonry, soils and others. The program takes the modulus E, Poisson's ratio ν and the weight γ from it, and the strength for the design.

For a user-defined material choose {Własny} and type the values. {Zapisz w bazie} keeps it for other calculations.

## Choose a section {#section howto section bar}
Steel profiles come from the built-in tables (I, channels, angles, tubes, cold-formed sections). Other shapes are given by their dimensions: rectangle, circle, tube, I, T, L, channel, Z. {Własny} takes the area and the moments of inertia directly; such a section has no stresses at its edges and cannot be designed or yield.

![Sections of a hall; the colour tells which profile it is](sections-3d)

![The palette of a bar with the material and the section](section-panel) ![The palette of a soil](soil-panel)

## Soils {#soil howto material solid slope}
Choose the kind of soil and its density index ID or liquidity index IL. The stiffness follows from PN-81/B-03020 or from measured values entered instead. φ, c and the angle of dilation ψ are needed for yielding and for the stability of slopes; values taken from the old code are announced with a warning.

{Poniżej wody gruntowej (γ′ = γ − 10)} gives the soil its weight under water.

## Self weight {#weight way own loads}
The weight of the structure comes from the sections, thicknesses and weights of the materials. It is switched on in one load case and has the factor 1.0; the partial factor comes from the combinations.

## Typical values of elastic constants {#values ref material}
^ Values for a preliminary check of the data
| Material | E [GPa] | ν | γ [kN/m³] |
| --- | --- | --- | --- |
| concrete C30/37, short-term | 33 | 0.2 | 25 |
| structural steel | 210 | 0.3 | 78.5 |
| timber C24, along the grain | 11 | – | 4–5 |

Concrete is taken as uncracked with the short-term modulus. Long-term and cracked stiffness is considered in the calculation of deflection in the [design of slabs](rc-plates#deflection). In a statically indeterminate structure the distribution of forces depends only on the ratios of stiffness; displacements depend on its absolute value.

=== supports | Supports | support fixed pinned roller elastic spring foundation subgrade uplift
> Displacements and rotations of points, edges and surfaces can be fixed or restrained elastically in any of six directions.

![Choosing a support](fem-support)

## Assignment of supports {#place way support}
Take the tool {Podpora}, choose the kind and click points, edges or faces. Or select the elements first and use the buttons of the palette: both ends, the whole length, the whole surface.

Ready kinds are {Przegubowa} (no displacement), {Utwierdzenie} (no displacement and rotation) and {Przesuwna} (vertical only). Further kinds can be defined in the list.

## Elastic supports {#springs way support}
Give a stiffness instead of a fixed direction: kN/m in a point, kN/m² along an edge, kN/m³ under a surface. A surface support with a vertical stiffness is the subgrade of a slab on the ground (Winkler). It works in tension, too; for a footing that lifts use [contact with the soil](nonlinear#contact).

## Common kinds of supports {#types concept support}
A kind of support in the list of the model is shared: change its stiffness once and all the places with it change.

## Mechanism – an unstable structure {#mechanism howto support trouble}
If a part can move without resistance, the calculation stops with a message about a mechanism. It should then be checked that every part is supported in three directions and against rotation, that bars with hinges at both ends cannot rotate about their own axis, and that parts intended to be joined are actually in contact.

## Estimation of the subgrade modulus {#winkler concept support}
The Winkler model assumes that the pressure at a point is proportional to the settlement at the same point, $p = k s$. The coefficient $k$ is not a property of the soil alone; it also depends on the dimensions of the foundation. Its order of magnitude follows from the settlement of an elastic half-space:
$$k \approx \frac{E_0}{\omega B (1 - \nu^2)}$$ {winkler}
where $B$ is the width of the foundation and $\omega$ a shape factor close to 1.

*Example.* For $E_0$ = 50 MPa, $\nu$ = 0.3, $B$ = 10 m and $\omega$ = 1 equation (@winkler) gives $k$ = 5500 kN/m³.

The model does not reproduce the interaction of neighbouring areas: a uniformly loaded slab settles uniformly and without bending. If this matters, the soil should be modelled with [solids](elements#solids). The sensitivity of the results is best assessed by repeating the calculation with $k$ halved and doubled.

## Influence of supports on the results {#influence concept support results}
Supports are frequently the least certain part of a model. A rigid support attracts forces; a wall or column modelled with its actual stiffness gives smaller moments in the slab than a fixed edge, and larger ones than a hinged edge. Point supports of plates produce a theoretically infinite moment, which the [design](algo-rc#forces) averages.

=== hinges | Hinges | hinge release pinned semi-rigid joint connection beam on beam crossing
> Joints between bars, and between plates, that turn freely, turn elastically, or only carry forces.

![Choosing a hinge](fem-hinge)

Without a hinge all the bars meeting in a point are joined rigidly.

## Hinge at a node {#place howto hinge bar}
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
An edge of a plate can have a hinge permitting rotation about the edge, for example a slab resting on a wall.

## When a joint is rigid or hinged {#classes concept hinge steel}
For steel joints PN-EN 1993-1-8, 5.2.2.5 classifies the initial rotational stiffness $S_{j,ini}$ with reference to the stiffness of the connected beam.

^ Classification of beam-to-column joints by stiffness
| Class | Condition |
| --- | --- |
| nominally pinned | $S_{j,ini} \le 0.5 E I_b / L_b$ |
| rigid, frames braced against sway | $S_{j,ini} \ge 8 E I_b / L_b$ |
| rigid, other frames | $S_{j,ini} \ge 25 E I_b / L_b$ |
| semi-rigid | between these limits |

*Example.* For a beam IPE 300 with a span of 6 m, $E I_b / L_b$ = 2925 kNm/rad. The joint may be modelled as a hinge up to 1460 kNm/rad and as rigid from 23 400 kNm/rad in a braced frame. Between these values the stiffness should be entered.

=== claddings | Claddings | sheeting roof covering load area surface distribute load to beams one way two way
> Surfaces without stiffness that catch the load from an area and hand it over to the bars.

## When to use a cladding {#use way cladding loads snow wind}
Draw a cladding on a skeleton of bars when the load comes as kN/m² but there is no slab: sheeting, glass, membranes. It has no material and no weight, and it is not meshed. Snow and wind from the project or from the simulation can be placed on it directly.

## Creating claddings {#make howto cladding}
Draw them with {Rysowanie → Okładzina}, or let the program find the roof and the walls of the skeleton with the automatic buttons in the palette. Cut openings with {Otwór}.

![Claddings of the roof and walls of a hall; the arrows show the direction of transfer](claddings)

## Distribution of the load {#ways concept cladding}
- **Two ways** – every place gives its load to the nearest bar, so a square field makes triangles and trapezoids.
- **One way** – the load goes along the chosen direction to the bars on both sides, as in sheeting.

Arrows on the cladding show the direction. The bars taking the load can also be specified. {Widok → Pokaż} can show the loads actually transferred to the bars. A loaded cladding that lies on no bar is reported as an error.

![The palette of a cladding](cladding-panel)

![The load the bars receive from the claddings](cladding-loads)

## Example {#example concept cladding}
Purlins with a spacing of 1.5 m and a span of 6 m carry a one-way cladding loaded with snow of 0.72 kN/m². An intermediate purlin receives $0.72 · 1.5 = 1.08$ kN/m, and an edge purlin half of this, 0.54 kN/m. With two-way distribution on a field of 1.5 × 6 m the purlin receives a trapezoidal load with the same ordinate of 0.54 kN/m from each side, reduced to zero at the ends; the remaining load, from two triangles with an area of $1.5^2/4$ = 0.56 m² each, passes to the rafters.

The total of the loads transferred always equals the total load of the cladding, which can be verified by the sum of reactions.

=== mesh | The mesh of finite elements | mesh size refine density elements quad triangle tetrahedron
> The mesh of finite elements is generated automatically. The user controls its density, on which the accuracy of the results depends.

## Set the size {#size howto mesh}
With nothing selected, the palette of the mode {Model} has the size of the elements. Plates can have their own size. {Siatka} shows the mesh before the calculation; otherwise it is generated after {Oblicz}.

A good start for slabs is the thickness to twice the thickness, and at least 6–8 elements along a span.

## Local refinement {#refine howto mesh}
Take the tool {Zagęszczenie} and click a point, an edge or a surface. Choose how many times smaller the elements should be and how far this reaches; from there they grow gradually.

![A mesh refined at one column](mesh)

![The palette of a refinement](mesh-panel)

## Verification of the mesh density {#check howto mesh results}
The size is halved and the relevant results are compared. Displacements converge first, moments later, and shear forces and stresses at corners last. A stress at a sharp inner corner or under a point load grows without limit ; the value has no physical meaning, and the place is assessed on the basis of the force.

How the mesh is made is described in [The mesher](algo-mesh).

## Estimation of the discretisation error {#study howto mesh results validation}
The error of a regular solution decreases with the size of the elements $h$ as $h^p$, where for displacements $p \approx 2$. Two calculations, with the sizes $h$ and $h/2$, give an improved estimate of the exact value (Richardson extrapolation):
$$f \approx f_{h/2} + \frac{f_{h/2} - f_h}{2^p - 1}$$ {richardson}
*Example.* A deflection of 10.00 mm for $h$ = 0.5 m and 10.30 mm for $h$ = 0.25 m gives $10.30 + 0.30/3 = 10.40$ mm. The error of the finer mesh is therefore about 1 %.

If the differences do not decrease with refinement, the place is singular and the value read there has no physical meaning.

^ Typical singularities
| Place | Quantity without a finite value | Recommended reading |
| --- | --- | --- |
| point support or force on a plate | moment, shear force | value at the face of the column, mean over a strip |
| re-entrant corner, corner of an opening | moment, stress | mean over a width equal to the thickness |
| end of a wall under a slab | moment, shear force | as for a column |
| sharp re-entrant edge of a solid | stress | stress at a distance from the edge, or a fillet in the model |
