=== stages | Stages of construction | construction phase sequence prop tensioning excavation add remove
> The analysis follows the construction of the structure: every stage begins with the state of stress and displacement left by the preceding one.

![A cable-stayed bridge in one of its stages](stages)

## Set up the stages {#set way stages}
Choose {Analiza → Rodzaj analizy → Etapy budowy}. A panel with the list of stages appears. Use it when the order of work changes the forces: props, excavations, prestressed stays, composite floors.

1. Add a stage and give it a name.
2. Select elements or supports and say that they appear or disappear in this stage.
3. For every load case give the factor with which it acts from this stage on.
4. If needed, type a tension for cables and bars. After the stage their length is locked and the force changes with the structure.
5. Click {Oblicz}. Choose the stage in the results.

An element that is said to appear in some stage is absent before it. Elements never mentioned are there from the beginning.

![The list of stages and what appears in the chosen one](stages-panel)

![Four moments of the construction of a bridge](stages-series)

## Rules of the calculation in stages {#notes concept stages}
- A new element comes without stress. New bars and plates go on from the deformed part they join.
- A support added later holds the place where the structure has come, not the original one.
- {Przemieszczenia od tego etapu} counts displacements from the beginning of that stage, for example settlements after a wall was built.
- {Pokaż tylko to, co jest w tym etapie} hides the rest.

## Limitations of the analysis in stages {#limits limit stages}
Time is not followed: no creep, shrinkage, maturing of concrete or consolidation of soil. Combinations, cracking and large displacements do not work in the stages. The method is in [Stages of construction – the method](algo-stages).

## Example: a temporary prop {#example concept stages}
A beam with a span of 6 m and a self weight of 6 kN/m is propped in the middle during construction. The prop is then removed.

^ Moments in the middle of the beam
| Stage | Calculation | Moment |
| --- | --- | --- |
| 1, with the prop | $-g L^2 / 32$; reaction of the prop $0.625 g L$ = 22.5 kN | −6.75 kNm |
| 2, removal of the prop | the reaction acts downwards: $+22.5 · 6 / 4$ | +33.75 kNm |
| total | $= g L^2 / 8$ | 27.0 kNm |

In an elastic beam of constant section the final state is the same as without the prop, which serves as a check. It is different if the section grows between the stages, for example in a composite floor: the load applied later, including the reversed reaction of the prop, is then carried by the larger section. This is the reason for the analysis in stages.

=== heat-water | Heat flow and water in the ground | heat temperature thermal bridge fire insulation seepage water table groundwater dam dewatering
> The same model serves to determine temperature fields, steady or transient, and the seepage of water through soil.

## Heat flow {#heat way heat temperature}
Choose {Analiza → Rodzaj analizy → Przepływ ciepła} and give conditions to surfaces, edges, points or elements:

- a fixed temperature,
- exchange with the surroundings: the coefficient h [W/(m²K)] and the temperature, with radiation if the emissivity is given,
- a heat flux, or a source inside an element.

The flow may be steady or in time; values can follow a table of time and value. For the heat to enter a plate from one side choose its face.

![A thermal bridge in a balcony slab](heat)

![Thermal conditions on the surfaces](heat-conditions) ![The heat flow gathers in the bridge](heat-flux)

## Temperatures as a load {#action way temperature loads heat}
In a load case of the kind temperature switch on the temperatures of the heat flow, steady or at a chosen hour. The structure then expands by $\alpha \Delta T$, and the forces follow where it cannot move.

## Water in the ground {#seep way water}
Choose {Analiza → Rodzaj analizy → Filtracja wody w gruncie} for solids or plates of soil. Conditions:

- standing water with its level,
- a surface where water can flow out,
- an inflow.

![Seepage through an earth dam](seep)

With {Program szuka zwierciadła wody} the program determines the free surface. The results are the head, the pressure, the velocity and the gradient; the total flow is given for every condition. The permeability comes from the kind of soil as a typical value with a warning; a measured value should be entered.

![Water levels as conditions](seep-conditions) ![The velocity of seepage](seep-velocity)

## Pressure of the water as a load {#pore way loads water}
In a load case switch on the pressure of the seeping water. It acts on the solids of soil as the pore pressure, so the stresses shown are effective ones. This does not work in the stages of construction.

The equations are in [Heat and water – the method](algo-fields).

## Typical values {#values ref heat water}
^ Thermal conductivity (PN-EN ISO 10456)
| Material | λ [W/(m·K)] |
| --- | --- |
| concrete (default in the program) | 2.0 |
| reinforced concrete, 1 % of steel | 2.3 |
| structural steel | 50 |
| softwood | 0.13 |
| glass | 1.0 |

^ Order of magnitude of the permeability of soils
| Soil | k [m/s] |
| --- | --- |
| gravel | $10^{-2}$ and more |
| sand | $10^{-5}$–$10^{-2}$ |
| silt | $10^{-8}$–$10^{-5}$ |
| clay | below $10^{-8}$ |

Permeability can vary by several orders of magnitude within one kind of soil. In steady seepage through a homogeneous soil the head and the pressure do not depend on it at all, whereas the flow is proportional to it. The discharge should therefore be calculated only from measured values.

=== slope | Stability of slopes | slope stability embankment factor of safety bishop strength reduction nails geogrid anchor excavation wall
> The factor of safety of a vertical soil section is determined by the strength reduction method and by Bishop's method, with groundwater and reinforcement.

![The slip surface of a nailed slope](slope)

## Calculate a slope {#run way slope}
Switch on the add-on {Stateczność zboczy} and choose {Analiza → Rodzaj analizy → Stateczność zbocza}.

1. Draw the section on a vertical plane, a plate for each layer of soil.
2. Give the soils φ, c and γ; for undrained conditions cᵤ is given instead.
3. Draw the water table with {Rysowanie → Woda}, if there is one.
4. Put the loads on the edges.
5. Choose the load of the analysis and click {Oblicz}.

The result is FS – the factor by which the strength may be reduced before stability is lost – the shape of the slide, and the critical circle of Bishop (violet line). If the two methods differ by more than 10 %, a warning is displayed.

![A section of a slope: soils, the water table and nails](slope-section)

## Reinforce the soil {#ties howto slope}
Draw lines with {Rysowanie → Zbrojenie gruntu} and choose a geosynthetic, a nail or an anchor. Give the design strength and the resistance to pulling out. The strengths are not divided by FS.

![The palette of a nail](tie-panel)

## Check to Eurocode 7 {#ec7 howto slope codes}
{Sprawdź warunek PN-EN 1997-1 (Eurokod 7)} repeats the calculation with design values: design approach 3, as chosen by the Polish National Annex. The condition is met when the factor is at least 1.

## Limits of applicability {#limits limit slope}
The analysis covers only a plane section of plates, without bars and solids. Values of φ and c from PN-81/B-03020 are suitable for a preliminary assessment; a design requires tests. The method is described in [Slopes – the method](algo-slope).

## Dimensions of the section {#domain howto slope}
The boundaries of the section must not restrict the slide. For a slope of height $H$ the following distances are recommended.

^ Extent of the soil section
| Direction | Distance |
| --- | --- |
| behind the crest | at least 2.5 H |
| in front of the toe | at least 1.5 H |
| below the toe | at least H, or down to a strong layer |

The slip surface on the map should end inside the section. If it reaches the side or the bottom, the section has to be enlarged. The element size should not exceed about H/10.

## Interpretation of the factor {#meaning concept slope}
The factor of safety refers to the strength and not to the load: FS = 1.3 means that the slope would fail if $\tan\varphi$ and $c$ were divided by 1.3. A value close to 1 indicates a state of limit equilibrium. If the design condition of PN-EN 1997-1 is calculated, the partial factors are already included and the required value is 1.0.

=== results | Results | show result map diagram value reading probe extreme scale legend envelope table
> This page describes the presentation of results, sign conventions, the reading of values and the scale of maps.

![A map of moments in a slab](fem-map)

## Show a result {#show howto results}
In the mode {Wyniki} choose the result ({Wyniki dla} – a case, a combination, an envelope, a shape or a stage) and the quantity ({Wielkość}). The list has only the quantities contained in the result. The largest and smallest value are marked on the view.

Maps are drawn on plates and solids, diagrams on bars. All quantities are listed in [Quantities](quantities).

![The vertical displacement on the undeformed model](slab-uz)

## Signs {#signs concept results}
- Axial force and stress: plus is tension.
- Moments of plates mx, my: the index is the direction in which the moment stretches the fibres – mx goes with bars along x. Plus stretches the face opposite to the axis z, for a floor the bottom.
- Diagrams of moments in bars are drawn on the stretched side.
- Displacement uz: minus is down.

![The sign of a moment and the side of the diagram](svg:signs)

## Read a value at any point {#probe howto results}
Choose {Odczyt wartości} (the tool {Odczyt}). A label follows the cursor and shows the value at that place of the element, diagram or section; a click leaves it. In the palette choose what the labels contain, for example other quantities, the coordinates, or only the nodes of the mesh. {Pomiar odległości} measures between two points.

![Readings left with a click](probe)

## The scale of the colours {#scale howto results colours}
Drag the sliders beside the legend to narrow the range; values outside turn grey, and the mark of the largest value moves to the largest one within the range. In this way the area where the moment exceeds a chosen value becomes visible. White always means zero in the default set of colours.

![The scale narrowed to a chosen range](scale) ![Two sets of colours](colours)

## Deformation and animation {#deform howto results}
{Deformacja} draws the displaced shape; its scale is chosen by the program or typed. {Animacja} moves from zero to the full load; in heat flow it follows the course in time, and in seepage it shows the movement of water along the flow lines. For nonlinear models the animation only scales the final state.

![The slab drawn with its deflection](slab-deformed)

## Averaging at nodes {#averaging concept results mesh}
Stresses and internal forces are calculated separately in each element, so at a common node the neighbouring elements give different values. The map shows their mean. Averaging is carried out only within one plate: at a change of thickness, material or plane the values remain separate, because a jump is physically justified there.

The difference between the values in neighbouring elements is a measure of the error of the solution. Where it is large, the mesh is too coarse or the place is a [singularity](mesh#study).

## Combined quantities {#equivalent ref results plate solid}
The equivalent stress according to the Huber–von Mises hypothesis describes the effort of ductile metals:
$$\sigma_{eq} = \sqrt{\frac{1}{2} ((\sigma_1 - \sigma_2)^2 + (\sigma_2 - \sigma_3)^2 + (\sigma_3 - \sigma_1)^2)}$$ {mises}
where $\sigma_1$, $\sigma_2$, $\sigma_3$ are the principal stresses. It is compared with the yield strength. For concrete and soil it is not suitable; principal stresses or the appropriate strength condition should be used instead. All quantities are listed in [Quantities](quantities).

=== result-views | Sections, surfaces and several windows | section cut plane clip relief surface side by side windows view diagram height
> Sections, surface diagrams and additional windows show the distribution of quantities inside the model and allow results to be compared.

## Cut the model with a plane {#section howto results}
Open {Zakres widoku…}. Choose a plane across X, Y or Z, or a box, and drag it with the handle on the view; a click on its coordinate lets you type it. {Wskaż punkt} puts the plane through a point of the model.

![Moments in the plane of the section](fem-section)

With {Wyniki w przekroju} plates show a diagram in the cut and solids a map on it. {Ukryj odciętą część} switched off keeps the whole model visible.

![Stresses on a cut through solids](solid-section)

## Moments as a surface {#relief howto results plate}
{Widok powierzchni} shows a quantity of plates like a diagram of a bar stretched over the slab: the slab is zero, moments over the supports rise above it, and those in the spans hang below it – always on the stretched side.

![Moments as a surface](fem-relief)

## Height of the diagrams {#height howto results}
The slider {Wykresy} at the bottom changes the height of all the diagrams of bars; a double click sets the automatic one.

![Bending moments in a frame](fem-diagram)

## Several views at once {#windows howto results view3d}
{Widok → Nowe okno widoku} opens another window on the same calculation. Each window has its own mode, quantity, combination and hidden parts, for example moments beside the reinforcement. The section and the rotation can be common. {Widok → Ułóż okna widoku obok siebie} arranges them.

![Two views of the same slab](views)

## Forms of presentation {#forms ref results view3d}
^ Choice of the form of presentation
| Purpose | Form |
| --- | --- |
| location of extreme values in a slab | map |
| course along a line, for bar arrangement | diagram in a section |
| general behaviour of a slab, zones of tension at the top and bottom | moments as a surface |
| stress inside a solid | map on a section |
| comparison of two quantities or combinations | two windows side by side |
| exact value | reading at a point |

All forms use the same values, so a reading on the map, on the surface and in the section gives the same number at the same point.

=== reactions | Reactions | reaction support force foundation load resultant table
> The forces of the supports on the structure: for each support, along lines, under surfaces, and in every node.

![Reactions of walls and columns](fem-reactions)

## Show the reactions {#show howto reaction results}
In {Wielkość} choose one component, for example {Reakcje podpór – siła Rz}, or all of them. Points show arrows, lines a diagram in kN/m, surfaces a map in kN/m², and each support its resultant.

{Reakcje w węzłach} shows instead an arrow with its value at every supported node.

![Reactions as arrows at the nodes](reaction-nodes)

## The table of supports {#table where reaction results}
The palette lists the supports with all six components and their sums; a click shows the support on the model. Use the sums to check the whole load. In an envelope the table also gives the combination, and the other forces that act together with the largest one – the way a foundation needs them.

![The table of support reactions](reaction-table)

## Signs {#signs concept reaction}
The reactions are the forces of the support on the structure in the global axes, so a positive Rz pushes up. The load on the foundation has the opposite sign. Moments of lines and surfaces are taken about their middle.

## Use for foundation design {#foundation howto reaction combo}
For a footing the components acting simultaneously are needed, and not the extreme values of each of them separately. In an envelope one component is chosen, and the table gives the combination in which it is extreme together with the other forces of the same combination. The following sets are usually examined:

^ Sets of forces for the design of a footing
| Set | Significance |
| --- | --- |
| largest $R_z$ with its moments | bearing pressure |
| smallest $R_z$ with its moments | overturning, uplift |
| largest horizontal force with its $R_z$ | sliding |
| largest moment with its $R_z$ | eccentricity |

Characteristic combinations are used for settlement, and the combinations of the set required by PN-EN 1997-1 for the resistance of the ground.
