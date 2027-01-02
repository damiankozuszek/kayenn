=== analyses | Kinds of analysis | analysis type run calculate solve static buckling modal vibration frequency stop
> This page lists the available kinds of analysis, the criteria for choosing one, and the verification of a completed calculation.

## Choose the analysis and run it {#run howto analysis}
Choose {Analiza → Rodzaj analizy} and click {Oblicz}. Only the chosen analysis is calculated; the results of the others stay until the model changes.

| Analysis | Answers |
| --- | --- |
| {Statyka} | displacements, forces, stresses, reactions – linear or [nonlinear](nonlinear) |
| {Wyboczenie} | how many times the load may grow before the structure buckles |
| {Częstotliwość drgań własnych} | natural frequencies and shapes |
| {Etapy budowy} | the state after every [stage of construction](stages) |
| {Przepływ ciepła} | [temperatures](heat-water), steady or in time |
| {Filtracja wody w gruncie} | [water in the ground](heat-water#seep) |
| {Stateczność zbocza} | the [factor of safety of a slope](slope) |

## Buckling {#buckling way buckling}
Choose {Wyboczenie} to get the multiplier αcr and the shape of buckling for every case and combination. αcr = 3.5 means that the load could grow 3.5 times before the elastic structure loses stability. The combination is safe from sway effects when αcr is large; PN-EN 1993-1-1 draws the line at 10 for elastic analysis.

![The buckling of a plate girder](buckling)

Imperfections and yielding are not included, so αcr is an upper limit, not the capacity. The same calculation gives the buckling lengths for the [design of steel](steel) and timber.

![The first four buckling modes](buckling-shapes)

## Natural vibrations {#modal way modal}
Choose {Częstotliwość drgań własnych} and the number of shapes. The mass of the elements is always counted; add the mass of other loads by typing a factor at each load case, for example 0.3 for the imposed load.

![The first shape of vibration of a footbridge](modal)

The size of a shape is not related to actual displacements; only the shape and the frequency are meaningful.

![The first four modes of vibration](modal-shapes)

## Messages that stop the calculation {#errors howto analysis trouble}
- **A mechanism** – a part can move freely; see [Supports](supports#mechanism).
- **No self weight** – the program asks whether to go on, because no case holds the weight of the structure.
- **No equilibrium** – in a nonlinear calculation the load is beyond the capacity. The result shows the multiplier reached.

{Analiza → Przerwij obliczenia} stops a running calculation.

## Duration of the calculation {#time concept analysis mesh}
Linear statics is quick, because the matrix is factorised once for all the cases. Solids are the most expensive. Nonlinear calculations solve every combination separately, step by step, so first find the right model and the important combinations with the linear one.

## Criteria for the choice of an analysis {#choice concept analysis nonlinear}
^ When linear statics is not sufficient
| Situation | Analysis |
| --- | --- |
| slender frame, $\alpha_{cr} < 10$ | buckling; then large displacements with imperfections |
| cables, bracing of slender bars | bars without compression |
| footing that may lift, parts only touching | contact |
| capacity after yielding | yielding material, collapse load |
| reinforced concrete detail with cracks | cracking |
| support or cable added during construction | stages of construction |
| floor or footbridge excited by people | natural vibrations |
| restrained structure exposed to sun, frost or fire | heat flow and temperature load |

It is advisable to begin with linear statics in every case. It reveals errors of the model quickly, and its result is a reference for the nonlinear calculation.

## Verification of a completed calculation {#verify howto analysis results}
1. **Equilibrium** – the sum of reactions equals the sum of loads in every case.
2. **Deformation** – its shape and magnitude agree with expectations; no part is detached.
3. **Order of magnitude** – the main forces are compared with a simple scheme, for example $q L^2 / 8$.
4. **Symmetry** – a symmetrical model with a symmetrical load gives symmetrical results.
5. **Mesh** – halving the elements does not change the results essential to the design (see [Mesh](mesh#study)).
6. **Messages** – all the warnings of the program have been considered.

The program verifies equilibrium of the solution itself; it cannot assess whether the model corresponds to the structure.

=== nonlinear | Nonlinear calculations | nonlinear plastic yielding cable contact friction crack cracking slip bond large displacements collapse ultimate capacity
> Nonlinear behaviour – of cables, yielding and cracking materials, contact, slip and large displacements – is activated individually for the selected elements.

All nonlinear options are initially switched off. An option applies to the chosen element (or to the whole model); every combination is then solved separately, because results of a nonlinear model must not be superposed.

## Cables and bars without tension or compression {#cables way large bar}
Choose {cięgno} or {ściskany} as the work of the bar. The program finds which bars switch off under each combination. The view {Pręty – stan (cięgna, nośność)} shows the slack and broken bars.

![Forces in a cable net](cables)

## Strength of a bar {#strength way plastic bar}
Type the strengths Nt, Nc, My, Mz in the palette, or the yield strength for the axial force. When a strength is reached the bar either breaks and passes its force to the rest, or yields and keeps it. This suits the check of a progressive collapse.

## Yielding of the material {#plastic way plastic bar plate solid}
Switch on {Materiał uplastycznia się} for bars, plates or solids. Enter fy and, optionally, the hardening modulus H. Soils yield by their φ, c and ψ. Bars then follow the whole section with its fibres, plates their layers, solids every point.

![Yielding of a steel bracket](plastic)

![Yielding in the palette of a solid](plastic-panel)

## Collapse load {#limit way limit}
Choose {Analiza → Nośność graniczna}:

- {Zwiększaj obciążenie do zniszczenia} – the load grows beyond the full one; the result is the multiplier λ,
- {Zmniejszaj wytrzymałość do zniszczenia} – the strength is divided by a growing number; the result is the factor of safety, as used for soils.

The quantity {Mechanizm zniszczenia} shows the shape of the collapse.

![The collapse mechanism of a bracket](mechanism)

## Cracking of concrete {#crack way crack rc}
Switch on {Materiał pęka przy rozciąganiu} for a solid, or for a plate working in its plane (a deep beam). Model the reinforcement as bars. The program follows the cracks one after another and shows their course and width.

![Cracks of a deep beam](cracks)

This analysis serves to assess the behaviour of a detail; it is time-consuming. The crack width wk of the code is found in the [design of slabs and walls](rc-plates).

![Crack widths in the same deep beam](crack-width)

## Contact instead of gluing {#contact way contact support}
Select a solid or its face and switch on {Kontakt zamiast sklejenia}. Give the coefficient of friction and a gap if there is one. The parts then press on each other, slide and lift. Use it for a footing on soil, a block on a block, a slab lifting from its support.

![Pressure under a footing that lifts](contact)

![The gap under an eccentrically loaded footing](contact-gap)

## Slip of a bar in a solid {#bond way bond}
Select the bars and switch on {Poślizg względem bryły}. Use it for reinforcement being pulled out, piles, nails and anchors. The strength of the joint comes from the two materials that meet (ribbed steel in concrete, any bar in soil), and for any other pair it is entered by the user: the shear strength and the part that grows with the pressure.

![Shear along a pile](bond)

![A pile in a block of soil](bond-model)

## Large displacements {#large way large}
Switch on {Analiza → Duże przemieszczenia} when the change of the shape changes the forces: slender frames, cables, membranes, shallow arches. The equilibrium is then found on the deformed shape. A perfectly straight column does not buckle by itself, so add a small imperfection or side load.

![Forces in a shallow dome](dome)

## Possible combinations of options {#together limit plastic contact bond crack large}
Yielding, contact and slip work together and in the stages of construction. Large displacements do not work with contact, slip or cracking; the program reports this before the calculation.

## Recommended procedure {#order howto nonlinear analysis}
1. Calculate the model as linear and verify its equilibrium, supports and loads.
2. Switch on one kind of nonlinearity at a time and compare the change of the results.
3. Limit the calculation to the combinations that matter; each is solved separately.
4. Check the final load multiplier. If it is smaller than 1, the full load was not reached and the results correspond to the multiplier given.
5. Repeat the decisive calculation with a finer mesh.

The results of a nonlinear calculation must not be added or multiplied by factors. A combination has to be calculated as a whole, with its partial factors already applied to the loads.

^ Interpretation of the end of a calculation
| Result | Meaning |
| --- | --- |
| $\lambda = 1$ | the full load is in equilibrium |
| $\lambda < 1$, displacements growing rapidly | the capacity of the structure has been exhausted |
| $\lambda < 1$ without a rapid growth | numerical difficulties; the value is a lower estimate |
| $\lambda > 1$ with {Nośność graniczna} | reserve of the load up to collapse |
