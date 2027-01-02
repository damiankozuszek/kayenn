=== algo-snow | Snow load | snow formula mu sk ce ct drift method en 1991-1-3
> This chapter gives the relations used to determine the snow load on roofs to PN-EN 1991-1-3 with the Polish National Annex: the ground snow load, roof shape coefficients, persistent and exceptional drifts, overhanging snow and the forces on snow guards.

## Scope and notation {#scope ref snow}
The calculation concerns characteristic loads on roofs in persistent and transient design situations and in the accidental situation caused by exceptional drifts [@ec1-3]. The load acts vertically and refers to the horizontal projection of the roof.

^ Notation
| Symbol | Unit | Meaning |
| --- | --- | --- |
| $s_k$ | kN/m² | characteristic ground snow load |
| $s$ | kN/m² | roof snow load on the horizontal projection |
| $\mu_i$ | – | roof shape coefficient |
| $C_e$, $C_t$ | – | exposure coefficient and thermal coefficient |
| $A$ | m | altitude of the site above sea level |
| $\alpha$ | ° | roof pitch |
| $l_s$ | m | drift length |
| $\gamma$ | kN/m³ | weight density of snow, 2 kN/m³ |

## Basic relation {#base algo snow}
In persistent and transient situations expression (5.1) of the standard applies:
$$s = \mu_i C_e C_t s_k$$ {s}
The exposure coefficient $C_e$ equals 0.8 for windswept, 1.0 for normal and 1.2 for sheltered topography (Table 5.1). The thermal coefficient $C_t$ is 1.0; a smaller value, by formula (NB.1), is used only for heated buildings with glass roofs whose thermal transmittance lies between 1 and 4.5 W/(m²K).

## Ground snow load {#ground algo snow location}
The value of $s_k$ depends on the zone and the altitude. The zone follows from the location on the map or is selected by the user.

^ Characteristic ground snow load (Table NB.1)
| Zone | $s_k$ [kN/m²] | Minimum |
| --- | --- | --- |
| 1 | 0.007·A − 1.4 | 0.70 |
| 2 | 0.9 | – |
| 3 | 0.006·A − 0.6 | 1.2 |
| 4 | 1.6 | – |
| 5 | 0.93·exp(0.00134·A) | 2.0 |

## Other return periods {#return algo snow}
The mapped values correspond to a return period of 50 years. For another mean return period $n$ of at least 5 years Annex D is applied, which assumes a Gumbel distribution of the annual maxima:
$$s_n = s_k \frac{1 - V \frac{\sqrt{6}}{\pi} (\ln(-\ln(1 - 1/n)) + 0.57722)}{1 + 2.5923 V}$$ {sn}
where the coefficient of variation $V = 0.8 \exp(-0.0006 A)$ is given in the National Annex. For $n = 50$ equation (@sn) yields $s_n = s_k$, which serves as a check.

## Roof shape coefficients {#shape algo snow}
On a pitch from which snow can slide off, the coefficient decreases linearly from 30° to zero at 60°. A snow guard or a parapet at the eaves prevents sliding, and $\mu_1$ is then not less than 0.8. Both coefficients are shown in (@fig:snow-mu).

^ Shape coefficients and load arrangements
| Roof | Clause | Coefficients and arrangements |
| --- | --- | --- |
| monopitch and duopitch | 5.3.2, 5.3.3 | μ₁ = 0.8 for α ≤ 30°; 0.8·(60 − α)/30 for 30° < α < 60°; arrangements (i)–(iii) of Fig. 5.3 |
| multi-span | 5.3.4 | (i) μ₁ on the pitches; (ii) μ₂ = 0.8 + 0.8·α/30 for the mean pitch in all valleys simultaneously, at most 1.6; μ₂ = 1.6 where α > 60° (NA.9) |
| cylindrical | 5.3.5 | μ₃ = 0.2 + 10h/b ≤ 2.0 where the tangent is inclined at β ≤ 60°; one uniform and two mirrored non-uniform arrangements |

![Shape coefficients as functions of the roof pitch](svg:snow-mu)

*Example.* Duopitch roof, α = 35°, zone 3, A = 300 m, normal topography. The ground load is $s_k = 0.006 · 300 - 0.6 = 1.2$ kN/m² and the coefficient $\mu_1 = 0.8 (60 - 35)/30 = 0.667$; hence $s = 0.667 · 1.2 = 0.80$ kN/m² in arrangement (i) and 0.40 kN/m² on one of the pitches in arrangements (ii) and (iii).

## Roof abutting a taller structure {#taller algo snow}
On the lower roof (5.3.6) the coefficient at the wall is the sum of a part due to snow sliding from the upper roof and a part due to wind, $\mu_2 = \mu_s + \mu_w$. The wind part is
$$\mu_w = \frac{b_1 + b_2}{2h} \le \frac{\gamma h}{s_k}, \quad 0.8 \le \mu_w \le 4$$ {muw}
The drift decreases linearly to $\mu_1 = 0.8$ over the length $l_s = 2h$, limited to the range 5–15 m. If the lower roof is shorter than the drift, the value at its edge is interpolated. The part $\mu_s$ is omitted when the pitch of the upper roof does not exceed 15°; above this limit, half of the total load of the adjacent pitch is distributed as a triangle over $l_s$.

![Load on the lower roof: the wind part and the sliding part](svg:snow-taller)

## Parapets and obstructions {#obstacle algo snow}
At projections and obstructions (6.2) the drift coefficient is
$$\mu_2 = \frac{\gamma h}{s_k}, \quad 0.8 \le \mu_2 \le 2.0$$ {mu2}
and decreases to 0.8 over the length $l_s = 2h$ (5 to 15 m). A parapet causes drifts along all the edges on which it stands; in a corner the larger of the two values governs. The drift around an obstruction is described by a rectangle divided by lines running to the corners of the obstruction.

## Exceptional drifts {#exceptional algo snow}
Exceptional drifts are determined to Annex B with the national choices NB1.3, NB1.10 and NB1.11. The load is $s = \mu s_k$, without the coefficients $C_e$ and $C_t$, and the roof outside the drift is taken as free of snow. The case belongs to the accidental design situation.

^ Exceptional drifts to Annex B
| Location | Coefficient μ | Length $l_s$ |
| --- | --- | --- |
| roof abutting a taller structure (B3) | min(2h/sk; 2b/ls; 8), b – the larger of the widths | min(5h; width of the lower roof; 15 m) |
| parapet around a flat roof, at the eaves or at the gable (B4) | min(2h/sk; 2b/ls; 8) | min(5h; b₁; 15 m) |
| obstruction on a roof (B4(2)) | min(2h/sk; 5) | min(5h; distance to the edge, ridge or valley) |
| canopy projecting up to 5 m (B4(2)) | min(2h/sk; 5), at most 2b/ls | min(5h; b₁) |

Exceptional drifts in the valleys of multi-span roofs are not determined, because NB1.3 excludes clauses B2(1)–(3).

## Overhanging snow and snow guards {#edge algo snow}
The weight of overhanging snow (6.3) is determined for $A > 300$ m and in zone 4, at every eaves except those protected by a parapet higher than the snow layer. The force on a snow guard per unit length (6.4) is
$$F_s = s b \sin\alpha$$ {fs}
where $b$ is the distance in plan from the guard to the next guard or to the ridge.

## Limitations {#limits limit snow}
The standard does not cover altitudes above 1500 m or local conditions in which snow is systematically blown in from the surroundings. Roof shapes other than those of (@fig:snow-mu) and the tables can be analysed by the [simulation of snow drifting](algo-cfd-snow), subject to the agreement required by clause 1.5 of the standard.

=== algo-wind | Wind load | wind formula qp ce cpe cpi cscd method en 1991-1-4 friction
> This chapter describes the determination of wind actions to PN-EN 1991-1-4 with the Polish National Annex: from the basic wind velocity, through the peak velocity pressure, to the pressures on building surfaces and the forces on other structures.

## Scope and notation {#scope ref wind}
The procedure consists of three steps: (1) the peak velocity pressure is established from the zone, altitude and terrain; (2) pressure or force coefficients are selected according to the shape; (3) pressures, friction and resultant forces are calculated [@ec1-4].

^ Notation
| Symbol | Unit | Meaning |
| --- | --- | --- |
| $v_{b,0}$, $q_{b,0}$ | m/s, kN/m² | fundamental basic wind velocity and the corresponding pressure |
| $q_p(z)$ | kN/m² | peak velocity pressure at height z |
| $c_e(z)$ | – | exposure factor |
| $c_{pe}$, $c_{pi}$ | – | external and internal pressure coefficients |
| $c_f$ | – | force coefficient |
| $c_s c_d$ | – | structural factor |
| $z_e$, $z_i$ | m | reference heights for external and internal pressure |

## Net pressure {#base algo wind}
The pressure on a surface is the difference of the pressures on its two sides (5.1, 5.2):
$$w = q_p(z_e) c_{pe} - q_p(z_i) c_{pi}$$ {w}
A positive value denotes pressure directed towards the surface, a negative one suction. The external coefficients correspond to a loaded area of at least 10 m² ($c_{pe,10}$); they are not intended for small elements and fixings, for which the standard gives $c_{pe,1}$.

## Peak velocity pressure {#qp algo wind}
$$q_p(z) = c_e(z) q_b, \quad q_b = q_{b,0} (c_{dir} c_{season})^2$$ {qp}

^ Basic values in the wind zones (Table NA.1)
| Zone | A ≤ 300 m | Pressure for A > 300 m |
| --- | --- | --- |
| 1 | 22 m/s, 0.30 kN/m² | 0.30·[1 + 0.0006(A − 300)]² |
| 2 | 26 m/s, 0.42 kN/m² | unchanged |
| 3 | 22 m/s, 0.30 kN/m² | as in zone 1, multiplied by (20000 − A)/(20000 + A) |

The directional factor $c_{dir}$ is taken from Table NA.2 for the selected 30° sector, or equals 1.0 when the orientation of the building is not known. The exposure factor is taken from Table NA.3.

^ Exposure factor (Table NA.3)
| Terrain category | $c_e(z)$ |
| --- | --- |
| 0 – sea, open coast | 3.0·(z/10)^0.17 |
| I – lakes, flat terrain without obstacles | 2.8·(z/10)^0.19 |
| II – low vegetation, isolated obstacles | 2.3·(z/10)^0.24 |
| III – suburbs, forests, villages | 1.9·(z/10)^0.26 |
| IV – dense urban development | 1.5·(z/10)^0.29 |

Outside the range from $z_{min}$ to $z_{max}$ the values at its limits apply.

![Exposure factor to Table NA.3](svg:wind-ce)

*Example.* Zone 1, A = 200 m, terrain category III, building height 10 m, any direction: $c_e = 1.9$ and $q_p = 1.9 · 0.30 = 0.57$ kN/m².

## Orography and surroundings {#orography algo wind}
For hills and escarpments the orography factor $c_0$ follows from formulas (A.4)–(A.13) as a function of the slope $\Phi = H/L_u$ and the position $x$ relative to the crest; for $\Phi < 0.05$ it equals 1. Since the National Annex gives the exposure factor for flat terrain, orography is introduced into expression (4.8) in the form
$$c_e = c_0^2 c_r^2 + c_0 (c_{e,NA} - c_r^2)$$ {ceo}
where $c_r$ is the roughness factor and $c_{e,NA}$ the exposure factor, both of Table NA.3. The first term describes the mean velocity pressure and the second its turbulent part.

On request, allowance is also made for smoother terrain on the upwind side (NA.16), a neighbouring building more than twice as high as the surroundings (A.4) and the displacement height $h_{dis}$ in dense development of category IV (A.5).

## External pressure coefficients {#zones algo wind}
The division into zones depends on the dimension $e = min(b; 2h)$, where $b$ is the crosswind dimension and $h$ the height of the building (@fig:wind-zones).

^ Sources of the external pressure coefficients
| Surface | Basis | Remarks |
| --- | --- | --- |
| walls | Table 7.1 | zones A–E; for h > b the pressure on the windward wall varies with height (Fig. 7.4) |
| flat roof | Table 7.2 | sharp, parapet, curved and mansard eaves; zone I with both +0.2 and −0.2 |
| monopitch, duopitch and hipped roof | Tables 7.3–7.5 | linear interpolation over the pitch; separate variants of suction and pressure |
| multispan roof | 7.2.7 | first span as a single roof, the following ones multiplied by 0.8 or 0.6 |
| vaulted roof, dome | Figs 7.11, 7.12 | values read from the graphs of the standard |
| canopy | Tables 7.6, 7.7 | net pressure in zones and the overall force with its position |

For wind parallel to the generators of a vaulted roof the standard gives no coefficients. The values of a duopitch roof with the pitch of the chord are used, which is an assumption of the author of the program.

![External pressure zones of a flat roof and walls in plan](svg:wind-zones)

## Internal pressure {#cpi algo wind}
One of three methods of 7.2.9 is used:
- where the distribution of openings is not known – the more unfavourable of $c_{pi} = +0.2$ and $c_{pi} = -0.3$,
- where the opening ratio $\mu$ is known, i.e. the area of openings in walls with negative $c_{pe}$ divided by the area of all openings – the value of Fig. 7.13, between +0.35 and −0.5,
- where one face is dominant – from $0.75 c_{pe}$ when the area of its openings is twice, to $0.90 c_{pe}$ when it is at least three times that of the remaining faces.

## Structural factor {#cscd algo wind}
For buildings up to 15 m high $c_s c_d = 1$ (6.2(1)a). For taller ones expression (6.1) is used:
$$c_s c_d = \frac{1 + 2 k_p I_v(z_s) \sqrt{B^2 + R^2}}{1 + 7 I_v(z_s)}$$ {cscd}
where $k_p$ is the peak factor, $I_v$ the turbulence intensity, $B^2$ the background response and $R^2$ the resonance response. The terms are determined by procedure 1 of Annex B, with the frequency $n_1 = 46/h$ for buildings and the structural damping of Table F.2. The factor applies to resultant forces, not to pressures on individual surfaces.

## Friction and parapets {#friction algo wind}
Friction forces (7.5) act on surfaces parallel to the wind beyond the distance $min(2b; 4h)$ from the windward edge, with the coefficient $c_{fr}$ equal to 0.01 (smooth), 0.02 (rough) or 0.04 (very rough). They are disregarded when the total area of the parallel surfaces does not exceed four times that of the perpendicular ones. Parapets are treated as free-standing walls (Table 7.9), with $c_{p,net}$ of 2.1, 1.8, 1.4 and 1.2 in zones A–D.

## Structures other than buildings {#structures algo wind}
The resultant force is calculated from expression (5.3):
$$F_w = c_s c_d c_f q_p(z_e) A_{ref}, \quad c_f = c_{f,0} \psi_r \psi_\lambda$$ {fw}
where $c_{f,0}$ is the force coefficient of an element of infinite slenderness, $\psi_r$ accounts for rounded corners and $\psi_\lambda$ for the end effect (7.13). For circular cylinders $c_{f,0}$ depends on the Reynolds number and the surface roughness. Values given in the standard only graphically (Figs 7.20, 7.23, 7.27, 7.28, 7.30, 7.33–7.36) were read from the figures and are interpolated linearly.

## Limitations {#limits limit wind}
The influence of neighbouring structures on the flow (4.3.4), interference, vortex shedding and galloping are not taken into account. Procedure 2 of Annex C and the charts of Annex D are not used. Shapes not described in the standard can be analysed by the [simulation of the air flow](algo-cfd-wind).

=== algo-imposed | Imposed loads | imposed live load formula reduction alpha dynamic factor barrier method en 1991-1-1
> This chapter gives the basis of the characteristic imposed loads to PN-EN 1991-1-1, the rules of their reduction, and the determination of loads from vehicles and forces on barriers.

## Characteristic values {#values algo imposed}
The uniform load $q_k$ and the concentrated load $Q_k$ are taken from Tables 6.2, 6.4, 6.8, 6.10, 6.11 and 6.12 [@ec1-1] according to the category of use. Where the standard gives a range, the recommended (underlined) value is the initial one. The load $Q_k$ serves local verifications and does not act together with $q_k$.

Movable partitions are replaced by a uniform load to 6.3.1.2(8).

^ Equivalent load of movable partitions
| Weight of the partition per metre of length | Equivalent load |
| --- | --- |
| up to 1.0 kN/m | 0.5 kN/m² |
| up to 2.0 kN/m | 0.8 kN/m² |
| up to 3.0 kN/m | 1.2 kN/m² |

## Reduction factors {#reduction algo imposed}
The probability that an entire area is fully loaded decreases with its size and with the number of storeys. For an element with the tributary area $A$, and for a column or wall loaded from $n > 2$ storeys of the same category:
$$\alpha_A = \frac{5}{7} \psi_0 + \frac{A_0}{A} \le 1.0$$ {aA}
$$\alpha_n = \frac{2 + (n-2)\psi_0}{n}$$ {an}
where $A_0 = 10$ m². For categories C and D factor (@aA) is not less than 0.6. The reduction applies to the value of Table 6.2 including the allowance for partitions; it does not apply to $Q_k$. Where the imposed load is an accompanying action and is multiplied by $\psi_0$, the factor $\alpha_n$ shall not be used at the same time (3.3.2(2)).

![Reduction factor for the loaded area, ψ₀ = 0.7](svg:imposed-alpha)

*Example.* A beam in an office building (category B, $\psi_0 = 0.7$) collecting load from 40 m²: $\alpha_A = 0.5 + 10/40 = 0.75$. A column below five floors: $\alpha_n = (2 + 3 · 0.7)/5 = 0.82$.

## Forklifts {#forklift algo imposed}
The vertical axle load of a forklift of class FL1–FL6 is increased by the dynamic factor $\varphi = 1.40$ for pneumatic and $\varphi = 2.00$ for solid tyres (6.3.2.3):
$$Q_{k,dyn} = \varphi Q_k$$ {fl}
The horizontal force due to acceleration and braking is $0.3 Q_k$. Outside the outline of the vehicle the uniform load of the area acts simultaneously.

## Forces on barriers {#barrier algo imposed}
Annex B gives the horizontal force caused by the impact of a vehicle of mass $m$ and velocity $v$, distributed over 1.5 m of the barrier:
$$F = \frac{0.5 m v^2}{\delta_c + \delta_b}$$ {barrier}
where $\delta_c$ is the deformation of the vehicle and $\delta_b$ that of the barrier. For vehicles up to 2500 kg, $m = 1500$ kg, $v = 4.5$ m/s and $\delta_c = 100$ mm; the force acts 375 mm above the floor. For a rigid barrier ($\delta_b = 0$) equation (@barrier) gives $F = 152$ kN, while the characteristic value of the standard is 150 kN. On ramps half of the force is taken at a height of 610 mm, and opposite straight ramps longer than 20 m twice the force.
