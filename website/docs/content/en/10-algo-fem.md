=== algo-overview | From the model to the result | pipeline overview how it works steps solver assumptions linear
> This chapter presents the sequence of a calculation, the assumptions on which it rests and the solution of the system of equations of the finite element method.

## The steps of a calculation {#steps algo analysis results}
Every calculation follows the same sequence, irrespective of the kind of analysis.

1. **Compilation of the model.** Elements, supports and loads are converted into geometrical entities with properties. Loads on claddings are converted into loads of bars; loads taken from the project and from the simulation of wind or snow are laid on their surfaces.
2. **Generation of the mesh.** One mesh is produced for bars, plates and solids. Parts that touch share their nodes ([The mesher](algo-mesh)).
3. **Assembly.** The stiffness matrix of the structure is the sum of the matrices of the [elements](algo-elements), transformed to global axes.
4. **Solution.** In a linear model one factorisation serves all load cases; in a nonlinear model the equilibrium is found step by step ([Nonlinear calculations](algo-nonlinear)).
5. **Recovery of forces.** Internal forces and stresses follow from the displacements, reactions from the equilibrium of the supported nodes ([Forces, diagrams and reactions](algo-forces)).
6. **Combinations and envelopes.** In a linear model they are formed by superposition of the load cases ([Combinations and envelopes](algo-combinations)).

![A result computed on the mesh: the map together with the elements](mesh-results)

## Governing equations {#theory algo analysis}
The method is based on the principle of virtual work [@bathe]. For every virtual displacement $\delta \mathbf{u}$ admissible with the supports the work of the stresses equals the work of the loads:
$$\int_V \delta \mathbf{\varepsilon}^T \mathbf{\sigma} dV = \int_V \delta \mathbf{u}^T \mathbf{b} dV + \int_S \delta \mathbf{u}^T \mathbf{t} dS$$ {virtual}
where $\mathbf{b}$ denotes body forces and $\mathbf{t}$ surface loads. Within an element the displacements are interpolated from the nodal values, $\mathbf{u} = \mathbf{N} \mathbf{d}$, hence the strains are $\mathbf{\varepsilon} = \mathbf{B} \mathbf{d}$ and, for a linearly elastic material, $\mathbf{\sigma} = \mathbf{D} \mathbf{\varepsilon}$. Substitution into (@virtual) gives the matrix and the load vector of the element
$$\mathbf{K}_e = \int_{V_e} \mathbf{B}^T \mathbf{D} \mathbf{B} dV, \quad \mathbf{F}_e = \int_{V_e} \mathbf{N}^T \mathbf{b} dV + \int_{S_e} \mathbf{N}^T \mathbf{t} dS$$ {ke}
and, after assembly, the system of equations of the structure
$$\mathbf{K} \mathbf{u} = \mathbf{F}$$ {kuf}

## Basic assumptions {#assumptions algo analysis}
^ Assumptions of the linear analysis and the ways of departing from them
| Assumption | Departure |
| --- | --- |
| the material is isotropic and linearly elastic | yielding, cracking of concrete ([Nonlinear calculations](algo-nonlinear), [Cracking](algo-cracking)) |
| displacements are small; equilibrium is written on the undeformed structure | [large displacements](algo-large) |
| touching parts are joined rigidly | hinges, [contact and slip](algo-contact-bond) |
| the whole structure exists from the beginning | [stages of construction](algo-stages) |
| loads act statically | natural frequencies only; no dynamic response is computed |

The calculation is carried out in metres, kilonewtons and kilopascals. The global axes form a right-handed system with the axis Z directed upwards. Each node of bars and plates has six degrees of freedom (three displacements and three rotations); a node belonging only to solids has three.

## The solution of the equations {#solver algo analysis}
The matrix $\mathbf{K}$ is sparse, symmetric and positive definite, so it is factorised by Cholesky's method
$$\mathbf{K} = \mathbf{L} \mathbf{L}^T, \quad \mathbf{L} \mathbf{y} = \mathbf{F}, \quad \mathbf{L}^T \mathbf{u} = \mathbf{y}$$ {chol}
The cost of the factorisation depends on the order in which the unknowns are eliminated. The order is found by nested dissection [@george]: the model is cut by narrow separators into parts of similar size, the unknowns of the separators being eliminated last. For smaller models the minimum degree ordering is determined as well and the better of the two is used.

The numerical factorisation is multifrontal [@duff]. Independent branches of the elimination tree are processed simultaneously on all cores, and the dense blocks near the root are divided into tiles. In nonlinear calculations only those blocks are factorised again whose elements have changed their stiffness. Once the factorisation is available, each further load case requires only the two triangular solutions of (@chol).

## Mechanisms and weak stabilisation {#mechanism algo limit analysis}
A zero pivot in the factorisation means that a part of the structure can move without resistance. The calculation is then stopped and a mechanism is reported.

Rotations to which no element gives stiffness are a separate case; an example is the twist of a bar whose nodes are shared only with solids. They receive a spring of stiffness equal to $10^{-9}$ of the largest rotational stiffness of the model. The effect on the results is far below the accuracy of their presentation.

=== algo-mesh | The mesher | mesh generation delaunay triangulation quad tetrahedra steiner method algorithm
> This chapter describes the generation of a single conforming mesh for bars, plates and solids that touch and intersect in any way.

## Requirements {#scope concept mesh}
The mesh has to satisfy three conditions: (1) conformity – parts that touch have common nodes; (2) grading – the size of the elements follows the prescribed values and changes gradually; (3) shape – the elements are as close as possible to squares, equilateral triangles and regular tetrahedra. The mesher is a part of the program, written in Rust. The signs of geometrical predicates (orientation, position against a circle or a sphere) are evaluated with adaptive precision [@shewchuk], so that rounding errors cannot spoil the topology of the mesh.

^ Steps of the mesh generation
| Step | Operation |
| --- | --- |
| 1 | grouping of plates, loaded areas, supports and openings by planes |
| 2 | intersection of planes, lines and points; division of all lines at the intersections |
| 3 | determination of the size field |
| 4 | division of the lines, common to all the parts that share them |
| 5 | triangulation of the planes, joining of triangles into quadrilaterals, smoothing |
| 6 | tetrahedra in solids |
| 7 | assignment of elements to the parts of the model, nodes in the middles of edges of solids |

## Joining the geometry {#conform algo mesh}
Plates lying in one plane form one domain of triangulation. Next, all intersections are determined: of plates lying in different planes, of lines with lines and planes, and of points with lines and planes. Each line is divided at the intersections, and the resulting pieces are shared by everything that lies on them. Touching elements are therefore joined without being divided by the user. Points closer to each other than the joining tolerance are merged.

![A wall and a slab share the nodes of their common edge](svg:mesh-conform)

Curved surfaces are replaced by triangles whose nodes lie on the surface; their size is reduced where the curvature is large.

## The size of the elements {#size algo mesh}
The size $s$ at a point $\mathbf{x}$ is the smallest of the values required by all the sources $i$:
$$s(\mathbf{x}) = \min \left( h, \min_i ( s_i + g d_i(\mathbf{x}) ) \right), \quad g = 0.3$$ {size}
where $h$ is the size set for the model or the plate, $d_i$ the distance from the source and $g$ the growth rate. The sources are the refinements given by the user (points, lines, areas) and the local dimensions of the geometry, i.e. the distance between edges that do not touch each other, such as the width of a narrow strip.

A line of length $L$ is divided into the number of segments nearest to
$$n = \int_0^L \frac{dl}{s(l)}$$ {division}
with equal shares of the integral per segment. Owing to this the lengths of neighbouring segments change gradually, and the division is the same for every plate and bar containing the line.

## Plates {#plates algo mesh plate}
The plane domains are triangulated in parallel. The boundary nodes are connected by the incremental Delaunay method [@bowyer; @watson], after which missing edges are recovered by swapping diagonals [@sloan]. Interior nodes are placed by the frontal–Delaunay method [@rebay]: a new node forms, with an edge of the front, a triangle of the required shape and size. Where quadrilaterals are wanted, the triangles generated are right-angled and isosceles, aligned with the nearest edges, so that two of them form a square.

Pairs of triangles are joined in the order of the quality of the resulting quadrilaterals. Triangles for which no good partner exists remain. Finally the nodes are smoothed; a displacement of a node is accepted only if the worst element around it improves.

## Solids {#solids algo mesh solid}
The surface of a solid is meshed in the same way as plates, with triangles. The interior is filled as follows:

1. a Delaunay tetrahedralisation of the surface nodes and of the nodes of bars lying inside is made,
2. edges and faces of the boundary that are missing are recovered by additional (Steiner) points,
3. regions are assigned to the solids that contain them,
4. nodes are inserted until the radius of the sphere circumscribed on every tetrahedron agrees with the size field,
5. poorly shaped tetrahedra are improved by moving nodes and by exchanging two tetrahedra for three and three for two.

Bars lying inside a solid are edges of tetrahedra, so they share their nodes with it. Each tetrahedron receives additional nodes in the middles of its edges (element TET10).

## Influence of the mesh on the results {#accuracy limit mesh results}
Displacements and moments in spans converge quickly as the mesh becomes finer. Theoretically infinite values exist at point supports, under concentrated forces and at re-entrant corners; there the extremes grow without limit as the size decreases, and the value shown depends on the mesh. In such places it is the mean over a finite width, the sum of forces, or the result at a distance of about the thickness of the plate that has engineering significance. A practical check consists in repeating the calculation with the size halved: a change below a few per cent indicates a sufficient mesh.

=== algo-elements | The finite elements | beam timoshenko shell mitc4 dkt tetrahedron tet10 element formulation stiffness
> This chapter gives the formulation of the elements for bars, plates and solids and the consequences for the accuracy of results.

![The finite elements of the program and their nodes](svg:elements)

## Bars {#beam algo bar}
A bar is a straight two-node element with six degrees of freedom per node, carrying an axial force, bending in two planes with shear deformation (Timoshenko's theory) and free torsion. In the plane of bending the coefficients of the stiffness matrix are
$$k_{ww} = \frac{12 E I}{(1 + \Phi) L^3}, \quad k_{w\varphi} = \frac{6 E I}{(1 + \Phi) L^2}, \quad k_{\varphi\varphi} = \frac{(4 + \Phi) E I}{(1 + \Phi) L}, \quad k_{\varphi\varphi}' = \frac{(2 - \Phi) E I}{(1 + \Phi) L}$$ {beam}
where $k_{\varphi\varphi}$ refers to the rotated end and $k_{\varphi\varphi}'$ to the opposite one. The influence of shear is described by the dimensionless parameter
$$\Phi = \frac{12 E I}{G A_s L^2}$$ {phi}
For $\Phi = 0$ the matrix of the Euler–Bernoulli beam is obtained. The matrix is exact for loads at the nodes, and the equivalent nodal forces of distributed loads are exact as well; the division of a bar into elements therefore does not change the result of a linear calculation.

^ Shear areas $A_s$ of sections
| Section | $A_s$ |
| --- | --- |
| rectangle | 5/6 of the area |
| solid circle | 0.9 of the area |
| thin-walled circular tube | half of the area |
| I section, along the web | height × web thickness |
| rectangular hollow section | area of the walls parallel to the force |

*Example.* A concrete beam 0.30 × 0.50 m, $L$ = 4 m, $E$ = 33 GPa, $\nu$ = 0.2, under $q$ = 20 kN/m. The deflection due to bending is $5 q L^4 / (384 E I) = 0.647$ mm and that due to shear $q L^2 / (8 G A_s) = 0.023$ mm. The program gives the sum, 0.670 mm, i.e. 3.6 % more than tables that neglect shear. For shorter beams the difference grows with $(h/L)^2$.

An eccentric bar is joined to its node by a rigid arm $\mathbf{e}$; the displacement of the axis is $\mathbf{u}_a = \mathbf{u} + \mathbf{\varphi} \times \mathbf{e}$. This is how the work of a rib with a slab is modelled: the axial force in the rib and the membrane forces in the slab arise without any assumed effective width. Torsion is free (Saint-Venant); warping and the bimoment are not analysed.

## Plates {#shell algo plate}
A flat shell element combines bending and a membrane state.

^ Plate elements
| Element | Bending | Membrane state |
| --- | --- | --- |
| quadrilateral | MITC4, with shear deformation [@dvorkin] | bilinear with incompatible modes, QM6 [@taylor], and a rotation about the normal |
| triangle | DKT, thin plate [@batoz] | with nodal rotations [@allman] |

**Quadrilateral.** Displacements and rotations are interpolated independently (Mindlin–Reissner theory). If transverse shear strains were calculated directly from the interpolation, thin plates would be far too stiff (shear locking). They are therefore sampled at the midpoints A, B, C, D of the edges and interpolated linearly:
$$\gamma_{\xi z} = \frac{1 + \eta}{2} \gamma_{\xi z}^A + \frac{1 - \eta}{2} \gamma_{\xi z}^C, \quad \gamma_{\eta z} = \frac{1 + \xi}{2} \gamma_{\eta z}^D + \frac{1 - \xi}{2} \gamma_{\eta z}^B$$ {mitc}
The incompatible modes allow the element to bend in its own plane, which matters in walls and deep beams.

**Triangle.** The discrete Kirchhoff condition requires the normal to remain perpendicular to the deflected surface at the corners and along the edges; shear deformation is not included. In a mesh consisting mainly of quadrilaterals triangles fill the places where a quadrilateral would be badly shaped.

The resultants in an element are
$$\mathbf{m} = \frac{E t^3}{12 (1 - \nu^2)} \mathbf{H} \mathbf{\kappa}, \quad \mathbf{n} = \frac{E t}{1 - \nu^2} \mathbf{H} \mathbf{\varepsilon}, \quad \mathbf{q} = \frac{5}{6} G t \mathbf{\gamma}$$ {plate}
where $\mathbf{H}$ is the matrix of a plane stress state depending on $\nu$. In a thick plate with simply supported edges the twisting moment vanishes in a boundary layer about as wide as the thickness; for $t/a$ = 1/20 the deflection is then about 5 % greater than according to the theory of thin plates. This is a property of the theory and not an error.

## Solids {#solid algo solid}
Solids are divided into ten-node tetrahedra with displacements of the second degree and, for straight edges, linear strains. The matrix is integrated at four points with the barycentric coordinates 0.5854 and 0.1382. The element reproduces bending with one layer of elements across the thickness and does not lock for usual Poisson's ratios. Stresses are calculated at the integration points, extrapolated to the nodes and averaged between elements of the same material.

Bars sharing nodes with solids pass only forces to them, because nodes of solids have no rotations. To clamp a bar in a solid, it has to be led into the solid over a certain length.

## Loads {#loads algo loads}
A load acting on a part of a plate need not coincide with the edges of the mesh. The polygon of the load is clipped with each element, and the nodal forces are exact integrals over the common part $S_c$:
$$F_i = \int_{S_c} N_i(x, y) p(x, y) dS$$ {clip}
The resultant and the moment of the load are therefore preserved regardless of the mesh. Points of concentrated forces and point supports become nodes of the mesh.

=== algo-forces | Forces, diagrams and reactions | internal forces averaging smoothing rib bars joined plate reactions nodes diagram
> This chapter explains how internal forces, stresses and reactions are derived from the displacements of nodes, including the treatment of bars joined with plates.

## Sign conventions {#signs ref results}
An axial force is positive in tension. Bending moments in bars are drawn on the side of the tension. Moments $m_x$ and $m_y$ in plates are described by the direction of the reinforcement that resists them: $m_x$ bends the strip running along the local axis x, and positive values mean tension on the face opposite to the local axis z. Stresses in solids are positive in tension. Reactions are the forces exerted by the support on the structure, in global axes.

## Bars {#bars algo bar results}
The end forces follow from the stiffness matrix of the element and its own loads, $\mathbf{f} = \mathbf{k} \mathbf{d} - \mathbf{f}_0$. Between the ends the forces result from equilibrium:
$$V(s) = V_1 - \int_0^s q dt, \quad M(s) = M_1 + V_1 s - \int_0^s q (s - t) dt$$ {along}
so that a parabolic diagram is exact also for a bar that is one element.

## Bars joined with plates {#tied algo bar plate results}
A plate passes its action on a rib only at the nodes of the mesh. A direct use of the end forces of the elements would give a diagram with a jump at every node. In the actual structure the action is continuous. The program therefore determines a line load $t(s)$, linear between the nodes, whose equivalent nodal forces are equal to those found in the mesh:
$$\int N_i(s) t(s) ds = F_i$$ {tied}
For each continuous run of bars this is a system with a tridiagonal matrix. The internal forces follow from the equilibrium of the bar under $t(s)$ according to (@along). The procedure involves no averaging: resultants of forces and moments are preserved. Jumps remain where they have a physical cause, i.e. at point supports, concentrated forces, ends of line supports and connections with other bars. Bars embedded in solids with a slip are treated in the same way.

![The shear force in a rib before and after the spreading](svg:tied)

*Check.* For a simply supported T-beam under a uniform load $q$ the shear force at the support equals $qL/2$ exactly, also with a coarse mesh.

## Plates {#plates algo plate results}
Moments and forces are calculated in every element in its local axes and then averaged at the nodes between the elements of one plane. Where the thickness, the plane or the material changes, each side retains its own value. The labels of extremes show nodal values, the same that are used for the map, the section and the reading at a point.

Transverse shear forces are derived from elements with shear deformation. Near sharp corners and point supports they increase as the mesh becomes finer, in accordance with the theory; in the design of reinforcement a [mean over a width](algo-rc-punching#shear) is therefore used.

## Principal and equivalent values {#principal algo results plate solid}
Principal moments and their direction are
$$m_{1,2} = \frac{m_x + m_y}{2} \pm \sqrt{\left(\frac{m_x - m_y}{2}\right)^2 + m_{xy}^2}, \quad \tan 2\theta = \frac{2 m_{xy}}{m_x - m_y}$$ {principal}
The equivalent stress by the von Mises hypothesis is
$$\sigma_{eq} = \sqrt{\frac{(\sigma_1 - \sigma_2)^2 + (\sigma_2 - \sigma_3)^2 + (\sigma_3 - \sigma_1)^2}{2}}$$ {eq}
It is intended for metals. In concrete and soils principal stresses should be examined instead.

## Stress of bars {#stress algo bar results}
$$\sigma = \frac{N}{A} + \frac{M_y}{I_y} z + \frac{M_z}{I_z} y$$ {sigma}
The value shown is that with the greatest absolute value on the edge of the section. Torsion and shear are not included. For a section given only by its numerical properties, without dimensions, only the quotient $N/A$ is calculated.

## Reactions {#reactions algo reaction results}
The reaction at a supported node is the force missing to its equilibrium, $\mathbf{R} = \mathbf{K} \mathbf{u} - \mathbf{F}$. If one node belongs to several supports, its reaction is attributed to the supports that hold it rigidly: first to a point support, then to line and surface supports in proportion to the corresponding length or area. Between elastic supports it is divided in proportion to their stiffness. The sum over the supports always equals the sum over the nodes, which in turn balances the loads; both sums are shown with the results and serve as a basic check of the calculation.

The course of a reaction along a line [kN/m] or over a surface [kN/m²] is found from the nodal values in the same way as the load $t(s)$ in (@tied).

=== algo-combinations | Combinations and envelopes | partial factor psi 6.10a 6.10b 6.14b gamma table factors envelope method pn-en 1990
> This chapter gives the rules by which combinations of actions are generated in accordance with PN-EN 1990 and the National Annex, and the method of determining envelopes.

## Scope and notation {#scope ref combo}
Load cases contain characteristic values. Design values arise only in combinations.

^ Notation
| Symbol | Meaning |
| --- | --- |
| $G_{k,j}$ | characteristic value of the permanent action j |
| $Q_{k,1}$, $Q_{k,i}$ | leading variable action and accompanying variable actions |
| $A_d$ | accidental action |
| $\gamma_G$, $\gamma_Q$ | partial factors |
| $\psi_0$, $\psi_1$, $\psi_2$ | factors for the combination, frequent and quasi-permanent values |
| $\xi$ | reduction factor for unfavourable permanent actions, 0.85 |

## Expressions and factors {#factors algo combo}
In the ultimate limit state STR the less favourable of two expressions [@ec0] is used:
$$\sum_j \gamma_{G,j} G_{k,j} + \gamma_{Q,1} \psi_{0,1} Q_{k,1} + \sum_{i>1} \gamma_{Q,i} \psi_{0,i} Q_{k,i}$$ {a610}
$$\sum_j \xi \gamma_{G,j} G_{k,j} + \gamma_{Q,1} Q_{k,1} + \sum_{i>1} \gamma_{Q,i} \psi_{0,i} Q_{k,i}$$ {b610}
In (@a610) each variable action has its combination value, in (@b610) the leading one has its full value and the permanent actions are reduced.

^ Partial factors and expressions of PN-EN 1990
| Set | Expression | γG unfavourable / favourable | γQ |
| --- | --- | --- | --- |
| STR | 6.10a and 6.10b | 1.35 / 1.0; in 6.10b ξ·γG = 1.15 | 1.5 |
| STR, simpler rule | 6.10 | 1.35 / 1.0 | 1.5 |
| EQU | 6.10 | 1.1 / 0.9 | 1.5 |
| GEO | 6.10, set C | 1.0 / 1.0 | 1.3 |
| accidental | 6.11b | 1.0 | ψ₁ for the leading, ψ₂ for the others |
| characteristic | 6.14b | 1.0 | 1.0 leading, ψ₀ others |
| frequent | 6.15b | 1.0 | ψ₁ leading, ψ₂ others |
| quasi-permanent | 6.16b | 1.0 | ψ₂ |

*Example.* A member carries the force 10 kN from permanent actions, 5 kN from the imposed load of category A and 2 kN from snow. Expression (@a610) gives $1.35 · 10 + 1.5 · 0.7 · 5 + 1.5 · 0.5 · 2 = 20.25$ kN. Expression (@b610) gives $1.15 · 10 + 1.5 · 5 + 1.5 · 0.5 · 2 = 20.50$ kN with the imposed load leading and 19.75 kN with snow leading. The design value is 20.50 kN.

## Factors ψ {#psi ref combo}
^ Factors ψ for buildings
| Action | ψ₀ | ψ₁ | ψ₂ |
| --- | --- | --- | --- |
| imposed A, B | 0.7 | 0.5 | 0.3 |
| imposed C, D | 0.7 | 0.7 | 0.6 |
| storage E | 1.0 | 0.9 | 0.8 |
| vehicles F (up to 30 kN) | 0.7 | 0.7 | 0.6 |
| vehicles G | 0.7 | 0.5 | 0.3 |
| roofs H | 0 | 0 | 0 |
| snow up to 1000 m | 0.5 | 0.2 | 0 |
| snow above 1000 m | 0.7 | 0.5 | 0.2 |
| wind | 0.6 | 0.2 | 0 |
| temperature | 0.6 | 0.5 | 0 |

## What acts together {#rules algo combo}
- All permanent cases act in every combination. Cases of one group have a common factor; separate groups have independent ones, so both the unfavourable and the favourable value are examined for each.
- Imposed loads are one action: all of them are leading or all accompanying, and each case may be absent.
- At most one case of snow and one case of wind act at a time. Loads of category H do not act simultaneously with snow or wind (PN-EN 1991-1-1, 3.3.2).
- At most one accidental case acts, in accidental combinations only.
- Arrangements of the imposed load in [zones](algo-imposed) exclude one another.

Combinations whose every factor lies between those of others cannot govern in a linear model and are omitted. At most 5000 combinations are generated.

## Envelopes {#envelope algo combo results}
In a linear model the value $E$ of a quantity at a place $x$ in the combination $j$ is a sum over the load cases, and the envelope is determined at each place separately:
$$E_{max}(x) = \max_j \sum_i \gamma_{ij} E_i(x), \quad E_{min}(x) = \min_j \sum_i \gamma_{ij} E_i(x)$$ {env}
The number of the governing combination is stored together with the value. Two consequences follow. Neighbouring places of an envelope may come from different combinations, therefore an envelope has no deformed shape. The extreme of one quantity must not be associated with the extreme of another: a moment and an axial force acting together are to be read from one combination. In the design of reinforcement, steel and timber every combination is examined separately, with its own set of forces.

For a nonlinear model superposition does not apply; each combination is calculated separately and the envelope is taken from these results. The same rule concerns envelopes of derived quantities, such as principal moments or equivalent stresses, which are calculated in each combination before the extreme is chosen.

![The envelope of moments of a frame over all the combinations](envelope)
