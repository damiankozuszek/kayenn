=== algo-buckling | Buckling and vibrations – the method | eigenvalue geometric stiffness critical load factor alpha cr natural frequency mass matrix lanczos algorithm
> This chapter presents two eigenvalue problems solved with the stiffness matrix of the structure: linear buckling and free vibrations. It also describes how buckling lengths of bars are derived from the buckling modes.

## Linear buckling {#buckling algo buckling}
The internal forces of a load case or a combination change the stiffness of the structure. In the linear theory of stability this effect is proportional to the load and is described by the geometric stiffness matrix $\mathbf{K}_G$. For a bar with the axial force $N$ it follows from the work of this force on the deflection $w$:
$$\delta W_G = \int_0^L N \frac{dw}{dx} \frac{d \delta w}{dx} dx$$ {kg}
and for plates from the membrane forces $n_x$, $n_y$, $n_{xy}$ in the same way. The structure loses its stability at the multiplier $\alpha$ of the load for which a deflection $\mathbf{v} \ne \mathbf{0}$ exists without an increase of load:
$$(\mathbf{K} + \alpha \mathbf{K}_G) \mathbf{v} = \mathbf{0}$$ {buck}
The smallest positive value is the critical factor $\alpha_{cr}$. The smallest eigenvalues are found by the block Lanczos method [@grimes] in the inner product of the matrix $\mathbf{K}$, with full orthogonalisation of vectors. Bars, plates and solids take part simultaneously; local buckling of plates and overall buckling of the structure therefore appear in one list of modes.

The forces come from linear statics. In a model with cables the state of the combination is used, with slack cables left out.

^ Interpretation of the critical factor (PN-EN 1993-1-1, 5.2.1)
| Value | Meaning |
| --- | --- |
| $\alpha_{cr} < 1$ | the structure loses stability before the full load is reached |
| $1 \le \alpha_{cr} < 10$ | second-order effects have to be taken into account |
| $\alpha_{cr} \ge 10$ | second-order effects may be neglected in elastic analysis |

*Check.* For a simply supported plate compressed uniformly in one direction the critical stress is
$$\sigma_{cr} = k_\sigma \frac{\pi^2 E}{12 (1 - \nu^2)} \left(\frac{t}{b}\right)^2, \quad k_\sigma = 4$$ {plate}
For steel and $t/b$ = 1/100 this gives 75.9 MPa. The program reproduces the coefficient with an error below 1 %, and Euler's force of a column exactly.

> The critical factor is an upper estimate of capacity. Imperfections and yielding reduce the actual resistance, which is determined by the code procedures of [steel](algo-steel#buckling) and [timber](algo-timber#stability).

## Free vibrations {#modal algo modal}
Undamped free vibrations of the structure satisfy
$$(\mathbf{K} - \omega^2 \mathbf{M}) \mathbf{v} = \mathbf{0}, \quad f = \frac{\omega}{2\pi}$$ {modal}
The mass matrix is consistent, i.e. calculated with the same shape functions as the stiffness:
$$\mathbf{M}_e = \int_{V_e} \rho \mathbf{N}^T \mathbf{N} dV$$ {mass}
It includes the elements and the selected loads acting downwards, divided by $g$ = 9.81 m/s² and multiplied by the factors given by the user. Damping is not included, and the stiffness is that of the unloaded structure; the influence of axial forces on the frequency is therefore omitted.

*Check.* For a simply supported beam with a uniform mass
$$f_1 = \frac{\pi}{2} \sqrt{\frac{E I}{m L^4}} \approx \frac{17.8}{\sqrt{\delta}}$$ {f1}
where $\delta$ is the deflection in millimetres under the weight of that mass. A deflection of 10 mm corresponds to 5.6 Hz. The formula provides a quick verification of masses and supports in the model.

The mode shape has no scale. Its picture is normalised, and values of forces are not assigned to it.

## Buckling lengths of bars {#lengths algo buckling steel timber}
In the design of steel and timber bars the critical axial force is derived from the behaviour of the whole structure (PN-EN 1993-1-1, 5.2.2(8)) and not from assumed conditions at the ends of the bar. For each ultimate combination:

1. the forces of the combination are determined; cables out of work are left without stiffness,
2. the consecutive modes of (@buck) are calculated, up to the factor 25; above it the bar is compressed by less than 4 % of its critical force, and buckling may be neglected (6.3.1.2(4)),
3. to each bar the first mode is attributed in which the work of its own axial force constitutes at least 10 % of the work of its bending,
4. the critical force and the buckling length are calculated:
$$N_{cr} = \alpha_{cr} N, \quad L_{cr} = \pi \sqrt{\frac{EI}{\alpha_{cr} N}}$$ {lcr}

Step 3 separates the bars that buckle from those that are merely bent by their neighbours. The limit of 10 % is an assumption of the program's author.

![The buckling length depends on the fixing and the sway of the ends](svg:lcr)

If the ends of the bar move laterally in the given mode, the length has no upper limit and may exceed the length of the bar many times. In other modes it is limited to the distance between the places that hold the bar. A factor typed by the user replaces the whole procedure and multiplies that distance.

Since the lengths of sway modes contain the influence of the displacements of joints, the forces themselves are of the first order, in accordance with clause 5.2.2(8).

=== algo-fields | Heat and water – the method | heat equation conduction convection radiation fourier darcy permeability free surface phreatic line transient algorithm
> This chapter describes the calculation of temperature fields and of the seepage of water through soil, and the transfer of their results to the analysis of the structure.

## Common equation {#scope concept heat water}
Conduction of heat and seepage of water are governed by the same equation:
$$C \frac{\partial \varphi}{\partial t} = \nabla \cdot (k \nabla \varphi) + Q$$ {field}
^ Meaning of the quantities
| Symbol | Heat | Water in the ground |
| --- | --- | --- |
| $\varphi$ | temperature T [°C] | hydraulic head h [m] |
| $k$ | thermal conductivity λ [W/(m·K)] | permeability [m/s] |
| $C$ | heat capacity ρc [J/(m³·K)] | 0 (steady flow) |
| $Q$ | heat source [W/m³] | inflow [1/s] |
| flux | $q = -\lambda \nabla T$ (Fourier) | $v = -k \nabla h$ (Darcy) |

The equation is solved on the same mesh as the structure, with one unknown per node; the shape functions are those of the elements of the structure.

## Heat {#heat algo heat temperature}
The equation has the form
$$\rho c \frac{\partial T}{\partial t} = \nabla \cdot (\lambda \nabla T) + Q$$ {heat}
^ Conditions on surfaces
| Condition | Relation |
| --- | --- |
| prescribed temperature | $T = T_0(t)$ |
| exchange with the surroundings | $q = h (T_a - T)$ |
| radiation, with an emissivity given | $q = \varepsilon \sigma (T_a^4 - T^4)$, temperatures in kelvins |
| prescribed flux | $q = q_0(t)$ |
| no condition | $q = 0$, insulation |

The coefficient $h$ is the inverse of the surface resistance; in building physics $h$ = 25 W/(m²K) outside and about 7.7 W/(m²K) at the inner surface of a wall. The values of $\lambda$ and $c$ are taken from [@iso10456] or given by the user and do not depend on temperature.

Plates have two unknowns per node: the mean temperature and half of the difference between the faces. Both the heating of a slab and the gradient that bends it are thus obtained without dividing the thickness into elements.

**Flow in time** is integrated by the two-stage diagonally implicit Runge–Kutta method of the second order, SDIRK2 [@alexander]:
$$(\mathbf{C} + \gamma \Delta t \mathbf{K}) \mathbf{k}_i = \mathbf{Q} - \mathbf{K} \mathbf{T}_i, \quad \gamma = 1 - \frac{1}{\sqrt{2}}$$ {sdirk}
where $\mathbf{k}_i$ is the rate of change in the stage $i$. Both stages have the same matrix, factorised once. The method is stable for every time step and damps the oscillations that appear after a sudden change of temperature.

![The temperature in a wall with a balcony slab](heat)

*Example.* A concrete wall 0.20 m thick ($\lambda$ = 2.3) with 0.15 m of insulation ($\lambda$ = 0.035) has the resistance $0.13 + 0.20/2.3 + 0.15/0.035 + 0.04 = 4.54$ m²K/W. At +20 °C inside and −20 °C outside the flux is $40/4.54 = 8.8$ W/m², and the inner surface has the temperature $20 - 8.8 · 0.13 = 18.9$ °C. In one-dimensional flow the program reproduces this result exactly.

## Water in the ground {#seep algo water}
Steady seepage is described by Darcy's law together with the continuity of flow:
$$\nabla \cdot (k \nabla h) = 0, \quad h = z + \frac{p}{\gamma_w}$$ {seep}
where $p$ is the pore water pressure and $\gamma_w$ = 10 kN/m³. The permeability may be different in the vertical direction.

The position of the free surface is unknown. It is determined on a fixed mesh [@bathekh]: where the calculated pressure is negative, the soil lies above the water, and its permeability is reduced to a thousandth. The distribution of permeability is updated until it agrees with the pressures. On the surfaces through which water can leave, the condition $h = z$ applies where water flows out, and elsewhere the surface is closed; this division is also found iteratively.

![The water head and the free surface in a dam](seep)

*Check.* The discharge through a rectangular dam with vertical faces is $q = k (h_1^2 - h_2^2) / (2 L)$ according to Dupuit; the program agrees with it within 2.5 %.

The analysis concerns steady flow. Changes in time and the capillary zone are not included.

## Action on the structure {#action algo loads heat water}
The change of temperature $\Delta T$ causes the free strains $\alpha \Delta T$. Stresses arise from the restraint of these strains:
$$\mathbf{\sigma} = \mathbf{D} (\mathbf{\varepsilon} - \alpha \Delta T \mathbf{m})$$ {thermal}
where $\mathbf{m}$ contains ones for normal strains and zeros for shear strains. In a statically determinate structure forces are zero, and only displacements occur. In a fully restrained element $\sigma = -E \alpha \Delta T$; for concrete ($E$ = 33 GPa, $\alpha = 10^{-5}$) a cooling by 10 K gives the tension of 3.3 MPa, more than the mean tensile strength of C30/37.

The pressure of seeping water acts in the soil as a volume load. The stresses shown are then effective, $\sigma' = \sigma + p$ with tension positive.

=== algo-slope | Slopes – the method | strength reduction finite element bishop simplified circular slip factor of safety water pore pressure algorithm
> This chapter describes the determination of the factor of safety of a slope by two independent methods: strength reduction in a finite element model and the simplified method of Bishop.

## Scope and notation {#scope ref slope}
The analysis concerns a vertical section of unit width in plane strain.

^ Notation
| Symbol | Meaning |
| --- | --- |
| $c$, $\varphi$, $\psi$ | cohesion, angle of friction and angle of dilation |
| $c_u$ | undrained shear strength |
| $F$ | factor of safety |
| $W$, $b$, $\alpha$ | weight of a slice, its width and the inclination of its base |
| $u$ | pore water pressure |

The factor of safety is the number by which the strength of the soil would have to be divided to bring the slope to the verge of failure. Both methods use the same definition, so their results can be compared directly.

## Strength reduction {#srm algo slope}
The section is divided into six-node triangles with three integration points; the soil is elastic and perfectly plastic with the [Mohr–Coulomb condition](algo-nonlinear#mohr). The weight of the soil and the loads are applied in full, and the strength is reduced:
$$c_F = \frac{c}{F}, \quad \varphi_F = \arctan \frac{\tan\varphi}{F}$$ {srm}
Equilibrium is sought for increasing $F$. The largest value for which it exists is the factor of safety [@griffiths]. The interval between the last equilibrium and the first failure is bisected down to 0.5 %.

The shape and position of the slip surface are not assumed in advance. They appear in the results as a band of large shear strains.

The distinction between slow convergence and an actual failure is based on displacements: failure is recognised when they become many times larger than those of the elastic body and continue to grow. Elastic moduli influence the displacements but not the factor of safety. By default $\psi = 0$, which is on the safe side.

## Bishop's method {#bishop algo slope}
Independently, the most unfavourable circular slip surface is sought by the simplified method of Bishop [@bishop]. The sliding mass is divided into vertical slices. From the equilibrium of moments about the centre of the circle and of vertical forces on each slice
$$F = \frac{\sum [c b + (W - u b) \tan\varphi] / m_\alpha}{\sum W \sin\alpha}, \quad m_\alpha = \cos\alpha + \frac{\sin\alpha \tan\varphi}{F}$$ {bishop}
The factor $F$ stands on both sides of (@bishop); it is found by successive substitution.

Circles are defined by two points on the surface of the ground and the rise of the arc. First a regular grid of such circles is examined (80 × 80 pairs of points, 24 rises), after which the best ones are improved by a pattern search. Thin slides shorter than 2.5 % of the width of the section are left out.

![The slip circle divided into slices](svg:bishop)

If the results of the methods differ by more than 10 %, a message is shown. Usual reasons are a slip surface different from a circle, e.g. along a weak layer, or a shallow slide at the surface that the mesh is too coarse to follow.

## Water {#water algo slope water}
Below the water table the soil has its saturated unit weight, and the pore pressure is hydrostatic:
$$u = \gamma_w h_w, \quad \sigma' = \sigma - u$$ {pore}
where $h_w$ is the vertical depth below the table and stresses are positive in compression. Water standing above the ground loads its surface. In undrained layers total stresses and $c_u$ with $\varphi = 0$ are used. Pressures from the [analysis of seepage](algo-fields#seep) are not transferred here.

## Nails, geosynthetics and anchors {#ties algo slope}
The reinforcement of soil carries tension only. Its largest force at a given place is the smallest of: the tensile resistance $R_d$, the pull-out resistance from the side of the slope, and the pull-out resistance from the deeper end. An element with a head, and every anchor, is held at the surface, so the first of the pull-out conditions does not apply to it. For a geosynthetic the pull-out resistance per unit length is
$$T = 2 k (\sigma'_v \tan\varphi + c)$$ {pullout}
with $k$ = 0.67 unless another value is given (an assumption of the program's author). Resistances are design values given by the user and are not divided by $F$.

In Bishop's method the force acts at the place where the circle crosses the reinforcement; in the finite element model the reinforcement is a bar embedded in the elements.

## Eurocode 7 {#ec7 algo slope}
Overall stability is verified by design approach 3, as required by the National Annex, with the sets A2 + M2 + R3 [@ec7].

^ Partial factors
| Quantity | Factor |
| --- | --- |
| $\tan\varphi$ and $c$ | 1.25 |
| $c_u$ | 1.4 |
| permanent actions | 1.0 |
| unfavourable variable actions | 1.3 |
| resistance | 1.0 |

The most unfavourable combination is selected by Bishop's method and then examined by both. The condition is $F_d \ge 1$ for the smaller result.

## Accuracy {#accuracy limit slope validation}
^ Comparison with known solutions
| Problem | Difference |
| --- | --- |
| bearing capacity of a strip according to Prandtl | up to 1.5 % |
| slopes published by Griffiths and Lane | 1–5 % |
| dry sand, $F = \tan\varphi / \tan\beta$ | as above |

*Example.* A long slope of dry sand with φ = 35° and the inclination 1:2 has $F = 0.700/0.500 = 1.40$; with the partial factor 1.25 this gives $F_d = 1.12$, so the slope is sufficiently stable.
