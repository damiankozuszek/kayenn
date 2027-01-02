=== rc-plates | Concrete slabs and walls | reinforcement reinforced concrete slab wall rebar area crack width deflection cover design eurocode 2
> Required reinforcement, crack widths and deflection of slabs and walls to PN-EN 1992-1-1, together with the verification of the reinforcement adopted by the user.

![Required reinforcement of a slab](rc-area)

## Design a slab or a wall {#design way rc}
Calculate the statics with [combinations](combinations) first. Then:

1. Switch on {Dodatki → Zbrojenie elementów żelbetowych} and go to the mode {Zbrojenie}.
2. Select the plates and click {Wymiaruj zaznaczone}, or design all the concrete ones from the menu {Zbrojenie}.
3. Set the cover, the diameters and the crack width. {Więcej parametrów} shows the rest; slabs and walls have their own sets.
4. Click {Przelicz zbrojenie}. The design is recalculated only with this button; the program indicates when it is out of date.
5. Look at „Checks” in the palette: for every plate the use of bending, cracks, deflection, shear, punching, buckling of walls, fire and anchorage. A click shows the governing place.

![The palette of the design with the checks](rc-panel)

## Read the maps {#maps howto rc results}
Choose a layer (bottom or top, direction x or y) and the map: the area in cm²/m, the spacing for the chosen diameter, what decides, the crack width, stresses. Bottom is the face opposite to the local axis z. {Odczyt} shows the bars of all the layers at a point.

![Crack widths on a slab](rc-cracks)

## User-defined bars {#bars howto rc}
In the part with own reinforcement choose the layer, diameter and spacing, and draw a rectangle or any area, or cover the whole slab. Bars laid one over another add up. Where they are too few the program keeps the calculated ones and shows what is missing; {Sprawdzaj tylko ułożone pręty} counts only yours.

Click the outline of an area to change it, drag its corners, or remove it with the delete key.

![Own bars over columns](rc-own)

## Deflection of the cracked slab {#deflection way rc deflection}
Choose {Zbrojenie → Sprawdź ugięcie}. The program finds the stiffness of every cracked element with creep and shrinkage and the deflection of the whole slab with it. The spans are recognised automatically; further spans are drawn with {Przęsło}.

![Deflection of a cracked slab](rc-deflection)

## Fire {#fire howto rc fire}
Choose the required resistance in the parameters. The thickness and the axis distance of the bars are checked by the tables of PN-EN 1992-1-2.

## Parameters influencing the amount of reinforcement {#settings concept rc}
- averaging of the moments over columns,
- redistribution of moments δ,
- shifting of the tensile force because of shear,
- the minimum reinforcement on the whole slab, and for cracks,
- hooks at the edges.

All are listed in [Design parameters](parameters#rc). The formulas are in [Slabs and walls – the method](algo-rc).

> Not checked: bringing half of the span bars to the end supports (9.3.1.2), and the transverse bars of laps.

## Concrete cover {#cover concept rc}
The nominal cover entered in the parameters follows from PN-EN 1992-1-1, 4.4.1:
$$c_{nom} = c_{min} + \Delta c_{dev}, \quad c_{min} = \max(c_{min,b}, c_{min,dur}, 10 mm)$$ {cover}
where $c_{min,b}$ is the diameter of the bar, $c_{min,dur}$ follows from the exposure class and $\Delta c_{dev}$ is usually 10 mm.

*Example.* An interior slab (XC1, structural class S4) with bars φ12: $c_{min}$ = max(12, 15, 10) = 15 mm and $c_{nom}$ = 25 mm.

## Areas of reinforcement {#areas ref rc}
^ Area of bars [mm²/m]
| Spacing [mm] | φ8 | φ10 | φ12 | φ16 | φ20 | φ25 |
| --- | --- | --- | --- | --- | --- | --- |
| 100 | 503 | 785 | 1131 | 2011 | 3142 | 4909 |
| 125 | 402 | 628 | 905 | 1608 | 2513 | 3927 |
| 150 | 335 | 524 | 754 | 1340 | 2094 | 3272 |
| 200 | 251 | 393 | 565 | 1005 | 1571 | 2454 |
| 250 | 201 | 314 | 452 | 804 | 1257 | 1963 |

The values help to choose the bars from the map of the required area. 100 mm²/m equals 1 cm²/m.

=== rc-punching | Punching, shear and studs | punching shear column slab stud stirrup flat slab capital drop panel perimeter
> Places of punching are identified and verified automatically; where the concrete alone is not sufficient, the program proposes studs or stirrups.

![Punching at the columns of a flat slab](rc-punch)

## Check punching {#check way punching rc}
Punching is calculated together with the reinforcement of the slab; show it with {Zbrojenie → Przebicie}. The places are found in the model: columns, point supports, ends and corners of walls, and concentrated loads. For each one the utilisation, the control perimeters and the governing condition are given.

A point support or a point force requires the size of the loaded area, which is entered after clicking the place. A head over a column is modelled as a thicker region of the slab.

## Studs and stirrups {#studs way punching shear rc}
Where the resistance of the concrete is not sufficient, the program proposes studs, as far as the code and the thickness allow. Change the diameter, the number on a perimeter, the number of perimeters and the spacing, or choose stirrups instead. Changes and deletions made by the user are retained; {Zbrojenie → Dobierz zbrojenie na przebicie i ścinanie} proposes everything again.

When even the densest studs are not enough, the message gives the thickness of the slab that would do.

![Control perimeters and the studs laid](rc-studs-zoom)

## Shear outside the punching zones {#shear way shear rc}
{Zbrojenie → Ścinanie poza przebiciem} shows the use of the shear resistance of the slab without stirrups and the stirrups needed. Shear reinforcement is possible in slabs of at least 200 mm.

![Utilisation in shear over the whole slab](rc-shear)

## When punching is exceeded {#fail howto punching trouble}
In this order: add bars at the top over the column (they raise vRd,c), lay studs, make a head or a thicker slab, enlarge the column, use better concrete. The method is in [Punching and shear – the method](algo-rc-punching).

## Influence of the parameters {#influence concept punching}
The resistance without shear reinforcement is proportional to the following quantities.

^ Effect of a change on the utilisation
| Change | Effect on $v_{Ed}/v_{Rd,c}$ |
| --- | --- |
| tension reinforcement over the column doubled | × 0.79 |
| concrete C40/50 instead of C30/37 | × 0.91 |
| slab with $d$ = 250 instead of 210 mm, column 400 × 400 | × 0.78 |
| column 500 × 500 instead of 400 × 400 mm, $d$ = 210 mm | × 0.91 |

Thickness and top reinforcement are thus considerably more effective than the class of concrete. The values follow from [the check](algo-rc-punching#check), for $\rho_l$ not exceeding 2 %.

=== rc-bars | Concrete beams and columns | beam column longitudinal bars stirrups shear torsion rebar reinforced concrete
> Longitudinal reinforcement, stirrups, cracking and deflection of reinforced concrete beams and columns to PN-EN 1992-1-1.

![Reinforcement of a beam with its stirrups](rc-bars)

## Design beams and columns {#design way rcbar}
In the mode {Zbrojenie} choose beams and columns instead of slabs and walls. Select the bars and click {Wymiaruj zaznaczone}, set the parameters, and click {Przelicz zbrojenie}. Rectangular and circular sections of concrete are designed.

Diagrams along the bars show the needed and adopted reinforcement, the use of the section, stirrups, cracks and deflection. {Odczyt} draws the section with its bars at the chosen place.

## Whole bars and stirrups {#propose howto rcbar}
The program can turn the needed areas into whole bars and zones of stirrups. Take its proposal and change it, or lay other bars: the number, the diameter and the part of the beam, indicated with two clicks ({Pręty na odcinku belki}, {Strzemiona na odcinku belki}). Longitudinal bars add up; stirrups replace those laid there before.

Drag the grips at the ends of a part to change its range, or click its dimension and type.

![Bars adopted by the program](rc-bars-own) ![Stirrups](rc-stirrups)

## Columns {#columns howto rcbar}
A column is divided into storeys, with one layout of bars in each. Type the effective length as a part of the height of the storey, and mark the directions in which the building can sway; then second-order moments act at the ends, too.

## Detailing rules that can be switched off {#rules howto rcbar}
Three recommendations of the code („should”) are on at first: the distance of the legs across a wide beam, the spacing of stirrups under torsion, and the denser stirrups at the ends of columns. Switched off, they are listed in the report. Strength requirements cannot be switched off.

> Not checked: joints, laps, shear between a rib and its slab, fire. The method is in [Beams and columns – the method](algo-rc-bars).

## Areas of bars {#areas ref rcbar}
^ Area of bars [mm²]
| Number | φ10 | φ12 | φ16 | φ20 | φ25 | φ32 |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 157 | 226 | 402 | 628 | 982 | 1608 |
| 3 | 236 | 339 | 603 | 942 | 1473 | 2413 |
| 4 | 314 | 452 | 804 | 1257 | 1963 | 3217 |
| 5 | 393 | 565 | 1005 | 1571 | 2454 | 4021 |
| 6 | 471 | 679 | 1206 | 1885 | 2945 | 4825 |

## Effective length of columns {#l0 concept rcbar buckling}
The effective length is entered as a multiple of the storey height (5.8.3.2).

^ Theoretical values
| Ends of the column | $l_0 / l$ |
| --- | --- |
| both hinged, without sway | 1.0 |
| one fixed, the other hinged, without sway | 0.7 |
| both fixed, without sway | 0.5 |
| both fixed, with sway | 1.0 |
| fixed at the base, free at the top | 2.0 |

Actual joints are never completely rigid; in braced frames values of 0.7–1.0 are generally adopted, and in sway frames values above 1.0. The [buckling analysis](analyses#buckling) of the model helps to determine them: $l_0 = \pi \sqrt{EI / (\alpha_{cr} N)}$.

=== steel | Steel bars | steel design eurocode 3 buckling lateral torsional cold formed purlin section choose
> Resistance, buckling and deflection of steel bars by PN-EN 1993-1-1, and of cold-formed sections by PN-EN 1993-1-3.

![The use of the bars of a steel hall](steel)

## Design steel bars {#design way steel}
Switch on {Dodatki → Wymiarowanie prętów stalowych} and go to the mode {Stal}. Select the bars and click {Wymiaruj zaznaczone}, or design all of them from the menu. The colours show the use; 1 is the limit. Choose a diagram: the section, shear, stability, buckling lengths, the class or the deflection.

{Odczyt} at a point gives the forces, the combination and the clause that decides.

![Results of the design of steel bars](steel-panel)

## Choose a lighter section {#propose howto steel section}
{Stal → Dobierz przekrój} finds the lightest section of the same series that is enough. All the elements with the same section are changed together. The forces change with the stiffness, so calculate again and check.

## Buckling lengths {#lengths concept steel buckling}
With the fields left empty the lengths come from the buckling of the whole structure, separately for every combination, so that sway of the frame is taken into account. A factor or a length should be entered only if justified by a separate analysis. Details: [Buckling lengths](algo-buckling#lengths).

![Buckling lengths found in the structure](steel-lengths)

## Lateral-torsional buckling {#ltb howto steel}
The program finds the places held sideways: supports, joined bars, plates. Set the distance of the bracing by hand if the model does not contain it, or say that the sheeting holds one or both flanges. Choose whether the load acts on the top flange, which is less favourable.

## Cold-formed sections {#cold way steel}
Channels, angles and Z sections with and without lips are designed by the effective section, with local and distortional buckling. Type the bearing length at the supports to check the web under local forces. Help from the sheeting of purlins is not counted.

> Not checked: connections, holes, forces on the webs of hot-rolled and welded sections, warping torsion, fire, fatigue. The method is in [Steel – the method](algo-steel).

## Measures when the limit is exceeded {#measures howto steel trouble}
The appropriate change depends on the verification that governs.

^ Governing verification and effective measures
| Governing | Effective | Of little effect |
| --- | --- | --- |
| section, bending | larger section modulus, higher steel grade | bracing |
| shear | thicker web | wider flanges |
| flexural buckling | bracing, larger radius of gyration | higher steel grade in slender bars |
| lateral-torsional buckling | bracing of the compression flange, wider flanges | thicker web |
| deflection | larger second moment of area, continuity | higher steel grade |
| class 4 section | thicker walls, lower grade | – |

In slender bars the resistance approaches the critical force, which depends on the stiffness and not on the strength of steel; hence the small benefit of higher grades.

## Limits of deflection {#limits-w concept steel deflection}
The limits are not prescribed by the standard; they are agreed with the client (7.2.1). They are entered as a fraction of the span. The result of a cantilever refers to its length from the support.

=== timber | Timber bars | timber wood glulam design eurocode 5 kmod fire service class rafter beam
> Strength, buckling, deflection with creep, and fire of solid timber and glulam by PN-EN 1995-1-1.

![The use of timber beams](timber)

## Design timber bars {#design way timber}
Switch on {Dodatki → Wymiarowanie prętów drewnianych} and go to the mode {Drewno}. Select the bars, choose the service class, and read the use along the bars. Rectangular and round sections of classes C, D and GL are designed.

Every combination is also checked without its short loads, because a smaller kmod may decide.

## Deflection {#deflection howto timber deflection}
Two limits are checked: the instantaneous deflection and the final one with creep. Type them in the parameters as L divided by a number.

![The deflection of a timber roof](timber-defl)

## Fire {#fire howto timber fire}
Choose the resistance from R 15 to R 120 and the number of sides exposed. The section is reduced by charring, and the rest is checked for the smaller load of a fire.

## Choose a section {#propose howto timber section}
{Drewno → Dobierz przekrój} finds the smallest sufficient section; the calculation has to be repeated afterwards.

> Not checked: connections, pressure across the grain at supports, notches, tapered and curved beams, vibrations of floors. The method is in [Timber – the method](algo-timber).

## Service classes and load duration {#classes ref timber}
^ Service classes (PN-EN 1995-1-1, 2.3.1.3)
| Class | Conditions | Examples |
| --- | --- | --- |
| 1 | relative humidity above 65 % only for a few weeks a year | heated interiors |
| 2 | above 85 % only for a few weeks a year | covered, unheated structures |
| 3 | higher humidity | exposed to rain |

^ Load-duration classes assumed by the program
| Load | Class |
| --- | --- |
| permanent | permanent |
| storage, category E | long-term |
| other imposed loads | medium-term |
| snow, wind | set in the parameters; initially medium-term and short-term |
| accidental | instantaneous |

The choice of the service class has a large influence: for class 3 the creep factor $k_{def}$ is 2.0 instead of 0.6, so the final deflection under permanent load is almost twice as large.
