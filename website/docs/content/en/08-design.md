=== rc-plates | Concrete slabs and walls | reinforcement reinforced concrete slab wall rebar area crack width deflection cover design eurocode 2
> Required reinforcement, crack widths and deflection of slabs and walls by PN-EN 1992-1-1, with the bars you lay yourself.

![Required reinforcement of a slab](rc-area)

## Design a slab or a wall {#design way rc}
Calculate the statics with [combinations](combinations) first. Then:

1. Switch on {Dodatki → Zbrojenie elementów żelbetowych} and go to the mode {Zbrojenie}.
2. Select the plates and click {Wymiaruj zaznaczone}, or design all the concrete ones from the menu {Zbrojenie}.
3. Set the cover, the diameters and the crack width. {Więcej parametrów} shows the rest; slabs and walls have their own sets.
4. Click {Przelicz zbrojenie}. The design is made again only with this button – the program tells you when it is out of date.
5. Look at „Checks” in the palette: for every plate the use of bending, cracks, deflection, shear, punching, buckling of walls, fire and anchorage. A click goes to the worst place.

![The palette of the design with the checks](rc-panel)

## Read the maps {#maps howto rc results}
Choose a layer (bottom or top, direction x or y) and the map: the area in cm²/m, the spacing for the chosen diameter, what decides, the crack width, stresses. Bottom is the face opposite to the local axis z. {Odczyt} shows the bars of all the layers at a point.

![Crack widths on a slab](rc-cracks)

## Lay your own bars {#bars howto rc}
In the part with own reinforcement choose the layer, diameter and spacing, and draw a rectangle or any area, or cover the whole slab. Bars laid one over another add up. Where they are too few the program keeps the calculated ones and shows what is missing; {Sprawdzaj tylko ułożone pręty} counts only yours.

Click the outline of an area to change it, drag its corners, or remove it with the delete key.

![Own bars over columns](rc-own)

## Deflection of the cracked slab {#deflection way rc deflection}
Choose {Zbrojenie → Sprawdź ugięcie}. The program finds the stiffness of every cracked element with creep and shrinkage and the deflection of the whole slab with it. The spans are found by themselves; your own span is drawn with {Przęsło}.

![Deflection of a cracked slab](rc-deflection)

## Fire {#fire howto rc fire}
Choose the required resistance in the parameters. The thickness and the axis distance of the bars are checked by the tables of PN-EN 1992-1-2.

## Settings that change the amount of steel {#settings concept rc}
- averaging of the moments over columns,
- redistribution of moments δ,
- shifting of the tensile force because of shear,
- the minimum reinforcement on the whole slab, and for cracks,
- hooks at the edges.

All are listed in [Design parameters](parameters#rc). The formulas are in [Slabs and walls – the method](algo-rc).

> Not checked: bringing half of the span bars to the end supports (9.3.1.2), and the transverse bars of laps.

=== rc-punching | Punching, shear and studs | punching shear column slab stud stirrup flat slab capital drop panel perimeter
> The program finds the places of punching by itself, checks them, and proposes studs where concrete alone is not enough.

![Punching at the columns of a flat slab](rc-punch)

## Check punching {#check way punching rc}
Punching is calculated together with the reinforcement of the slab; show it with {Zbrojenie → Przebicie}. The places are found in the model: columns, point supports, ends and corners of walls, and concentrated loads. Each gets its use, its perimeters and the reason.

A point support or a point force needs the size of the loaded area from you – click the place and type it. A head over a column is modelled as a thicker region of the slab.

## Studs and stirrups {#studs way punching shear rc}
Where the concrete is not enough the program lays studs by itself, as far as the code and the thickness allow. Change the diameter, the number on a perimeter, the number of perimeters and the spacing, or choose stirrups instead. What you have changed stays as it is, what you remove does not come back; {Zbrojenie → Dobierz zbrojenie na przebicie i ścinanie} proposes everything again.

When even the densest studs are not enough, the message gives the thickness of the slab that would do.

![Control perimeters and the studs laid](rc-studs-zoom)

## Shear away from punching {#shear way shear rc}
{Zbrojenie → Ścinanie poza przebiciem} shows the use of the shear resistance of the slab without stirrups and the stirrups needed. Shear reinforcement is possible in slabs of at least 200 mm.

![Utilisation in shear over the whole slab](rc-shear)

## When punching is exceeded {#fail howto punching trouble}
In this order: add bars at the top over the column (they raise vRd,c), lay studs, make a head or a thicker slab, enlarge the column, use better concrete. The method is in [Punching and shear – the method](algo-rc-punching).

=== rc-bars | Concrete beams and columns | beam column longitudinal bars stirrups shear torsion rebar reinforced concrete
> Longitudinal bars, stirrups, cracks and deflection of concrete bars of the model by PN-EN 1992-1-1.

![Reinforcement of a beam with its stirrups](rc-bars)

## Design beams and columns {#design way rcbar}
In the mode {Zbrojenie} choose beams and columns instead of slabs and walls. Select the bars and click {Wymiaruj zaznaczone}, set the parameters, and click {Przelicz zbrojenie}. Rectangular and circular sections of concrete are designed.

Diagrams along the bars show the needed and adopted reinforcement, the use of the section, stirrups, cracks and deflection. {Odczyt} draws the section with its bars at the chosen place.

## Whole bars and stirrups {#propose howto rcbar}
The program can turn the needed areas into whole bars and zones of stirrups. Take its proposal and change it, or lay your own: the number, the diameter and the part of the beam, which you show with two clicks ({Pręty na odcinku belki}, {Strzemiona na odcinku belki}). Longitudinal bars add up; stirrups replace those laid there before.

Drag the grips at the ends of a part to change its range, or click its dimension and type.

![Bars adopted by the program](rc-bars-own) ![Stirrups](rc-stirrups)

## Columns {#columns howto rcbar}
A column is divided into storeys, with one layout of bars in each. Type the effective length as a part of the height of the storey, and mark the directions in which the building can sway; then second-order moments act at the ends, too.

## Detailing rules you can switch off {#rules howto rcbar}
Three recommendations of the code („should”) are on at first: the distance of the legs across a wide beam, the spacing of stirrups under torsion, and the denser stirrups at the ends of columns. Switched off, they are listed in the report. Strength requirements cannot be switched off.

> Not checked: joints, laps, shear between a rib and its slab, fire. The method is in [Beams and columns – the method](algo-rc-bars).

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
With the fields left empty the lengths come from the buckling of the whole structure, separately for every combination, so a sway frame gets long ones. Type a factor or a length only when you know better. Details: [Buckling lengths](algo-buckling#lengths).

![Buckling lengths found in the structure](steel-lengths)

## Lateral-torsional buckling {#ltb howto steel}
The program finds the places held sideways: supports, joined bars, plates. Set the distance of the bracing by hand if the model does not contain it, or say that the sheeting holds one or both flanges. Choose whether the load acts on the top flange, which is worse.

## Cold-formed sections {#cold way steel}
Channels, angles and Z sections with and without lips are designed by the effective section, with local and distortional buckling. Type the bearing length at the supports to check the web under local forces. Help from the sheeting of purlins is not counted.

> Not checked: connections, holes, forces on the webs of hot-rolled and welded sections, warping torsion, fire, fatigue. The method is in [Steel – the method](algo-steel).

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
{Drewno → Dobierz przekrój} looks for the smallest sufficient section; calculate again afterwards.

> Not checked: connections, pressure across the grain at supports, notches, tapered and curved beams, vibrations of floors. The method is in [Timber – the method](algo-timber).
