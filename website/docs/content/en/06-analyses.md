=== analyses | Kinds of analysis | analysis type run calculate solve static buckling modal vibration frequency stop
> What can be calculated for a model, how to start it, and what to check when it stops.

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

The size of a shape says nothing about real displacements; only the shape and the frequency do.

![The first four modes of vibration](modal-shapes)

## Messages that stop the calculation {#errors howto analysis trouble}
- **A mechanism** – a part can move freely; see [Supports](supports#mechanism).
- **No self weight** – the program asks whether to go on, because no case holds the weight of the structure.
- **No equilibrium** – in a nonlinear calculation the load is beyond the capacity. The result shows the multiplier reached.

{Analiza → Przerwij obliczenia} stops a running calculation.

## How long it takes {#time concept analysis mesh}
Linear statics is quick, because the matrix is factorised once for all the cases. Solids are the most expensive. Nonlinear calculations solve every combination separately, step by step, so first find the right model and the important combinations with the linear one.

=== nonlinear | Nonlinear calculations | nonlinear plastic yielding cable contact friction crack cracking slip bond large displacements collapse ultimate capacity
> Cables, yielding, cracks, contact, slip and large displacements; each is switched on only where it is needed.

Everything here is off at first. What is switched on belongs to the element (or to the model), and then every combination is solved on its own, because results of a nonlinear model cannot be added up.

## Cables and bars without tension or compression {#cables way large bar}
Choose {cięgno} or {ściskany} as the work of the bar. The program finds which bars switch off under each combination. In the view {Pręty – stan (cięgna, nośność)} you see the slack and broken ones.

![Forces in a cable net](cables)

## Strength of a bar {#strength way plastic bar}
Type the strengths Nt, Nc, My, Mz in the palette, or the yield strength for the axial force. When a strength is reached the bar either breaks and passes its force to the rest, or yields and keeps it. This suits the check of a progressive collapse.

## Yielding of the material {#plastic way plastic bar plate solid}
Switch on {Materiał uplastycznia się} for bars, plates or solids. Give fy and, if you like, the hardening modulus H. Soils yield by their φ, c and ψ. Bars then follow the whole section with its fibres, plates their layers, solids every point.

![Yielding of a steel bracket](plastic)

![Yielding in the palette of a solid](plastic-panel)

## The load at the collapse {#limit way limit}
Choose {Analiza → Nośność graniczna}:

- {Zwiększaj obciążenie do zniszczenia} – the load grows beyond the full one; the result is the multiplier λ,
- {Zmniejszaj wytrzymałość do zniszczenia} – the strength is divided by a growing number; the result is the factor of safety, as used for soils.

The quantity {Mechanizm zniszczenia} shows the shape of the collapse.

![The collapse mechanism of a bracket](mechanism)

## Cracking of concrete {#crack way crack rc}
Switch on {Materiał pęka przy rozciąganiu} for a solid, or for a plate working in its plane (a deep beam). Model the reinforcement as bars. The program follows the cracks one after another and shows their course and width.

![Cracks of a deep beam](cracks)

It is a way to look at the behaviour of a detail, and it takes long. The crack width wk of the code is found in the [design of slabs and walls](rc-plates).

![Crack widths in the same deep beam](crack-width)

## Contact instead of gluing {#contact way contact support}
Select a solid or its face and switch on {Kontakt zamiast sklejenia}. Give the coefficient of friction and a gap if there is one. The parts then press on each other, slide and lift. Use it for a footing on soil, a block on a block, a slab lifting from its support.

![Pressure under a footing that lifts](contact)

![The gap under an eccentrically loaded footing](contact-gap)

## Slip of a bar in a solid {#bond way bond}
Select the bars and switch on {Poślizg względem bryły}. Use it for reinforcement being pulled out, piles, nails and anchors. The strength of the joint comes from the two materials that meet (ribbed steel in concrete, any bar in soil), or you type your own for any other pair: the shear strength and the part that grows with the pressure.

![Shear along a pile](bond)

![A pile in a block of soil](bond-model)

## Large displacements {#large way large}
Switch on {Analiza → Duże przemieszczenia} when the change of the shape changes the forces: slender frames, cables, membranes, shallow arches. The equilibrium is then found on the deformed shape. A perfectly straight column does not buckle by itself, so add a small imperfection or side load.

![Forces in a shallow dome](dome)

## What can be joined with what {#together limit plastic contact bond crack large}
Yielding, contact and slip work together and in the stages of construction. Large displacements do not work with contact, slip or cracking; the program says so before it starts.
