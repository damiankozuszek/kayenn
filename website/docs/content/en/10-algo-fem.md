=== algo-overview | From the model to the result | pipeline overview how it works steps solver assumptions linear
> What happens between the click on Calculate and the map on the screen.

## The steps of a calculation {#steps algo analysis results}
1. **The model is checked and compiled.** Elements, supports and loads become layers with properties; claddings turn into loads of bars; loads from the project and the simulation are laid on their surfaces.
2. **The mesh is made** – one mesh for bars, plates and solids, in which everything that touches shares its nodes. See [The mesher](algo-mesh).
3. **The stiffness matrix is assembled** from the matrices of the [elements](algo-elements).
4. **The equations are solved** $\mathbf{K} \mathbf{u} = \mathbf{F}$ – once for all load cases in a linear model, step by step in a nonlinear one.
5. **Forces are found** from the displacements, and the reactions from the equilibrium of the supported nodes.
6. **Combinations and envelopes** are made by adding up the cases, if the model is linear.

![A result computed on the mesh: the map together with the elements](mesh-results)

## Basic assumptions {#assumptions algo analysis}
Units inside are m, kN and kPa. Materials are isotropic and, unless yielding or cracking is switched on, linearly elastic. Displacements are small unless large ones are switched on. The axes are right-handed with Z up.

## The solution of the equations {#solver algo analysis}
The matrix is sparse, symmetric and positive definite, so it is factorised by Cholesky's method $\mathbf{K} = \mathbf{L}\mathbf{L}^T$. The unknowns are put in order by nested dissection, which cuts the model into independent parts; the parts are factorised at the same time on all the cores of the processor (the multifrontal method).

A zero on the diagonal means that something moves freely; the program reports a mechanism. Free rotations without any stiffness, such as the twist of a bar on solids, get a spring 10⁹ times weaker than the stiffest rotation, which does not change the results.

=== algo-mesh | The mesher | mesh generation delaunay triangulation quad tetrahedra steiner method algorithm
> How one mesh is made of bars, plates and solids that touch and cross anywhere.

The mesher is a part of the program, written in Rust.

## Joining the geometry {#conform algo mesh}
Plates lying in one plane become one domain. Then the program finds all intersections: of plates in different planes, of lines with lines and planes, and of points on lines. Every line is divided there, and the pieces are shared by everything that lies on them. That is why touching elements are joined without dividing them by hand.

![A wall and a slab share the nodes of their common edge](svg:mesh-conform)

## The size of the elements {#size algo mesh}
The size at a place is the smallest of: the size of the model or plate, the refinements nearby, and the local size of the geometry – the distance to the nearest edge that does not touch. Away from a small feature the elements grow by 0.3 of the distance, so neighbours differ little.

## Plates {#plates algo mesh plate}
Edges are divided first, the same for every plate and bar on them. The inside is filled by a constrained Delaunay triangulation, where each new point makes a triangle of the wanted shape at the front (the frontal–Delaunay method). Pairs of triangles are then joined into quadrilaterals, the best ones first, and the nodes are smoothed so that the worst element around a node gets better. A few triangles stay.

## Solids {#solids algo mesh solid}
The surface is meshed like plates. The inside is filled with tetrahedra by the Bowyer–Watson method; missing edges and faces are recovered by extra points, and bad tetrahedra are repaired by moving nodes and swapping faces. Bars inside a solid are edges of tetrahedra, so they share nodes with it. Elements get nodes in the middles of their edges.

=== algo-elements | The finite elements | beam timoshenko shell mitc4 dkt tetrahedron tet10 element formulation stiffness
> Which elements describe bars, plates and solids, and what follows from it for the accuracy.

![The finite elements of the program and their nodes](svg:elements)

## Bars {#beam algo bar}
A bar is a Timoshenko beam with two nodes and six displacements at each: axial force, bending in two planes with shear deformation, and free torsion. The stiffness matrix is exact for loads at the nodes, and the equivalent forces of a distributed load are exact, too; the division of the bar changes only its drawing and the joints with plates.

Because shear deformation is included, short deep beams deflect slightly more than by the usual tables. An eccentric bar is joined to its node by a rigid arm – this is how ribs work with the slab.

Torsion is free (Saint-Venant); warping is not followed.

## Plates {#shell algo plate}
Every plate carries bending and forces in its plane at the same time.

| Element | Bending | In the plane |
| --- | --- | --- |
| quadrilateral | MITC4 – with shear deformation (Mindlin) | QM6 with a rotation about the axis z |
| triangle | DKT – thin plate (Kirchhoff) | Allman, with the same rotation |

MITC4 takes its shear strains at the middles of the edges, so thin plates do not lock. The moments are linear within an element.

## Solids {#solid algo solid}
Solids are tetrahedra with ten nodes (TET10) and linear strains, integrated at four points. They describe bending well and do not lock in usual materials. Stresses are averaged at the nodes between elements of the same material.

## Loads {#loads algo loads}
A load on a part of a plate does not need edges of the mesh: its polygon is cut with every element, and the forces at the nodes are exact integrals over the common part. The total force and its moment are therefore always kept.

=== algo-forces | Forces, diagrams and reactions | internal forces averaging smoothing rib bars joined plate reactions nodes diagram
> How forces are read from the displacements, and why diagrams of ribs have no teeth.

## Bars {#bars algo bar results}
The forces at the ends follow from the stiffness matrix. Between the ends they come from the equilibrium of the bar with its own load, so a parabola of moments is exact also in one long element.

## Bars joined with plates {#tied algo bar plate results}
A plate passes its force to a rib only at the nodes of the mesh, which would give a diagram with jumps. The program finds a line load t, linear between the nodes, that gives the same nodal forces:

$$\int N_i(s) t(s) ds = F_i$$

and takes the forces of the bar from its equilibrium under t. Nothing is averaged and the totals are kept. Jumps stay where they are real: at supports, point forces and joining bars. The same holds for bars with a slip in solids.

![The shear force in a rib before and after the spreading](svg:tied)

## Plates {#plates algo plate results}
Moments and forces are found in every element in the local axes and averaged at the nodes between elements of one plane. Where the thickness, the plane or the material changes, each side keeps its own value. The labels of extremes show the values at nodes.

Shear forces come from the elements with shear deformation; near sharp corners and point supports they grow with the density of the mesh, like in theory. That is why the design uses a [mean over a width](algo-rc-punching#shear).

## Stress of bars {#stress algo bar results}
$$\sigma = \frac{N}{A} + \frac{M_y}{I_y} z + \frac{M_z}{I_z} y$$

at the corner of the section with the largest absolute value; torsion and shear are not included.

## Reactions {#reactions algo reaction results}
The reaction of a node is what is missing to its equilibrium. When a node belongs to several supports, the reaction goes to the support that holds it rigidly – first a point, then lines and surfaces by their length and area – and to springs by their stiffness. The sum over the supports always equals the reactions of the nodes, and these balance the loads.

=== algo-combinations | Combinations and envelopes | partial factor psi 6.10a 6.10b 6.14b gamma table factors envelope method pn-en 1990
> Partial factors, ψ, the rules of acting together, and the way envelopes are found.

## Expressions and factors {#factors algo combo}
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

In 6.10a every variable action has ψ₀; in 6.10b the leading one has its full value.

## Factors ψ {#psi ref combo}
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
- All permanent cases always act. In one group they share one factor, different groups have their own.
- Imposed loads are one action: all lead or all accompany, each case may be absent.
- One case of snow and one of wind at a time. Roofs of category H never act with snow or wind.
- One accidental case at a time, only in accidental combinations.

Combinations that lie between others and cannot decide in a linear model are left out. The longest list has 5000.

## Envelopes {#envelope algo combo results}
In a linear model each value is the sum of the cases times the factors, and the largest and smallest are looked for at every place separately, together with the combination. So neighbouring places may come from different combinations, and an envelope has no deformation. In a nonlinear model the envelope is taken from the combinations solved one by one.

![The envelope of moments of a frame over all the combinations](envelope)
