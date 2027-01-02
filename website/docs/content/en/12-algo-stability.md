=== algo-buckling | Buckling and vibrations – the method | eigenvalue geometric stiffness critical load factor alpha cr natural frequency mass matrix lanczos algorithm
> Two eigenvalue problems on the same stiffness matrix.

## Buckling {#buckling algo buckling}
The forces of a case or a combination give the geometric stiffness $\mathbf{K}_G$ – the effect of axial forces on bending. The multiplier of the load at which the structure loses its stiffness follows from

$$(\mathbf{K} + \alpha_{cr} \mathbf{K}_G) \mathbf{v} = \mathbf{0}$$

The smallest multipliers are found by the block Lanczos method. Bars, plates and solids all take part, so plates may buckle locally. Forces come from linear statics; for a nonlinear model from the state of the combination, with slack cables left out.

## Vibrations {#modal algo modal}
$$(\mathbf{K} - \omega^2 \mathbf{M}) \mathbf{v} = \mathbf{0}, \quad f = \frac{\omega}{2\pi}$$

The matrix of mass contains the elements and the loads acting downwards, divided by g = 9.81 m/s² and multiplied by the factors you gave. Damping is not included, and the stiffness is the initial one.

## Buckling lengths of bars {#lengths algo buckling steel timber}
For each ultimate combination the buckling shapes of the whole structure are found. A bar takes part in a shape when its own force does at least 10 % of the work of its bending (an assumption of the author). Then

$$L_{cr} = \pi \sqrt{\frac{EI}{\alpha_{cr} N}}$$

A shape in which the ends of the bar move sideways gives a length of any size. In the others the length is limited to the distance of the places that hold the bar. A factor you type replaces all this and multiplies that distance.

![The buckling length depends on the fixing and the sway of the ends](svg:lcr)

=== algo-fields | Heat and water – the method | heat equation conduction convection radiation fourier darcy permeability free surface phreatic line transient algorithm
> One equation describes the flow of heat and of water; only the quantities differ.

## Heat {#heat algo heat temperature}
$$\rho c \frac{\partial T}{\partial t} = \nabla \cdot (\lambda \nabla T) + Q$$

On the surface heat is exchanged by $q = h (T_a - T)$, and with an emissivity also by radiation, $q = \varepsilon \sigma (T_a^4 - T^4)$ in kelvins. λ and c come from PN-EN ISO 10456 or from you, and do not change with the temperature. Plates have a temperature on both faces, so a difference through the thickness is seen.

In time the program uses an implicit method of the second order with two stages (SDIRK2), stable for any step.

![The temperature in a wall with a balcony slab](heat)

## Water in the ground {#seep algo water}
Steady flow by Darcy's law:

$$\nabla \cdot (k \nabla h) = 0, \quad h = z + \frac{p}{\gamma_w}$$

with γw = 10 kN/m³. Where the pressure is negative, the soil is above the water and its permeability is reduced to a thousandth. So the free surface appears by itself on a fixed mesh. A face where water may leave has p = 0 as long as water flows out, and is closed elsewhere. Flow in time and the capillary zone are not followed.

![The water head and the free surface in a dam](seep)

## Action on the structure {#action algo loads heat water}
A temperature gives free strains $\alpha \Delta T$; the stresses come from what holds the structure. The pressure of water acts as a force in the soil, and the stresses shown are effective: $\sigma' = \sigma + p$, with tension positive.

=== algo-slope | Slopes – the method | strength reduction finite element bishop simplified circular slip factor of safety water pore pressure algorithm
> Two independent methods for one factor of safety.

## Reduction of strength {#srm algo slope}
The section is divided into triangles with six nodes, in plane strain, with the Mohr–Coulomb soil. The strength is divided by a growing F (c/F, tan φ/F) until no equilibrium exists; that F is the factor of safety. The shape of the slide is not assumed – it comes out as the band where the soil yields. Soil with ψ < φ is solved as described in [Yielding of soil](algo-nonlinear#mohr).

## Bishop's method {#bishop algo slope}
Independently, the program looks for the worst circle by the simplified method of Bishop:

$$F = \frac{\sum [c b + (W - u b) \tan\varphi] / m_\alpha}{\sum W \sin\alpha}, \quad m_\alpha = \cos\alpha + \frac{\sin\alpha \tan\varphi}{F}$$

It checks a grid of circles through two points of the surface and then improves the worst one. A difference between the methods larger than 10 % is reported: usually the real slide is not a circle, or it is a thin one at the surface.

![The slip circle divided into slices](svg:bishop)

## Water {#water algo slope water}
Under the water table the soil has its saturated weight, and the pressure in the pores is γw times the depth below the table. Water standing above the ground presses on it. Undrained layers use total stresses and cᵤ. The flow of water is not taken from the seepage analysis here.

## Nails, geosynthetics and anchors {#ties algo slope}
The tension at a place is limited by the strength and by pulling out from both ends; an anchor and a nail with a head are held at the surface. For a geosynthetic the pull-out resistance is $2 k (\sigma'_v \tan\varphi + c)$ per metre, k = 0.67 if not given (an assumption of the author).

## Eurocode 7 {#ec7 algo slope}
Design approach 3 with the sets A2 + M2 + R3: tan φ and c divided by 1.25, cᵤ by 1.4, variable loads multiplied by 1.3. The worst GEO combination is found with Bishop's method, then checked with both; the smaller factor must be at least 1.
