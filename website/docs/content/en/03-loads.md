=== code-loads | Code loads | snow wind imposed load form window eurocode
> One window with three tabs – imposed loads, snow and wind – where the values follow only from the data the code asks for.

Open {Obciążenia → Obciążenia normowe}. Fill in the form; the results, the formulas and the 3D model are recalculated while you type. {Model 3D} opens the model in its own window, {Dodaj do projektu} adds a case to the project.

![The form of the snow load with the results](codes-snow)

## Why some values cannot be typed {#strict concept snow wind imposed codes}
The window accepts only what the code lets you choose. For example, the basic wind pressure follows from the zone and altitude, and the internal pressure only from the methods of the code. So with the data entered correctly the result follows the code. Free values belong to the [own loads](own-loads).

## What you get {#results concept snow wind imposed}
Every value is a characteristic one, with the intermediate steps and the clauses of the code. The report of a case can be read in the card, on the printout, or as text with the command `RESULTS`.

## Put a code load into the project {#add howto snow wind imposed}
Set the location in the project first, so the zones are right. Fill in the form, click {Dodaj do projektu} and go on with the next case: the window stays open with your data. To change a case later, use {Edytuj} on its card.

=== snow | Snow load to the code | roof snow drift drifts sk mu shape coefficient
> The snow on a roof by PN-EN 1991-1-3: the shape of the roof, the zone, drifts, exceptional drifts, overhangs and snow guards.

## Snow on a roof to the code {#roof way snow}
Choose the shape of the roof and its dimensions in the tab {Śnieg} of the window {Obciążenia normowe}; the program gives every load arrangement the code asks for. Use it for the usual roofs, and when you need a report with the clauses of the code.

1. Set the zone and the altitude A – from the [map](location) or by hand.
2. Choose the shape of the roof and enter the dimensions.
3. Choose the exposure of the site (coefficient Ce) and, for heated glass roofs, the thermal coefficient Ct.
4. Look through the load arrangements under the model: undrifted and drifted.
5. Click {Dodaj do projektu}.

The case can then be printed, or [placed on the model of the structure](loads-project).

## The shapes of roofs {#shapes ref snow}
| Shape | Load arrangements |
| --- | --- |
| {Płaski} | uniform; with a parapet or an obstruction also the drifts at it |
| {Jednopołaciowy} | uniform |
| {Dwupołaciowy} | (i) uniform, (ii) and (iii) one side with half the snow; the two slopes may differ |
| {Wielopołaciowy} | (i) uniform, (ii) snow gathered in the valleys |
| cylindrical | uniform and the triangular drifts on one side |
| next to a taller building | uniform, and the drift from the wind and from snow sliding off the higher roof |

![The same shapes on the model, with the load drawn on the roof](snow-shapes)

![A drift at a taller building](snow-taller) ![Drifts behind parapets](snow-parapet)

## Exceptional snow drifts {#exceptional howto snow}
Switch on {Wyjątkowe} in the card of the building. Extra elements appear: an annex, a canopy over a door, an obstruction, a parapet at the eaves or at the gable. They follow Annex B with the choices of the Polish National Annex, give separate accidental cases, and do not change the persistent ones.

![An exceptional drift behind a parapet at the eaves](snow-exceptional)

## Snow overhanging the edge, snow guards {#overhang howto snow}
The overhanging snow (6.3) is added by itself for sites above 300 m and in zone 4. The force on snow guards (6.4) appears when you switch on {Barierki przeciwśnieżne lub attyka przy okapie}; then the snow cannot slide off, so μ is at least 0.8.

## Another return period {#return howto snow}
For temporary structures you can enter a mean return period other than 50 years. The program then replaces sk by sn from Annex D in the whole calculation. The annex is informative, so agree the value with the authorities or the client.

The formulas are in [How the snow load is calculated](algo-snow).

=== wind | Wind load on buildings | wind pressure suction cpe cpi qp terrain orography
> The wind on walls and roofs by PN-EN 1991-1-4: zones, pressures inside and outside, terrain, hills and friction.

![The zones of wind on a building](codes-wind-3d)

## Wind on a building to the code {#building way wind}
Choose the shape of the building and its dimensions in the tab {Wiatr} of the window {Obciążenia normowe}; the program divides the walls and the roof into the zones of the code and gives the pressure on each. Use it for buildings of the usual shapes.

1. Set the zone and altitude – from the [map](location) or by hand.
2. Choose the shape and enter the dimensions.
3. Choose the category of the terrain.
4. Choose the direction of the wind θ and the variant of the coefficients (pressure or suction on the roof).
5. Choose how the pressure inside is found.
6. Click {Dodaj do projektu}; repeat for the other directions.

The shapes are flat (with sharp, rounded or mansard edges, or a parapet), mono- and duopitch, hipped, multispan, vaulted roofs, domes and canopies.

![The form of the wind load](wind-form)

![Building shapes with zones of pressure (red) and suction (blue)](wind-shapes)

## The pressure inside {#cpi howto wind}
Three methods of the code are offered:

- {+0,2 i −0,3 (niekorzystniejsza)} – when the openings are not known,
- {wg wskaźnika otworów μ} – from the share of openings in the walls with suction,
- {ściana dominująca} – when one wall has at least twice as many openings as the others.

## Direction and season {#cdir howto wind}
Without knowing how the building is turned, leave {dowolny kierunek (c_dir = 1,0)}. With a sector of 30° chosen, the directional factor comes from Table NA.2 for the zone, and the model shows a compass rose. The sector is the side the wind blows from.

![The chosen wind sector and the points of the compass around the building](wind-rose)

## Hills, neighbours, rougher terrain {#terrain howto wind}
Options in the card {Teren}:

- **Orography** – a hill or an escarpment with its height, slopes and the position of the building; the terrain is drawn to scale.
- {Teren niższej kategorii od strony nawietrznej (NA.16)} – open terrain near the building decides.
- {Budynek ponad dwa razy wyższy w sąsiedztwie (Załącznik A.4)} – the peak pressure is taken higher up.
- {Wysokość przemieszczenia h_dis – teren kategorii IV (Załącznik A.5)} – dense buildings lift the wind profile.

![A building on a hill at the real scale](wind-hill)

## Further parts of the wind load {#more howto wind}
The report also gives the structural factor cₛcd for buildings higher than 15 m, the friction along long walls and roofs, the load on a parapet, and the pressures on the skins of walls with several layers.

The formulas are in [How the wind load is calculated](algo-wind).

=== wind-structures | Wind on walls, signboards, chimneys and lattices | fence sign chimney mast lattice flag sphere cylinder force coefficient
> The wind on structures other than buildings, in the same tab of the code loads.

## Wind on a structure other than a building {#structure way wind}
In the tab {Wiatr} choose the structure from the same list {Rodzaj} where the shapes of buildings are; the fields change to those the code needs. The result is a pressure, a load per metre or a force, drawn on the model.

| Structure | Clause | Result |
| --- | --- | --- |
| Free-standing walls, fences | 7.4.1, 7.4.2 | net pressure in zones A–D, shelter of another wall |
| Signboards | 7.4.3 | force and its eccentricity |
| Rectangular and sharp-edged elements | 7.6, 7.7 | load per metre |
| Regular polygons | 7.8 | load per metre |
| Circular cylinders, chimneys | 7.9 | pressure round the circumference, or load per metre |
| Spheres | 7.10 | forces Fx, Fz |
| Lattices | 7.11 | force on the members |
| Flags | 7.12 | force |

![The structures on the model](wind-structures)

## Slenderness and the structural factor {#factor concept wind}
The reduction for the free end ψλ (7.13) is found from the length and the solidity. The factor cₛcd follows Annex B, procedure 1, with the natural frequency n₁ and the damping you enter; for a circular chimney that meets 6.2(1)d it is 1.

> Bridges, scaffolding and Annex E (vortex shedding) are not covered.

=== imposed | Imposed loads | live load floor category office storage parking forklift barrier partitions
> Characteristic loads of floors, roofs, storage, traffic and barriers by PN-EN 1991-1-1.

![The tab of imposed loads](codes-use)

## Imposed load to the code {#category way imposed}
In the tab {Użytkowe} choose the type of area, then the category and the description; the program shows the range of the code with the recommended value already taken. You can type another value, but not one below the lower limit of Table 6.2.

## Movable partitions {#partitions howto imposed}
For floors of categories A–D choose the weight of the partition per metre. The program adds 0.5, 0.8 or 1.2 kN/m² for partitions up to 1, 2 and 3 kN/m. Heavier ones have to be taken at their real place.

## Reduction for a large area or many storeys {#reduction howto imposed}
Enter the area A carried by the element (αA) or the number of storeys n above the column or wall (αn). Only the cases the code allows are offered. In combinations αn and ψ₀ must not be used together for an accompanying load.

![The reduction factor αA for the categories A and B](svg:imposed-alpha)

## Forklifts, vehicles and barriers {#special howto imposed}
Besides uniform loads there are the axle loads of forklifts FL1–FL6 with the dynamic factor of their tyres, vehicles in garages (categories F and G), roofs (H, and I when used like A–G), and the forces on parking barriers by Annex B.

The rules are in [How the imposed load is found](algo-imposed). To place the load in the worst arrangement of spans see [Imposed loads in zones](pattern-loads).

=== own-loads | Own loads | dead load layers weight self weight permanent finishes sum add up
> A list of layers and things that adds up to one load, with its calculation and sources.

![The window of own loads](lab)

## Your own value with a calculation {#own way own snow wind imposed}
In {Obciążenia → Obciążenia własne} type any load yourself and add it up with others. Use it for the weight of layers and equipment, and for values from a manufacturer, an older design or another source than the codes in the program.

1. Click {Dodaj obciążenie ręcznie} and type the name, value and unit, or {Dodaj z bazy materiałów…} and pick from the [database](materials).
2. Add the dimensions: thickness turns kN/m³ into kN/m², width or length goes on to kN/m and kN.
3. Use the multiplier for several equal things, for example 12 beams on a pallet.
4. Read the total under the list and click {Dodaj do projektu}.

## Dimensions and units {#units concept own}
| Unit of the value | Dimensions you can add |
| --- | --- |
| kN/m³ | thickness, width, length |
| kN/m² | width, length |
| kN/m | length |
| kN | none |

Every dimension lowers the unit by one metre. All the items must end in the same unit; otherwise the program shows a warning and the list cannot be added to the project. Moments kNm and kNm/m are accepted, too.

## A value from a formula {#formula howto own formula}
The value may come from a worksheet: click *fx* in the field or press Ctrl+G. See [Formulas](formulas).

## Keep an item for later {#todb howto own material}
{Dodaj do bazy} saves an item typed by hand in your database, with a category and a source. Cases used recently come back from {Ostatnio dodane}.

=== materials | The database of materials | weight density unit weight layers category edit own materials
> Weights of materials, layers and steel sections, which you can search, edit and extend.

![The database with its groups](materials)

## Find a material {#find howto material own}
Type any part of the name; several words narrow the search, and Polish letters may be typed without their marks. Double-click an item to add it to the own loads.

A range from the code is shown in words; the upper limit is taken for the calculation.

## What is in it {#content ref material}
- Tables A.1–A.12 of PN-EN 1991-1-1: construction materials, stored materials, liquids,
- common layers and finishes,
- rolled and cold-formed steel sections with their weight per metre.

The names stay Polish also with the English interface.

## Edit the database {#edit howto material}
Every item has {Edytuj}, {Duplikuj} and {Usuń}. Drag items and groups by the handle ⠿ to change their order, or to the right to make a subgroup. Double click renames.

Nothing is saved by itself: the title shows „*”, and {Plik bazy} saves the changes. When you close the window with unsaved changes the program asks.

## Several databases {#several howto material}
{Plik bazy} also opens the list of your databases: make copies, rename them and choose the default one. The database of the program itself cannot be damaged – you can always bring its contents back. A database can be saved to a file and loaded on another computer.

> The materials of a structure (stiffness, strength, soils) are chosen in the calculation window – see [Materials and sections](sections).

=== formulas | Formulas in own loads | worksheet calculation expression math smath variable fx
> A worksheet where you write formulas as on paper; its last result becomes the value of the load.

![The formula window](formula)

## Write a formula {#write howto formula own}
Open it with *fx* in the value field or Ctrl+G. Click an empty place and type. Enter ends a region and starts one below.

| You type | You get |
| --- | --- |
| `a = 5` | the variable a (the first use of a name defines it) |
| `a*b =` | the result |
| `/` | a fraction |
| `^`, `_` | a power, a lower index |
| `\`, Ctrl+`\` | a square root, a root of any degree |
| `'` | a unit: `25'kN/'m^3` |
| `if(` | a condition with two results |
| `"` | a comment |
| Ctrl+G | a Greek letter instead of the Latin one before the cursor |

{Pomoc} in the window shows all the keys on the sheet.

## The order of calculation {#order concept formula}
Regions are read from the top down and from left to right, so a variable works only below its definition. The value of the load is the last result with „=”. An error in any region makes the item invalid.

## Units {#units howto formula}
Units are checked: metres cannot be added to kilonewtons. A click on the unit of a result lets you type another one of the same kind. An unknown name after `'` is treated as your own unit, for example `'pcs`. The unit of the final result sets the unit of the load.

## Functions {#functions ref formula}
sin, cos, tan, cot, asin, acos, atan, ln, log, exp, min, max, sqrt, root and |x|. Angles without a unit are in radians; `30'deg` is in degrees. Comparisons can be joined with *and*, *or*, *xor*.

The worksheet goes to the printout exactly as you see it.
