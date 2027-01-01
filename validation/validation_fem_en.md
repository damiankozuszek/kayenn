# KAYENN – validation of the calculation module (FEM) and of the design

1 January 2027 · Damian Kożuszek

## Aim and method

This document checks the Calculations module of KAYENN 0.5.2: statics, stability, vibrations, nonlinear analyses, slopes, the flow of water and heat, the design of concrete, steel and timber, and the simulation of wind and snow. Every example was calculated twice: by hand and by the program.

1. **The hand side goes another way than the program.** Instead of finite elements: the theorem of three moments, the slope-deflection and the force method, Navier and Fourier series, integration of the differential equation, the Ritz method, the kinematic theorem of limit analysis, a logarithmic spiral for a slope, conformal mapping for seepage, and for the design the formulas of the codes written out from scratch. On this side the scripts of this folder use no function of the program.
2. **The program side** is the same functions the Calculations window uses: the model, the mesh, the solution and the design modules.
3. **The tolerance was set before the comparison**, for every quantity separately: about 0.1–1 % where both sides solve the same problem, 2–5 % where the result depends on the mesh or the hand side is an estimate, 25 % for the comparison of the flow simulation with the code. When a difference was larger, its cause was looked for; the tolerance was not raised.
4. Units: m, kN, kPa unless stated otherwise. Code values follow the PN-EN standards with the Polish national annexes.

**Errors found during the validation and corrected in the program:**

- Crack width of slabs: the stress of the steel was taken at the mean level of both layers of bars instead of the layer crossing the crack. The crack came out about 7 % too small (example K1).
- Columns of doubly symmetric sections: the slenderness of torsional buckling was mixed with flexural buckling about the stronger axis and checked with the curve of the weaker axis. The use came out up to about 8 % too large, i.e. on the safe side (example M2).

## Summary

Examples: 48, comparisons: 148, beyond the tolerance: 3. The table gives the comparison nearest to its tolerance.

| No. | Example | Comparisons | Largest difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| L1 | Three-span continuous beam | 5 | 0.4584 % (≤ 1 %) | agrees |
| L2 | Portal frame with sway | 4 | 2.166 % (≤ 3 %) | agrees |
| L3 | Truss with one redundant bar | 5 | 0 % (≤ 0.2 %) | agrees |
| L4 | Grillage of two crossing beams | 3 | 0 % (≤ 0.5 %) | agrees |
| L5 | Beam with a spring support and a hinge | 4 | 0 % (≤ 0.2 %) | agrees |
| L6 | Simply supported rectangular plate | 3 | 2.185 % (≤ 3 %) | agrees |
| P1 | Wall of a cylindrical tank | 3 | 0.5607 % (≤ 3 %) | agrees |
| P2 | Thick tube under pressure (solids) | 4 | 0.2719 % (≤ 2 %) | agrees |
| P3 | T beam: a rib under a plate | 3 | 1.375 % (≤ 3 %) | agrees |
| P4 | Clamped circular plate | 3 | 0.7298 % (≤ 2 %) | agrees |
| P5 | Cladding on four beams | 2 | 0.06165 % (≤ 1 %) | agrees |
| D1 | Natural vibrations of beams | 5 | 0.5593 % (≤ 1.5 %) | agrees |
| G1 | Large displacements of a cantilever | 4 | 0.0446 % (≤ 0.5 %) | agrees |
| G2 | Snap-through of a shallow truss | 1 | 0.06617 % (≤ 1 %) | agrees |
| U1 | Buckling of columns with different ends | 3 | 0.2295 % (≤ 1 %) | agrees |
| U2 | Sway buckling of a portal | 1 | 0.07165 % (≤ 1 %) | agrees |
| U3 | Buckling of plates in compression and in shear | 2 | 0.5712 % (≤ 1.5 %) | agrees |
| N1 | Limit load of a portal frame | 2 | 0.01886 % (≤ 1 %) | agrees |
| N2 | Rectangular section in bending with an axial force | 1 | 0.3669 % (≤ 1 %) | agrees |
| N3 | Limit load of a circular plate | 2 | 3.604 % (≤ 5 %) | agrees |
| N4 | Limit pressure of a thick tube (solids) | 1 | 0.2113 % (≤ 2 %) | agrees |
| N5 | Bearing capacity of a strip (Prandtl) | 1 | 0.7694 % (≤ 3 %) | agrees |
| N6 | Cracking of a reinforced tie | 3 | 0.1013 % (≤ 5 %) | agrees |
| N7 | Pull-out of a bar with a partial slip | 1 | 0 % (≤ 2 %) | agrees |
| N8 | Contact with friction: sliding and uplift | 4 | 0.4 % (≤ 1.5 %) | agrees |
| N9 | Straight cable loaded in its middle | 2 | 0 % (≤ 0.5 %) | agrees |
| N10 | Stages of construction: a prop added and taken away | 4 | 0 % (≤ 0.5 %) | agrees |
| C1 | Two-layer wall – heat transfer | 2 | 0 % (≤ 0.01 %) | agrees |
| C2 | Cooling of a wall – transient flow | 6 | 0.008516 % (≤ 1 %) | agrees |
| C3 | Seepage under a dam | 1 | 0.2996 % (≤ 2 %) | agrees |
| C4 | Temperature: a frame and a clamped beam | 3 | 0.5861 % (≤ 2 %) | agrees |
| Z1 | Stability of a slope – limit analysis | 6 | 2.201 % (≤ 3 %) | agrees |
| Z2 | Slope with the water table at its surface | 1 | 0.5383 % (≤ 2 %) | agrees |
| K1 | One-way reinforced concrete slab | 5 | 2.431 % (≤ 3 %) | agrees |
| K2 | Punching at an inner column | 6 | 0.4447 % (≤ 0.5 %) | agrees |
| K3 | Reinforced concrete beam | 3 | 0.2495 % (≤ 2 %) | agrees |
| K4 | Slender cantilever column | 3 | 0 % (≤ 0.5 %) | agrees |
| K5 | Anchorage of bars and fire resistance | 7 | 0 % (≤ 0.1 %) | agrees |
| M1 | Steel beam IPE 300 – lateral-torsional buckling | 3 | 2.587 % (≤ 4 %) | agrees |
| M2 | Column of a sway frame, HEB 200 | 2 | 0.9266 % (≤ 3 %) | agrees |
| M3 | Cold-formed lipped channel | 4 | 0.07195 % (≤ 0.5 %) | agrees |
| O1 | Combinations and arrangements of imposed loads | 3 | 0.2135 % (≤ 1 %) | agrees |
| T1 | Timber beam and column | 5 | 0.03091 % (≤ 0.5 %) | agrees |
| F1 | Wind CFD: a cube | 3 | 10.95 % (≤ 8 %) | DISAGREES |
| F2 | Wind CFD: a low building | 3 | 2.881 % (≤ 8 %) | agrees |
| F3 | Wind CFD: a tall building | 3 | 10.64 % (≤ 8 %) | DISAGREES |
| F4 | Wind CFD: a single column | 1 | 13.21 % (≤ 10 %) | DISAGREES |
| F5 | Snow CFD: a roof beside a taller building | 2 | 7.965 % (≤ 25 %) | agrees |

## Linear statics

### L1 Three-span continuous beam

**Data:** Spans 4, 6 and 5 m, section 0.3 × 0.6 m, E = 30 GPa; q = 20 kN/m along the whole beam and a force of 50 kN in the middle of the second span.

**Hand calculation:** The theorem of three moments for the supports B and C, the span moments by superposition.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| moment at the support B | −77.65 kNm | −77.29 kNm | +0.46 % (≤ 1 %) | agrees |
| moment at the support C | −87 kNm | −86.66 kNm | +0.40 % (≤ 1 %) | agrees |
| moment in the middle of the span 2 | 82.67 kNm | 83.03 kNm | +0.43 % (≤ 1 %) | agrees |
| reaction A | 20.59 kN | 20.68 kN | +0.43 % (≤ 1 %) | agrees |
| reaction B | 142.9 kN | 142.8 kN | −0.06 % (≤ 1 %) | agrees |

*Note:* The difference comes from the shear deformation: the program has a Timoshenko beam, the theorem of three moments leaves it out.

### L2 Portal frame with sway

**Data:** Columns of 4 m fixed in the foundations, a beam of 6 m; columns 0.3 × 0.3 m, the beam 0.3 × 0.5 m; a horizontal force of 30 kN at the corner and q = 15 kN/m on the beam.

**Hand calculation:** The displacement method (φB, φC, Δ) with the slope-deflection equations, without axial and shear deformation.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| sway of the beam | 4.558 mm | 4.657 mm | +2.17 % (≤ 3 %) | agrees |
| \|M\| at the foot of the left column | 22.69 kNm | 23 kNm | +1.36 % (≤ 3 %) | agrees |
| \|M\| at the foot of the right column | 40.38 kNm | 40.18 kNm | −0.51 % (≤ 3 %) | agrees |
| \|M\| at the right corner | 46.16 kNm | 45.91 kNm | −0.53 % (≤ 3 %) | agrees |

*Note:* The hand method leaves out the shortening of the columns and the shear – hence differences up to 3 %.

### L3 Truss with one redundant bar

**Data:** A square 3 × 3 m with both diagonals, steel bars of A = 10 cm², a horizontal force of 100 kN at the upper node.

**Hand calculation:** The force method: one diagonal cut, δ₁₁ and δ₁₀ by the Maxwell–Mohr integral.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| force in the bar AD | 50 kN | 50 kN | −0.00 % (≤ 0.2 %) | agrees |
| force in the bar BC | −50 kN | −50 kN | −0.00 % (≤ 0.2 %) | agrees |
| force in the bar DC | −50 kN | −50 kN | −0.00 % (≤ 0.2 %) | agrees |
| force in the bar AC | 70.71 kN | 70.71 kN | +0.00 % (≤ 0.2 %) | agrees |
| force in the bar BD | −70.71 kN | −70.71 kN | +0.00 % (≤ 0.2 %) | agrees |

### L4 Grillage of two crossing beams

**Data:** Simply supported beams of 6 m and 4 m crossing in their middles, section 0.2 × 0.4 m, a force of 80 kN at the crossing.

**Hand calculation:** Equal deflections of both beams at the crossing: the force is shared inversely to L³/48EI + L/4GAₛ.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| deflection of the crossing | 2.636 mm | 2.636 mm | −0.00 % (≤ 0.5 %) | agrees |
| reaction of the 6 m beam | 9.254 kN | 9.254 kN | +0.00 % (≤ 0.5 %) | agrees |
| moment in the 4 m beam | 61.49 kNm | 61.49 kNm | −0.00 % (≤ 0.5 %) | agrees |

### L5 Beam with a spring support and a hinge

**Data:** A beam fixed on the left, 8 m long (0.3 × 0.5 m), q = 10 kN/m, a spring k = 5000 kN/m at the right end. A second beam: fixed at both ends, 2 × 4 m, with a hinge in the middle, only the left half loaded.

**Hand calculation:** The force method: the reaction of the spring R = f₀ / (f₁ + 1/k); the force in the hinge from the equal deflections of the tips of both cantilevers.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| reaction of the spring | 27.06 kN | 27.06 kN | −0.00 % (≤ 0.2 %) | agrees |
| moment at the fixed end | −103.5 kNm | −103.5 kNm | +0.00 % (≤ 0.2 %) | agrees |
| the hinge: moment at the left end | −49.89 kNm | −49.89 kNm | +0.00 % (≤ 0.2 %) | agrees |
| the hinge: moment at the right end | −30.11 kNm | −30.11 kNm | +0.00 % (≤ 0.2 %) | agrees |

### L6 Simply supported rectangular plate

**Data:** A plate 6 × 4 m, t = 0.16 m, ν = 0.2, p = 10 kN/m², mesh 0.2 m, a vertical support round it, the corners held down.

**Hand calculation:** The double series of Navier (Kirchhoff plate), 60 × 60 terms.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| deflection of the middle | 1.854 mm | 1.894 mm | +2.18 % (≤ 3 %) | agrees |
| moment mx in the middle | 6.811 kNm/m | 6.849 kNm/m | +0.56 % (≤ 3 %) | agrees |
| moment my in the middle | 12.54 kNm/m | 12.67 kNm/m | +1.05 % (≤ 3 %) | agrees |

*Note:* The MITC4 element is a Reissner–Mindlin plate: with a soft support of the edge its deflection is 1–3 % over that of the Kirchhoff plate.

## Shells, solids, ribs, claddings

### P1 Wall of a cylindrical tank

**Data:** A wall fixed in the base, radius 5 m, height 4 m, t = 0.2 m, ν = 0.2, water 10 kN/m³; a quarter of the tank with the conditions of symmetry, 24 flat strips of a shell.

**Hand calculation:** A strip of the wall as a Timoshenko beam on an elastic foundation Et/R² (M′ = V, V′ = p(z) − Et/R²·w), a clamped and a free edge – the shooting method (Runge–Kutta).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| largest radial displacement | 0.0961 mm | 0.09623 mm | +0.13 % (≤ 2 %) | agrees |
| meridional moment at the height 0.05 m | 7.887 kNm/m | 7.931 kNm/m | +0.56 % (≤ 3 %) | agrees |
| clamping moment from the reactions, per metre | 9.192 kNm/m | 9.185 kNm/m | −0.07 % (≤ 3 %) | agrees |

### P2 Thick tube under pressure (solids)

**Data:** Radii 0.5 and 1.0 m, an internal pressure of 1 MPa, plane strain, ν = 0.3; a quarter of TET10 solids.

**Hand calculation:** The solution of Lamé.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| displacement of the inner surface | 4.54 µm | 4.527 µm | −0.27 % (≤ 2 %) | agrees |
| displacement of the outer surface | 2.889 µm | 2.882 µm | −0.23 % (≤ 2 %) | agrees |
| hoop stress at r ≈ 0.6 m | 1278 kPa | 1276 kPa | −0.10 % (≤ 3 %) | agrees |
| hoop stress at r ≈ 0.8 m | 858.6 kPa | 857.9 kPa | −0.08 % (≤ 3 %) | agrees |

*Note:* The circle is replaced by 12 chords in the quarter.

### P3 T beam: a rib under a plate

**Data:** Span 8 m, a plate 1.2 × 0.12 m (shell, ν = 0), a rib 0.3 × 0.4 m under the plate (bar), q = 20 kN/m, E = 30 GPa.

**Hand calculation:** The T section as a whole (the parallel axis theorem), the deflection from bending and the shear of the web.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| deflection in the middle | 5.819 mm | 5.899 mm | +1.38 % (≤ 3 %) | agrees |
| tension of the rib | 439.4 kN | 437.4 kN | −0.46 % (≤ 2 %) | agrees |
| own moment of the rib | 41.31 kNm | 41.72 kNm | +1.01 % (≤ 3 %) | agrees |

### P4 Clamped circular plate

**Data:** Radius 2 m, t = 0.1 m, p = 10 kN/m², ν = 0.2; a polygon of 48 sides.

**Hand calculation:** The closed solution: w₀ = pR⁴/64D + pR²/4κGt, m₀ = (1+ν)pR²/16, mR = −pR²/8.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| deflection of the middle | 0.9696 mm | 0.9625 mm | −0.73 % (≤ 2 %) | agrees |
| moment in the middle (the mean to r = 0.3 m) | 2.936 kNm/m | 2.947 kNm/m | +0.38 % (≤ 2 %) | agrees |
| clamping moment from the reactions | 5 kNm/m | 4.972 kNm/m | −0.57 % (≤ 3 %) | agrees |

### P5 Cladding on four beams

**Data:** A rectangular frame 6 × 4 m on its four corners, a two-way cladding with a load of 5 kN/m².

**Hand calculation:** The envelope of tributary areas: trapezoids on the 6 m beams, triangles on the 4 m ones.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| moment in the 6 m beam | 38.33 kNm | 38.32 kNm | −0.02 % (≤ 1 %) | agrees |
| moment in the 4 m beam | 13.33 kNm | 13.33 kNm | −0.06 % (≤ 1 %) | agrees |

## Buckling, vibrations, large displacements

### D1 Natural vibrations of beams

**Data:** A steel beam of 6 m, 0.1 × 0.12 m (vertical vibrations): fixed at both ends; fixed–pinned; a cantilever with a mass of 1 t at its tip.

**Hand calculation:** The frequency equations: cos β·cosh β = 1; tan β = tanh β; 1 + cos β·cosh β = μβ(sin β·cosh β − cos β·sinh β), μ – the ratio of the masses.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| f1, fixed at both ends | 17.55 Hz | 17.51 Hz | −0.26 % (≤ 1.5 %) | agrees |
| f2, fixed at both ends | 48.39 Hz | 48.11 Hz | −0.56 % (≤ 1.5 %) | agrees |
| f1, fixed–pinned | 12.1 Hz | 12.08 Hz | −0.14 % (≤ 1.5 %) | agrees |
| f2, fixed–pinned | 39.2 Hz | 39.06 Hz | −0.37 % (≤ 1.5 %) | agrees |
| f1, cantilever with a mass | 0.9676 Hz | 0.9675 Hz | −0.02 % (≤ 1.5 %) | agrees |

*Note:* The program takes the shear deformation into account; the Euler–Bernoulli equations leave it out – hence frequencies lower by up to about 1 %.

### G1 Large displacements of a cantilever

**Data:** A cantilever of 10 m, 0.4 × 0.2 m, E = 210 GPa, a vertical force P at the tip keeping its direction, PL²/EI = 2 and 8.

**Hand calculation:** The equation of the elastica EIθ″ = −P·cos θ integrated by Runge–Kutta, shooting at the condition θ′(L) = 0.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| deflection of the tip / L, PL²/EI = 2 | 0.4935 | 0.4936 | +0.02 % (≤ 0.5 %) | agrees |
| shortening / L, PL²/EI = 2 | 0.1606 | 0.1607 | +0.02 % (≤ 0.5 %) | agrees |
| deflection of the tip / L, PL²/EI = 8 | 0.785 | 0.7853 | +0.04 % (≤ 0.5 %) | agrees |
| shortening / L, PL²/EI = 8 | 0.5048 | 0.5049 | +0.01 % (≤ 0.5 %) | agrees |

### G2 Snap-through of a shallow truss

**Data:** Two pinned bars ⌀50 mm, span 2 × 5 m, rise 0.5 m, a vertical force at the crown.

**Hand calculation:** The equilibrium in the deformed position; the maximum of P(w) found numerically.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| the snap-through force | 157.1 kN | 157 kN | −0.07 % (≤ 1 %) | agrees |

### U1 Buckling of columns with different ends

**Data:** A steel column of 5 m, section 0.1 × 0.1 m: fixed–pinned, fixed–free, with a rotational spring at its foot (k = 1500 kNm/rad), pinned at the top.

**Hand calculation:** The transcendental equations: tan(kL) = kL; cos(kL) = 0; with the spring tan(x) = x·c/(c + x²), c = kL/EI.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| Ncr, the column fixed–pinned | 1413 kN | 1410 kN | −0.23 % (≤ 1 %) | agrees |
| Ncr, the column fixed–free | 172.7 kN | 172.7 kN | −0.03 % (≤ 1 %) | agrees |
| Ncr, the column spring–pinned | 1040 kN | 1038 kN | −0.16 % (≤ 1 %) | agrees |

### U2 Sway buckling of a portal

**Data:** Columns of 4 m pinned at the feet, a beam of 6 m; all bars 0.1 × 0.1 m, steel; vertical forces on both columns.

**Hand calculation:** The equation of the antisymmetric mode: x·tan x = 6·(Ib/b)/(Ic/h), x = h√(N/EI).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| Ncr of a column | 174.9 kN | 174.8 kN | −0.07 % (≤ 1 %) | agrees |

### U3 Buckling of plates in compression and in shear

**Data:** A steel plate 1 × 1 m, t = 10 mm, simply supported round it; compression nx = 100 kN/m, then pure shear nxy = 100 kN/m.

**Hand calculation:** Compression: k = 4. Shear: the Ritz method with 12 × 12 sine functions (exactly k = 9.32).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| coefficient k, compression | 4 | 3.977 | −0.57 % (≤ 1.5 %) | agrees |
| coefficient k, shear | 9.325 | 9.366 | +0.44 % (≤ 1.5 %) | agrees |

## Yielding, cracking, slip, contact, cables, stages

### N1 Limit load of a portal frame

**Data:** A frame 6 × 4 m with fixed feet, bars 0.1 × 0.1 m, fy = 235 MPa; a horizontal force H = 30 kN at the corner and a vertical one V = 60 kN in the middle of the beam, the factor λ.

**Hand calculation:** The kinematic method: the least factor of the mechanisms of the beam (4Mp), of sway (4Mp) and the combined one (6Mp).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| limit factor, sections of fibres | 1.175 | 1.175 | +0.02 % (≤ 1 %) | agrees |
| limit factor, plastic hinges (the strength My given) | 1.175 | 1.175 | +0.00 % (≤ 0.5 %) | agrees |

### N2 Rectangular section in bending with an axial force

**Data:** A cantilever of 1 m, 0.1 × 0.2 m, fy = 235 MPa, at its tip a tension of 3000 kN and a moment of 120 kNm growing together.

**Hand calculation:** The interaction curve M/Mp + (N/Np)² = 1.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| limit factor | 1.061 | 1.057 | −0.37 % (≤ 1 %) | agrees |

### N3 Limit load of a circular plate

**Data:** A steel plate R = 1 m, t = 20 mm, fy = 235 MPa, clamped round it; a quarter of a polygon of 48 sides.

**Hand calculation:** The equilibrium (r·m\_r)′ = m\_φ − p·r²/2 with the yield condition of Huber–Mises, integrated from the centre; p such that m\_r(R) = −2mp/√3.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| p·R²/mp, mesh 0.03 m | 12.55 | 13 | +3.60 % (≤ 5 %) | agrees |
| p·R²/mp, extrapolated from the meshes 0.05 and 0.03 m | 12.55 | 12.4 | −1.21 % (≤ 2 %) | agrees |

*Note:* The plastic hinge at the clamped edge has the width of an element, so the result is too high in proportion to the mesh: 0.08 m by 10 %, 0.05 m by 7 %, 0.03 m by 4 %. The mesh has to be refined where the yield lines are expected.

### N4 Limit pressure of a thick tube (solids)

**Data:** Radii 0.1 and 0.2 m, fy = 235 MPa without hardening, plane strain; a quarter of TET10 solids.

**Hand calculation:** p = 2/√3 · fy · ln(b/a).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| limit pressure | 188.1 MPa | 187.7 MPa | −0.21 % (≤ 2 %) | agrees |

### N5 Bearing capacity of a strip (Prandtl)

**Data:** Weightless soil φ = 0, c = 10 kPa, a strip 2 m wide; a half of it of solids, plane strain.

**Hand calculation:** q = (2 + π)·c.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| limit load | 51.42 kPa | 51.81 kPa | +0.77 % (≤ 3 %) | agrees |

### N6 Cracking of a reinforced tie

**Data:** A wall (shell) 2 × 0.2 m, t = 0.2 m, a bar ⌀20 in its axis bonded with the concrete, fct = 2 MPa, E = 30 GPa, an axial force of 150 kN at the ends of the bar.

**Hand calculation:** In a crack the steel takes the whole force: N = P; the elongation between that of the uncracked section and that of the bare bar.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| force of the steel in a crack | 150 kN | 150.2 kN | +0.10 % (≤ 5 %) | agrees |
| elongation between the uncracked section and the bare bar | yes | yes | – | agrees |
| the concrete is cracked | yes | yes | – | agrees |

### N7 Pull-out of a bar with a partial slip

**Data:** A bar ⌀20 mm (E = 200 GPa) in a rigid block along 0.8 m; an elastic-plastic bond τ = 2 MPa at s₁ = 1 mm; a force of 75 kN.

**Hand calculation:** A slipping part of the length x and an elastic one: P = τπd·x + (τπd/α)·tanh α(L−x), α² = τπd/(s₁·EA).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| slip of the loaded end | 1.041 mm | 1.041 mm | −0.00 % (≤ 2 %) | agrees |

### N8 Contact with friction: sliding and uplift

**Data:** A block 1 × 1 × 0.5 m on a block, μ = 0.5, a pressure of 100 kPa. The sliding by a growing horizontal force; a rigid block with a force at an eccentricity of 0.3 m on a thin soft layer.

**Hand calculation:** FS = μN/H; a triangular block of stress on the length 3(b/2 − e), σmax = 2N/(3(b/2 − e)).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| safety against sliding at H = 30 kN | 1.667 | 1.66 | −0.40 % (≤ 1.5 %) | agrees |
| pressure at x = 0.95 m | 61.11 kPa | 61.08 kPa | −0.05 % (≤ 3 %) | agrees |
| pressure at x = 0.7 m | 33.33 kPa | 33.35 kPa | +0.04 % (≤ 3 %) | agrees |
| pressure of the lifted part | 0 kPa | 0 kPa | +0.00 % (exact) | agrees |

### N9 Straight cable loaded in its middle

**Data:** A cable ⌀10 mm, span 10 m, E = 200 GPa, a force of 5 kN in the middle, no initial tension.

**Hand calculation:** The equilibrium in the deformed position: 2N·f/l = P, N = EA(l − l₀)/l₀.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| sag | 341.8 mm | 341.8 mm | +0.00 % (≤ 0.5 %) | agrees |
| force of the cable | 36.66 kN | 36.66 kN | +0.00 % (≤ 0.5 %) | agrees |

### N10 Stages of construction: a prop added and taken away

**Data:** A beam of 8 m, 0.2 × 0.4 m. Stage 1: g = 10 kN/m without the prop; stage 2: a support added in the middle; stage 3: q = 15 kN/m; stage 4: the support taken away.

**Hand calculation:** Superposition: after stage 3 M = gL²/8 and the two-span moment of q (with the shear, by the force method), after stage 4 a simple beam under g + q.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| deflection after the stage 1 | 16.76 mm | 16.76 mm | −0.00 % (≤ 0.5 %) | agrees |
| reaction of the support after the stage 3 | 74.89 kN | 74.89 kN | +0.00 % (≤ 0.5 %) | agrees |
| moment in the middle after the stage 3 | 50.21 kNm | 50.21 kNm | −0.00 % (≤ 0.5 %) | agrees |
| deflection after the stage 4 | 41.91 mm | 41.91 mm | −0.00 % (≤ 0.5 %) | agrees |

## Slopes, water, heat, temperature

### C1 Two-layer wall – heat transfer

**Data:** Layers of 0.2 m (λ = 1.7) and 0.1 m (λ = 0.04 W/mK), +20 °C with h = 7.7 and −20 °C with h = 25 W/m²K.

**Hand calculation:** The sum of the thermal resistances.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| temperature of the inner surface | 18.14 °C | 18.14 °C | −0.00 % (≤ 0.01 %) | agrees |
| temperature between the layers | 16.45 °C | 16.45 °C | −0.00 % (≤ 0.01 %) | agrees |

### C2 Cooling of a wall – transient flow

**Data:** A wall of 0.4 m, λ = 2 W/mK, ρc = 1 MJ/m³K, from 100 °C, air of 0 °C on both sides, h = 10 W/m²K (Bi = 1).

**Hand calculation:** The Fourier series with the roots β·tan β = Bi.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| the middle after 3 h | 75.01 °C | 75.01 °C | +0.00 % (≤ 1 %) | agrees |
| the surface after 3 h | 48.97 °C | 48.96 °C | −0.01 % (≤ 1 %) | agrees |
| the middle after 6 h | 50.32 °C | 50.32 °C | −0.00 % (≤ 1 %) | agrees |
| the surface after 6 h | 32.82 °C | 32.81 °C | −0.00 % (≤ 1 %) | agrees |
| the middle after 12 h | 22.62 °C | 22.62 °C | −0.01 % (≤ 1 %) | agrees |
| the surface after 12 h | 14.75 °C | 14.75 °C | −0.01 % (≤ 1 %) | agrees |

### C3 Seepage under a dam

**Data:** A pervious layer of 6 m, k = 10⁻⁴ m/s, a flat impervious base of 8 m, a difference of the water levels of 5 m; the region of 30 m on each side.

**Hand calculation:** The conformal mapping: Q = k·ΔH·K(√(1−m²))/(2K(m)), m = tanh(πB/4T) (Harr).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| discharge per metre | 19.52 m³/d | 19.58 m³/d | +0.30 % (≤ 2 %) | agrees |

### C4 Temperature: a frame and a clamped beam

**Data:** A beam of 6 m fixed at both ends, 0.2 × 0.4 m, heated by 30 K with a difference of 20 K between its edges; a portal with fixed columns (b = 6, h = 4 m, bars 0.3 × 0.3 m), the beam heated by 40 K.

**Hand calculation:** N = −EA·αΔT, M = EI·αΔT/h; the frame – the displacement method with the elongation αΔT·b.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| axial force | −720 kN | −720 kN | −0.00 % (≤ 0.2 %) | agrees |
| bending moment | 16 kNm | 16 kNm | +0.00 % (≤ 0.2 %) | agrees |
| the frame: moment at the foot of a column | 5.685 kNm | 5.652 kNm | −0.59 % (≤ 2 %) | agrees |

### Z1 Stability of a slope – limit analysis

**Data:** Height 8 m, γ = 20 kN/m³: slope 60°, φ = 20°, c = 20 kPa; slope 45°, φ = 25°, c = 15 kPa; slope 70°, φ = 0, c = 40 kPa. ψ = φ.

**Hand calculation:** The kinematic theorem: a rotation along a logarithmic spiral through the toe, the least F of 155 000 spirals.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| FS, FEM, β = 60°, φ = 20° | 1.171 | 1.197 | +2.20 % (≤ 3 %) | agrees |
| FS, Bishop, β = 60°, φ = 20° | 1.171 | 1.149 | −1.88 % (≤ 3 %) | agrees |
| FS, FEM, β = 45°, φ = 25° | 1.387 | 1.416 | +2.04 % (≤ 3 %) | agrees |
| FS, Bishop, β = 45°, φ = 25° | 1.387 | 1.383 | −0.33 % (≤ 3 %) | agrees |
| FS, FEM, β = 70°, φ = 0° | 1.2 | 1.197 | −0.23 % (≤ 3 %) | agrees |
| FS, Bishop, β = 70°, φ = 0° | 1.2 | 1.199 | −0.01 % (≤ 3 %) | agrees |

*Note:* The kinematic solution is an upper bound. The FEM result falls with a finer mesh (β = 45°: 0.8 m – 1.434; 0.5 m – 1.416; 0.35 m – 1.404), so it is 1–3 % too high, on the unsafe side; that is why the program gives the result of Bishop beside it.

### Z2 Slope with the water table at its surface

**Data:** Slope 1:2, a cohesionless soil φ = 40°, γsat = 20 kN/m³, the water table at the surface (hydrostatic below the table).

**Hand calculation:** The infinite slope: F = (1 − γw/(γ·cos²β))·tan φ / tan β.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| FS, Bishop | 0.6293 | 0.6327 | +0.54 % (≤ 2 %) | agrees |

## Design: concrete, steel, timber; combinations

### K1 One-way reinforced concrete slab

**Data:** A strip 5 × 1 m, t = 0.20 m, C30/37, B500, cover 25 mm, ⌀10; g = 8 kN/m² (with the self weight), q = 4 kN/m²; φ = 2, no shrinkage.

**Hand calculation:** Reinforcement: the resistance integrated in 4000 strips with the parabola–rectangle diagram (the program: the rectangular block). Deflection: the curvatures (7.18) integrated along the strip. VRd,c (6.2), the crack (7.8)–(7.11).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| reinforcement in the middle of the span | 742.3 mm²/m | 740.5 mm²/m | −0.25 % (≤ 2 %) | agrees |
| crack width, ⌀10 at 90 mm | 0.1318 mm | 0.1315 mm | −0.24 % (≤ 3 %) | agrees |
| long-term deflection (cracked) | 20.56 mm | 20.42 mm | −0.67 % (≤ 4 %) | agrees |
| shear near the support (mean) | 35.7 kN/m | 34.83 kN/m | −2.43 % (≤ 3 %) | agrees |
| vRd,c (6.2a) | 0.6398 MPa | 0.6396 MPa | −0.02 % (≤ 1 %) | agrees |

### K2 Punching at an inner column

**Data:** A column 0.4 × 0.4 m under the middle of a slab 6 × 6 m, t = 0.25 m, C30/37, ⌀16 at 125 mm at the top both ways (cover 25 mm), a design load of 15 kN/m², symmetrical.

**Hand calculation:** vEd = V/(u₁d), u₁ = 4c + 4πd; vRd,c (6.47) with ρ = √(ρxρy); at the column vRd,max = 0.4ν·fcd.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| punching force | 540 kN | 540 kN | −0.00 % (≤ 1 %) | agrees |
| control perimeter u₁ | 4.226 m | 4.226 m | +0.00 % (≤ 0.5 %) | agrees |
| β with symmetry | 1 | 1 | +0.00 % (≤ 0.5 %) | agrees |
| stress on u₁ | 0.6113 MPa | 0.6113 MPa | −0.00 % (≤ 0.5 %) | agrees |
| vRd,c | 0.7244 MPa | 0.7276 MPa | +0.44 % (≤ 0.5 %) | agrees |
| vRd,max at the column | 4.526 MPa | 4.526 MPa | +0.00 % (≤ 0.5 %) | agrees |

### K3 Reinforced concrete beam

**Data:** A beam of 6 m, 0.3 × 0.5 m, C30/37, cover 25 mm, stirrups ⌀8, bars ⌀20 (d = 0.457 m), g = 20, q = 10 kN/m; φ = 2.

**Hand calculation:** Bending – the section in strips; stirrups (6.8) with cot θ = 2; deflection – the curvatures integrated twice.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| reinforcement in the middle of the span | 1032 mm² | 1030 mm² | −0.25 % (≤ 2 %) | agrees |
| stirrups at the support Asw/s | 352.3 mm²/m | 352.3 mm²/m | −0.00 % (≤ 1 %) | agrees |
| long-term deflection | 12.78 mm | 12.8 mm | +0.19 % (≤ 3 %) | agrees |

### K4 Slender cantilever column

**Data:** A column of 4 m, 0.3 × 0.3 m, C30/37, N = 400 kN, H = 10 kN at the top (design values), ⌀20, stirrups ⌀8, cover 25 mm; l₀ = 2l, φef = 0.

**Hand calculation:** The nominal curvature, 5.8.8: 1/r₀ = εyd/(0.45d), e₂ = (1/r)·l₀²/10.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| slenderness | 92.38 | 92.38 | +0.00 % (≤ 0.1 %) | agrees |
| eccentricity e₂ | 120.3 mm | 120.3 mm | +0.00 % (≤ 0.5 %) | agrees |
| second-order moment at the foot | 88.12 kNm | 88.12 kNm | −0.00 % (≤ 0.5 %) | agrees |

### K5 Anchorage of bars and fire resistance

**Data:** C30/37, a bar ⌀12 fully used, cover 25 mm, spacing 200 mm, good conditions; a one-way slab and a flat slab REI 120.

**Hand calculation:** (8.2)–(8.4), (8.10): fbd = 2.25·0.7·fctm/1.4, lb,rqd = ⌀·fyd/(4fbd); Tables 5.8 and 5.9 of PN-EN 1992-1-2.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| fbd | 3.259 MPa | 3.259 MPa | +0.00 % (≤ 0.1 %) | agrees |
| lbd of a straight bar | 335.2 mm | 335.2 mm | +0.00 % (≤ 0.2 %) | agrees |
| lap length (100 %) | 502.9 mm | 502.9 mm | +0.00 % (≤ 0.2 %) | agrees |
| REI 120, one-way slab: thickness | 120 mm | 120 mm | +0.00 % (exact) | agrees |
| REI 120, one-way slab: a | 40 mm | 40 mm | +0.00 % (exact) | agrees |
| REI 120, flat slab: thickness | 200 mm | 200 mm | +0.00 % (exact) | agrees |
| REI 120, flat slab: a | 35 mm | 35 mm | +0.00 % (exact) | agrees |

### M1 Steel beam IPE 300 – lateral-torsional buckling

**Data:** S235, L = 6 m, g = q = 5 kN/m on the upper flange, fork supports at the ends.

**Hand calculation:** Mcr from the differential equation of lateral-torsional buckling EIω·θ⁗ − GIt·θ″ − (M²/EIz)·θ − q·zg·θ = 0, finite differences (200 intervals); χLT by 6.3.2.3; the section from the catalogue.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| use of the section | 0.4342 | 0.4338 | −0.09 % (≤ 1 %) | agrees |
| use in lateral-torsional buckling | 0.8809 | 0.883 | +0.23 % (≤ 2 %) | agrees |
| deflection | 9.617 mm | 9.865 mm | +2.59 % (≤ 4 %) | agrees |

*Note:* The deflection of the program has the shear of the web (about 2–3 %).

### M2 Column of a sway frame, HEB 200

**Data:** A frame 8 × 5 m, columns HEB 200 pinned at the feet, a beam IPE 400, S355, forces of 500 kN (design) on the columns; held out of its plane at the nodes.

**Hand calculation:** The length of buckling from the equation x·tan x = 6(Ib/b)/(Ic/h), Lcr = πh/x; χ of the curve b.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| length of buckling in the plane of the frame | 10.65 m | 10.72 m | +0.60 % (≤ 2 %) | agrees |
| use in buckling | 0.6059 | 0.6115 | +0.93 % (≤ 3 %) | agrees |

### M3 Cold-formed lipped channel

**Data:** C 200 × 70 × 20 × 2 mm, S350GD, r = 3 mm: pure compression; and a plain channel 200 × 70 × 2 mm – the warping constant and the shear centre.

**Hand calculation:** PN-EN 1993-1-3, 5.5.3.2: the iteration of χd of the edge stiffener on its spring, the effective widths by PN-EN 1993-1-5; Iω = tb³h²(3b + 2h)/(12(6b + h)), e = 3b²/(h + 6b).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| Iω of the plain channel | 2115 cm⁶ | 2115 cm⁶ | +0.00 % (≤ 0.2 %) | agrees |
| the shear centre from the web | 23.34 mm | 23.34 mm | +0.00 % (≤ 0.2 %) | agrees |
| χd of the stiffener | 0.7283 | 0.7283 | +0.00 % (≤ 0.5 %) | agrees |
| Aeff in compression | 448 mm² | 447.7 mm² | −0.07 % (≤ 0.5 %) | agrees |

### O1 Combinations and arrangements of imposed loads

**Data:** G, Q (cat. B), S, W – the combinations (6.10a/b); a four-span beam 4 × 6 m with q = 10 kN/m on any spans.

**Hand calculation:** The largest sum γψF of the variants written by hand; the beam – the envelope of all 16 arrangements by the theorem of three moments.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| largest STR value (6.10a/b) | 99.7 kN | 99.7 kN | +0.00 % (exact) | agrees |
| largest span moment | 35.87 kNm | 35.88 kNm | +0.03 % (≤ 1 %) | agrees |
| largest support moment | −43.39 kNm | −43.3 kNm | +0.21 % (≤ 1 %) | agrees |

### T1 Timber beam and column

**Data:** A beam C24 100 × 240 mm, 5 m, g = 1, q = 2 kN/m, service class 1; a column GL24h 160 × 160 mm, 4 m, N = 100 kN (design, medium-term), class 3.

**Hand calculation:** PN-EN 1995-1-1: (6.11), (6.13) with kcr = 0.67, (6.25)–(6.29), (2.3), (2.4).

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| bending | 0.9588 | 0.9588 | −0.00 % (≤ 0.5 %) | agrees |
| shear | 0.4121 | 0.4121 | −0.00 % (≤ 0.5 %) | agrees |
| winst | 19.95 mm | 19.94 mm | −0.03 % (≤ 0.5 %) | agrees |
| wfin | 26.33 mm | 26.32 mm | −0.03 % (≤ 0.5 %) | agrees |
| buckling of the column | 0.6589 | 0.6589 | +0.00 % (≤ 0.5 %) | agrees |

## Wind and snow from the flow simulation (CFD)

### F1 Wind CFD: a cube

**Data:** A closed building: 12 m along the wind, 12 m across, height 12 m, a flat roof, terrain II, accuracy “normal”.

**Hand calculation:** PN-EN 1991-1-4: 7.2.2 (walls D and E, Table 7.1) acting together, without the correlation factor of 7.2.2(3); the internal pressure cancels out.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| drag / (qp·A) | 1.3 | 1.293 | −0.53 % (≤ 25 %) | agrees |
| side force / drag | 0 | 0.1095 | +10.95 % (≤ 8 %) | DISAGREES |
| internal pressure on the roof / (qp·A) | 0.5 | 0.5 | −0.00 % (≤ 1 %) | agrees |

*Note:* The tolerance of 25 %: the code gives one value for a wide group of buildings, the simulation the pressures of the very shape. The code lets the sum of the pressure and the suction of the walls be reduced (0.85 for h/d ≤ 1), as their peaks do not come at the same moment; KAYENN does not reduce it (the safe side), so the values without it are compared. With the reduction the differences would be +17 % (F1), +27 % (F2) and +17 % (F3). The side force should be zero by symmetry; what remains is the scatter of an average over a limited time (about 40 h/U, tens of seconds of wind). It was checked on the cube with other gusts (accuracy “fast”): drag 1.01–1.18, side force 4–6 % of the drag.

### F2 Wind CFD: a low building

**Data:** A closed building: 12 m along the wind, 24 m across, height 6 m, a flat roof, terrain II, accuracy “normal”.

**Hand calculation:** PN-EN 1991-1-4: 7.2.2 (walls D and E, Table 7.1) acting together, without the correlation factor of 7.2.2(3); the internal pressure cancels out.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| drag / (qp·A) | 1.1 | 1.186 | +7.78 % (≤ 25 %) | agrees |
| side force / drag | 0 | −0.02881 | −2.88 % (≤ 8 %) | agrees |
| internal pressure on the roof / (qp·A) | 0.5 | 0.5 | +0.00 % (≤ 1 %) | agrees |

*Note:* The tolerance of 25 %: the code gives one value for a wide group of buildings, the simulation the pressures of the very shape. The code lets the sum of the pressure and the suction of the walls be reduced (0.85 for h/d ≤ 1), as their peaks do not come at the same moment; KAYENN does not reduce it (the safe side), so the values without it are compared. With the reduction the differences would be +17 % (F1), +27 % (F2) and +17 % (F3). The side force should be zero by symmetry; what remains is the scatter of an average over a limited time (about 40 h/U, tens of seconds of wind). It was checked on the cube with other gusts (accuracy “fast”): drag 1.01–1.18, side force 4–6 % of the drag.

### F3 Wind CFD: a tall building

**Data:** A closed building: 12 m along the wind, 12 m across, height 30 m, a flat roof, terrain II, accuracy “normal”.

**Hand calculation:** PN-EN 1991-1-4: 7.2.2 (walls D and E, Table 7.1) acting together, without the correlation factor of 7.2.2(3); the internal pressure cancels out.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| drag / (qp·A) | 1.375 | 1.452 | +5.61 % (≤ 25 %) | agrees |
| side force / drag | 0 | 0.1064 | +10.64 % (≤ 8 %) | DISAGREES |
| internal pressure on the roof / (qp·A) | 0.5 | 0.5 | +0.00 % (≤ 1 %) | agrees |

*Note:* The tolerance of 25 %: the code gives one value for a wide group of buildings, the simulation the pressures of the very shape. The code lets the sum of the pressure and the suction of the walls be reduced (0.85 for h/d ≤ 1), as their peaks do not come at the same moment; KAYENN does not reduce it (the safe side), so the values without it are compared. With the reduction the differences would be +17 % (F1), +27 % (F2) and +17 % (F3). The side force should be zero by symmetry; what remains is the scatter of an average over a limited time (about 40 h/U, tens of seconds of wind). It was checked on the cube with other gusts (accuracy “fast”): drag 1.01–1.18, side force 4–6 % of the drag.

### F4 Wind CFD: a single column

**Data:** A column 0.3 × 0.3 m, height 6 m, terrain II.

**Hand calculation:** PN-EN 1991-1-4, 7.6: cf,0 = 2.1 (d/b = 1), ψr = ψλ = 1; the force Σ cf·qp(z)·b.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| drag of the column | 2.082 kN | 2.357 kN | +13.21 % (≤ 10 %) | DISAGREES |

*Note:* cf,0 is an input of the simulation (the drag of a bar put into the flow). The example checks that a drag slowing down its own stream still gives the whole force. The excess is on the safe side. Its reason was checked: without gusts the program gives +6 %, with three different sets of gusts from +4 % to +13 % – the scatter of an average over a limited time.

### F5 Snow CFD: a roof beside a taller building

**Data:** A lower roof 12 × 20 m (h = 4 m) beside a building 10 × 20 m higher by 4 m, sk = 0.9 kN/m², the wind from the side of the taller one.

**Hand calculation:** PN-EN 1991-1-3: 5.3.2 (μ₁ = 0.8); 5.3.6: μw = (b₁ + b₂)/2h = 2.75, not more than γh/sk and 4.

| Quantity | By hand | KAYENN | Difference (tolerance) | Result |
| --- | --- | --- | --- | --- |
| without wind: the sum / (sk·A) | 0.8 | 0.8 | −0.00 % (≤ 2 %) | agrees |
| largest s/sk of the drift at the step | 2.75 | 2.969 | +7.97 % (≤ 25 %) | agrees |

## Scope and limits

- The examples are simple because only such ones can be calculated by hand. They check the methods of the program, not whether a model built by the user is right.
- A finite element result depends on the mesh. The notes of the examples with yielding and of the slopes say how the result converges with a finer mesh.
- Limit loads and the stability of slopes from finite elements converge to the exact result from above, i.e. from the unsafe side. The mesh has to be refined until the result stops changing.
- The CFD wind and snow were compared with the code only for the order of magnitude and the resultants. The code generalises many shapes; the simulation calculates one. Three comparisons of the simulated wind are beyond the tolerance (F1, F3, F4): the result is an average over a short time and has a statistical scatter of several per cent of the drag, up to about 13 % in the cases checked.
- Not checked by separate examples: redistribution and averaging of moments in slabs, walls with second-order effects, soil reinforcement in a slope and the check to PN-EN 1997-1. The tests of the program cover them with hand calculations.
- The code loads are checked by a separate document (in Polish): [walidacja_pl.md](walidacja_pl.md).
