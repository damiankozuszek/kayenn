=== algo-rc | Slabs and walls – the method | reinforcement design sandwich wood armer crack width 7.3 deflection creep redistribution averaging algorithm pn-en 1992-1-1
> This chapter describes the design of reinforced concrete slabs and walls to PN-EN 1992-1-1 with the Polish National Annex: the design forces, the required reinforcement, crack widths, deflection of the cracked slab, second-order effects in walls, anchorage and fire.

## Scope and notation {#scope ref rc}
The design is carried out in every finite element, for two perpendicular directions of bars x, y and two faces of the slab, giving four layers of reinforcement [@ec2].

^ Notation
| Symbol | Unit | Meaning |
| --- | --- | --- |
| $m_x$, $m_y$, $m_{xy}$ | kNm/m | bending and twisting moments in the directions of the bars |
| $n_x$, $n_y$, $n_{xy}$ | kN/m | in-plane forces |
| $h$, $d$ | m | slab thickness and effective depth |
| $A_s$ | mm²/m | area of reinforcement per unit width |
| $f_{ck}$, $f_{cd}$ | MPa | characteristic and design compressive strength of concrete |
| $f_{yk}$, $f_{yd}$ | MPa | characteristic and design yield strength of steel |
| $f_{ctm}$ | MPa | mean tensile strength of concrete |
| $w_k$ | mm | design crack width |

^ Partial factors (2.4.2.4 with the National Annex)
| Situation | $\gamma_C$ | $\gamma_S$ |
| --- | --- | --- |
| persistent and transient | 1.4 | 1.15 |
| accidental | 1.2 | 1.0 |

The design strength of concrete is $f_{cd} = \alpha_{cc} f_{ck} / \gamma_C$ with $\alpha_{cc} = 1.0$.

^ Sequence of calculation
| Step | Result |
| --- | --- |
| 1 | forces of all combinations, averaged at supports and, on request, redistributed |
| 2 | reinforcement for the ultimate limit states |
| 3 | shift of the tensile force caused by shear |
| 4 | minimum reinforcement |
| 5 | increase of the area until crack widths and stresses are within their limits |
| 6 | punching, shear, deflection and fire for the adopted reinforcement |

## Design forces {#forces algo rc}
Forces in the finite elements are transformed to the directions of the bars. Three operations precede the design.

**Averaging over supports.** In an elastic slab the moment over a point support grows without limit as the mesh is refined. The moments $m_x$ and $m_y$ are therefore averaged over a strip perpendicular to the bars, of width
$$b_w = \max(\min(3h, L/10), 2h)$$ {bw}
where $L$ is the span [@pacoste]. Within the outline of a column the value at its face is used (5.3.2.2(3)). Another width, or none, can be set by the user.

**Redistribution.** If a redistribution coefficient $\delta < 1$ is given, support moments in the ultimate limit states are reduced to $\delta$ times the elastic value. The stiffness of the support zones is lowered and the model is solved again, so that the redistributed forces remain in equilibrium with the load. The limit follows 5.5(4):
$$\delta \ge k_1 + k_2 \frac{x_u}{d}, \quad \delta \ge 0.7$$ {delta}
with $k_1 = 0.44$ and $k_2 = 1.25$ for concrete up to C50/60.

**Shift of the tensile force.** Inclined cracks increase the tension in the bars. The required tensile force is shifted along the bars by $a_l = d$ in both directions (6.2.2(5)). The peak values remain unchanged; only the length over which bars are needed increases.

## Required reinforcement {#required algo rc}
The section is treated as a sandwich (Annex F; Annex LL of PN-EN 1992-2). Two outer layers carry the moments and in-plane forces as membranes, and concrete struts inclined at 45° carry the in-plane shear of each layer.

![A slab as two layers carrying the moment](svg:layers)

With $z$ denoting the lever arm, the tension to be carried by the bars of one layer in the direction x is
$$f_x = \frac{n_x}{2} \pm \frac{m_x}{z} + \left|\frac{n_{xy}}{2} \pm \frac{m_{xy}}{z}\right|$$ {layer}
and analogously in y. In the absence of in-plane forces this reduces to the well-known relations of Wood and Armer:
$$m_{x,d} = m_x \pm |m_{xy}|, \quad m_{y,d} = m_y \pm |m_{xy}|$$ {armer}
The area follows from the equilibrium of the section with a rectangular stress block (3.1.7(3)). For concrete up to C50/60 and bending alone
$$\mu = \frac{m_d}{b d^2 f_{cd}}, \quad \omega = 1 - \sqrt{1 - 2\mu}, \quad A_s = \omega b d \frac{f_{cd}}{f_{yd}}$$ {as}
The diagonal compression in the concrete is limited to $\nu f_{cd}$.

*Example.* Slab with $d$ = 170 mm, concrete C30/37 ($f_{cd}$ = 21.4 MPa), steel B500 ($f_{yd}$ = 435 MPa), $m_x$ = 50 and $m_{xy}$ = 10 kNm/m. Equation (@armer) gives $m_{x,d}$ = 60 kNm/m; hence $\mu = 0.060/(0.17^2 · 21.4) = 0.097$, $\omega = 0.102$ and $A_s$ = 856 mm²/m, e.g. bars φ12 every 130 mm (870 mm²/m).

## Minimum reinforcement {#minimum algo rc}
^ Detailing rules included in the required reinforcement
| Requirement | Value | Clause |
| --- | --- | --- |
| minimum in slabs | $0.26 f_{ctm}/f_{yk} · d$, at least $0.0013 d$ | 9.3.1.1, 9.2.1.1 |
| maximum | $0.04 A_c$ | 9.2.1.1 |
| transverse bars | 20 % of the main reinforcement | 9.3.1.1(2) |
| spacing, main bars | 3h, at most 400 mm | 9.3.1.1(3) |
| spacing, transverse bars | 3.5h, at most 450 mm | 9.3.1.1(3) |
| walls, vertical bars | $0.002 A_c$ | 9.6.2 |
| walls, horizontal bars | 25 % of the vertical, at least $0.001 A_c$ | 9.6.3 |

Where cracks are to be limited, the reinforcement must also take over the tension released at the formation of a crack (7.3.2):
$$A_{s,min} \sigma_s = k_c k f_{ct,eff} A_{ct}$$ {asmin}
The map {Co decyduje o zbrojeniu} shows which requirement was decisive in every place.

## Crack width {#cracks algo rc crack}
The crack width is determined for the quasi-permanent combination according to 7.3.4:
$$w_k = s_{r,max} (\varepsilon_{sm} - \varepsilon_{cm})$$ {wk}
The mean difference of strains accounts for the concrete in tension between cracks:
$$\varepsilon_{sm} - \varepsilon_{cm} = \frac{1}{E_s} \left(\sigma_s - k_t \frac{f_{ct,eff}}{\rho_{p,eff}} (1 + \alpha_e \rho_{p,eff})\right) \ge 0.6 \frac{\sigma_s}{E_s}$$ {esm}
where $k_t$ = 0.4 for long-term loads, and the maximum crack spacing is
$$s_{r,max} = 3.4 c + 0.425 k_1 k_2 \frac{\phi}{\rho_{p,eff}}$$ {srmax}
Here $c$ is the cover, $\phi$ the bar diameter, $\rho_{p,eff}$ the reinforcement ratio of the effective tension area, $k_1$ = 0.8 for ribbed bars, and $k_2$ depends on the strain distribution. For bars spaced wider than $5(c + \phi/2)$ the spacing of cracks is $1.3(h - x)$.

The steel stress $\sigma_s$ is calculated in the cracked section, divided into 40 layers through the thickness, with the crack perpendicular to the largest tensile strain. If the crack is oblique to the bars, expression (7.15) combines the spacings of both directions.

The program increases the area until $w_k$ is within the limit given by the user. A crack is assumed on a face only if its own tension exceeds $f_{ctm}$ or if the crack passes through the whole thickness. The stresses are limited at the same time (7.2): steel to $0.8 f_{yk}$ and concrete to $f_{ck}$ in the characteristic combination, concrete to $0.45 f_{ck}$ in the quasi-permanent one.

## Deflection {#deflection algo rc deflection}
Cracking can increase the deflection of a slab several times, so the slab is analysed again with the stiffness of its cracked state. Each element receives a flexibility intermediate between the uncracked state (I) and the fully cracked state (II), by expressions (7.18) and (7.19):
$$\alpha = \zeta \alpha_{II} + (1 - \zeta) \alpha_I, \quad \zeta = 1 - \beta \left(\frac{\sigma_{sr}}{\sigma_s}\right)^2$$ {zeta}
where $\sigma_{sr}$ is the steel stress at the moment of cracking and $\beta$ = 0.5 for long-term loads. The coefficient is shown in (@fig:zeta).

![The curvature adopted between the uncracked and the cracked state](svg:zeta)

Long-term effects enter through the effective modulus and the curvature caused by shrinkage (7.4.3(5), (6)):
$$E_{c,eff} = \frac{E_{cm}}{1 + \varphi(\infty, t_0)}, \quad \frac{1}{r_{cs}} = \varepsilon_{cs} \alpha_e \frac{S}{I}$$ {creep}
The creep coefficient and the shrinkage strain follow Annex B and 3.1.4. An area is considered cracked if the characteristic combination cracked it, because a crack does not heal when the load decreases.

The stiffness depends on the moments and the moments on the stiffness. The solution is therefore repeated until both agree. The result is measured from the line joining the supports of the span, in accordance with the definition of deflection in the code, and not from the original position. The program finds the spans; additional ones can be indicated.

## Walls {#walls algo rc}
The effective length of a wall is $l_0 = \beta l$, with $\beta$ from Table 12.1 [@ec2]. The program recognises floors and cross walls in the model.

^ Coefficient β (12.6.5.1)
| Restraint | β |
| --- | --- |
| top and bottom edge | 1.0 |
| three edges | $1 / (1 + (l/3b)^2)$ |
| four edges, $b \ge l$ | $1 / (1 + (l/b)^2)$ |
| four edges, $b < l$ | $b / 2l$ |
| cantilever | 2.0 |

Here $l$ is the height and $b$ the length of the wall. If the slenderness $\lambda = l_0 \sqrt{12} / h$ exceeds
$$\lambda_{lim} = \frac{20 A B C}{\sqrt{n}}, \quad n = \frac{N_{Ed}}{A_c f_{cd}}$$ {lamlim}
the nominal curvature method (5.8.8) adds the moment $N_{Ed} e_2$, in both directions in turn; here $B$ = 1.1 and $C$ = 0.7. The imperfection $e_i = l_0/400$ is taken into account at any slenderness. The factor $K_r$ is taken as 1, on the safe side.

## Anchorage, edges and fire {#detail algo rc fire}
A bar given by the user carries its full force only at the distance $l_{bd}$ from its end; over this length the force grows linearly (8.4, 9.2.1.3(3)):
$$l_{bd} = \alpha_1 \alpha_2 \frac{\phi}{4} \frac{f_{yd}}{f_{bd}}, \quad f_{bd} = 2.25 \eta_1 \eta_2 f_{ctd}$$ {lbd}
where $\eta_1$ = 0.7 for poor bond conditions, that is, for the top bars of slabs thicker than 250 mm and for horizontal bars of walls. At the edges of the slab and its openings the same rule applies from the edge, with the effect of hooks if they are provided.

*Example.* For a straight bar φ12 of B500 steel in C30/37 concrete, $f_{ctd} = 2.0/1.4 = 1.43$ MPa and $f_{bd}$ = 3.21 MPa in good conditions; hence $l_{bd} = (12/4) · 435/3.21 = 406$ mm with $\alpha_1 = \alpha_2 = 1$.

Fire resistance is verified with the tabulated data of [@ec2-fire]: the thickness and the axis distance of the bars from the heated face are compared with Tables 5.4 (walls), 5.8 and 5.9 (slabs).

## What is not checked {#limits limit rc}
- half of the span reinforcement extended to the end supports (9.3.1.2),
- transverse reinforcement at laps of bars with φ ≥ 20 mm (8.7.4.1),
- length of top bars of continuous slabs and the 20 % of continuous top bars of flat slabs from REI 90,
- the ratio of adjacent spans from 0.5 to 2 required for redistribution.

These items remain to be verified by the designer.

## Basis of every quantity {#basis ref rc codes}
Values that depend on the slab are examples.

@@basis rc

=== algo-rc-punching | Punching and shear – the method | punching vrd,c control perimeter beta studs asw 6.4 6.2.2 algorithm pn-en 1992-1-1
> This chapter describes the verification of slabs for punching at columns, walls and concentrated loads, the design of studs and stirrups, and the verification of shear away from supports.

## The place and its force {#force algo punching}
The program finds the places of punching itself: columns, point supports, ends and corners of walls, and concentrated loads. The force $V_{Ed}$ is the force transferred to the slab at the node. For a column continuing above the slab it equals the difference between the column forces below and above. The load acting inside the control perimeter is not subtracted, which is on the safe side.

At ends and corners of walls, and at columns with beams, part of the force reaches the support directly. The force is then integrated from the shear forces of the slab along the control perimeter.

## The check {#check algo punching}
The basic control perimeter $u_1$ lies at the distance $2d$ from the loaded area (6.4.2). It is constructed around the actual shape of the support, extended to free edges where this gives a shorter perimeter, and reduced by the part shaded by openings closer than $6d$.

![The control perimeter and the reinforcement around a column](svg:punching)

Two conditions are verified. At the face of the column:
$$\frac{\beta V_{Ed}}{u_0 d} \le v_{Rd,max} = 0.4 \nu f_{cd}, \quad \nu = 0.6 \left(1 - \frac{f_{ck}}{250}\right)$$ {vmax}
and on the control perimeter, for a slab without shear reinforcement:
$$v_{Ed} = \beta \frac{V_{Ed}}{u_1 d} \le v_{Rd,c} = \frac{0.18}{\gamma_C} k (100 \rho_l f_{ck})^{1/3} + 0.1 \sigma_{cp}$$ {vrdc}
where $k = 1 + \sqrt{200/d} \le 2$ with $d$ in millimetres, $\rho_l = \sqrt{\rho_x \rho_y} \le 0.02$ is the ratio of the tension reinforcement and $\sigma_{cp}$ the mean compressive stress in the slab. The first term is not less than $0.035 k^{3/2} \sqrt{f_{ck}}$.

## Eccentricity of the load {#beta algo punching}
The moment $M_{Ed}$ transferred between the slab and the column makes the distribution of shear along the perimeter uneven, which is expressed by the factor $\beta$ (6.4.3):
$$\beta = 1 + k \frac{M_{Ed}}{V_{Ed}} \frac{u_1}{W_1}, \quad W_1 = \int_0^{u_1} |e| dl$$ {beta}
where $e$ is the distance of the length $dl$ from the axis of the moment and $k$ depends on the proportions of the column (Table 6.1). For edge and corner columns expressions (6.44)–(6.46) apply.

^ Constant values, which can be selected instead (6.4.3(6))
| Column | β |
| --- | --- |
| internal | 1.15 |
| at an edge | 1.4 |
| at a corner | 1.5 |

For ends and corners of walls the code gives no value. The factor is the ratio of the largest to the mean shear in the sectors of the perimeter, or the constant 1.35 and 1.20 of the German annex.

*Example.* Internal column 400 × 400 mm, slab with $d$ = 210 mm, C30/37, $\rho_l$ = 0.5 %, $V_{Ed}$ = 600 kN, β = 1.15. The perimeter is $u_1 = 4 · 400 + 2 \pi · 420 = 4239$ mm and $v_{Ed} = 1.15 · 600000 / (4239 · 210) = 0.775$ MPa. With $k$ = 1.976 the resistance is $v_{Rd,c} = 0.1286 · 1.976 · 15^{1/3} = 0.627$ MPa. Shear reinforcement is therefore necessary; since $0.775 < 1.5 · 0.627 = 0.940$ MPa, it can be designed without changing the thickness.

## Studs and stirrups {#studs algo punching shear}
With shear reinforcement the resistance is (6.52):
$$v_{Rd,cs} = 0.75 v_{Rd,c} + 1.5 \frac{d}{s_r} \frac{A_{sw} f_{ywd,ef}}{u_1 d} \le 1.5 v_{Rd,c}$$ {vrdcs}
where $A_{sw}$ is the area of one perimeter of reinforcement, $s_r$ the radial spacing and $f_{ywd,ef} = 250 + 0.25 d \le f_{ywd}$ [MPa], with $d$ in millimetres.

^ Arrangement of the reinforcement (9.4.3)
| Distance | Value |
| --- | --- |
| first perimeter from the face of the column | 0.3d–0.5d |
| spacing of perimeters | at most 0.75d |
| tangential spacing inside the control perimeter | at most 1.5d |
| tangential spacing outside the control perimeter | at most 2d |
| last perimeter from the outer perimeter $u_{out}$ | at most 1.5d |
| number of perimeters | at least 2 |

The reinforcement continues up to the perimeter on which the concrete alone is sufficient, $u_{out} = \beta V_{Ed} / (v_{Rd,c} d)$. Where the geometry allows, the program proposes the layout itself. Studs are calculated as vertical stirrups; the higher resistances given in the technical assessments of individual products are not used. If the limit $1.5 v_{Rd,c}$ is exceeded, the smallest sufficient slab thickness is reported.

In the example above, (@vrdcs) requires $A_{sw}/s_r$ = 2.85 mm²/mm, i.e. 427 mm² per perimeter at $s_r$ = 150 mm. The largest tangential spacing, 315 mm, requires 14 studs on the perimeter $u_1$, so spacing governs their number.

## Shear away from columns {#shear algo shear}
The principal shear force and its direction are
$$v = \sqrt{v_x^2 + v_y^2}, \quad \tan \theta = \frac{v_y}{v_x}$$ {princ}
It is compared with the resistance $v_{Rd,c}$ of 6.2.2, in which the ratio of the tension reinforcement in the direction of the force is $\rho_l = \rho_x \cos^2\theta + \rho_y \sin^2\theta$. Values at single points of an elastic slab depend on the mesh, so the force is averaged over the width $4d$ perpendicular to its direction (an assumption of the program's author).

At a distance smaller than $d$ from the face of a support only the compression struts are verified (6.2.1(8)). Where the concrete is not sufficient, stirrups follow from (6.8), with minimum reinforcement and spacing by 9.3.2. Slabs thinner than 200 mm cannot have shear reinforcement.

=== algo-rc-bars | Beams and columns – the method | biaxial bending stirrups strut angle cot theta torsion nominal curvature second order slenderness algorithm pn-en 1992-1-1
> This chapter describes the design of reinforced concrete beams and columns of rectangular and circular section: biaxial bending with axial force, shear, torsion, second-order effects, cracking and deflection.

## Scope {#scope ref rcbar}
^ Design procedure
| Quantity | Beam | Column |
| --- | --- | --- |
| sections | along the whole length, every station of the model | one layout of bars per storey |
| forces | $N$, $M_y$, $M_z$, $V_y$, $V_z$, $T$ of each combination | as in beams, with second-order moments |
| longitudinal bars | bottom and top, shift of the tensile force | symmetrical or given by the user |
| transverse bars | stirrups with variable spacing | hoops, denser at the ends of the storey |
| serviceability | cracks, stresses, deflection | cracks, stresses |

Partial factors and strengths are the same as for [slabs](algo-rc#scope).

## Bending with axial force {#bending algo rcbar}
The strain distribution over the section is linear:
$$\varepsilon(y, z) = \varepsilon_0 + \kappa_y z + \kappa_z y$$ {strain}
Concrete in compression follows the parabola–rectangle diagram (3.1.7(1)), for concrete up to C50/60
$$\sigma_c = f_{cd} \left(1 - \left(1 - \frac{\varepsilon_c}{0.002}\right)^2\right), \quad \varepsilon_c \le 0.002$$ {parabola}
and $\sigma_c = f_{cd}$ up to the strain 0.0035. Concrete in tension is neglected, and steel yields at $f_{yd}$ without hardening. The resistance is reached when either material attains its limiting strain.

The three unknowns of (@strain) are found from the equilibrium of $N$, $M_y$ and $M_z$ simultaneously, on the exact shape of the section with its actual bars. Biaxial bending is therefore not replaced with an approximate interaction formula. The eccentricity of a compressive force is not less than $h/30$ and 20 mm (6.1(4)).

In beams the required tensile force is increased by the effect of shear, $\Delta F_{td} = 0.5 V_{Ed} \cot\theta$, but not above its value for the largest moment (6.2.3(7)).

## Shear and torsion {#shear algo rcbar}
Without calculated stirrups the resistance is $V_{Rd,c}$ by (6.2). If it is insufficient, the whole force is carried by a truss with compression struts inclined at the angle $\theta$:
$$V_{Rd,s} = \frac{A_{sw}}{s} z f_{ywd} \cot\theta, \quad V_{Rd,max} = \frac{\alpha_{cw} b_w z \nu_1 f_{cd}}{\cot\theta + \tan\theta}$$ {vrds}
with $z = 0.9 d$ and $1 \le \cot\theta \le 2$ in accordance with the National Annex. The program adopts the largest $\cot\theta$ for which the struts remain within $V_{Rd,max}$, because this requires the fewest stirrups.

![The truss in a beam](svg:truss)

*Example.* Beam with $b_w$ = 300 mm, $d$ = 450 mm, C30/37, $V_{Ed}$ = 200 kN. With $\cot\theta$ = 2 the struts carry $V_{Rd,max}$ = 550 kN, and the required area is $A_{sw}/s = 200000 / (405 · 435 · 2) = 0.57$ mm²/mm: two-legged stirrups φ8 (101 mm²) every 175 mm.

Torsion is carried by an equivalent thin-walled section with the area $A_k$ enclosed by the centre line of the walls. The shear flow $T_{Ed}/(2 A_k)$ gives the additional stirrups and longitudinal bars (6.3.2). The compression struts must satisfy
$$\frac{T_{Ed}}{T_{Rd,max}} + \frac{V_{Ed}}{V_{Rd,max}} \le 1$$ {tv}

## Columns {#columns algo rcbar}
Second-order effects are neglected if the slenderness does not exceed the limit (5.13N):
$$\lambda_{lim} = \frac{20 A B C}{\sqrt{n}}, \quad A = \frac{1}{1 + 0.2 \varphi_{ef}}, \quad B = 1.1, \quad C = 1.7 - r_m$$ {lim}
where $r_m$ is the ratio of the end moments, $C$ = 0.7 in sway structures, and $\varphi_{ef}$ the effective creep coefficient. Above the limit the nominal curvature method applies (5.8.8):
$$M_{Ed} = M_{0Ed} + N_{Ed} (e_i + e_2), \quad e_2 = \frac{1}{r} \frac{l_0^2}{10}, \quad \frac{1}{r} = K_r K_\varphi \frac{f_{yd}}{0.45 d E_s}$$ {e2}
with the imperfection $e_i = l_0/400$, $K_r$ depending on the axial force and $K_\varphi$ on creep.

![The parts of the moment in a slender column](svg:column2)

In a braced structure the second-order moment acts in the middle of the storey; in a structure that can sway it acts also at the ends. The structure is treated as sway if it is marked so or if $l_0$ exceeds the length of the column. The imperfection is applied in one direction at a time, the less favourable one (5.8.9(2)). The effective length is given by the user as a multiple of the storey height.

*Example.* Column 400 × 400 mm, C30/37, $N_{Ed}$ = 1000 kN, $l_0$ = 4.0 m. Here $\lambda = 4.0/0.1155 = 34.6$ and $n = 1000/(0.16 · 21430) = 0.29$; for $A$ = 0.7 and $C$ = 0.7 the limit is 20.0, so second-order effects have to be included.

## Detailing {#detail algo rcbar}
^ Detailing rules
| Requirement | Beams | Columns |
| --- | --- | --- |
| minimum longitudinal reinforcement | $0.26 f_{ctm}/f_{yk} b d$ and $0.0013 b d$ | $0.10 N_{Ed}/f_{yd}$ and $0.002 A_c$ |
| maximum longitudinal reinforcement | $0.04 A_c$ | $0.04 A_c$ |
| minimum stirrups | $\rho_w = 0.08 \sqrt{f_{ck}}/f_{yk}$ | – |
| largest spacing of stirrups | $0.75 d$ | $20\phi$, the smaller side, 400 mm; 0.6 of that near the ends |

Recommendations that the code expresses with “should”, such as the number of legs in a wide beam, can be switched off; the report lists them.

## Cracks and deflection {#service algo rcbar crack deflection}
Crack widths follow [the same expressions as in slabs](algo-rc#cracks), applied in every section. The deflection is obtained by integrating the mean curvature twice along the beam:
$$w(x) = \int_0^x \int_0^\xi \frac{1}{r_m(\eta)} d\eta d\xi + C_1 x + C_2$$ {defl}
where the constants follow from zero deflection at the supports of the span. The mean curvature is intermediate between the uncracked and the cracked state by (7.18) and includes creep and shrinkage. Supports are columns, walls, supports of the model and cross beams recognised by the program. The internal forces are not redistributed after cracking.

## What is not checked {#limits limit rcbar}
Joints and bearing areas, laps, longitudinal shear between a rib and its slab, mandrel diameters and fire are not checked. A rib under a slab is designed as a rectangle for its own forces $N$ and $M$; the slab contributes through the model and not through an effective width.

## Basis of every quantity {#basis ref rcbar codes}
@@basis rcb

=== algo-steel | Steel – the method | class of section interaction kij annex b lateral torsional mcr chi effective width algorithm pn-en 1993-1-1 1993-1-3
> This chapter describes the verification of steel members to PN-EN 1993-1-1 with the Polish National Annex: classification, resistance of sections, flexural, torsional and lateral-torsional buckling, interaction, cold-formed sections and deflection.

## Scope and procedure {#scope ref steel}
Every ultimate combination is verified in every station along the bar [@ec3]. The largest utilisation, with its combination and place, is the result for the bar.

^ Procedure for one member
| Step | Verification | Clause |
| --- | --- | --- |
| 1 | class of the section for the forces of the combination | 5.5 |
| 2 | resistance: $N$, $M_y$, $M_z$, $V_y$, $V_z$, $T$ jointly | 6.2 |
| 3 | buckling lengths and critical forces | 5.2.2(8), 6.3.1 |
| 4 | critical moment and lateral-torsional buckling | 6.3.2 |
| 5 | interaction of compression and bending | 6.3.3, Annex B |
| 6 | shear buckling of slender webs | PN-EN 1993-1-5, 5 |
| 7 | deflection in the characteristic combinations | 7.2.1 |

The partial factors $\gamma_{M0}$ and $\gamma_{M1}$ equal 1.0 (National Annex). The yield strength is reduced for walls thicker than 40 mm (Table 3.1).

## The section {#section algo steel}
The class expresses whether the walls of the section buckle before plastic deformations develop. It depends on the slenderness of the wall $c/t$, the stress distribution and $\varepsilon = \sqrt{235/f_y}$, and is therefore determined separately for each combination.

^ Properties used
| Class | Resistance | Bending resistance |
| --- | --- | --- |
| 1, 2 | plastic | $W_{pl} f_y / \gamma_{M0}$ |
| 3 | elastic | $W_{el} f_y / \gamma_{M0}$ |
| 4 | effective section [@ec3-5] | $W_{eff} f_y / \gamma_{M0}$ |

For bending in two planes with an axial force, I sections of classes 1 and 2 satisfy (6.41):
$$\left(\frac{M_{y,Ed}}{M_{N,y,Rd}}\right)^\alpha + \left(\frac{M_{z,Ed}}{M_{N,z,Rd}}\right)^\beta \le 1$$ {biax}
Because this expression is non-linear, its left side does not show the actual reserve. The program therefore seeks the number $\eta$ by which all the forces can be multiplied simultaneously before the limit is reached; the utilisation is $1/\eta$.

If the shear force exceeds half of the shear resistance, the yield strength of the shear area is reduced by the factor $1 - \rho$, where $\rho = (2 V_{Ed}/V_{pl,Rd} - 1)^2$ (6.2.8).

## Buckling of a bar {#buckling algo steel buckling}
$$N_{b,Rd} = \chi \frac{A f_y}{\gamma_{M1}}, \quad \bar{\lambda} = \sqrt{\frac{A f_y}{N_{cr}}}$$ {nb}
The reduction factor accounts for geometrical imperfections and residual stresses:
$$\chi = \frac{1}{\Phi + \sqrt{\Phi^2 - \bar{\lambda}^2}} \le 1, \quad \Phi = 0.5 (1 + \alpha (\bar{\lambda} - 0.2) + \bar{\lambda}^2)$$ {chi}

^ Imperfection factor (Table 6.1)
| Curve | $a_0$ | a | b | c | d |
| --- | --- | --- | --- | --- | --- |
| α | 0.13 | 0.21 | 0.34 | 0.49 | 0.76 |

![The buckling curves of PN-EN 1993-1-1, Fig. 6.4](svg:chi)

The critical force $N_{cr}$ is determined from the [buckling modes of the whole structure](algo-buckling#lengths). For open sections the torsional and torsional-flexural modes are also verified.

*Example.* Column HEB 200, S355, $L_{cr,z}$ = 4.0 m: $i_z$ = 50.7 mm, $\bar{\lambda}_z = (4000/50.7)/76.4 = 1.03$, curve c, $\chi_z$ = 0.521. The resistance is $N_{b,Rd} = 0.521 · 7810 · 355 = 1445$ kN.

## Lateral-torsional buckling {#ltb algo steel}
$$M_{b,Rd} = \chi_{LT} \frac{W_y f_y}{\gamma_{M1}}, \quad \bar{\lambda}_{LT} = \sqrt{\frac{W_y f_y}{M_{cr}}}$$ {mb}
For I sections $\chi_{LT}$ follows 6.3.2.3 with $\bar{\lambda}_{LT,0} = 0.4$, $\beta = 0.75$ and the correction for the moment diagram; for other sections the general method (6.3.2.2) with curve d is used.

The code gives no formula for $M_{cr}$. The program determines it by the energy method: the lateral deflection $v$ and the twist $\phi$ between the restrained places are described by sine series, and the critical moment is the smallest multiplier of the actual moment diagram at which the total energy has a stationary value. For a uniform moment and a doubly symmetric section the result agrees with the classical expression
$$M_{cr} = \frac{\pi^2 E I_z}{L^2} \sqrt{\frac{I_w}{I_z} + \frac{L^2 G I_t}{\pi^2 E I_z}}$$ {mcr}
The place at which the transverse load acts is taken into account: a load on the top flange reduces $M_{cr}$, a load on the bottom flange increases it. Restraints are found in the model or given by the user.

## Bending with compression {#interaction algo steel}
The expressions (6.61) and (6.62) of the code are applied:
$$\frac{N_{Ed}}{\chi_y N_{Rk}} + k_{yy} \frac{M_{y,Ed}}{\chi_{LT} M_{y,Rk}} + k_{yz} \frac{M_{z,Ed}}{M_{z,Rk}} \le 1$$ {i61}
$$\frac{N_{Ed}}{\chi_z N_{Rk}} + k_{zy} \frac{M_{y,Ed}}{\chi_{LT} M_{y,Rk}} + k_{zz} \frac{M_{z,Ed}}{M_{z,Rk}} \le 1$$ {i62}
with the factors $k_{ij}$ of Annex B (method 2). The equivalent moment factors $C_m$ follow from the shape of the diagram; in a mode in which the ends of the bar move, $C_m$ = 0.9. For class 4 sections the moment caused by the shift of the centroid is added.

## Cold-formed sections {#cold algo steel}
Thin walls buckle locally, and a flange with a lip may also rotate as a whole (distortional buckling) [@ec3-3]. The effective section is determined iteratively:

1. The effective widths of the walls are found for the current stresses.
2. The lip with the adjacent part of the flange is treated as a strut on an elastic foundation; its reduction factor $\chi_d$ reduces its thickness.
3. Steps 1 and 2 are repeated until the thickness no longer changes.
4. The properties of the effective section and the shift of its centroid are calculated.

Bending with compression is verified by (6.36):
$$\left(\frac{N_{Ed}}{N_{b,Rd}}\right)^{0.8} + \left(\frac{M_{Ed}}{M_{b,Rd}}\right)^{0.8} \le 1$$ {cold}
If a bearing length is given, the web is also verified for local transverse forces. The restraint of purlins by sheeting is not included, which is on the safe side.

## Deflection {#deflection algo steel deflection}
Deflection is calculated in the characteristic combinations, including shear deformation, and measured from the line joining the supports of the beam, or, on a cantilever, from its support. The limit, by default a fraction of the span, is a parameter set by the designer. In cold-formed sections the second moment of area depends on the stress level (PN-EN 1993-1-3, 7.1(3)).

## What is not checked {#limits limit steel}
Connections, net sections at holes, concentrated forces on the webs of rolled and welded sections, warping stresses from torsion, fatigue, vibrations and fire are not checked.

## Basis of every quantity {#basis ref steel codes}
@@basis steel

=== algo-timber | Timber – the method | kmod kdef km kcrit kc charring reduced section algorithm pn-en 1995-1-1 1995-1-2
> This chapter describes the verification of solid timber and glued laminated timber members to PN-EN 1995-1-1 and, for fire, PN-EN 1995-1-2.

## Strength {#strength algo timber}
The strength of timber depends on the duration of the load and on moisture [@ec5]:
$$f_d = k_{mod} \frac{f_k}{\gamma_M}$$ {fd}

^ Values for solid and glued laminated timber (Tables 2.3, 3.1, 3.2)
| Quantity | Class 1 | Class 2 | Class 3 |
| --- | --- | --- | --- |
| $k_{mod}$, permanent | 0.60 | 0.60 | 0.50 |
| $k_{mod}$, long-term | 0.70 | 0.70 | 0.55 |
| $k_{mod}$, medium-term | 0.80 | 0.80 | 0.65 |
| $k_{mod}$, short-term | 0.90 | 0.90 | 0.70 |
| $k_{mod}$, instantaneous | 1.10 | 1.10 | 0.90 |
| $k_{def}$ | 0.60 | 0.80 | 2.00 |

The partial factor $\gamma_M$ is 1.3 for solid timber and 1.25 for glued laminated timber, unless the user sets another value. The factor $k_{mod}$ corresponds to the load of the shortest duration in the combination (3.1.3(2)). A combination without its short-term loads has smaller forces but also a smaller $k_{mod}$, and may govern; each combination is therefore also verified without its shorter loads.

For members with a depth in bending below 150 mm (solid timber) or 600 mm (glued laminated timber) the strength is increased by the factor $k_h$; this can be switched off.

## Bending, axial force and shear {#section algo timber}
Bending with tension is verified by (6.17), (6.18) and with compression by (6.19), (6.20), e.g.
$$\left(\frac{\sigma_{c,0,d}}{f_{c,0,d}}\right)^2 + \frac{\sigma_{m,y,d}}{f_{m,y,d}} + k_m \frac{\sigma_{m,z,d}}{f_{m,z,d}} \le 1$$ {m619}
where $k_m$ = 0.7 for rectangular sections. The second condition has $k_m$ at the other bending term.

Shear stress is determined for the width reduced by cracks:
$$\tau_d = \frac{1.5 V_d}{k_{cr} b h} \le f_{v,d}$$ {tau}
where $k_{cr}$ = 0.67 by default. For shear with torsion the code contains no expression; the program applies, as an assumption of its author,
$$\frac{\tau_{tor,d}}{k_{shape} f_{v,d}} + \left(\frac{\tau_d}{f_{v,d}}\right)^2 \le 1$$ {tors}

*Example.* Floor joist 100 × 240 mm, C24, service class 1, medium-term load, $M_d$ = 10 kNm. Here $f_{m,d} = 0.8 · 24/1.3 = 14.8$ MPa, $\sigma_{m,d} = 10 · 10^6 / 960000 = 10.4$ MPa and the utilisation is 71 %.

## Stability {#stability algo timber buckling}
The factor $k_c$ for a compressed member follows 6.3.2:
$$k_c = \frac{1}{k + \sqrt{k^2 - \lambda_{rel}^2}}, \quad k = 0.5 (1 + \beta_c (\lambda_{rel} - 0.3) + \lambda_{rel}^2)$$ {kc}
with $\beta_c$ = 0.2 for solid and 0.1 for glued laminated timber. The relative slenderness is
$$\lambda_{rel} = \frac{\lambda}{\pi} \sqrt{\frac{f_{c,0,k}}{E_{0.05}}}$$ {lrel}
and the slenderness $\lambda$ is determined from the [buckling lengths](algo-buckling#lengths) found for the whole structure.

Lateral-torsional buckling is described by the factor $k_{crit}$ (6.3.3), dependent on $\lambda_{rel,m} = \sqrt{f_{m,k}/\sigma_{m,crit}}$:

^ Factor for lateral-torsional buckling (6.34)
| $\lambda_{rel,m}$ | $k_{crit}$ |
| --- | --- |
| up to 0.75 | 1 |
| 0.75–1.4 | $1.56 - 0.75 \lambda_{rel,m}$ |
| above 1.4 | $1 / \lambda_{rel,m}^2$ |

The critical stress $\sigma_{m,crit}$ is calculated by the energy method from the actual moment diagram, as for [steel](algo-steel#ltb), with $E_{0.05}$ and $G_{0.05}$, instead of using the effective lengths of Table 6.1.

## Deflection {#deflection algo timber deflection}
Two values are verified: the instantaneous deflection in the characteristic combinations and the final deflection, which includes creep (2.2.3(5)):
$$w_{fin} = w_G (1 + k_{def}) + w_{Q,1} (1 + \psi_{2,1} k_{def}) + \sum_{i>1} w_{Q,i} (\psi_{0,i} + \psi_{2,i} k_{def})$$ {wfin}
Each limit is a parameter set by the designer. Shear deformation is included because the shear modulus of timber is small compared with $E$.

## Fire {#fire algo timber fire}
The reduced cross-section method is used [@ec5-fire]. Each exposed side loses the depth
$$d_{ef} = \beta_n t + k_0 d_0, \quad d_0 = 7 mm$$ {def}
where $\beta_n$ is the notional charring rate, e.g. 0.8 mm/min for softwood and 0.7 mm/min for glued laminated timber, and $k_0$ increases to 1 during the first 20 minutes.

![The section after a fire](svg:charring)

The remaining section is verified with the 20 % fractile strength $f_{20} = k_{fi} f_k$, where $k_{fi}$ is 1.25 for solid and 1.15 for glued laminated timber, with $k_{mod,fi} = \gamma_{M,fi} = 1$. The forces are those of the fundamental combinations multiplied by $\eta_{fi}$, 0.6 by default.

*Example.* Glued laminated beam 180 × 720 mm heated on three sides for 30 minutes: $d_{ef} = 0.7 · 30 + 7 = 28$ mm, and the section that remains is 124 × 692 mm.

## What is not checked {#limits limit timber}
Connections, compression perpendicular to the grain at supports, notches, tapered and curved beams, and vibrations of floors are not checked.

## Basis of every quantity {#basis ref timber codes}
@@basis timber
