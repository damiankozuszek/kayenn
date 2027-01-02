=== algo-cfd-wind | Computed wind – the method | cfd lattice boltzmann cumulant les turbulence grid domain peak pressure algorithm
> The flow of gusty air round the model, and the way it becomes a static load.

## The simulation of air {#flow algo cfd wind}
The air is divided into cubic cells. In each cell the program follows 27 groups of particles that move to the neighbours and collide; together they behave like air (the lattice Boltzmann method D3Q27 with cumulants, Geier et al. 2015). Large eddies are calculated, smaller than a cell are replaced by additional viscosity (large eddy simulation, Smagorinsky's constant 0.08).

Two finer grids surround the building, and a third lies right at its walls. The true distance of every wall from the centre of a cell is used, so slanted walls are not stairs.

![The simulated space in a section](svg:cfd)

## The wind that flows in {#inflow algo cfd wind}
The mean speed and the turbulence follow PN-EN 1991-1-4 for the chosen terrain: $v_m(z) = c_r(z) v_b$ and $I_v(z)$ by (4.7). The gusts are made from the von Kármán spectrum with the length of Annex B. Gusts larger than the simulated space are added afterwards by the quasi-steady theory (Asghari Mooneghi et al. 2016).

## From the pressure to the load {#peak algo cfd wind loads}
At every place the program finds the mean and the standard deviation of the pressure in time. The load is

$$w = \bar{p} \pm 3.5 \sigma_p$$

in agreement with the code, where $1 + 7 I_v = 1 + 2 \cdot 3.5 I_v$. The sign is that of the larger absolute value. Extremes at different places do not happen at the same moment, so adding them up is on the safe side for the whole building. The internal pressure +0.2 and −0.3 is added for a closed one.

## Exposed bars {#bars algo cfd wind bar}
A bar of a lattice is thinner than a cell, so it slows the air down by a force equal to its drag; the sheltering of bars by others then comes from the flow. Its drag coefficient is taken from PN-EN 1991-1-4, 7.6, 7.7 and 7.9 by the section, without the reduction for slenderness.

## Grid and time {#grid concept cfd}
| Accuracy | Cells per height | Cells along the model at the walls, at least | Averaged time [h/U] |
| --- | --- | --- | --- |
| fast | 9 | 26 | 25 |
| normal | 13 | 36 | 40 |
| fine | 18 | 56 | 60 |
| finest | 26 | 84 | 60 |

h/U is the time in which the wind passes the height of the building.

## Basis of every quantity {#basis ref cfd wind codes}
The table says what comes from the code or a paper and what is an assumption of the author of the program. Values that depend on the calculation (zone, pressure, sizes) are an example; the report of your calculation has its own.

@@basis wind

=== algo-cfd-snow | Computed snow – the method | snow drift simulation friction velocity erosion deposition cfd algorithm
> How the wind carries fallen snow and where it leaves it.

## The even arrangement {#even algo cfd snow}
Without wind the snow lies as in the code: $s = \mu_1(\alpha) s_k$, and without snow guards it slides off steep roofs. Snow sliding from a higher roof lands on the lower one.

## Carrying the snow {#drift algo cfd snow}
The simulated wind gives the friction at the surface of the roof. Where the friction velocity is over 0.2 m/s, it picks the snow up; the amount carried follows Pomeroy and Gray (1990), averaged over the gusts. Where the wind slows down – behind an edge, a ridge, at a wall – it leaves the snow. Of the snow carried over an edge half stays in the shelter behind it.

## The shape of a drift {#shape algo cfd snow}
The snow fills the shelter from its deepest place, the foot of a wall or a valley, with the slope 1:4. A drift is not higher than what makes the shelter. The weight of drifted snow is 2 kN/m³.

![Snow from the higher roof fills the sheltered place](svg:snow-shelter)

## The wind during the snowfall {#speed algo cfd snow}
The program tries mean speeds from 4 to 10 m/s and keeps the one that puts the most snow into drifts. When another speed makes some drift higher by over 15 %, it becomes a second case.

## Comparison with the code {#compare concept cfd snow validation}
The largest s/sk in our trials at up to 10 m/s:

| Roof | Simulation | Shape coefficient of the code |
| --- | --- | --- |
| at a taller building | 2.4 | 2.75 |
| behind parapets | 2.15 | 2.0 |
| valley | 1.7 | 1.6 |
| vault | 2.2 | 2.0 |
| at an obstruction | 1.75 | 2.0 |
| behind a ridge of 30° | 1.75 | 0.8 |

The last row shows a real difference: the code gives no drift behind a ridge.

## Basis of every quantity {#basis ref cfd snow codes}
Values that depend on the calculation are an example; the report of your calculation has its own.

@@basis snow
