=== loads | Loads on the model | load case force line area pressure temperature self weight define apply
> This page describes load cases and the ways of applying forces, pressures and temperatures to bars, plates and solids.

![Loads of a case with their legend](fem-loads)

## Load cases {#cases howto loads}
In the mode {Obciążenia} the panel on the left lists the load cases. Add one with {Dodaj przypadek}, double-click to rename it, and choose its kind (permanent, imposed A–H, snow, wind, temperature, accidental). The kind decides how the case enters the [combinations](combinations).

Each new load goes into the case chosen in the list. The self weight of the structure is switched on in one case.

## Load on a whole element {#element way loads snow wind imposed bar plate solid}
Select bars, plates, edges, faces or points and type the value in the palette. Use it for a load that covers the whole element: an imposed load on a slab, or snow on a flat roof entered as one number.

| Where | Unit |
| --- | --- |
| plate, face of a solid, cladding | kN/m² |
| bar, edge | kN/m |
| point | kN, kNm |

Directions are global, so a load downwards has a negative Fz. {Na m² rzutu poziomego} counts the load per area in plan, as the code does for snow on a slope.

![Line loads on beams as diagrams](load-lines)

## Load on a part of an element {#part way loads snow wind imposed bar plate solid}
Draw it with {Siła skupiona}, {Obciążenie liniowe}, {Obszar prostokątny} or {Dowolny obszar} from the menu {Obciążenia}. Use it for a drift of snow, a strip under a wall, or a machine. The mesh needs no edges there, and a load along a line or over an area may change linearly.

## Load square to a surface {#normal howto loads wind}
Choose the direction square to the surface for pressure and suction: plus presses, minus pulls off. The load then follows the slope of each surface.

![Water pressure growing with the depth](load-water)

## Value taken from the project {#link way loads snow wind imposed own}
The small button › at a field of a value takes the number from a case of the project. This way is appropriate when the load is placed by the user but its value is to follow the code load: {Odśwież pola z wartościami z projektu} updates all such fields after a change.

Whole arrangements of snow and wind can be placed at once – see [Snow and wind from the project](loads-project).

## Temperature {#temperature way loads temperature}
Select elements and type a change of temperature, and for bars and plates also the difference between their faces. A case can also take the temperatures from the [heat flow](heat-water). In a structure that can expand freely temperature causes no forces.

![A temperature on the wall of a tank](load-temp)

## Change or delete loads {#edit howto loads}
Without a selection the palette lists the loads of the case. Click a row to see the load on the model, change its value there, or delete it. Equal loads lying side by side are one row. A click on a load in the view selects it; the delete key removes it.

## Verification of the loads {#verify howto loads reaction}
Errors in loads are more frequent than errors in the analysis. Before the results are used, it is recommended that:

1. every load case be displayed and its legend compared with the assumed values,
2. the sum of the reactions of each case be compared with the product of the load and the area,
3. the self weight be checked to act in exactly one case,
4. the sign of the loads be checked on the deformation.

*Example.* A slab 6 × 5 m and 0.20 m thick with an imposed load of 2 kN/m² should give, in the case of self weight, a sum of reactions $R_z = 6 · 5 · 0.2 · 25 = 150$ kN, and in the imposed case 60 kN.

## Equivalent nodal forces {#nodes algo loads mesh}
A load distributed over a surface or a line is replaced by forces at the nodes that perform the same work on the displacements of the element:
$$\mathbf{F}_e = \int_{A_e} \mathbf{N}^T \mathbf{p} dA$$ {consistent}
The resultant and the moment of the load are therefore retained exactly, irrespective of the mesh. Where the edge of a loaded area crosses the elements, only the covered part is integrated.

=== loads-project | Snow and wind from the project on the model | transfer code load place zones roof walls match refresh
> A snow or wind case determined to the standard is transferred to the plates, claddings and bars of the model with the division into zones retained.

## Snow from the project on the model {#snow way snow loads}
In the calculation window choose {Obciążenia → Śnieg zgodnie z normą} and pick a snow case of the project. The program places all its zones and drifts on the roof of the model. Use it when the roof has one of the shapes of the code ; the drifts are then placed without drawing.

![Snow from the project on the roof of a hall](hall-snow)

## Wind from the project on the model {#wind way wind loads}
Choose {Obciążenia → Wiatr zgodnie z normą} and pick a wind case. Every zone of the walls and roof lands on the surface it belongs to, together with the chosen pressure inside. Repeat it for each direction of the wind.

![Wind from the project on the walls and the roof](hall-wind)

## Fit the building to the model {#fit howto snow wind loads}
The position is determined automatically. If the model is turned or has another shape, it can be corrected in one of two ways:

- turn it by 90° and set the centre of the plan and the level of the ground,
- **match by points** – click a corner of the building and the same corner of the model, at least three pairs.

Loads go to the plates and claddings lying in the planes of the roof and walls. Bars can be added by selecting them.

## After a change in the project {#refresh howto snow wind loads}
The link is permanent: after a change of the dimensions or the zone in the project, {Odśwież obciążenia z projektu} lays the loads again. The place and the matching are remembered.

=== loads-cfd | Wind and snow from a simulation (CFD) | cfd simulation air flow drifting wind tunnel lattice boltzmann irregular building
> The flow of air around the actual shape of the model is simulated numerically and converted into load cases of wind and drifted snow.

![Pressure of the computed wind](wind-cfd)

## Wind from a simulation {#wind way wind cfd loads}
Choose {Obciążenia → Wiatr CFD}. The program simulates the gusty wind around the model and adds load cases for the chosen directions. Use it for shapes the code does not describe, for groups of parts that shelter each other, and for lattices and towers.

1. Make sure the model has surfaces that stop the wind: plates, solids or [claddings](claddings). Exposed bars are found by themselves.
2. Set the zone, altitude and terrain; the level of the ground is suggested.
3. Choose the directions. The default is eight, every 45°, because a shape strong along its axes may be weak in an oblique wind.
4. Choose whether the building is closed. For a closed one cases are created with cpi = +0.2 and −0.3.
5. Choose the accuracy and start. The simulation runs in the background.

![The computed wind on two buildings](wind-map)

![Settings of the wind simulation](wind-cfd-panel)

## Snow from a simulation {#snow way snow cfd loads}
Choose {Obciążenia → Śnieg CFD}. The program lets the snow fall, blow and settle in the computed wind, and adds one even case and the drifts for the chosen directions. Use it for roofs with many levels, valleys and obstacles. The model needs surfaces; bars alone are not enough.

![Snow drifts from the simulation](snow-cfd)

Switch on the snow guards if the snow cannot slide off. The wind during the snowfall is not an input: the program determines the speed that produces the largest drifts.

![Even snow and snow with drifts](snow-maps)

## Accuracy {#accuracy concept cfd}
A finer grid sees smaller details and takes longer: halving the cells costs about sixteen times more work. Start with the quick setting to check the idea, and use the finest one for the final result. Details smaller than one cell are not seen.

## Admissibility of the results in a design {#allowed limit cfd snow wind}
PN-EN 1991-1-4, 1.5 allows proven numerical methods for wind; PN-EN 1991-1-3, 1.5 asks for an agreement with the client and the authorities for snow. Compare the result with the code where the shape allows it. The neighbouring buildings and hills are not in the simulation, and the structural factor is 1. Three of the comparisons of our validation were beyond their tolerance – see [Validation](validation).

The method is described in [Computed wind](algo-cfd-wind) and [Computed snow](algo-cfd-snow).

## Assessment of the results {#judge howto cfd snow wind}
^ Checks recommended after a simulation
| Check | Expected result |
| --- | --- |
| windward wall, middle of the height | $c_{pe}$ of about 0.7–0.9 |
| leeward wall | suction, $c_{pe}$ of about −0.3 to −0.7 |
| symmetrical building, opposite directions | symmetrical maps within the accuracy of the simulation |
| total force | of the same order as calculated from the code for a similar cuboid |
| repetition with a higher accuracy | differences below about 10 % on large areas |
| even snow case | $0.8 s_k$ on gently sloping roofs |

If a result deviates considerably without a physical explanation, the model should be checked first: unclosed walls, parts thinner than a cell of the grid, and the level of the ground are the most frequent causes.

=== combinations | Combinations of loads | combination uls sls str equ geo 6.10 partial factor psi envelope
> Combinations of actions to PN-EN 1990 are generated from the kinds of the load cases. The list can be supplemented by the user.

## Generate the combinations {#generate way combo}
Give every load case its kind and click {Generuj kombinacje}. The list is then updated automatically after every change of the cases.

| Set | Use |
| --- | --- |
| {Nośność (STR)} | strength, expressions 6.10a and 6.10b (or 6.10) |
| {Równowaga (EQU)} | overturning |
| {Podłoże (GEO)} | soil |
| {Wyjątkowa} | accidental situations |
| {Charakterystyczna}, {Częsta}, {Quasi-stała} | deflection, cracks, comfort |

![Load cases and combinations in the palette](cases-panel)

## Cases that act together or exclude each other {#groups howto combo}
Snow cases exclude each other, and so do wind cases, so several arrangements can be added without worry. Imposed loads are free: each may be absent. Give cases the same group to make them act together, and different groups to make them exclude each other.

Permanent cases in different groups have their own partial factors, favourable and unfavourable.

## User-defined combination {#own way combo}
Click {Dodaj własną} and type the factors of the cases. Own combinations stay when the automatic list changes.

## Envelopes {#envelope howto combo results}
In the results choose an envelope instead of one combination: every place then shows its largest or smallest value over all the combinations of the class, and which combination gives it.

The factors and the rules are listed in [Combinations and envelopes](algo-combinations).

![The envelope of moments of a frame](envelope)

## Choice of the combination {#which ref combo}
^ Combinations appropriate to the verification
| Verification | Combination |
| --- | --- |
| resistance and stability of members | {Nośność (STR)} |
| overturning, uplift, loss of equilibrium | {Równowaga (EQU)} |
| bearing of soil, stability of slopes | {Podłoże (GEO)} |
| exceptional snow, impact, fire | {Wyjątkowa} |
| stresses in concrete, deflection of steel and timber | {Charakterystyczna} |
| crack width, long-term deflection of concrete | {Quasi-stała} |

Design modules select the appropriate combinations themselves. The choice matters when results are read or added to the report.

=== pattern-loads | Imposed loads in zones | pattern loading chequerboard spans worst arrangement alternate
> The imposed load is arranged on selected spans so as to obtain the extreme internal forces required by PN-EN 1991-1-1, 6.2.1.

## Switch on the zones {#on way imposed loads combo pattern}
Choose {Obciążenia → Obciążenia użytkowe strefami} and switch it on. The program divides the floors and beams into spans and adds the arrangements to the combinations. Use it for continuous slabs and beams, where a full load gives too small moments in the spans.

![A slab divided into zones](pattern-slab)

## Correction of the division {#division howto imposed loads pattern}
The zones can be shown on the model. Join zones that carry one load together, or cut a zone with a line; {Auto} goes back to the division of the program. A single case can be left undivided.

## Arrangements generated {#arrangements algo imposed combo pattern}
PN-EN 1991-1-1, 6.2.1, treats the imposed load of one storey as free and lets the other storeys be fully loaded. For each storey the program makes:

- the whole load (always, as needed for columns and walls),
- every other row of spans, in both directions, two ways each,
- a chequerboard, two ways,
- two neighbouring rows at a support, then every other one – for the largest moment at the support,
- for irregular plans, arrangements that leave out every zone once and load every pair of neighbours once.

Only one arrangement acts at a time. The number of combinations grows quickly, so use [envelopes](combinations#envelope) to read the results.

![Examples of arrangements on a slab with 4 × 3 spans](svg:pattern)

## Significance of the arrangement {#example concept combo pattern}
For a continuous beam with two equal spans and an imposed load $q$:

^ Extreme moments in a two-span beam
| Arrangement | Span moment | Support moment |
| --- | --- | --- |
| both spans loaded | $0.070 q L^2$ | $-0.125 q L^2$ |
| one span loaded | $0.096 q L^2$ | $-0.063 q L^2$ |

Loading everything at once underestimates the span moment by 27 %. The smaller the share of the permanent load, the more significant the effect. For a single-span slab the arrangement has no influence and the function need not be switched on.
