=== algo-rc | Slabs and walls – the method | reinforcement design sandwich wood armer crack width 7.3 deflection creep redistribution averaging algorithm pn-en 1992-1-1
> From the moments in every element to four layers of bars, with cracks and deflection.

## The forces of the design {#forces algo rc}
Every ultimate and serviceability combination is checked in every element. Three things happen to the forces first:

- moments over a column are averaged across a strip: the smaller of 3h and L/10, at least 2h (KTH 2012); inside the column its face decides,
- with δ below 1 the moments over the supports are redistributed: the slab there becomes softer and the model is solved again, so the forces stay in equilibrium,
- the tension of bars is shifted by al = d because of inclined cracks (6.2.2(5)).

## Required reinforcement {#required algo rc}
The section is a sandwich: two outer layers carry the moments and forces in the plane, including twisting, with concrete struts at 45°. For pure bending it is the well-known rule

$$m_{x,d} = m_x \pm |m_{xy}|, \quad m_{y,d} = m_y \pm |m_{xy}|$$

and the area follows from a rectangular stress block. Then come the minimum (9.3.1.1, and 9.6 for walls), the minimum for cracks (7.3.2), the crack width and the stress limits of 7.2. The largest decides, and the map {Co decyduje o zbrojeniu} says which.

![A slab as two layers carrying the moment](svg:layers)

## Crack width {#cracks algo rc crack}
For the quasi-permanent combination by 7.3.4:

$$w_k = s_{r,max} (\varepsilon_{sm} - \varepsilon_{cm})$$

The strains come from the cracked section divided into 40 layers, with the crack square to the largest tension; for cracks oblique to the bars the spacing follows (7.15). A face has a crack only where its own tension exceeds fctm, or where the crack goes through the whole slab.

## Deflection {#deflection algo rc deflection}
Each element gets a stiffness between the uncracked and the cracked state by (7.18):

$$\zeta = 1 - \beta \left(\frac{\sigma_{sr}}{\sigma_s}\right)^2, \quad \beta = 0.5$$

with creep by the effective modulus and with shrinkage (Annex B). The slab is solved again with these stiffnesses until they settle. The deflection is measured from the line between the supports of a span, as the code limits it, and not from the original level.

![The curvature adopted between the uncracked and the cracked state](svg:zeta)

## Walls {#walls algo rc}
The effective length follows Table 12.1 from the floors and cross walls of the model. Above λlim the nominal curvature method adds second-order moments in both directions, with an imperfection of l₀/400.

## Anchorage, edges and fire {#detail algo rc fire}
Your bars carry their full force only at the distance lbd from their end (8.4), linearly less before it. At edges the same holds from the edge, with hooks counted if you choose them. Fire is checked by Tables 5.4, 5.8 and 5.9 of PN-EN 1992-1-2.

## Basis of every quantity {#basis ref rc codes}
Numbers that depend on the slab are an example.

@@basis rc

=== algo-rc-punching | Punching and shear – the method | punching vrd,c control perimeter beta studs asw 6.4 6.2.2 algorithm pn-en 1992-1-1
> Control perimeters found from the geometry, the factor β from the moments, and studs laid by the rules of the code.

## The place and its force {#force algo punching}
The force is what the column and the support give to the slab at the node; for a column going through it is the difference between the floors. At ends and corners of walls, and at columns with beams, it is the shear of the slab along the perimeter.

## The check {#check algo punching}
$$v_{Ed} = \beta \frac{V_{Ed}}{u_1 d} \le v_{Rd,c} = \frac{0.18}{\gamma_C} k (100 \rho_l f_{ck})^{1/3} + 0.1 \sigma_{cp}$$

The perimeter u₁ lies 2d from the column. The program draws it round the real shape, goes to the free edges when this is shorter, and cuts out the part behind openings nearer than 6d. At the face of the column vEd must not exceed 0.4·ν·fcd.

β follows from the moments passed to the slab, expressions (6.39)–(6.46), or is the constant value of 6.4.3(6). For walls it is the most loaded part of the perimeter divided by the mean.

![The control perimeter and the reinforcement around a column](svg:punching)

## Studs and stirrups {#studs algo punching shear}
$$v_{Rd,cs} = 0.75 v_{Rd,c} + 1.5 \frac{d}{s_r} \frac{A_{sw} f_{ywd,ef}}{u_1 d} \le 1.5 v_{Rd,c}$$

The first perimeter lies between 0.3d and 0.5d, the next at most 0.75d apart, as far as the concrete alone is enough (1.5d inside the outer perimeter). Studs are counted as vertical stirrups; the higher resistances of technical approvals are not used.

## Shear away from columns {#shear algo shear}
The main shear $v = \sqrt{v_x^2 + v_y^2}$ is compared with vRd,c (6.2.2), with the bars in tension along its direction. The force is a mean over a width of 4d across the flow of shear (an assumption of the author), because peaks at single points of an elastic slab have no physical meaning. Nearer than d to a support only the struts are checked. Stirrups follow (6.8) and 9.3.2.

=== algo-rc-bars | Beams and columns – the method | biaxial bending stirrups strut angle cot theta torsion nominal curvature second order slenderness algorithm pn-en 1992-1-1
> The exact section with its bars, shear by the truss, and second-order effects in columns.

## Bending with axial force {#bending algo rcbar}
Strains are linear over the section, concrete follows the parabola–rectangle diagram, and steel yields without hardening. N acts together with both moments. Beams are designed in every section along their length, columns with one layout per storey.

## Shear and torsion {#shear algo rcbar}
When VRd,c is not enough, a truss carries the force:

$$V_{Rd,s} = \frac{A_{sw}}{s} z f_{ywd} \cot\theta, \quad 1 \le \cot\theta \le 2$$

The program takes the flattest struts the concrete can bear. The additional tension 0.5·V·cot θ is added to the longitudinal bars. Torsion acts on an equivalent thin-walled section; the uses of the struts by shear and torsion add up.

![The truss in a beam](svg:truss)

## Columns {#columns algo rcbar}
Above λlim = 20·A·B·C/√n the nominal curvature method gives

$$M_{Ed} = M_{0Ed} + N_{Ed} (e_i + e_2), \quad e_2 = \frac{1}{r} \frac{l_0^2}{c}$$

with an imperfection eᵢ = l₀/400. In a building that can sway the second-order moment acts at the ends, too.

![The parts of the moment in a slender column](svg:column2)

## Cracks and deflection {#service algo rcbar crack deflection}
The same formulas as for [slabs](algo-rc#cracks), in every section. The deflection is the double integral of the mean curvature between the supports, which the program finds in the model. The forces stay those of the elastic model.

## Basis of every quantity {#basis ref rcbar codes}
@@basis rcb

=== algo-steel | Steel – the method | class of section interaction kij annex b lateral torsional mcr chi effective width algorithm pn-en 1993-1-1 1993-1-3
> Class of the section, resistance, stability and deflection in every section and combination.

## The section {#section algo steel}
The class is found for the forces of each combination. Classes 1 and 2 use plastic, class 3 elastic, class 4 effective properties (PN-EN 1993-1-5). The use is found as the number by which all the forces could grow together to reach the limit; its inverse is shown. Above half the shear resistance the bending resistance is reduced.

## Buckling of a bar {#buckling algo steel buckling}
$$N_{b,Rd} = \chi \frac{A f_y}{\gamma_{M1}}, \quad \bar{\lambda} = \sqrt{\frac{A f_y}{N_{cr}}}$$

with the curves of Table 6.2. Ncr follows from the [buckling lengths](algo-buckling#lengths); torsional and torsional-flexural buckling are checked, too.

![The buckling curves of PN-EN 1993-1-1, Fig. 6.4](svg:chi)

## Lateral-torsional buckling {#ltb algo steel}
χLT follows 6.3.2.3 with $\bar{\lambda}_{LT,0} = 0.4$ and β = 0.75 for I sections and the general method for others. The critical moment Mcr is found by the energy method from the real diagram of moments between the places held, with the position of the load on the section.

## Bending with compression {#interaction algo steel}
Expressions (6.61) and (6.62) with the factors kij of Annex B (method 2). In a structure that sways Cm = 0.9.

## Cold-formed sections {#cold algo steel}
The effective section is found by iteration: effective widths of the walls (local buckling) and a reduced thickness of the lip (distortional buckling). Bending with compression:

$$\left(\frac{N_{Ed}}{N_{b,Rd}}\right)^{0.8} + \left(\frac{M_{Ed}}{M_{b,Rd}}\right)^{0.8} \le 1$$

## Basis of every quantity {#basis ref steel codes}
@@basis steel

=== algo-timber | Timber – the method | kmod kdef km kcrit kc charring reduced section algorithm pn-en 1995-1-1 1995-1-2
> Strength depending on the time of the load and the humidity, stability, creep and fire.

## Strength {#strength algo timber}
$$f_d = k_{mod} \frac{f_k}{\gamma_M}$$

kmod is that of the shortest load in the combination. Because a combination of long loads alone has a smaller kmod, each one is checked also without its shorter loads.

## Bending, axial force and shear {#section algo timber}
Expressions 6.2.3 and 6.2.4 with km = 0.7 for rectangles. Shear uses the width reduced by kcr for cracks. Shear with torsion has no expression in the code; the program uses $\tau_{tor}/(k_{shape} f_{v,d}) + (\tau_d/f_{v,d})^2 \le 1$.

## Stability {#stability algo timber buckling}
kc by 6.3.2 from the [buckling lengths](algo-buckling#lengths); kcrit by 6.3.3 from the critical stress found with the real diagram of moments.

## Deflection {#deflection algo timber deflection}
$$w_{fin} = w_G (1 + k_{def}) + w_{Q,1} (1 + \psi_2 k_{def}) + \sum w_{Q,i} (\psi_0 + \psi_2 k_{def})$$

## Fire {#fire algo timber fire}
The section loses $d_{ef} = \beta_n t + k_0 \cdot 7$ mm from each exposed side. The rest is checked with the strength of the 20 % fractile and the forces multiplied by ηfi.

![The section after a fire](svg:charring)

## Basis of every quantity {#basis ref timber codes}
@@basis timber
