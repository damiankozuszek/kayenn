=== algo-snow | How the snow load is calculated | snow formula mu sk ce ct drift method pn-en 1991-1-3
> The formulas, limits and choices of the National Annex behind every number of the snow report.

## The basic formula {#base algo snow}
The load on the plan of the roof is the snow on the ground multiplied by three coefficients (5.1):

$$s = \mu_i C_e C_t s_k$$

- $s_k$ – Table NB.1 from the zone and altitude A,
- $C_e$ – Table 5.1: 0.8 windswept, 1.0 normal, 1.2 sheltered,
- $C_t$ – 1.0, or expression (NB.1) for a heated glass roof with U between 1 and 4.5 W/m²K.

It acts downwards on the plan, not on the slope.

## Another return period {#return algo snow}
For n other than 50 years (Annex D):

$$s_n = s_k \frac{1 - V \frac{\sqrt{6}}{\pi} (\ln(-\ln(1 - 1/n)) + 0.57722)}{1 + 2.5923 V}$$

with $V = 0.8 \exp(-0.0006 A)$ and n ≥ 5. For n = 50 it gives $s_k$ back.

## The shape coefficients {#shape algo snow}
| Roof | Coefficients |
| --- | --- |
| mono- and duopitch (5.3.2, 5.3.3) | μ₁ = 0.8 up to 30°, then falling linearly to 0 at 60°; at least 0.8 with snow guards or a parapet; cases (i)–(iii) of Fig. 5.3 |
| multispan (5.3.4) | (i) μ₁ on the slopes, (ii) μ₂ of the mean angle in all valleys at once; μ₂ = 1.6 when a slope is over 60° (NA.9) |
| cylindrical (5.3.5) | μ₃ = 0.2 + 10h/b, at most 2.0, where the tangent is up to 60°; 0 beyond; (ii) and (iii) are mirror images |

![Shape coefficients against the slope](svg:snow-mu)

## Next to a taller building {#taller algo snow}
On the lower roof (5.3.6) $\mu_2 = \mu_s + \mu_w$:

$$\mu_w = \frac{b_1 + b_2}{2h} \le \frac{\gamma h}{s_k}$$

with 0.8 ≤ μw ≤ 4 and γ = 2 kN/m³. The drift has the length ls = 2h, between 5 and 15 m. μs comes from the snow sliding off the higher roof: nothing up to 15°, otherwise half of the load of the adjacent slope, spread as a triangle over ls.

![The load on the lower roof](svg:snow-taller)

## At parapets and obstructions {#obstacle algo snow}
By 6.2 the drift has μ₂ = γh/sk between 0.8 and 2.0 and falls to μ₁ = 0.8 over ls = 2h (5–15 m). A parapet gives drifts along all the edges; in a corner the nearer edge decides.

## Exceptional drifts {#exceptional algo snow}
Annex B with the choices NB1.3, NB1.10 and NB1.11 of the National Annex: $s = \mu s_k$ without Ce and Ct, and no other snow on the roof. The case is accidental.

| Place | μ | Length ls |
| --- | --- | --- |
| roof next to a taller building (B3) | min(2h/sk; 2b/ls; 8), b – the larger of the widths | min(5h; width of the lower roof; 15 m) |
| parapet round a flat roof, at the eaves or gable (B4) | min(2h/sk; 2b/ls; 8) | min(5h; b₁; 15 m) |
| obstruction on the roof (B4(2)) | min(2h/sk; 5) | min(5h; distance to the edge, ridge or valley) |
| canopy up to 5 m (B4(2)) | min(2h/sk; 5), at most 2b/ls | min(5h; b₁) |

Exceptional drifts in the valleys of multispan roofs are not used, because NB1.3 excludes B2(1)–(3).

## Overhang and snow guards {#edge algo snow}
The overhang (6.3) is calculated for A > 300 m and zone 4 at every eaves, except behind a parapet higher than the snow. The force on snow guards (6.4) is $F_s = s b \sin\alpha$, where b is the distance in plan from the guard to the ridge.

=== algo-wind | How the wind load is calculated | wind formula qp ce cpe cpi cscd method pn-en 1991-1-4 friction
> From the zone to the pressure on every part of the building, with the choices of the Polish National Annex.

## The pressure on a surface {#base algo wind}
$$w = q_p(z_e) c_{pe} - q_p(z_i) c_{pi}$$

Plus presses towards the surface, minus pulls away from it. External coefficients are $c_{pe,10}$ for areas of 10 m² and more.

## The peak velocity pressure {#qp algo wind}
$$q_p(z) = c_e(z) q_b, \quad q_b = q_{b,0} (c_{dir} c_{season})^2$$

| Zone | A ≤ 300 m | above 300 m |
| --- | --- | --- |
| 1 | 22 m/s, 0.30 kN/m² | × [1 + 0.0006(A − 300)]², for the pressure |
| 2 | 26 m/s, 0.42 kN/m² | no change |
| 3 | 22 m/s, 0.30 kN/m² | as zone 1, and × (20000 − A)/(20000 + A) |

The exposure coefficient is taken from Table NA.3 of the published standard:

| Terrain | ce(z) |
| --- | --- |
| 0 | 3.0 (z/10)^0.17 |
| I | 2.8 (z/10)^0.19 |
| II | 2.3 (z/10)^0.24 |
| III | 1.9 (z/10)^0.26 |
| IV | 1.5 (z/10)^0.29 |

Below zmin and above zmax the values of the limits apply.

![The exposure factor of Table NA.3](svg:wind-ce)

## Hills and escarpments {#orography algo wind}
c₀ follows from expressions (A.4)–(A.13) with the slope Φ = H/Lu and the place x; for Φ below 0.05 it is 1. Then the exposure coefficient is

$$c_e = c_0^2 c_r^2 + c_0 (c_{e,NA} - c_r^2)$$

which is expression (4.8) with the roughness factor of Table NA.3.

## Walls and roofs {#zones algo wind}
- **Walls** – Table 7.1, zones A–E with e = min(b; 2h); for h > b the windward wall gets a pressure changing with the height (Fig. 7.4).
- **Flat roofs** – Table 7.2 for sharp edges, parapets, rounded and mansard edges; zone I with both +0.2 and −0.2.
- **Mono- and duopitch, hipped roofs** – Tables 7.3–7.5, interpolated by the angle, each with its variants of suction and pressure.
- **Multispan** – 7.2.7: the first span as a single roof, the following ones with 0.8 or 0.6 of it.
- **Vaults and domes** – Fig. 7.11 and 7.12. Along a vault the code gives no values; the program takes those of a duopitch roof with the angle of the chord, which is an assumption of the author.
- **Canopies** – Tables 7.6 and 7.7: net pressures by zones and the total force with its centre.

![Zones of a flat roof and walls, seen from above](svg:wind-zones)

## The pressure inside {#cpi algo wind}
Either +0.2 and −0.3, or the value of Fig. 7.13 for the ratio μ of openings (0.35 to −0.5), or with a dominant wall 0.75·cpe (openings twice as large as elsewhere) to 0.90·cpe (three times and more).

## The structural factor {#cscd algo wind}
Buildings up to 15 m: cₛcd = 1 (6.2(1)a). Higher ones: expression (6.1) with procedure 1 of Annex B, n₁ = 46/h and the damping of the structure from Table F.2. It applies to total forces, not to the pressures on single surfaces.

## Friction and parapets {#friction algo wind}
Friction (7.5) acts on surfaces parallel to the wind beyond min(2b; 4h) from the windward edge, with cfr = 0.01, 0.02 or 0.04. It is left out when the parallel surfaces are at most four times the perpendicular ones. Parapets follow Table 7.9: cp,net 2.1, 1.8, 1.4 and 1.2 in zones A–D.

## Structures other than buildings {#structures algo wind}
The force is $F_w = c_s c_d c_f q_p(z_e) A_{ref}$ (5.3) with the force coefficient of the clause for the given shape. Values from the figures (7.20, 7.23, 7.27, 7.28, 7.30, 7.33–7.36) were read from the drawings of the standard and are interpolated linearly.

=== algo-imposed | How the imposed load is found | imposed formula alpha reduction dynamic factor barrier method pn-en 1991-1-1
> Tables of values, reductions, forklifts and the force on a barrier.

## Values from the tables {#values algo imposed}
qk and Qk come from Tables 6.2, 6.4, 6.8, 6.10, 6.11 and 6.12; the value underlined in the code is taken at first. Partitions add 0.50, 0.80 or 1.20 kN/m² by 6.3.1.2(8).

## Reductions {#reduction algo imposed}
For the area A carried by an element and for n storeys above it:

$$\alpha_A = \frac{5}{7} \psi_0 + \frac{A_0}{A} \le 1.0, \quad \alpha_n = \frac{2 + (n-2)\psi_0}{n}$$

with A₀ = 10 m². For categories C and D αA is at least 0.6. The reduction covers the value of Table 6.2 with the allowance for partitions, not the concentrated load Qk.

![αA for ψ₀ = 0.7](svg:imposed-alpha)

## Forklifts {#forklift algo imposed}
The axle load is multiplied by φ = 1.40 for pneumatic and 2.00 for solid tyres; the horizontal force is 0.3·Qk. The uniform load of the area acts at the same time.

## Parking barriers {#barrier algo imposed}
$$F = \frac{0.5 m v^2}{\delta_c + \delta_b}$$

For cars up to 2500 kg: m = 1500 kg, v = 4.5 m/s, δc = 100 mm, 375 mm above the floor. On ramps half the force at 610 mm; opposite a straight ramp longer than 20 m twice the force.
