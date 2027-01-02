=== algo-nonlinear | Nonlinear calculations – the method | newton iteration load step yielding von mises mohr coulomb return mapping fibres layers limit load algorithm
> This chapter describes the determination of equilibrium in models whose stiffness depends on the load: with yielding materials, cables and bars of limited strength.

## Scope {#scope concept plastic limit analysis}
^ Sources of nonlinearity and the methods used
| Source | Method | Chapter |
| --- | --- | --- |
| cables, bars in compression only, strengths of bars | event to event, exact between events | [below](#events) |
| yielding of metals | return to the von Mises surface | [below](#mises) |
| yielding of soils | return to the Mohr–Coulomb surface | [below](#mohr) |
| cracking of concrete | sequence of cracks with secant stiffness | [Cracking](algo-cracking) |
| contact, slip | elastic layer with limited stress | [Contact and slip](algo-contact-bond) |
| change of geometry | corotational description | [Large displacements](algo-large) |

Superposition does not apply to such models. Each combination is calculated separately, from the unloaded state to its full load.

## Equilibrium step by step {#newton algo plastic limit}
The load is increased in proportion to one factor, $\mathbf{F} = \lambda \mathbf{F}_0$, from $\lambda = 0$ to $\lambda = 1$. At each level the displacements are sought for which the residual vanishes:
$$\mathbf{R}(\mathbf{u}) = \lambda \mathbf{F}_0 - \mathbf{F}_{int}(\mathbf{u}) = \mathbf{0}, \quad \mathbf{F}_{int} = \sum_e \int_{V_e} \mathbf{B}^T \mathbf{\sigma} dV$$ {residual}
Newton's method is applied:

1. the strains and stresses at all integration points are determined for the current displacements $\mathbf{u}^i$, with the history of plastic strains from the last accepted level,
2. the residual (@residual) is calculated; if its norm is small enough against the load, the level is accepted,
3. the correction is found from $\mathbf{K}_T \Delta \mathbf{u} = \mathbf{R}$, where $\mathbf{K}_T = \partial \mathbf{F}_{int} / \partial \mathbf{u}$ is the tangent stiffness consistent with the integration of stresses,
4. $\mathbf{u}^{i+1} = \mathbf{u}^i + \Delta \mathbf{u}$ and the procedure returns to step 1.

![One load step of Newton's method](svg:newton)

Near the solution the error decreases quadratically. If the iteration does not converge, the increment of load is halved and the level is repeated from the last accepted state.

The system in step 3 is solved by the iterative method GMRES. The preconditioner is a symmetric matrix factorised earlier, which is factorised anew only when the number of iterations grows. In this way one factorisation serves many corrections, and nonsymmetric tangents – of friction and of soils with $\psi \ne \varphi$ – are admissible.

## Cables and strengths of bars {#events algo large plastic bar}
If only bars have limits (cables, bars in compression only, strengths Nt, Nc, My, Mz), the response between two events is linear. The factor at which the next event takes place is found directly:
$$\lambda_{k+1} = \lambda_k + \min_e \frac{N_{lim,e} - N_e(\lambda_k)}{dN_e / d\lambda}$$ {event}
^ Events and their consequences
| Event | Consequence |
| --- | --- |
| a cable loses its tension | no stiffness until its elongation returns to zero |
| a bar reaches its strength, failure by breaking | the bar is removed and its forces pass to the rest of the structure |
| a bar reaches Nt or Nc, yielding | the axial force remains constant; unloading is elastic |
| a bending moment reaches My or Mz | a plastic hinge at the end of the element; it does not unload |

After a breakage further bars may fail at the same load; such a sequence represents progressive collapse. If the structure becomes a mechanism, the factor $\lambda$ reached is its load capacity as a multiple of the applied load.

## Yielding of steel and other metals {#mises algo plastic}
The von Mises condition with linear isotropic hardening is
$$\sigma_{eq} = \sqrt{\frac{3}{2} \mathbf{s} : \mathbf{s}} \le f_y + H \bar{\varepsilon}_p$$ {vm}
where $\mathbf{s}$ is the stress deviator, $H$ the hardening modulus and $\bar{\varepsilon}_p$ the equivalent plastic strain. The stress is integrated by the implicit method of return mapping [@souza]. First a trial stress is calculated as if the increment were elastic. If it violates (@vm), it is returned to the surface along the normal:
$$\Delta \gamma = \frac{\sigma_{eq}^{tr} - f_y - H \bar{\varepsilon}_p}{3G + H}, \quad \mathbf{s} = \left(1 - \frac{3 G \Delta \gamma}{\sigma_{eq}^{tr}}\right) \mathbf{s}^{tr}$$ {return}
The pressure does not change, because metals yield without a change of volume.

^ Integration of stresses in elements
| Element | What is followed |
| --- | --- |
| bar | 5 sections along each element (Gauss–Lobatto), divided into fibres; N acts with both moments, shear and torsion stay elastic |
| plate | 8 layers through the thickness in plane stress; transverse shear stays elastic |
| solid | 4 points in every tetrahedron |

![The stress–strain curve and the layers of a plate](svg:mises)

Bars are formulated on the basis of forces [@spacone]: the forces along an element satisfy equilibrium exactly, so a plastic zone at the end of a bar is described without dividing it into short elements.

*Checks.* A rectangular section reaches the plastic moment $W_{pl} f_y = 1.5 W_{el} f_y$. The limit load of a beam clamped at both ends under a uniform load is $16 M_{pl} / L^2$; the program gives it within 0.3 %.

## Yielding of soil {#mohr algo plastic slope solid}
The Mohr–Coulomb condition limits the shear stress on every plane by the cohesion $c$ and the angle of friction $\varphi$:
$$\tau \le c + \sigma_n \tan\varphi$$ {mc}
In principal stresses, with tension positive, $\sigma_1 \ge \sigma_2 \ge \sigma_3$, this reads
$$f = (\sigma_1 - \sigma_3) + (\sigma_1 + \sigma_3) \sin\varphi - 2 c \cos\varphi \le 0$$ {mcp}
The surface is a pyramid with six faces. The trial stress is returned to a face, an edge or the apex, depending on its position [@souza]. The direction of plastic strains is determined by the angle of dilation $\psi$.

![The strength limit of a soil and circles of stress](svg:mohr)

For $\psi < \varphi$ the problem is not associated, and the direct iteration often fails. The method of [@krabb] is then used: a sequence of associated problems with the angle $\psi$ is solved, whose cohesion $c^*$ is chosen at each point so that the strength agrees with the actual one at the current mean stress $p = -(\sigma_1 + \sigma_3)/2$:
$$c^* \cos\psi = c \cos\varphi + p (\sin\varphi - \sin\psi)$$ {krabb}
The sequence ends when $c^*$ no longer changes. Undrained soil is described with $\varphi = 0$ and $c = c_u$ in total stresses.

> Ground with φ of about 30° and ψ = 0 is the most difficult case. The calculation may stop before the actual limit, so the capacity found can be underestimated – for a strip footing by 15 % against Prandtl's solution.

## Load at the collapse {#limit algo limit}
Once the full load has been reached, the calculation is continued in one of two ways. Either the load is multiplied further, $\lambda > 1$, or its value is kept and the strength is reduced:
$$c_F = \frac{c}{F}, \quad \tan\varphi_F = \frac{\tan\varphi}{F}, \quad f_{y,F} = \frac{f_y}{F}$$ {reduction}
until no equilibrium exists. The last level with equilibrium is the result. Collapse is recognised by displacements that grow without limit; the picture of this growth shows the mechanism of failure. If the calculation stops without such growth, the program warns that the limit is uncertain.

The first way suits structures loaded from outside. The second suits slopes and excavations, where the load is the weight of the soil itself.

=== algo-cracking | Cracking of concrete – the method | crack fixed tensile strength fctm shear retention crack width sequential algorithm
> This chapter describes the formation of cracks in plates and solids of concrete. Cracks are introduced one after another, each of them relieving the concrete beside it.

## Model of the material {#criterion algo crack}
Concrete is linearly elastic up to cracking. An element cracks when the largest principal tension at its centroid reaches the tensile strength:
$$\sigma_1 \ge f_{ct}$$ {crack}
where $f_{ct}$ is the value given by the user or, by default, the mean strength $f_{ctm}$ of the class (Table 3.1 of [@ec2]; 2.9 MPa for C30/37). The crack is perpendicular to the direction of $\sigma_1$, and its direction does not change afterwards (fixed crack model).

^ Stiffness of a cracked element
| Direction | Crack open | Crack closed |
| --- | --- | --- |
| across the crack | $10^{-5} E$ | $E$ |
| along the crack | $E$ | $E$ |
| shear along the crack | 0.1 of the initial stiffness | 0.1 of the initial stiffness |

A tetrahedron may contain up to three cracks and a plate up to two. In plates the criterion concerns the membrane state, i.e. walls and deep beams. Concrete in compression remains elastic and does not crush.

## The order of cracks {#order algo crack}
If all elements exceeding the strength cracked at once, a wide zone of uniformly softened concrete would result instead of cracks. The calculation therefore proceeds from crack to crack:

1. for the present stiffness the load level is found at which the most stressed uncracked element reaches its strength, $\lambda = \lambda_k f_{ct} / \max \sigma_1$,
2. the elements reaching the strength are arranged by the ratio $\sigma_1 / f_{ct}$; each one accepted holds back the candidates lying along the normal to its crack closer than two sizes of the mesh,
3. the stiffness is changed in the accepted elements, and the model is solved again at the same level; the concrete beside the new crack is relieved,
4. steps 2 and 3 are repeated until no further element cracks, and the procedure returns to step 1.

![The numbers show the order of cracks in a bent beam](svg:crack-order)

The elements lying in the plane of a crack are not held back, so a crack propagates as a line. After a few changes of state within one level a crack that alternately opens and closes is left open.

Reinforcement is modelled with bars. With perfect bond they share the nodes of the concrete; with a [slip](algo-contact-bond#bond) they are connected by springs.

## The width of a crack {#width algo crack}
The width shown on the map is the strain across the crack multiplied by the dimension of the element in that direction:
$$w = \varepsilon_n h_e$$ {width}
This definition is an assumption of the program's author. It is not the calculated width $w_k$ according to PN-EN 1992-1-1, which is determined in the [design of slabs and walls](algo-rc#cracks). Lines of cracks are traced over the surface in the places where the width has its local maximum; their thickness in the picture is proportional to the width and enlarged.

## Limitations {#limits limit crack}
- The model is brittle: after cracking no tension is transferred (no tension softening). The result therefore depends to some extent on the mesh. The elements should be small compared with the spacing of cracks.
- Plain concrete without reinforcement fails at the first crack; the calculation ends with a mechanism.
- Cracking cannot be combined with yielding, contact, temperature or stages of construction.
- The force in the tension reinforcement is a reliable result and should be compared with a manual calculation, $F_s \approx M/z$.

=== algo-contact-bond | Contact and slip – the method | contact penalty friction coulomb slip bond model code 2010 pile skin friction interface algorithm
> This chapter describes the connections that transfer limited stresses: the contact of surfaces with friction and the bond of bars embedded in concrete or soil.

## Contact of surfaces {#contact algo contact}
The mesh is separated along the surface of contact, so that each side has its own nodes. A thin elastic layer without tensile strength lies between them:
$$p = k_n \langle \delta - g \rangle, \quad k_n = 100 \frac{E}{h}, \quad |\tau| \le \mu p$$ {contact}
where $\delta$ is the approach of the surfaces, $g$ the initial gap, $E$ the modulus of the softer part and $h$ the size of its elements; the brackets denote zero for negative values. The stiffness along the surface is half of $k_n$. The layer is stiff enough to have no visible influence on the results; its deformation is about a hundredth of the deformation of one layer of elements.

Stresses are integrated at six points of each triangle of the surface. Friction does not satisfy the associated flow rule, for sliding does not lift the surfaces. Equilibrium is therefore sought with fixed limits of the shear stress, after which the limits are updated according to the pressure, until both agree.

![Pressure only where the parts touch; sliding beyond μp](svg:contact)

Cohesion of the contact is not available, and the relative displacement is assumed to be small: a point keeps its partner on the other side. The stiffness of the layer and the proposed $\mu = 0.3$ are assumptions of the program's author.

*Check.* A block pressed with the force $N$ remains at rest under the horizontal force 0.98·μN and slides at 1.02·μN.

## Slip of ribbed bars in concrete {#bond algo bond}
The bar has its own nodes, connected with the solid by springs distributed along its surface. The bond stress depends on the slip $s$ according to the fib Model Code 2010 [@mc2010, Table 6.1-1], for pull-out failure and mean values:
$$\tau = \tau_{max} (s/s_1)^{0.4}$$ {bond}
for $s \le s_1$; then $\tau = \tau_{max}$ up to $s_2$, and a linear decrease to $0.4 \tau_{max}$ at $s_3$.

^ Parameters of the bond of ribbed bars
| Parameter | Good bond conditions | Other conditions |
| --- | --- | --- |
| $\tau_{max}$ [MPa] | $2.5 \sqrt{f_{cm}}$ | $1.25 \sqrt{f_{cm}}$ |
| $s_1$ [mm] | 1.0 | 1.8 |
| $s_2$ [mm] | 2.0 | 3.6 |
| $s_3$ [mm] | max(0.6·d; $s_2$ + 2) | max(0.6·d; $s_2$ + 2) |

In the Model Code $s_3$ is the clear spacing of the ribs; the value in the table replaces it and is an assumption of the program's author. Good conditions apply to vertical bars and to horizontal bars in the lower part of the element (as in PN-EN 1992-1-1, 8.4.2).

![The bond stress against the slip](svg:bond)

*Example.* For concrete C30/37, $f_{cm}$ = 38 MPa, the strength is $\tau_{max} = 2.5 \sqrt{38} = 15.4$ MPa in good and 7.7 MPa in other conditions.

Splitting of the cover is not checked. Across its axis the bar is connected by springs ten times stiffer.

## Bars in soil {#soil algo bond slope}
The limit along the surface of a pile, a nail or an anchor increases with the pressure of the soil on the bar:
$$\tau \le k (c + \sigma'_n \tan\varphi), \quad k = 2/3$$ {skin}
The value of $k$ can be changed. The pressure $\sigma'_n$ is the mean normal stress across the bar in the neighbouring elements and is updated during the calculation. The elastic stiffness along the surface is $10 G/d$, where $G$ is the shear modulus of the soil and $d$ the diameter. Under the base of a pile a resistance can be included that acts in compression only, with the stiffness $30 G/d$. These stiffnesses are assumptions of the program's author. Changes in the soil caused by the installation of the pile are not included.

## Other pairs of materials {#own algo bond}
For any two materials the limit can be given directly, as the sum of a constant part and a part proportional to the pressure:
$$\tau \le \tau_0 + \mu \sigma_n$$ {own}
The program names the pairs of materials found along the bar. If a bar passes through several solids, each pair has its own law.

## Forces along the bar {#forces algo bond bar results}
The stress on the surface constitutes a continuous load along the bar, and the axial force follows from equilibrium, as for [bars joined with plates](algo-forces#tied). The weight of a bar inside a solid is taken as the difference between its own weight and that of the material it replaces; otherwise the volume of the bar would be counted twice.

=== algo-large | Large displacements – the method | geometric nonlinearity corotational green strain second order p-delta snap through algorithm
> This chapter describes calculations in which equilibrium is written on the deformed structure.

## Description of motion {#method algo large}
Bars and plates are described by the corotational method [@felippa]. A local frame moves and rotates with each element. The displacements of the nodes are divided into the motion of the frame, which may be of any size, and the deformation measured within the frame, which is small:
$$\mathbf{F}_{int} = \sum_e \mathbf{T}_e^T(\mathbf{u}) \mathbf{f}_e(\mathbf{d}_e(\mathbf{u}))$$ {corot}
The forces $\mathbf{f}_e$ in the frame are calculated from the same formulas as in the linear analysis, including yielding. Rotations of nodes are described by rotation vectors, whose composition is exact.

![Axes that move with the element](svg:corot)

Solids are described by the Green strain and the second Piola–Kirchhoff stress:
$$\mathbf{E} = \frac{1}{2} (\mathbf{F}^T \mathbf{F} - \mathbf{I})$$ {green}
where $\mathbf{F}$ is the deformation gradient. Loads keep their values and their directions in space; they do not rotate with the structure.

## Second-order effects {#pdelta concept large buckling}
The tangent stiffness includes the effect of the current forces:
$$\mathbf{K}_T = \mathbf{K}_0 + \mathbf{K}_G$$ {kt}
Tension increases the stiffness and compression reduces it. Both second-order effects are thus included: the one caused by the displacement of nodes (P–Δ) and the one caused by the deflection of a bar between its nodes (P–δ). Further amplification factors must not be applied to forces obtained in this way.

*Example.* The moment at the base of a cantilever column with a horizontal force at the top increases by the factor of approximately $1/(1 - N/N_{cr})$. With $N/N_{cr}$ = 0.2 the increase is 25 %. The comparison of this value with the program is a convenient check of the settings.

## Loss of stability {#stability algo large buckling}
An equilibrium is stable when the matrix $\mathbf{K}_T$ is positive definite. At every level the sign is checked during the factorisation. When stability is lost – the structure buckles or snaps through to another shape – the calculation stops, and the last stable level is reported. The path behind that point is not followed.

No imperfections are added. A perfectly straight column carries the full Euler force. An initial bow or a small lateral force has to be included in the model; the values are given in PN-EN 1993-1-1, 5.3.

## Sagging cables {#cables algo large}
A cable carries axial force only. A single straight cable loaded across finds its sag in every analysis, also in the linear one, because on the undeformed axis equilibrium would be impossible. For a cable of span $L$ under the load $q$ the sag $f$ and the horizontal force $H$ are related by $H = q L^2 / (8 f)$.

=== algo-stages | Stages of construction – the method | construction stage activation locked strain tension accumulation algorithm
> This chapter describes the calculation of a structure whose elements, supports and loads appear and disappear in the course of its construction.

## How a stage is solved {#method algo stages}
All stages use one mesh. Elements that are absent have no stiffness and no weight. In the stage $n$ the load changes from the internal forces left by the previous stage in the elements still present to the full loads of the current stage:
$$\mathbf{F}(\lambda) = \mathbf{F}_{0} + \lambda (\mathbf{F}_{n} - \mathbf{F}_{0}), \quad 0 \le \lambda \le 1$$ {stage}
where $\mathbf{F}_0$ denotes the forces left and $\mathbf{F}_n$ the loads of the stage. When an element is removed, the force it carried is no longer balanced; the difference in (@stage) releases it onto the rest of the structure. All changes within one stage take place together, in proportion to $\lambda$. If their order matters, they should be divided between two stages.

## The birth of an element {#birth algo stages}
An element measures its strains from the displacements $\mathbf{u}_0$ present at the moment of its appearance:
$$\mathbf{\varepsilon} = \mathbf{B} (\mathbf{u} - \mathbf{u}_0)$$ {birth}
so it starts without stress. New bars and plates continue the deformed part, tangentially to it. New solids, such as layers of fill, and new supports start at the position given in the model; a support holds the place at which it finds the structure.

![A new segment continues the deflected part](svg:stages)

*Example.* A beam loaded by its own weight $g$ is supported in the middle of the span after it has deflected. The prop receives no force from $g$; only a load added later divides itself between three supports. If all supports existed from the beginning, the middle one would carry $1.25 g L_1$, where $L_1$ is half of the span.

## Tension of cables and bars {#pull algo stages}
In the stage of tensioning the force in the bar is prescribed, and the bar contributes no stiffness of its own. At the end of the stage its unstressed length is fixed. In subsequent stages the force changes together with the structure; the tensioning of each next cable therefore alters the forces in the earlier ones, as on a building site. Forces after the last stage, and not those set during tensioning, are decisive for the design.

## Yielding, contact and slip {#nonlinear algo stages plastic contact bond}
Plastic strains, slips and openings are retained through all the stages. {Nośność graniczna} can be determined after every stage; the state is then restored and the next stage proceeds as if the capacity had not been examined.

## Limitations {#limits limit stages}
Time does not enter the calculation: creep, shrinkage, the increase of strength of concrete and consolidation of soil are not included. Results of stages are not combined; partial factors have to be included in the loads of the stages when design values are required.
