=== algo-cfd-wind | Computed wind – the method | cfd lattice boltzmann cumulant les turbulence grid domain peak pressure algorithm
> This chapter describes the simulation of turbulent air flow around a structure and the derivation of an equivalent static load from it.

## Scope {#scope concept cfd wind}
Tables of the code give pressure coefficients for simple shapes. For other shapes PN-EN 1991-1-4, 1.5(1), permits numerical methods that have been proven or properly validated. The simulation replaces only the coefficients: the wind velocity, its profile and turbulence are still taken from the code for the given site.

^ Steps of the calculation for one wind direction
| Step | Operation |
| --- | --- |
| 1 | the model is placed in a virtual wind tunnel and rotated to the wind |
| 2 | turbulent air with the profile of the code flows in |
| 3 | after the flow has developed, the mean and the deviation of the pressure are recorded at all walls |
| 4 | gusts larger than the tunnel are added by calculation |
| 5 | the peak pressure is related to $q_p(h)$ and applied to the model as a load |

## The simulation of air {#flow algo cfd wind}
The flow is calculated by the lattice Boltzmann method. In each cubic cell the distribution functions $f_i$ of 27 velocities $\mathbf{c}_i$ (the D3Q27 lattice) are followed. In one step they collide and move to the neighbouring cells:
$$f_i(\mathbf{x} + \mathbf{c}_i \Delta t, t + \Delta t) = f_i(\mathbf{x}, t) + \Omega_i(f)$$ {lbm}
The density and the velocity of the air are their sums:
$$\rho = \sum_i f_i, \quad \rho \mathbf{u} = \sum_i f_i \mathbf{c}_i$$ {moments}
For velocities low in comparison with the speed of sound this procedure gives solutions of the Navier–Stokes equations. The collision $\Omega_i$ is carried out in the space of cumulants [@geier], which ensures stability at the large Reynolds numbers of wind.

Eddies larger than a cell are resolved in time (large eddy simulation). The effect of smaller ones is represented by an additional viscosity [@smag]:
$$\nu_t = (C_s \Delta)^2 |\mathbf{S}|, \quad C_s = 0.08$$ {smagorinsky}
where $\Delta$ is the size of the cell and $|\mathbf{S}|$ the rate of strain.

## Domain and grid {#domain algo cfd}
The domain extends from 3h in front of the model to 6h behind it, where h is the height. Around the building there are two nested grids, each with cells twice smaller than the previous one, connected so that mass is conserved [@rohde]; a further, twice finer skin of cells lies at the walls. The true distance of the wall from the centre of a cell is taken into account [@bouzidi], so inclined walls are not replaced by steps. At walls the velocity follows the logarithmic law with the roughness of 2 mm, and on the ground the roughness of the terrain category.

![The simulated space in a section](svg:cfd)

## The wind that flows in {#inflow algo cfd wind}
The mean velocity and the intensity of turbulence correspond to the selected terrain [@ec1-4]:
$$v_m(z) = c_r(z) c_0(z) v_b, \quad I_v(z) = \frac{\sigma_v}{v_m(z)}$$ {inflow}
Gusts are composed of waves with random directions and phases whose energies follow the von Kármán spectrum with the length scale $L(z)$ of Annex B, formula (B.1). In this way the incoming air has the intensity and sizes of gusts that correspond to natural wind.

Gusts larger than the domain do not fit into it. Their effect is added afterwards by the quasi-steady theory (partial turbulence simulation [@mooneghi]): a slow change of wind velocity by the fraction $I_L$ changes the pressure by $2 I_L$ of its mean value.

## From the pressure to the load {#peak algo cfd wind loads}
At each point of a surface the mean pressure $\bar{p}$ and the standard deviation $\sigma_p$ are obtained from the record. Large gusts are included in the deviation:
$$\sigma = \sqrt{\sigma_p^2 + (2 I_L \bar{p})^2}$$ {sigma}
The peak value is the mean increased by 3.5 deviations in the direction of its sign:
$$w = \bar{p} \pm 3.5 \sigma$$ {peak}
The factor 3.5 is the one contained in the code, where $q_p = (1 + 7 I_v) q_m = (1 + 2 · 3.5 I_v) q_m$. The result is expressed as a coefficient referred to the peak pressure at the height of the building:
$$c_{pe} = \frac{\bar{c}_p \pm 3.5 \sigma_c}{1 + 7 I_v(h)}, \quad w = q_p(h) (c_{pe} - c_{pi})$$ {cpe}
where $\bar{c}_p$ and $\sigma_c$ are the mean and the deviation referred to the mean velocity pressure. Coefficients obtained in this way are directly comparable with the tables of the code.

Extremes at different places do not occur simultaneously. Their simultaneous application is on the safe side for the total force on the building. In a closed building the internal pressures $c_{pi}$ = +0.2 and −0.3 are considered as separate cases.

## Exposed bars {#bars algo cfd wind bar}
Bars of lattices are thinner than a cell. Instead of their shape, the force with which they retard the air is introduced (the actuator line method [@sorensen]):
$$F = \frac{1}{2} \rho c_f b v^2$$ {drag}
per unit length, with the force coefficient $c_f$ according to PN-EN 1991-1-4, 7.6, 7.7 and 7.9, and without the reduction for slenderness. The sheltering of bars by those standing in front of them results from the flow. The slowing of the air by the bar itself is corrected, so that a single bar receives the load of the code.

## Grid and time {#grid concept cfd}
^ Levels of accuracy
| Accuracy | Cells per height | Cells along the model at the walls, at least | Averaged time [h/U] |
| --- | --- | --- | --- |
| fast | 9 | 26 | 25 |
| normal | 13 | 36 | 40 |
| fine | 18 | 56 | 60 |
| finest | 26 | 84 | 60 |

The quotient h/U is the time in which the wind covers the height of the building. Halving the cells multiplies their number by eight and the number of time steps by two, so the time of calculation grows with the fourth power of accuracy.

## Assessment of results {#accuracy limit cfd wind}
- The mean coefficient on the windward wall should lie between 0.7 and 0.9. A mean pressure coefficient clearly above 1 is physically impossible and indicates an error in the model.
- Results on large surfaces stabilise sooner than local suctions at edges and corners, which depend on the grid. For the design of fixings of cladding the code values are more reliable.
- Shapes with rounded surfaces depend on the Reynolds number, and the place of separation is reproduced less accurately than at sharp edges.
- The model stands on flat terrain without neighbouring buildings, unless they are included in it.

## Basis of every quantity {#basis ref cfd wind codes}
The table distinguishes values taken from the code or the literature from assumptions of the program's author. Values that depend on the calculation (zone, pressure, sizes) are an example; the report of a given calculation contains its own.

@@basis wind

=== algo-cfd-snow | Computed snow – the method | snow drift simulation friction velocity erosion deposition cfd algorithm
> This chapter describes the calculation of the distribution of snow carried by wind on roofs of any shape.

## Scope {#scope concept cfd snow}
The code specifies drifts for eight typical situations. For other shapes the distribution is determined from the [simulated wind](algo-cfd-wind): the field of velocity shows the places from which snow is removed and those in which it settles. The amount of snow on the ground $s_k$ is still that of the code.

## The even arrangement {#even algo cfd snow}
Without wind the load equals $s = \mu_1(\alpha) s_k$, with $C_e = C_t = 1$. From roofs without snow guards the part of snow exceeding $\mu_1(\alpha)$ slides off; if there is a lower roof below, the snow lands on it.

## Transport of snow {#drift algo cfd snow}
The friction velocity at the surface is calculated from the wind velocity $u$ at the distance $z$ from the roof according to the logarithmic law:
$$u_* = \frac{\kappa u(z)}{\ln(z/z_0)}, \quad \kappa = 0.4$$ {ustar}
with the roughness of snow $z_0$ = 0.5 mm. Snow is moved when $u_*$ exceeds the threshold $u_{*t}$ = 0.2 m/s characteristic of fresh snow. The flux of snow blown over a strip of unit width [@pomeroy] equals
$$q = \frac{0.68 \rho}{g} \frac{u_{*t}}{u_*} (u_*^2 - u_{*t}^2)$$ {flux}
in kg/(m·s), where the constant 0.68 is expressed in m/s. The flux is averaged over the velocities of gusts.

The change of the thickness of the cover follows from the balance of snow in a cell of the roof:
$$\frac{\partial s}{\partial t} = s_f - g \nabla \cdot \mathbf{q}$$ {balance}
where $s_f$ is the snowfall. Where the flux increases along the wind, snow is removed; where it decreases – behind an edge or a ridge, at a wall – snow is deposited.

Behind an edge the flow separates from the roof, and the air beneath it moves slowly in the opposite direction. There the flux is calculated from a quarter of the velocity above, and the friction recovers over a distance of three lengths of the separated zone. Half of the snow carried over an edge remains in the shelter behind it; the rest is carried away.

## The shape of a drift {#shape algo cfd snow}
Deposited snow fills the sheltered place starting from its deepest part, i.e. the foot of a wall or the bottom of a valley, and its surface has the slope 1:4, as in [@asce7]. The drift is not higher than the obstacle that causes it. The unit weight of drifted snow is 2 kN/m³.

![Snow from the higher roof fills the sheltered place](svg:snow-shelter)

## The wind during the snowfall {#speed algo cfd snow}
The size of drifts does not increase monotonically with the wind velocity: weak wind does not move the snow, and strong wind removes it from the roof altogether. For each direction mean velocities from 4 to 10 m/s at the height of 10 m, in steps of 0.5 m/s, are examined, and the one that puts the most snow into drifts is selected. If at another velocity the deepest drift is higher by more than 15 %, it becomes a second load case. If no drifts form, the most uneven distribution of snow is taken, e.g. with one side of the ridge blown clear.

## Comparison with the code {#compare concept cfd snow validation}
^ The largest values of $s/s_k$ for wind velocities up to 10 m/s
| Roof | Simulation | Shape coefficient of the code |
| --- | --- | --- |
| at a taller building | 2.4 | 2.75 |
| behind parapets | 2.15 | 2.0 |
| valley | 1.7 | 1.6 |
| vault | 2.2 | 2.0 |
| at an obstruction | 1.75 | 2.0 |
| behind a ridge of 30° | 1.75 | 0.8 |

In five cases the differences do not exceed 13 %. The last row shows a real discrepancy: the code does not provide for a drift behind a ridge, although it allows for an uneven arrangement with a smaller load on one side.

## Limitations {#limits limit cfd snow}
The application of results requires agreement with the client and the relevant authority (PN-EN 1991-1-3, 1.5). Melting, freezing and successive snowfalls with different wind directions are not simulated. A coarse grid underestimates drifts at steps of roofs; the final calculation should be made at least with the normal accuracy.

## Basis of every quantity {#basis ref cfd snow codes}
Values that depend on the calculation are an example; the report of a given calculation contains its own.

@@basis snow
