=== algo-nonlinear | Nonlinear calculations – the method | newton iteration load step yielding von mises mohr coulomb return mapping fibres layers limit load algorithm
> How the program finds the equilibrium when the stiffness depends on the load.

## Equilibrium step by step {#newton algo plastic limit}
The load grows from zero to full, $\mathbf{F} = \lambda \mathbf{F}_0$. At every level the program looks for displacements for which the internal forces balance the load:

$$\mathbf{R}(\mathbf{u}) = \lambda \mathbf{F}_0 - \mathbf{F}_{int}(\mathbf{u}) = \mathbf{0}$$

by Newton's method: the remaining force is solved with the current (tangent) stiffness, and this is repeated until it disappears. When a step does not converge, it is halved. Every combination is solved this way separately; the history of yielding and sliding goes from one step to the next.

![One load step of Newton's method](svg:newton)

## Cables and strengths of bars {#events algo large plastic bar}
A model in which only bars have limits (cables, bars in compression only, strengths Nt, Nc, My, Mz) is solved **from event to event**. Between events it is linear, so the load at which the next bar slackens, tightens, yields or breaks is found exactly. A broken bar disappears, and its force passes to the rest. Plastic hinges made this way do not unload.

## Yielding of steel and other metals {#mises algo plastic}
The von Mises condition with linear hardening:

$$\sigma_{eq} = \sqrt{\frac{3}{2} \mathbf{s} : \mathbf{s}} \le f_y + H \bar{\varepsilon}_p$$

| Element | What is followed |
| --- | --- |
| bar | 5 sections along each element, divided into fibres; N acts with both moments, shear and torsion stay elastic |
| plate | 8 layers through the thickness in plane stress; transverse shear stays elastic |
| solid | 4 points in every tetrahedron |

![The stress–strain curve and the layers of a plate](svg:mises)

## Yielding of soil {#mohr algo plastic slope solid}
The Mohr–Coulomb condition with cohesion c, friction φ and dilation ψ:

$$\tau \le c + \sigma_n \tan\varphi$$

The stress is returned to the surface of the condition in principal stresses. With ψ < φ the program solves a sequence of problems with ψ = φ whose cohesion is adjusted to the present pressure (Krabbenhøft 2012), because the direct way often fails to converge. A soil without drainage uses φ = 0 and cᵤ.

Ground with φ about 30° and ψ = 0 is the hardest case: the program may stop before the true limit, so the capacity found can be too small – in the test of a strip footing by 15 %.

![The strength limit of a soil and circles of stress](svg:mohr)

## Load at the collapse {#limit algo limit}
After the full load is reached, either the load is multiplied by λ or the strength divided by F:

$$c_F = \frac{c}{F}, \quad \tan\varphi_F = \frac{\tan\varphi}{F}$$

until no equilibrium exists and displacements grow without bounds. The last level with equilibrium is the result. When the calculation stops without such growth, the program warns that the limit is doubtful.

=== algo-cracking | Cracking of concrete – the method | crack fixed tensile strength fctm shear retention crack width sequential algorithm
> Cracks appear one after another, and each one relieves the concrete beside it.

## When an element cracks {#criterion algo crack}
An element cracks when its largest tension in the middle reaches $f_{ct}$ – your value, or fctm of the class. The crack stands square to that tension. It loses its stiffness across (to 10⁻⁵ of E), keeps a tenth of the shear stiffness, and has the full one again when it closes. A tetrahedron may have up to three cracks, a plate two. Concrete in compression stays elastic and does not crush.

## The order of cracks {#order algo crack}
The load goes from crack to crack: the next level is the one at which the most stressed uncracked element reaches its strength. Only some candidates crack at once – a new crack holds back the elements beside it along its normal, nearer than two sizes of the mesh – and then the model is solved again. So cracks come out as separate lines, like in reality, and not as a cracked zone.

![The numbers show the order of cracks in a bent beam](svg:crack-order)

## The width of a crack {#width algo crack}
The width on the map is the strain across the crack multiplied by the size of the element. This is an assumption of the author. It is not the calculated width wk of PN-EN 1992-1-1, which is found in the design of slabs and walls.

## What to expect {#limits limit crack}
A crack is brittle, without softening, so the result depends somewhat on the mesh. Use elements small compared with the spacing of cracks, and compare the sum of forces in the bars with a hand calculation.

=== algo-contact-bond | Contact and slip – the method | contact penalty friction coulomb slip bond model code 2010 pile skin friction interface algorithm
> How parts press on each other, slide and lift, and how a bar slips in concrete or soil.

## Contact of surfaces {#contact algo contact}
The mesh is parted along the surface, so each side has its own nodes. Between them lies a thin elastic layer that only carries pressure:

$$p = k_n \delta, \quad k_n = 100 \frac{E}{h}, \quad |\tau| \le \mu p$$

where E belongs to the softer part and h is the size of its elements. The layer is stiff enough not to change the results visibly. A gap is taken up first. There is no cohesion, and sliding is small: a point keeps its partner on the other side. The stiffness of the layer and the proposed μ = 0.3 are assumptions of the author.

![Pressure only where the parts touch; sliding beyond μp](svg:contact)

## Slip of ribbed bars in concrete {#bond algo bond}
The bar gets its own nodes, joined with the solid by springs along its surface. The stress depends on the slip by fib Model Code 2010, Table 6.1-1, pull-out, mean values:

$$\tau = \tau_{max} (s/s_1)^{0.4}$$

up to s₁, then constant, then falling to the residual value. Splitting of the cover is not checked.

![The bond stress against the slip](svg:bond)

## Bars in soil {#soil algo bond slope}
The limit along the surface grows with the pressure on the bar:

$$\tau \le k (c + \sigma'_n \tan\varphi)$$

with k = 2/3 at first. For a pile you can add the resistance under the base, which works only in compression. The change of soil caused by making the pile is not included.

## Other pairs of materials {#own algo bond}
For any two materials you give the limit yourself: a constant part τ and a part μ that multiplies the pressure. The program names the pair of materials it found along the bar and uses the law for each pair separately.

## Forces along the bar {#forces algo bond bar results}
The stress on the surface is a continuous load along the bar, and the axial force follows from the equilibrium under it. A bar inside a solid weighs only the difference between its own weight and that of the material it replaces.

=== algo-large | Large displacements – the method | geometric nonlinearity corotational green strain second order p-delta snap through algorithm
> The equilibrium is written on the deformed structure.

## The description {#method algo large}
Each bar and plate carries its own frame that moves and turns with it; in that frame its strains stay small (the corotational method). Solids use Green's strains with the second Piola–Kirchhoff stresses. Rotations may be large. Loads keep their directions in space.

The tangent stiffness contains the effect of the present forces, $\mathbf{K}_T = \mathbf{K}_0 + \mathbf{K}_G$, so tension stiffens and compression softens the structure. This covers second-order effects (P–Δ and P–δ) completely.

![Axes that move with the element](svg:corot)

## Loss of stability {#stability algo large buckling}
When the tangent stiffness stops being positive, the equilibrium is unstable: the structure buckles or snaps through. The program stops there and gives the load reached. It does not follow the path behind that point.

No imperfections are added. A perfectly straight column carries the full Euler load, so give it a small bow or a side force.

## Sagging cables {#cables algo large}
A cable carries axial force only. A single straight cable loaded across finds its sag by itself, because without it there would be no equilibrium.

=== algo-stages | Stages of construction – the method | construction stage activation locked strain tension accumulation algorithm
> One model, in which every element starts to strain at the moment it is built.

## How a stage is solved {#method algo stages}
All stages share one mesh. Absent elements have no stiffness. Within a stage the load goes from the forces left by the previous one to the full loads of the present one:

$$\mathbf{F}(\lambda) = \mathbf{F}_{left} + \lambda (\mathbf{F}_{stage} - \mathbf{F}_{left})$$

Everything that changes in one stage changes together, in proportion to λ. When an element disappears, the force it carried is released onto the rest.

## The birth of an element {#birth algo stages}
An element measures its strains from the displacements at the moment it appears, so it starts without stress. New bars and plates continue the deformed part, tangent to it. New solids start at the place given in the model.

![A new segment continues the deflected part](svg:stages)

## Tension of cables and bars {#pull algo stages}
In the stage of tensioning the force is set and the bar has no stiffness of its own. Afterwards its length is locked and the force changes with the structure, so the next tensioned cable changes the earlier ones, as on a building site.

## Yielding, contact and slip {#nonlinear algo stages plastic contact bond}
They keep their history through all the stages. {Nośność graniczna} can be found after every stage.
