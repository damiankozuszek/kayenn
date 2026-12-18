"""KAYENN FEM – the calculation core of the module „Obliczenia” (no Qt here).

Units everywhere inside: metre, kN, kPa (= kN/m²), radian. Materials: E, G in kPa, weight γ in kN/m³.

Parts of this file:
  elements   – the stiffness of a 3D beam (Timoshenko, eccentric axis), a flat shell triangle (DKT bending + Allman
               membrane with drilling rotations), a flat shell quadrilateral (MITC4 bending / shear + QM6 membrane),
               a quadratic tetrahedron (TET10); results inside the elements
  materials  – presets (concrete EN 1992-1-1 Table 3.1, steel, timber, soil)
  sections   – parametric bar sections (A, I, J, shear areas)
  import     – the AutoCAD drawing (DXF; DWG through ODA File Converter or AutoCAD) → bars, plates, solids, points
  mesh       – Gmsh: the geometry fragmented into one conforming model, sizes, local refinements
  solve      – assembly (scipy.sparse), supports, load cases, one factorisation for all cases
  results    – displacements, reactions, bar forces along the bars, shell forces, solid stresses, nodal averages
"""

import hashlib
import json
import math
import os
import pickle

import numpy as np

# ----------------------------------------------------------------------------------------------------------------
# elements
# ----------------------------------------------------------------------------------------------------------------


def frame_axes(a, b, angle=0.0, vertical_tol=1e-6):
    """Local axes of a bar a→b (rows x, y, z). x – along the bar; z – „up” (positive global Z component), y = z × x
    makes the right-handed set (for a horizontal bar along global X: y = global Y, z = global Z). A vertical bar:
    z – global X turned… i.e. y = global Y, z = x × y. angle – the turn of y, z about x [rad]."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = b - a
    L = np.linalg.norm(x)
    x = x / L
    if math.hypot(x[0], x[1]) < vertical_tol:          # vertical
        y = np.array([0.0, 1.0, 0.0])
        z = np.cross(x, y)
    else:
        y = np.cross((0.0, 0.0, 1.0), x)
        y /= np.linalg.norm(y)
        z = np.cross(x, y)
    if angle:
        c, s = math.cos(angle), math.sin(angle)
        y, z = c * y + s * z, -s * y + c * z
    return np.array([x, y, z]), L


def beam_k_local(L, E, G, A, Iy, Iz, J, Asy=0.0, Asz=0.0):
    """12×12 stiffness of a straight 3D beam in its local axes (DOF per node: ux uy uz rx ry rz). Shear
    deformation (Timoshenko) when the shear areas are given (0 – Euler-Bernoulli)."""
    k = np.zeros((12, 12))
    fz = 12 * E * Iz / (G * Asy * L * L) if Asy > 0 else 0.0     # bending about z (in the xy plane)
    fy = 12 * E * Iy / (G * Asz * L * L) if Asz > 0 else 0.0     # bending about y (in the xz plane)
    ea = E * A / L
    gj = G * J / L
    k[0, 0] = k[6, 6] = ea
    k[0, 6] = k[6, 0] = -ea
    k[3, 3] = k[9, 9] = gj
    k[3, 9] = k[9, 3] = -gj
    # xy plane: uy, rz
    c = E * Iz / (L ** 3 * (1 + fz))
    k[1, 1] = k[7, 7] = 12 * c
    k[1, 7] = k[7, 1] = -12 * c
    k[1, 5] = k[5, 1] = k[1, 11] = k[11, 1] = 6 * L * c
    k[7, 5] = k[5, 7] = k[7, 11] = k[11, 7] = -6 * L * c
    k[5, 5] = k[11, 11] = (4 + fz) * L * L * c
    k[5, 11] = k[11, 5] = (2 - fz) * L * L * c
    # xz plane: uz, ry
    c = E * Iy / (L ** 3 * (1 + fy))
    k[2, 2] = k[8, 8] = 12 * c
    k[2, 8] = k[8, 2] = -12 * c
    k[2, 4] = k[4, 2] = k[2, 10] = k[10, 2] = -6 * L * c
    k[8, 4] = k[4, 8] = k[8, 10] = k[10, 8] = 6 * L * c
    k[4, 4] = k[10, 10] = (4 + fy) * L * L * c
    k[4, 10] = k[10, 4] = (2 - fy) * L * L * c
    return k


def beam_fixed_end(L, qx, qy, qz, Iy=0.0, Iz=0.0, E=1.0, G=1.0, Asy=0.0, Asz=0.0):
    """Fixed-end forces (local, 12) of a uniform load q = (qx, qy, qz) [kN/m] in the local axes: the forces the
    clamped ends EXERT ON the bar are −(this); the equivalent nodal loads are this vector."""
    f = np.zeros(12)
    f[0] = f[6] = qx * L / 2
    f[1] = f[7] = qy * L / 2
    f[2] = f[8] = qz * L / 2
    f[5], f[11] = qy * L * L / 12, -qy * L * L / 12
    f[4], f[10] = -qz * L * L / 12, qz * L * L / 12
    return f


def offset_T(e1, e2):
    """12×12: the axis DOF of an eccentric bar from the node DOF – u_axis = u_node + θ × e (e – the offset vector
    of each end in the same axes as the DOF)."""
    T = np.eye(12)
    for i, e in ((0, e1), (6, e2)):
        ex, ey, ez = e
        # θ × e = [θy ez − θz ey, θz ex − θx ez, θx ey − θy ex]
        T[i:i + 3, i + 3:i + 6] = [[0.0, ez, -ey], [-ez, 0.0, ex], [ey, -ex, 0.0]]
    return T


def rot12(R):
    T = np.zeros((12, 12))
    for i in range(4):
        T[3 * i:3 * i + 3, 3 * i:3 * i + 3] = R
    return T


# --- plates: DKT (Batoz, Bathe, Ho 1980) – thin plate triangle; DOF per node w, θx, θy (θx = w,y, θy = −w,x)

def _dkt_hderiv(xi, eta, P, q, r, t):
    P4, P5, P6 = P
    q4, q5, q6 = q
    r4, r5, r6 = r
    t4, t5, t6 = t
    a, b = 1 - 2 * xi, 1 - 2 * eta
    hx_x = [P6 * a + (P5 - P6) * eta, q6 * a - (q5 + q6) * eta, -4 + 6 * (xi + eta) + r6 * a - eta * (r5 + r6),
            -P6 * a + eta * (P4 + P6), q6 * a - eta * (q6 - q4), -2 + 6 * xi + r6 * a + eta * (r4 - r6),
            -eta * (P5 + P4), eta * (q4 - q5), -eta * (r5 - r4)]
    hy_x = [t6 * a + eta * (t5 - t6), 1 + r6 * a - eta * (r5 + r6), -q6 * a + eta * (q5 + q6),
            -t6 * a + eta * (t4 + t6), -1 + r6 * a + eta * (r4 - r6), -q6 * a - eta * (q4 - q6),
            -eta * (t4 + t5), eta * (r4 - r5), -eta * (q4 - q5)]
    hx_e = [-P5 * b - xi * (P6 - P5), q5 * b - xi * (q5 + q6), -4 + 6 * (xi + eta) + r5 * b - xi * (r5 + r6),
            xi * (P4 + P6), xi * (q4 - q6), -xi * (r6 - r4),
            P5 * b - xi * (P4 + P5), q5 * b + xi * (q4 - q5), -2 + 6 * eta + r5 * b + xi * (r4 - r5)]
    hy_e = [-t5 * b - xi * (t6 - t5), 1 + r5 * b - xi * (r5 + r6), -q5 * b + xi * (q5 + q6),
            xi * (t4 + t6), xi * (r4 - r6), -xi * (q4 - q6),
            t5 * b - xi * (t4 + t5), -1 + r5 * b + xi * (r4 - r5), -q5 * b - xi * (q4 - q5)]
    return np.array(hx_x), np.array(hy_x), np.array(hx_e), np.array(hy_e)


def _dkt_coef(x, y):
    P, q, r, t = [], [], [], []
    for i, j in ((1, 2), (2, 0), (0, 1)):              # edges 23, 31, 12 (k = 4, 5, 6)
        xij, yij = x[i] - x[j], y[i] - y[j]
        l2 = xij * xij + yij * yij
        P.append(-6 * xij / l2)
        q.append(3 * xij * yij / l2)
        r.append(3 * yij * yij / l2)
        t.append(-6 * yij / l2)
    return P, q, r, t


def dkt_B(x, y, xi, eta, coef=None):
    """3×9 curvature matrix of DKT at (ξ, η): κ = [βx,x, βy,y, βx,y + βy,x] from U = [w, θx, θy]×3 (Batoz)."""
    P, q, r, t = coef or _dkt_coef(x, y)
    x31, x12 = x[2] - x[0], x[0] - x[1]
    y31, y12 = y[2] - y[0], y[0] - y[1]
    A2 = x31 * y12 - x12 * y31
    hx_x, hy_x, hx_e, hy_e = _dkt_hderiv(xi, eta, P, q, r, t)
    B = np.array([y31 * hx_x + y12 * hx_e,
                  -x31 * hy_x - x12 * hy_e,
                  -x31 * hx_x - x12 * hx_e + y31 * hy_x + y12 * hy_e]) / A2
    return B, A2


TRI3_GP = ((0.5, 0.0), (0.5, 0.5), (0.0, 0.5))         # midside points, weight 1/6 each (exact for degree 2)


def dkt_k(x, y, Db):
    """9×9 bending stiffness of DKT (local DOF w, θx, θy)."""
    coef = _dkt_coef(x, y)
    K = np.zeros((9, 9))
    for xi, eta in TRI3_GP:
        B, A2 = dkt_B(x, y, xi, eta, coef)
        K += B.T @ Db @ B * (A2 / 6.0)
    return K


# --- membranes

def cst_B(x, y):
    A2 = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
    b = [y[1] - y[2], y[2] - y[0], y[0] - y[1]]
    c = [x[2] - x[1], x[0] - x[2], x[1] - x[0]]
    B = np.zeros((3, 6))
    for i in range(3):
        B[0, 2 * i] = b[i]
        B[1, 2 * i + 1] = c[i]
        B[2, 2 * i] = c[i]
        B[2, 2 * i + 1] = b[i]
    return B / A2, A2 / 2.0


def lst_B(x6, y6, L):
    """3×12 strain matrix of the 6-node triangle (straight sides) at area coordinates L (corners 0–2, mids 3:01,
    4:12, 5:20)."""
    L1, L2, L3 = L
    x, y = x6[:3], y6[:3]
    A2 = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
    b = np.array([y[1] - y[2], y[2] - y[0], y[0] - y[1]]) / A2     # ∂Li/∂x
    c = np.array([x[2] - x[1], x[0] - x[2], x[1] - x[0]]) / A2     # ∂Li/∂y
    Ls = (L1, L2, L3)
    dN = np.zeros((6, 2))
    for i in range(3):
        dN[i] = (4 * Ls[i] - 1) * np.array([b[i], c[i]])
    for m, (i, j) in enumerate(((0, 1), (1, 2), (2, 0))):
        dN[3 + m] = 4 * (Ls[i] * np.array([b[j], c[j]]) + Ls[j] * np.array([b[i], c[i]]))
    B = np.zeros((3, 12))
    B[0, 0::2] = dN[:, 0]
    B[1, 1::2] = dN[:, 1]
    B[2, 0::2] = dN[:, 1]
    B[2, 1::2] = dN[:, 0]
    return B, A2 / 2.0


def allman_T(x, y):
    """12×9: the LST DOF (u, v of 3 corners and 3 mids) from the corner DOF (u, v, ωz) – Allman: on the edge ij
    the midside displacement = average + (l/8)(ωj − ωi)·n (n – the outward normal of the edge)."""
    T = np.zeros((12, 9))
    for i in range(3):
        T[2 * i, 3 * i] = 1.0
        T[2 * i + 1, 3 * i + 1] = 1.0
    xc, yc = sum(x) / 3.0, sum(y) / 3.0
    for m, (i, j) in enumerate(((0, 1), (1, 2), (2, 0))):
        dx, dy = x[j] - x[i], y[j] - y[i]
        l = math.hypot(dx, dy)
        nx, ny = dy / l, -dx / l
        if (x[i] + dx / 2 - xc) * nx + (y[i] + dy / 2 - yc) * ny < 0:
            nx, ny = -nx, -ny
        r = 6 + 2 * m
        T[r, 3 * i] = T[r, 3 * j] = 0.5
        T[r + 1, 3 * i + 1] = T[r + 1, 3 * j + 1] = 0.5
        T[r, 3 * i + 2], T[r, 3 * j + 2] = -l / 8 * nx, l / 8 * nx
        T[r + 1, 3 * i + 2], T[r + 1, 3 * j + 2] = -l / 8 * ny, l / 8 * ny
    return T


def allman_k(x, y, Dm, Gt, drill=1e-2):
    """9×9 membrane stiffness (u, v, ωz per node) of the Allman triangle (the LST through allman_T) + the penalty
    of the drilling rotations against the rotation of the continuum at the centre (removes the zero mode of equal
    ω)."""
    x6 = np.array([x[0], x[1], x[2], (x[0] + x[1]) / 2, (x[1] + x[2]) / 2, (x[2] + x[0]) / 2])
    y6 = np.array([y[0], y[1], y[2], (y[0] + y[1]) / 2, (y[1] + y[2]) / 2, (y[2] + y[0]) / 2])
    K6 = np.zeros((12, 12))
    A = 0.0
    for L in ((2 / 3, 1 / 6, 1 / 6), (1 / 6, 2 / 3, 1 / 6), (1 / 6, 1 / 6, 2 / 3)):
        B, A = lst_B(x6, y6, L)
        K6 += B.T @ Dm @ B * (A / 3.0)
    T = allman_T(x, y)
    K = T.T @ K6 @ T
    # drilling penalty: Σ (ωi − r_c)², r_c = (v,x − u,y)/2 at the centre of the LST field
    Bc, _ = lst_B(x6, y6, (1 / 3, 1 / 3, 1 / 3))
    # rotation from LST: r = 0.5(∂v/∂x − ∂u/∂y): rows of B give ∂u/∂x (row 0, u cols) … build directly
    rr = np.zeros(12)
    # Bc[2] = [∂N/∂y for u, ∂N/∂x for v] → r = 0.5(∂N/∂x·v − ∂N/∂y·u)
    rr[0::2] = -0.5 * Bc[2, 0::2]
    rr[1::2] = 0.5 * Bc[2, 1::2]
    r9 = rr @ T
    for i in range(3):
        g = -r9.copy()
        g[3 * i + 2] += 1.0
        K += drill * Gt * A / 3.0 * np.outer(g, g)
    return K


# --- quadrilateral: bilinear shape functions
Q4_NODES = np.array([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)])
G2 = 1.0 / math.sqrt(3.0)
Q4_GP = [(-G2, -G2), (G2, -G2), (G2, G2), (-G2, G2)]


def q4_shape(xi, eta):
    N = 0.25 * (1 + Q4_NODES[:, 0] * xi) * (1 + Q4_NODES[:, 1] * eta)
    dN = np.array([0.25 * Q4_NODES[:, 0] * (1 + Q4_NODES[:, 1] * eta),
                   0.25 * Q4_NODES[:, 1] * (1 + Q4_NODES[:, 0] * xi)])      # 2×4: d/dξ, d/dη
    return N, dN


def qm6_k(x, y, Dm, Gt, drill=1e-2):
    """12×12 membrane stiffness (u, v, ωz per node) of the quadrilateral with incompatible modes (QM6, Taylor's
    correction) + the drilling penalty against the continuum rotation at the centre."""
    X = np.column_stack((x, y))
    _, dN0 = q4_shape(0.0, 0.0)
    J0 = dN0 @ X
    dJ0 = np.linalg.det(J0)
    J0i = np.linalg.inv(J0)
    Kuu = np.zeros((8, 8))
    Kua = np.zeros((8, 4))
    Kaa = np.zeros((4, 4))
    for xi, eta in Q4_GP:
        _, dN = q4_shape(xi, eta)
        J = dN @ X
        dJ = np.linalg.det(J)
        d = np.linalg.solve(J, dN)                   # 2×4 ∂N/∂x, ∂N/∂y
        B = np.zeros((3, 8))
        B[0, 0::2] = d[0]
        B[1, 1::2] = d[1]
        B[2, 0::2] = d[1]
        B[2, 1::2] = d[0]
        # incompatible modes (1 − ξ²), (1 − η²): derivatives through J0, scaled det J0 / det J
        dP = J0i @ np.array([[-2 * xi, 0.0], [0.0, -2 * eta]])   # columns – the two modes
        dP *= dJ0 / dJ
        Ba = np.zeros((3, 4))
        Ba[0, 0::2] = dP[0]
        Ba[1, 1::2] = dP[1]
        Ba[2, 0::2] = dP[1]
        Ba[2, 1::2] = dP[0]
        Kuu += B.T @ Dm @ B * dJ
        Kua += B.T @ Dm @ Ba * dJ
        Kaa += Ba.T @ Dm @ Ba * dJ
    K8 = Kuu - Kua @ np.linalg.solve(Kaa, Kua.T)
    K = np.zeros((12, 12))
    idx = [0, 1, 3, 4, 6, 7, 9, 10]
    K[np.ix_(idx, idx)] = K8
    d = np.linalg.solve(J0, dN0)
    area = 4 * dJ0
    r = np.zeros(12)                                 # continuum rotation at the centre
    r[0::3] = -0.5 * d[1]
    r[1::3] = 0.5 * d[0]
    for i in range(4):
        g = -r.copy()
        g[3 * i + 2] += 1.0
        K += drill * Gt * area / 4.0 * np.outer(g, g)
    return K


def mitc4_k(x, y, Db, Ds):
    """12×12 plate stiffness of MITC4 (Bathe, Dvorkin) – DOF per node w, θx, θy (θx = w,y, θy = −w,x in the thin
    limit). Rotations of the normal: βx = −θy, βy = θx; κ = [βx,x, βy,y, βx,y + βy,x], γ = ∇w − β with the
    assumed covariant shear strains tied at the edge midpoints."""
    X = np.column_stack((x, y))

    def cov_shear(xi, eta):
        """2×12: covariant shear strains [γξ, γη] = [w,ξ − β·x,ξ, w,η − β·x,η] at (ξ, η)."""
        N, dN = q4_shape(xi, eta)
        J = dN @ X                                   # rows: x,ξ ; x,η
        G = np.zeros((2, 12))
        for a in range(2):
            G[a, 0::3] = dN[a]
            # β·x,a = βx x_a + βy y_a ; βx = −θy, βy = θx
            G[a, 1::3] = -N * J[a, 1]
            G[a, 2::3] = N * J[a, 0]
        return G
    gA, gC = cov_shear(0.0, 1.0)[0], cov_shear(0.0, -1.0)[0]
    gB, gD = cov_shear(-1.0, 0.0)[1], cov_shear(1.0, 0.0)[1]
    K = np.zeros((12, 12))
    for xi, eta in Q4_GP:
        N, dN = q4_shape(xi, eta)
        J = dN @ X
        dJ = np.linalg.det(J)
        d = np.linalg.solve(J, dN)
        Bb = np.zeros((3, 12))
        # βx = −θy → columns 2::3 with −; βy = θx → columns 1::3
        Bb[0, 2::3] = -d[0]
        Bb[1, 1::3] = d[1]
        Bb[2, 2::3] = -d[1]
        Bb[2, 1::3] = d[0]
        gxi = 0.5 * (1 + eta) * gA + 0.5 * (1 - eta) * gC
        geta = 0.5 * (1 + xi) * gD + 0.5 * (1 - xi) * gB
        Bs = np.linalg.solve(J, np.vstack((gxi, geta)))    # Cartesian γx, γy
        K += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * dJ
    return K


def plane_stress_D(E, nu):
    return E / (1 - nu * nu) * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1 - nu) / 2]])


def shell_axes(P):
    """Local axes (rows e1, e2, e3) and the centre of a flat shell element from its corner points (n×3). e3 – the
    normal (the mean plane for a warped quad), e1 – along the projection of global X on the plane (global Y when
    the plane is perpendicular to X): the directions of the results do not depend on the node order."""
    P = np.asarray(P, float)
    c = P.mean(axis=0)
    if len(P) == 3:
        n = np.cross(P[1] - P[0], P[2] - P[0])
    else:
        n = np.cross(P[2] - P[0], P[3] - P[1])
    n /= np.linalg.norm(n)
    ref = np.array([1.0, 0.0, 0.0])
    if abs(n[0]) > 0.95:
        ref = np.array([0.0, 1.0, 0.0])
    e1 = ref - n * (ref @ n)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    return np.array([e1, e2, n]), c


def shell_k(P, E, nu, t, drill=1e-2, kshear=5.0 / 6.0):
    """Global stiffness (6 DOF per node: ux uy uz rx ry rz) of a flat shell element with 3 or 4 corners, and the
    local data (axes R, local 2D coordinates) needed for the results."""
    R, c = shell_axes(P)
    loc = (np.asarray(P, float) - c) @ R.T
    x, y = loc[:, 0], loc[:, 1]
    n = len(P)
    G = E / (2 * (1 + nu))
    Dm = plane_stress_D(E, nu) * t
    Db = plane_stress_D(E, nu) * t ** 3 / 12.0
    if n == 3:
        if (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]) < 0:
            raise ValueError("triangle orientation")
        Km = allman_k(x, y, Dm, G * t, drill)
        Kb = dkt_k(x, y, Db)
    else:
        Km = qm6_k(x, y, Dm, G * t, drill)
        Ds = np.eye(2) * kshear * G * t
        Kb = mitc4_k(x, y, Db, Ds)
    Kl = np.zeros((6 * n, 6 * n))
    mi = [6 * i + j for i in range(n) for j in (0, 1, 5)]      # u, v, ωz
    bi = [6 * i + j for i in range(n) for j in (2, 3, 4)]      # w, θx, θy
    Kl[np.ix_(mi, mi)] = Km
    Kl[np.ix_(bi, bi)] = Kb
    T = np.zeros((6 * n, 6 * n))
    for i in range(2 * n):
        T[3 * i:3 * i + 3, 3 * i:3 * i + 3] = R
    return T.T @ Kl @ T, (R, c, x, y)


def shell_forces(P, E, nu, t, ue, data=None, kshear=5.0 / 6.0):
    """Shell forces at the centre of the element from its global displacements ue (6n): dict nx, ny, nxy [kN/m],
    mx, my, mxy [kNm/m] (positive moment – tension at the bottom face, z the local normal e3), qx, qy [kN/m]."""
    R, c, x, y = data if data is not None else shell_k(P, E, nu, t)[1]
    n = len(P)
    ul = np.zeros(6 * n)
    for i in range(2 * n):
        ul[3 * i:3 * i + 3] = R @ ue[3 * i:3 * i + 3]
    um = ul[[6 * i + j for i in range(n) for j in (0, 1, 5)]]
    ub = ul[[6 * i + j for i in range(n) for j in (2, 3, 4)]]
    Dm = plane_stress_D(E, nu) * t
    Db = plane_stress_D(E, nu) * t ** 3 / 12.0
    G = E / (2 * (1 + nu))
    if n == 3:
        x6 = np.array([x[0], x[1], x[2], (x[0] + x[1]) / 2, (x[1] + x[2]) / 2, (x[2] + x[0]) / 2])
        y6 = np.array([y[0], y[1], y[2], (y[0] + y[1]) / 2, (y[1] + y[2]) / 2, (y[2] + y[0]) / 2])
        B, _ = lst_B(x6, y6, (1 / 3, 1 / 3, 1 / 3))
        nm = Dm @ (B @ (allman_T(x, y) @ um))
        Bb, _ = dkt_B(x, y, 1 / 3, 1 / 3)
        kap = -(Bb @ ub)                             # DKT gives −[w,xx, w,yy, 2w,xy]
        q = np.zeros(2)
        # thin plate: q from the moment gradient (mean of the gradients at the three Gauss points)
        coef = _dkt_coef(x, y)
        x31, x12 = x[2] - x[0], x[0] - x[1]
        y31, y12 = y[2] - y[0], y[0] - y[1]
        A2 = x31 * y12 - x12 * y31
        # m is linear in ξ, η: dm/dξ, dm/dη from finite differences of B (exact for a linear field)
        h = 1e-3
        mxi = Db @ (dkt_B(x, y, 1 / 3 + h, 1 / 3, coef)[0] - dkt_B(x, y, 1 / 3 - h, 1 / 3, coef)[0]) @ ub / (2 * h)
        meta = Db @ (dkt_B(x, y, 1 / 3, 1 / 3 + h, coef)[0] - dkt_B(x, y, 1 / 3, 1 / 3 - h, coef)[0]) @ ub / (2 * h)
        # ξ = ((y3−y1)… : ∂ξ/∂x = y31/A2, ∂η/∂x = y12/A2, ∂ξ/∂y = −x31/A2, ∂η/∂y = −x12/A2
        dmx = -(mxi * y31 / A2 + meta * y12 / A2)
        dmy = -(-mxi * x31 / A2 - meta * x12 / A2)
        q[0] = dmx[0] + dmy[2]
        q[1] = dmx[2] + dmy[1]
    else:
        X = np.column_stack((x, y))
        _, dN = q4_shape(0.0, 0.0)
        J = dN @ X
        d = np.linalg.solve(J, dN)
        B = np.zeros((3, 12))
        B[0, 0::3] = d[0]
        B[1, 1::3] = d[1]
        B[2, 0::3] = d[1]
        B[2, 1::3] = d[0]
        nm = Dm @ (B @ um)                           # the incompatible modes are left out (centre: zero there)
        Bb = np.zeros((3, 12))
        Bb[0, 2::3] = -d[0]
        Bb[1, 1::3] = d[1]
        Bb[2, 2::3] = -d[1]
        Bb[2, 1::3] = d[0]
        kap = Bb @ ub
        N, dN0 = q4_shape(0.0, 0.0)
        gs = []
        for (a, xi, eta) in ((0, 0.0, 1.0), (0, 0.0, -1.0), (1, -1.0, 0.0), (1, 1.0, 0.0)):
            Nn, dNn = q4_shape(xi, eta)
            Jn = dNn @ X
            # covariant γ = w,a − (βx x_a + βy y_a), βx = −θy, βy = θx
            g = dNn[a] @ ub[0::3] - (Nn @ (-ub[2::3])) * Jn[a, 0] - (Nn @ ub[1::3]) * Jn[a, 1]
            gs.append(g)
        gcov = np.array([0.5 * (gs[0] + gs[1]), 0.5 * (gs[2] + gs[3])])
        q = kshear * G * t * np.linalg.solve(J, gcov)
    m = Db @ kap
    return dict(nx=nm[0], ny=nm[1], nxy=nm[2], mx=m[0], my=m[1], mxy=m[2], qx=q[0], qy=q[1])



# --- shells, all elements at once (numpy): the same formulas as shell_k / shell_forces, one element per row

def _btdb(B, D, C):
    """Bᵀ·D·C for stacks of matrices (n×…), by matrix products (faster than einsum)."""
    return np.swapaxes(B, 1, 2) @ (D @ C)


def shell_axes_batch(P):
    """P – n×k×3 (k = 3 or 4). Rows e1, e2, e3 of every element (n×3×3) and the centres (n×3); as shell_axes."""
    c = P.mean(axis=1)
    if P.shape[1] == 3:
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    else:
        n = np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1])
    n /= np.linalg.norm(n, axis=1)[:, None]
    ref = np.zeros_like(n)
    ref[:, 0] = 1.0
    sw = np.abs(n[:, 0]) > 0.95
    ref[sw] = (0.0, 1.0, 0.0)
    e1 = ref - n * np.einsum("ij,ij->i", ref, n)[:, None]
    e1 /= np.linalg.norm(e1, axis=1)[:, None]
    e2 = np.cross(n, e1)
    return np.stack((e1, e2, n), axis=1), c


def _pstress(E, nu):
    """n×3×3 plane stress matrices."""
    D = np.zeros((len(E), 3, 3))
    f = E / (1 - nu * nu)
    D[:, 0, 0] = D[:, 1, 1] = f
    D[:, 0, 1] = D[:, 1, 0] = f * nu
    D[:, 2, 2] = f * (1 - nu) / 2
    return D


def _dkt_coef_b(x, y):
    P, q, r, t = [], [], [], []
    for i, j in ((1, 2), (2, 0), (0, 1)):
        xij, yij = x[:, i] - x[:, j], y[:, i] - y[:, j]
        l2 = xij * xij + yij * yij
        P.append(-6 * xij / l2)
        q.append(3 * xij * yij / l2)
        r.append(3 * yij * yij / l2)
        t.append(-6 * yij / l2)
    return P, q, r, t


def dkt_B_batch(x, y, xi, eta, coef=None):
    """n×3×9 DKT curvature matrices at (ξ, η) and 2A (n)."""
    P, q, r, t = coef or _dkt_coef_b(x, y)
    hx_x, hy_x, hx_e, hy_e = (h.T for h in _dkt_hderiv(xi, eta, P, q, r, t))
    x31, x12 = x[:, 2] - x[:, 0], x[:, 0] - x[:, 1]
    y31, y12 = y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]
    A2 = x31 * y12 - x12 * y31
    c = lambda a: a[:, None]
    B = np.stack((c(y31) * hx_x + c(y12) * hx_e,
                  -c(x31) * hy_x - c(x12) * hy_e,
                  -c(x31) * hx_x - c(x12) * hx_e + c(y31) * hy_x + c(y12) * hy_e), axis=1) / A2[:, None, None]
    return B, A2


def lst_B_batch(x6, y6, L):
    """n×3×12 strain matrices of the 6-node triangle at the area coordinates L; area (n)."""
    x, y = x6[:, :3], y6[:, :3]
    A2 = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    b = np.stack((y[:, 1] - y[:, 2], y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]), axis=1) / A2[:, None]
    c = np.stack((x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]), axis=1) / A2[:, None]
    n = len(x)
    dNx, dNy = np.zeros((n, 6)), np.zeros((n, 6))
    for i in range(3):
        dNx[:, i] = (4 * L[i] - 1) * b[:, i]
        dNy[:, i] = (4 * L[i] - 1) * c[:, i]
    for m, (i, j) in enumerate(((0, 1), (1, 2), (2, 0))):
        dNx[:, 3 + m] = 4 * (L[i] * b[:, j] + L[j] * b[:, i])
        dNy[:, 3 + m] = 4 * (L[i] * c[:, j] + L[j] * c[:, i])
    B = np.zeros((n, 3, 12))
    B[:, 0, 0::2] = dNx
    B[:, 1, 1::2] = dNy
    B[:, 2, 0::2] = dNy
    B[:, 2, 1::2] = dNx
    return B, A2 / 2.0


def allman_T_batch(x, y):
    n = len(x)
    T = np.zeros((n, 12, 9))
    for i in range(3):
        T[:, 2 * i, 3 * i] = 1.0
        T[:, 2 * i + 1, 3 * i + 1] = 1.0
    xc, yc = x.mean(axis=1), y.mean(axis=1)
    for m, (i, j) in enumerate(((0, 1), (1, 2), (2, 0))):
        dx, dy = x[:, j] - x[:, i], y[:, j] - y[:, i]
        l = np.hypot(dx, dy)
        nx, ny = dy / l, -dx / l
        s = np.where((x[:, i] + dx / 2 - xc) * nx + (y[:, i] + dy / 2 - yc) * ny < 0, -1.0, 1.0)
        nx, ny = nx * s, ny * s
        r = 6 + 2 * m
        T[:, r, 3 * i] = T[:, r, 3 * j] = 0.5
        T[:, r + 1, 3 * i + 1] = T[:, r + 1, 3 * j + 1] = 0.5
        T[:, r, 3 * i + 2], T[:, r, 3 * j + 2] = -l / 8 * nx, l / 8 * nx
        T[:, r + 1, 3 * i + 2], T[:, r + 1, 3 * j + 2] = -l / 8 * ny, l / 8 * ny
    return T


def _mid6(x):
    return np.column_stack((x, (x[:, 0] + x[:, 1]) / 2, (x[:, 1] + x[:, 2]) / 2, (x[:, 2] + x[:, 0]) / 2))


def tri_k_batch(x, y, Dm, Db, Gt, drill):
    """Membrane (Allman, n×9×9) and bending (DKT, n×9×9) stiffness of triangles."""
    x6, y6 = _mid6(x), _mid6(y)
    T = allman_T_batch(x, y)
    K6 = np.zeros((len(x), 12, 12))
    A = None
    for L in ((2 / 3, 1 / 6, 1 / 6), (1 / 6, 2 / 3, 1 / 6), (1 / 6, 1 / 6, 2 / 3)):
        B, A = lst_B_batch(x6, y6, L)
        K6 += _btdb(B, Dm, B) * (A / 3.0)[:, None, None]
    Km = _btdb(T, K6, T)
    Bc, _ = lst_B_batch(x6, y6, (1 / 3, 1 / 3, 1 / 3))
    rr = np.zeros((len(x), 12))
    rr[:, 0::2] = -0.5 * Bc[:, 2, 0::2]
    rr[:, 1::2] = 0.5 * Bc[:, 2, 1::2]
    r9 = np.einsum("nk,nkj->nj", rr, T)
    w = drill * Gt * A / 3.0
    for i in range(3):
        g = -r9.copy()
        g[:, 3 * i + 2] += 1.0
        Km += w[:, None, None] * g[:, :, None] * g[:, None, :]
    coef = _dkt_coef_b(x, y)
    Kb = np.zeros((len(x), 9, 9))
    for xi, eta in TRI3_GP:
        B, A2 = dkt_B_batch(x, y, xi, eta, coef)
        Kb += _btdb(B, Db, B) * (A2 / 6.0)[:, None, None]
    return Km, Kb


def _q4_d(x, y, xi, eta):
    """Shape functions N (4), dN (2×4) and, for every element, J (n×2×2), det J, ∂N/∂(x, y) (n×2×4)."""
    N, dN = q4_shape(xi, eta)
    J = np.stack((np.stack((dN[0] @ x.T, dN[0] @ y.T), axis=1), np.stack((dN[1] @ x.T, dN[1] @ y.T), axis=1)),
                 axis=1)
    dJ = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
    d = np.linalg.solve(J, np.broadcast_to(dN, (len(x), 2, 4)))
    return N, dN, J, dJ, d


def quad_k_batch(x, y, Dm, Db, Ds, Gt, drill):
    """Membrane (QM6 + drilling, n×12×12) and bending (MITC4, n×12×12) stiffness of quadrilaterals."""
    n = len(x)
    _, _, J0, dJ0, d0 = _q4_d(x, y, 0.0, 0.0)
    J0i = np.linalg.inv(J0)
    Kuu, Kua, Kaa = np.zeros((n, 8, 8)), np.zeros((n, 8, 4)), np.zeros((n, 4, 4))
    Kb = np.zeros((n, 12, 12))
    X = np.stack((x, y), axis=2)

    def cov(xi, eta, a):
        N, dN = q4_shape(xi, eta)
        J = np.einsum("k,nkc->nc", dN[a], X)        # row a of J: (x,a ; y,a)
        G = np.zeros((n, 12))
        G[:, 0::3] = dN[a]
        G[:, 1::3] = -N[None, :] * J[:, 1:2]
        G[:, 2::3] = N[None, :] * J[:, 0:1]
        return G
    gA, gC = cov(0.0, 1.0, 0), cov(0.0, -1.0, 0)
    gB, gD = cov(-1.0, 0.0, 1), cov(1.0, 0.0, 1)
    for xi, eta in Q4_GP:
        N, dN, J, dJ, d = _q4_d(x, y, xi, eta)
        B = np.zeros((n, 3, 8))
        B[:, 0, 0::2] = d[:, 0]
        B[:, 1, 1::2] = d[:, 1]
        B[:, 2, 0::2] = d[:, 1]
        B[:, 2, 1::2] = d[:, 0]
        dP = np.einsum("nij,jk->nik", J0i, np.array([[-2 * xi, 0.0], [0.0, -2 * eta]])) * (dJ0 / dJ)[:, None, None]
        Ba = np.zeros((n, 3, 4))
        Ba[:, 0, 0::2] = dP[:, 0]
        Ba[:, 1, 1::2] = dP[:, 1]
        Ba[:, 2, 0::2] = dP[:, 1]
        Ba[:, 2, 1::2] = dP[:, 0]
        w = dJ[:, None, None]
        Kuu += _btdb(B, Dm, B) * w
        Kua += _btdb(B, Dm, Ba) * w
        Kaa += _btdb(Ba, Dm, Ba) * w
        Bb = np.zeros((n, 3, 12))
        Bb[:, 0, 2::3] = -d[:, 0]
        Bb[:, 1, 1::3] = d[:, 1]
        Bb[:, 2, 2::3] = -d[:, 1]
        Bb[:, 2, 1::3] = d[:, 0]
        gxi = 0.5 * (1 + eta) * gA + 0.5 * (1 - eta) * gC
        geta = 0.5 * (1 + xi) * gD + 0.5 * (1 - xi) * gB
        Bs = np.linalg.solve(J, np.stack((gxi, geta), axis=1))
        Kb += (_btdb(Bb, Db, Bb) + _btdb(Bs, Ds, Bs)) * w
    K8 = Kuu - np.einsum("nij,njk->nik", Kua, np.linalg.solve(Kaa, np.transpose(Kua, (0, 2, 1))))
    Km = np.zeros((n, 12, 12))
    idx = np.array([0, 1, 3, 4, 6, 7, 9, 10])
    Km[:, idx[:, None], idx[None, :]] = K8
    r = np.zeros((n, 12))
    r[:, 0::3] = -0.5 * d0[:, 1]
    r[:, 1::3] = 0.5 * d0[:, 0]
    w = drill * Gt * 4 * dJ0 / 4.0
    for i in range(4):
        g = -r.copy()
        g[:, 3 * i + 2] += 1.0
        Km += w[:, None, None] * g[:, :, None] * g[:, None, :]
    return Km, Kb


def shell_k_batch(P, E, nu, t, drill, kshear=5.0 / 6.0, Dm=None):
    """Global stiffness of n flat shell elements with k corners (P n×k×3; E, nu, t, drill – n arrays): n×6k×6k,
    and the local data (R n×3×3, c n×3, x, y n×k) – the same as shell_k element by element."""
    R, c = shell_axes_batch(P)
    loc = np.einsum("nkj,nij->nki", P - c[:, None, :], R)
    x, y = loc[:, :, 0], loc[:, :, 1]
    n, k = P.shape[:2]
    G = E / (2 * (1 + nu))
    D = _pstress(E, nu)
    if Dm is None:                                   # (a cracked membrane brings its own matrices)
        Dm = D * t[:, None, None]
    Db = D * (t ** 3 / 12.0)[:, None, None]
    if k == 3:
        A2 = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
        if np.any(A2 < 0):
            raise ValueError("triangle orientation")
        Km, Kb = tri_k_batch(x, y, Dm, Db, G * t, drill)
    else:
        Ds = np.zeros((n, 2, 2))
        Ds[:, 0, 0] = Ds[:, 1, 1] = kshear * G * t
        Km, Kb = quad_k_batch(x, y, Dm, Db, Ds, G * t, drill)
    Kl = np.zeros((n, 6 * k, 6 * k))
    mi = np.array([6 * i + j for i in range(k) for j in (0, 1, 5)])
    bi = np.array([6 * i + j for i in range(k) for j in (2, 3, 4)])
    Kl[:, mi[:, None], mi[None, :]] = Km
    Kl[:, bi[:, None], bi[None, :]] = Kb
    # T = blockdiag(R) (2k blocks): Kg = Tᵀ Kl T, block by block
    def right(M):                                    # every 3×3 block of M multiplied by R from the right
        return (M.reshape(n, 6 * k, 2 * k, 3) @ R[:, None]).reshape(n, 6 * k, 6 * k)
    Kg = np.swapaxes(right(np.swapaxes(right(Kl), 1, 2)), 1, 2)
    return Kg, (R, c, x, y)


def shell_forces_batch(E, nu, t, ue, data, kshear=5.0 / 6.0, Dm=None, strain=False):
    """n×8 [nx, ny, nxy, mx, my, mxy, qx, qy] at the centres (ue n×6k global) – as shell_forces; Dm – own membrane
    matrices (a cracked wall); strain – also the membrane strains at the centres (n×3)."""
    R, c, x, y = data
    n, k = x.shape
    ul = np.einsum("nij,nbj->nbi", R, ue.reshape(n, 2 * k, 3)).reshape(n, 6 * k)
    um = ul[:, [6 * i + j for i in range(k) for j in (0, 1, 5)]]
    ub = ul[:, [6 * i + j for i in range(k) for j in (2, 3, 4)]]
    D = _pstress(E, nu)
    if Dm is None:
        Dm = D * t[:, None, None]
    Db = D * (t ** 3 / 12.0)[:, None, None]
    G = E / (2 * (1 + nu))
    q = np.zeros((n, 2))
    if k == 3:
        x6, y6 = _mid6(x), _mid6(y)
        B, _ = lst_B_batch(x6, y6, (1 / 3, 1 / 3, 1 / 3))
        em = np.einsum("nij,nj->ni", B, np.einsum("nij,nj->ni", allman_T_batch(x, y), um))
        nm = np.einsum("nij,nj->ni", Dm, em)
        coef = _dkt_coef_b(x, y)
        Bb, A2 = dkt_B_batch(x, y, 1 / 3, 1 / 3, coef)
        kap = -np.einsum("nij,nj->ni", Bb, ub)
        h = 1e-3

        def mgrad(dx, dy):
            Bp = dkt_B_batch(x, y, 1 / 3 + dx, 1 / 3 + dy, coef)[0]
            Bm = dkt_B_batch(x, y, 1 / 3 - dx, 1 / 3 - dy, coef)[0]
            return np.einsum("nij,nj->ni", Db, np.einsum("nij,nj->ni", Bp - Bm, ub)) / (2 * h)
        mxi, meta = mgrad(h, 0.0), mgrad(0.0, h)
        x31, x12 = x[:, 2] - x[:, 0], x[:, 0] - x[:, 1]
        y31, y12 = y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]
        a = A2[:, None]
        dmx = -(mxi * y31[:, None] / a + meta * y12[:, None] / a)
        dmy = -(-mxi * x31[:, None] / a - meta * x12[:, None] / a)
        q[:, 0] = dmx[:, 0] + dmy[:, 2]
        q[:, 1] = dmx[:, 2] + dmy[:, 1]
    else:
        N, dN, J, dJ, d = _q4_d(x, y, 0.0, 0.0)
        B = np.zeros((n, 3, 12))
        B[:, 0, 0::3] = d[:, 0]
        B[:, 1, 1::3] = d[:, 1]
        B[:, 2, 0::3] = d[:, 1]
        B[:, 2, 1::3] = d[:, 0]
        em = np.einsum("nij,nj->ni", B, um)
        nm = np.einsum("nij,nj->ni", Dm, em)
        Bb = np.zeros((n, 3, 12))
        Bb[:, 0, 2::3] = -d[:, 0]
        Bb[:, 1, 1::3] = d[:, 1]
        Bb[:, 2, 2::3] = -d[:, 1]
        Bb[:, 2, 1::3] = d[:, 0]
        kap = np.einsum("nij,nj->ni", Bb, ub)
        X = np.stack((x, y), axis=2)
        gs = []
        for (a, xi, eta) in ((0, 0.0, 1.0), (0, 0.0, -1.0), (1, -1.0, 0.0), (1, 1.0, 0.0)):
            Nn, dNn = q4_shape(xi, eta)
            Jn = np.einsum("k,nkc->nc", dNn[a], X)
            g = ub[:, 0::3] @ dNn[a] - (-ub[:, 2::3] @ Nn) * Jn[:, 0] - (ub[:, 1::3] @ Nn) * Jn[:, 1]
            gs.append(g)
        gcov = np.stack((0.5 * (gs[0] + gs[1]), 0.5 * (gs[2] + gs[3])), axis=1)
        q = (kshear * G * t)[:, None] * np.linalg.solve(J, gcov[:, :, None])[:, :, 0]
    m = np.einsum("nij,nj->ni", Db, kap)
    if strain:
        return np.column_stack((nm, m, q)), em
    return np.column_stack((nm, m, q))


def shell_node_areas_batch(data):
    """n×k: the share of the element area of each corner (A/3 for triangles, consistent for the quad)."""
    R, c, x, y = data
    n, k = x.shape
    if k == 3:
        A = 0.5 * np.abs((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0]))
        return np.repeat(A[:, None] / 3.0, 3, axis=1)
    a = np.zeros((n, 4))
    for xi, eta in Q4_GP:
        N, _, _, dJ, _ = _q4_d(x, y, xi, eta)
        a += N[None, :] * dJ[:, None]
    return a


# --- solids: TET10 (corners 0–3, mids 4:01, 5:12, 6:20, 7:03, 8:23, 9:13 – the Gmsh order)
TET10_EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (2, 3), (1, 3))
_a, _b = 0.5854101966249685, 0.1381966011250105
TET4_GP = np.array([(_a, _b, _b, _b), (_b, _a, _b, _b), (_b, _b, _a, _b), (_b, _b, _b, _a)])


def tet10_dN(L):
    """10×4 derivatives of the TET10 shape functions with respect to the volume coordinates L0..L3."""
    d = np.zeros((10, 4))
    for i in range(4):
        d[i, i] = 4 * L[i] - 1
    for m, (i, j) in enumerate(TET10_EDGES):
        d[4 + m, i] = 4 * L[j]
        d[4 + m, j] = 4 * L[i]
    return d


def iso_D(E, nu):
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    D = np.zeros((6, 6))
    D[:3, :3] = lam
    D[np.arange(3), np.arange(3)] += 2 * mu
    D[3, 3] = D[4, 4] = D[5, 5] = mu
    return D


def tet10_B_all(X, Ls):
    """Strain matrices (len(Ls)×6×30) and det J of a TET10 with nodes X (10×3) at the volume coordinates Ls.
    Strain order: εx, εy, εz, γxy, γyz, γzx."""
    Bs, dets = [], []
    for L in Ls:
        dL = tet10_dN(L)                            # 10×4
        # x = Σ N X ; with L0 = 1 − L1 − L2 − L3 → ∂/∂(L1, L2, L3) = ∂/∂Li − ∂/∂L0
        dNr = dL[:, 1:] - dL[:, [0]]                  # 10×3
        J = dNr.T @ X                                 # 3×3
        d = np.linalg.solve(J, dNr.T)                 # 3×10 ∂N/∂x
        B = np.zeros((6, 30))
        B[0, 0::3] = d[0]
        B[1, 1::3] = d[1]
        B[2, 2::3] = d[2]
        B[3, 0::3] = d[1]
        B[3, 1::3] = d[0]
        B[4, 1::3] = d[2]
        B[4, 2::3] = d[1]
        B[5, 0::3] = d[2]
        B[5, 2::3] = d[0]
        Bs.append(B)
        dets.append(np.linalg.det(J))
    return Bs, dets


def tet10_k(X, D):
    Bs, dets = tet10_B_all(X, TET4_GP)
    K = np.zeros((30, 30))
    for B, dJ in zip(Bs, dets):
        K += B.T @ D @ B * (dJ / 24.0)
    return K


def tet10_k_batch(X, D):
    """Stiffness of many TET10 at once: X – ne×10×3 → ne×30×30 (vectorised; D – one 6×6 or ne×6×6)."""
    ne = len(X)
    K = np.zeros((ne, 30, 30))
    for L in TET4_GP:
        dL = tet10_dN(L)
        dNr = dL[:, 1:] - dL[:, [0]]                  # 10×3
        J = np.einsum("na,enb->eab", dNr, X)          # ne×3×3 (J[a,b] = Σ dN_n/dLa X_nb)
        d = np.linalg.solve(J, np.broadcast_to(dNr.T, (ne, 3, 10)))   # ne×3×10
        B = np.zeros((ne, 6, 30))
        B[:, 0, 0::3] = d[:, 0]
        B[:, 1, 1::3] = d[:, 1]
        B[:, 2, 2::3] = d[:, 2]
        B[:, 3, 0::3] = d[:, 1]
        B[:, 3, 1::3] = d[:, 0]
        B[:, 4, 1::3] = d[:, 2]
        B[:, 4, 2::3] = d[:, 1]
        B[:, 5, 0::3] = d[:, 2]
        B[:, 5, 2::3] = d[:, 0]
        dJ = np.linalg.det(J)
        K += (np.swapaxes(B, 1, 2) @ (D @ B)) * (dJ / 24.0)[:, None, None]
    return K


def tet10_stress_nodes(X, D, ue):
    """Stresses (10×6) at the nodes of one TET10 (evaluated directly at the node coordinates)."""
    Lnodes = [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)]
    Lnodes += [tuple(0.5 * (np.array(Lnodes[i]) + np.array(Lnodes[j]))) for i, j in TET10_EDGES]
    Bs, _ = tet10_B_all(X, Lnodes)
    return np.array([D @ (B @ ue) for B in Bs])


def tet10_stress_batch(X, D, ue):
    """Stresses at the nodes of many TET10 at once: X – ne×10×3, ue – ne×30 → ne×10×6 (D – one 6×6 or ne×6×6)."""
    ne = len(X)
    Ln = np.zeros((10, 4))
    Ln[np.arange(4), np.arange(4)] = 1.0
    for m, (i, j) in enumerate(TET10_EDGES):
        Ln[4 + m, i] = Ln[4 + m, j] = 0.5
    out = np.zeros((ne, 10, 6))
    u = ue.reshape(ne, 10, 3)
    for k in range(10):
        dL = tet10_dN(Ln[k])
        dNr = dL[:, 1:] - dL[:, [0]]
        J = np.einsum("na,enb->eab", dNr, X)
        d = np.linalg.solve(J, np.broadcast_to(dNr.T, (ne, 3, 10)))     # ne×3×10 ∂N/∂x
        g = np.einsum("ean,enb->eab", d, u)                              # ne×3×3 ∂u_b/∂x_a
        eps = np.stack((g[:, 0, 0], g[:, 1, 1], g[:, 2, 2], g[:, 1, 0] + g[:, 0, 1], g[:, 2, 1] + g[:, 1, 2],
                        g[:, 2, 0] + g[:, 0, 2]), axis=1)
        out[:, k] = eps @ D.T if D.ndim == 2 else np.einsum("ej,eij->ei", eps, D)
    return out


TET10_BODY = np.array([-1 / 20] * 4 + [1 / 5] * 6)      # consistent body force distribution of a TET10


def tet_volume(X):
    return abs(np.linalg.det(np.array([X[1] - X[0], X[2] - X[0], X[3] - X[0]]))) / 6.0


def von_mises(s):
    s = np.asarray(s)
    sx, sy, sz, txy, tyz, tzx = s[..., 0], s[..., 1], s[..., 2], s[..., 3], s[..., 4], s[..., 5]
    return np.sqrt(0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) + 3 * (txy ** 2 + tyz ** 2 + tzx ** 2))


# ----------------------------------------------------------------------------------------------------------------
# analysis: the finite element model (nodes + elements + supports + load cases) and its solution
# ----------------------------------------------------------------------------------------------------------------

def factorise(A):
    """A factorisation of the symmetric stiffness matrix with .solve(b): CHOLMOD (supernodal Cholesky of cvxopt –
    many times faster on solid meshes) when available, otherwise SuperLU of scipy."""
    import scipy.sparse as sp
    import scipy.sparse.linalg as sla
    msg = "model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)"
    try:
        from cvxopt import spmatrix, matrix, cholmod
    except ImportError:
        cholmod = None
    if cholmod is not None:
        C = sp.triu(A).tocoo()                       # (CHOLMOD reads the lower triangle of the transposed – the same)
        M = spmatrix(matrix(C.data.astype(float)), matrix(C.col.astype(int)), matrix(C.row.astype(int)), A.shape)
        cholmod.options["supernodal"] = 2
        cholmod.options["print"] = 0
        try:
            Fs = cholmod.symbolic(M, uplo="L")
            cholmod.numeric(M, Fs)
        except ArithmeticError as e:                 # not positive definite – a mechanism
            raise FemError(msg) from e

        class _Chol:
            def solve(self, b):
                x = matrix(np.ascontiguousarray(b, float).reshape(-1, 1))
                cholmod.solve(Fs, x)
                return np.array(x).ravel()
        return _Chol()
    try:
        return sla.splu(A.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                        options=dict(SymmetricMode=True))
    except RuntimeError:
        try:
            return sla.splu(A.tocsc(), permc_spec="COLAMD")
        except RuntimeError as e:
            raise FemError(msg) from e


class FemError(Exception):
    """A problem of the model the user must fix (the message is Polish – shown in the interface)."""


class LoadCase:
    """One load case: gravity factor (self weight of every element with γ > 0, downward), nodal forces
    {node: [Fx Fy Fz Mx My Mz]}, uniform bar loads [(beam index, (qx, qy, qz) global kN/m)], shell surface loads
    [(shell index, (px, py, pz) global kN/m²)]."""

    def __init__(self, name="", gravity=0.0):
        self.name = name
        self.gravity = gravity
        self.nodal = {}
        self.beam_q = []
        self.shell_q = []

    def add_force(self, node, F):
        v = self.nodal.setdefault(int(node), np.zeros(6))
        v[:len(F)] += F


class Results:
    """Displacements of one load case and what is derived from them (filled by FeModel.solve)."""

    def __init__(self, name, U, R):
        self.name = name
        self.U = U                                   # nn×6 global displacements / rotations
        self.R = R                                   # nn×6 reactions (0 where free)
        self.beam_end = None                         # nb×12 local end forces (forces of the nodes on the bar)
        self.shell = None                            # ns×8 nx ny nxy mx my mxy qx qy at the element centres
        self.solid = None                            # ne×10×6 stresses at the TET10 nodes


class FeModel:
    """nodes – nn×3 [m]. Elements: add_beam, add_shell (3 or 4 corners), add_tets (TET10, Gmsh node order)."""

    def __init__(self, nodes):
        self.X = np.asarray(nodes, float).reshape(-1, 3)
        self.beams = []                              # dict(n=(i, j), p=prop, R=axes, L, T=offset)
        self.shells = []                             # dict(n=tuple, p=prop)
        self.tets = np.zeros((0, 10), np.int64)
        self.tet_p = []                              # prop per tet
        self.fix = {}                                # node → 6 bools
        self.spring = {}                             # node → 6 stiffness values [kN/m, kNm/rad]
        self.links = []                              # dict(n=(a, b), K=3×3) – a translational spring between two
        #                                              nodes (the bond of a bar to the concrete around it)
        self.cases = []
        self.info = {}

    # --- elements
    def add_beam(self, i, j, p):
        """p: E, G, A, Iy, Iz, J, Asy, Asz [kPa, m², m⁴], gamma [kN/m³], angle [rad], ey, ez – offset of the axis from
        the nodes in the local y, z [m] (e.g. a rib below a slab: ez = −(h + t)/2)."""
        R, L = frame_axes(self.X[i], self.X[j], p.get("angle", 0.0))
        if L < 1e-9:
            raise FemError("pręt o zerowej długości")
        e = R.T @ np.array([0.0, p.get("ey", 0.0), p.get("ez", 0.0)])      # global offset vector
        self.beams.append(dict(n=(int(i), int(j)), p=p, R=R, L=L, e=e))
        return len(self.beams) - 1

    def add_shell(self, nodes, p):
        """p: E, nu, t [m], gamma."""
        self.shells.append(dict(n=tuple(int(k) for k in nodes), p=p))
        return len(self.shells) - 1

    def add_tets(self, conn, p):
        conn = np.asarray(conn, np.int64).reshape(-1, 10)
        self.tets = np.vstack((self.tets, conn))
        self.tet_p += [p] * len(conn)

    def support(self, node, flags=(1, 1, 1, 1, 1, 1), springs=None):
        f = self.fix.setdefault(int(node), [False] * 6)
        for k in range(6):
            f[k] = f[k] or bool(flags[k])
        if springs is not None:
            s = self.spring.setdefault(int(node), np.zeros(6))
            s += np.asarray(springs, float)

    # --- element matrices
    def beam_k(self, b):
        p = b["p"]
        if p.get("work", "pręt") != "pręt":            # pinned bar / cable / compression-only: the axial force only
            kl = np.zeros((12, 12))
            ea = p["E"] * p["A"] / b["L"]
            kl[0, 0] = kl[6, 6] = ea
            kl[0, 6] = kl[6, 0] = -ea
        else:
            kl = beam_k_local(b["L"], p["E"], p["G"], p["A"], p["Iy"], p["Iz"], p["J"], p.get("Asy", 0.0),
                              p.get("Asz", 0.0))
        T = rot12(b["R"]) @ offset_T(b["e"], b["e"])
        return kl, T

    def _shell_cache(self):
        """The shells in groups of the same corner count, all elements of a group at once: list of dict(idx – the
        shell numbers, conn – n×k nodes, K – n×6k×6k global stiffness, data – local axes and coordinates, E, nu, t)."""
        if getattr(self, "_shk", None) is None or self._shk_n != len(self.shells):
            self._shk, self._shk_n = [], len(self.shells)
            for k in (3, 4):
                idx = np.array([i for i, s in enumerate(self.shells) if len(s["n"]) == k], np.int64)
                if not len(idx):
                    continue
                conn = np.array([self.shells[i]["n"] for i in idx], np.int64)
                pr = [self.shells[i]["p"] for i in idx]
                E = np.array([p["E"] for p in pr], float)
                nu = np.array([p["nu"] for p in pr], float)
                t = np.array([p["t"] for p in pr], float)
                dr = np.array([p.get("drill", 1e-2) for p in pr], float)
                K, data = shell_k_batch(self.X[conn], E, nu, t, dr)
                self._shk.append(dict(idx=idx, conn=conn, K=K, data=data, E=E, nu=nu, t=t))
        return self._shk

    # --- assembly
    def assemble(self):
        nn = len(self.X)
        rows, cols, vals = [], [], []

        def put(dofs, K):
            dofs = np.asarray(dofs)
            rows.append(np.repeat(dofs, len(dofs)))
            cols.append(np.tile(dofs, len(dofs)))
            vals.append(K.reshape(-1))
        rot_used = np.zeros(nn, bool)
        for b in self.beams:
            kl, T = self.beam_k(b)
            i, j = b["n"]
            put([6 * i + k for k in range(6)] + [6 * j + k for k in range(6)], T.T @ kl @ T)
            rot_used[[i, j]] = True
        for g in self._shell_cache():
            conn, K = g["conn"], g["K"]
            m = conn.shape[1] * 6
            dofs = (6 * conn[:, :, None] + np.arange(6)[None, None, :]).reshape(len(conn), m)
            rows.append(np.repeat(dofs, m, axis=1).reshape(-1))
            cols.append(np.tile(dofs, (1, m)).reshape(-1))
            vals.append(K.reshape(-1))
            rot_used[conn.reshape(-1)] = True
        if len(self.tets):
            groups = {}
            for e, p in enumerate(self.tet_p):
                groups.setdefault(id(p), (p, []))[1].append(e)
            for p, idx in groups.values():
                conn = self.tets[idx]
                Ke = tet10_k_batch(self.X[conn], iso_D(p["E"], p["nu"]))
                dofs = (6 * conn[:, :, None] + np.arange(3)[None, None, :]).reshape(len(idx), 30)
                rows.append(np.repeat(dofs, 30, axis=1).reshape(-1))
                cols.append(np.tile(dofs, (1, 30)).reshape(-1))
                vals.append(Ke.reshape(-1))
        for n, k in self.spring.items():
            put([6 * n + d for d in range(6)], np.diag(k))
        for lk in self.links:
            a, b = lk["n"]
            Kl = lk["K"]
            put([6 * a, 6 * a + 1, 6 * a + 2, 6 * b, 6 * b + 1, 6 * b + 2], np.block([[Kl, -Kl], [-Kl, Kl]]))
        import scipy.sparse as sp
        N = 6 * nn
        if rows:
            K = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
        else:
            K = sp.coo_matrix((N, N))
        self.K = K.tocsc()
        self.rot_used = rot_used
        return self.K

    def load_vector(self, case):
        nn = len(self.X)
        F = np.zeros(6 * nn)
        fe_beam = {}                                 # beam index → local fixed-end vector (for the bar forces)
        g = case.gravity
        for n, v in case.nodal.items():
            F[6 * n:6 * n + 6] += v
        qs = {}
        if g:
            for bi, b in enumerate(self.beams):
                w = b["p"].get("gamma", 0.0) * b["p"]["A"]
                if w:
                    qs.setdefault(bi, np.zeros(3))
                    qs[bi] += np.array([0.0, 0.0, -w * g])
        for bi, q in case.beam_q:
            qs.setdefault(bi, np.zeros(3))
            qs[bi] += np.asarray(q, float)
        for bi, q in qs.items():
            b = self.beams[bi]
            ql = b["R"] @ q
            fl = beam_fixed_end(b["L"], *ql)
            if b["p"].get("work", "pręt") != "pręt":   # a pinned bar: the load goes to the ends, no moments
                fl[[3, 4, 5, 9, 10, 11]] = 0.0
            fe_beam[bi] = fl
            kl, T = self.beam_k(b)
            i, j = b["n"]
            dofs = [6 * i + k for k in range(6)] + [6 * j + k for k in range(6)]
            F[dofs] += T.T @ fl
        if self.shells:
            ps = np.zeros((len(self.shells), 3))           # the surface load of every shell [kN/m²]
            if g:
                ps[:, 2] -= g * np.array([s["p"].get("gamma", 0.0) * s["p"]["t"] for s in self.shells])
            for si, q in case.shell_q:
                ps[si] += np.asarray(q, float)
            F3 = F.reshape(-1, 6)
            for grp in self._shell_cache():
                q = ps[grp["idx"]]
                a = shell_node_areas_batch(grp["data"])          # n×k
                for c in range(a.shape[1]):
                    np.add.at(F3[:, :3], grp["conn"][:, c], q * a[:, c:c + 1])
        if g and len(self.tets):
            gam = np.array([p.get("gamma", 0.0) for p in self.tet_p], float)
            P = self.X[self.tets[:, :4]]
            vol = np.abs(np.einsum("ni,ni->n", P[:, 1] - P[:, 0], np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 0]))) / 6
            W = gam * vol * g
            for c in range(10):
                np.add.at(F, 6 * self.tets[:, c] + 2, -W * TET10_BODY[c])
        return F, fe_beam

    def shell_node_areas(self, si):
        """The share of the element area belonging to each corner (consistent for the bilinear quad)."""
        s = self.shells[si]
        P = self.X[list(s["n"])]
        if len(P) == 3:
            A = 0.5 * np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0]))
            return [A / 3.0] * 3
        R, c = shell_axes(P)
        loc = (P - c) @ R.T
        X = loc[:, :2]
        a = np.zeros(4)
        for xi, eta in Q4_GP:
            N, dN = q4_shape(xi, eta)
            a += N * np.linalg.det(dN @ X)
        return list(a)

    # --- solution
    def solve(self, progress=None):
        """All load cases with one factorisation. Returns the list of Results."""
        import scipy.sparse as sp
        import scipy.sparse.linalg as sla
        if not self.cases:
            raise FemError("brak przypadków obciążeń")
        if _crack_model(self):
            return self.solve_cracking(progress)
        if _nl_model(self):
            return self.solve_nonlinear(progress)
        nn = len(self.X)
        K = self.assemble()
        if progress:
            progress("macierz sztywności zbudowana")
        diag = K.diagonal()
        fixed = np.zeros(6 * nn, bool)
        for n, f in self.fix.items():
            fixed[6 * n:6 * n + 6] |= np.array(f, bool)
        scale = max(np.abs(diag).max(), 1.0)
        unused = np.abs(diag) <= 1e-12 * scale       # DOF without any stiffness (rotations of solid nodes,
        fixed |= unused                              # nodes of no element)
        free = np.nonzero(~fixed)[0]
        if not len(free):
            raise FemError("model nie ma swobodnych stopni swobody")
        # a rotation no element resists (e.g. the twist of a bar lying on solids, whose nodes have no rotations):
        # a tiny spring on every rotation keeps the matrix regular; it carries no load worth mentioning
        rot = np.zeros(6 * nn, bool)
        for k in (3, 4, 5):
            rot[k::6] = True
        rd = np.abs(diag[rot & ~fixed])
        eps = 1e-9 * (rd.max() if len(rd) else 0.0)
        if eps > 0:
            K = K + sp.diags(np.where(rot & ~fixed, eps, 0.0)).tocsr()
        Kff = K[free][:, free]
        lu = factorise(Kff)
        if progress:
            progress(f"układ równań rozłożony ({len(free)} niewiadomych)")
        out = []
        for case in self.cases:
            F, fe_beam = self.load_vector(case)
            U = np.zeros(6 * nn)
            U[free] = lu.solve(F[free])
            if not np.all(np.isfinite(U)):
                raise FemError("model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)")
            Rv = K @ U - F
            Rv[~fixed] = 0.0
            for n, k in self.spring.items():
                Rv[6 * n:6 * n + 6] -= k * U[6 * n:6 * n + 6]      # springs give reactions too
            Rv[unused] = 0.0
            r = Results(case.name, U.reshape(nn, 6), Rv.reshape(nn, 6))
            self._fill_dropped(r)
            r.fe_beam = fe_beam
            r.F = F.reshape(nn, 6)
            self._post(r)
            out.append(r)
        self.results = out
        self._check_mechanism(K, out, fixed)
        return out

    def case_loads(self, case):
        """The load of a case split for the incremental analysis: the vector without the bar loads and the local
        fixed-end vectors of the bars."""
        F, fl = self.load_vector(case)
        F = F.copy()
        for bi, v in fl.items():
            kl, T = self.beam_k(self.beams[bi])
            i, j = self.beams[bi]["n"]
            F[[6 * i + k for k in range(6)] + [6 * j + k for k in range(6)]] -= T.T @ v
        return F, fl

    def solve_nonlinear(self, progress=None, combos=()):
        """Cables, compression-only bars and bar strengths: every case solved incrementally (no superposition)."""
        inc = Incremental(self)
        self._inc = inc
        self._loads = {}
        out = []
        for case in self.cases:
            F, fl = self.case_loads(case)
            self._loads[case.name] = (F, fl)
            if progress:
                progress(f"analiza nieliniowa: {case.name}")
            r = inc.run(F, fl, case.name)
            self._fill_dropped(r)
            out.append(r)
        self.results = out
        return out

    def solve_cracking(self, progress=None):
        """Cracking concrete (and the bars with it): every case solved in load steps (no superposition)."""
        cr = Cracking(self)
        self._crk = cr
        self.cracking_model = True                  # (a model read from the results cache makes its Cracking again)
        self._loads = {}
        out = []
        for case in self.cases:
            F, fb = self.load_vector(case)
            self._loads[case.name] = (F, fb)
            if progress:
                progress(f"analiza z pękaniem betonu: {case.name}")
            r = cr.run(F, fb, case.name, progress)
            self._fill_dropped(r)
            out.append(r)
        self.results = out
        return out

    def solve_combination(self, name, factors):
        """A combination of a nonlinear model: the sum of the loads solved incrementally (cracking – in steps)."""
        if getattr(self, "_crk", None) is None and getattr(self, "cracking_model", False):
            self._crk = Cracking(self)                # a model from the results cache
        if getattr(self, "_crk", None) is not None:
            F = np.zeros(6 * len(self.X))
            fb = {}
            for cname, f in factors.items():
                f = float(f or 0.0)
                if not f or cname not in self._loads:
                    continue
                Fi, fbi = self._loads[cname]
                F += f * Fi
                for bi, v in fbi.items():
                    fb[bi] = fb.get(bi, 0.0) + f * v
            r = self._crk.run(F, fb, name)
            self._fill_dropped(r)
            return r
        inc = getattr(self, "_inc", None) or Incremental(self)
        F = np.zeros(6 * len(self.X))
        fl = {}
        for cname, f in factors.items():
            f = float(f or 0.0)
            if not f or cname not in self._loads:
                continue
            Fi, fli = self._loads[cname]
            F += f * Fi
            for bi, v in fli.items():
                fl[bi] = fl.get(bi, 0.0) + f * v
        r = inc.run(F, fl, name)
        self._fill_dropped(r)
        return r

    def _fill_dropped(self, r):
        """Nodes inside a straight cable (merged into one bar): displacements interpolated between its ends."""
        for n, (a, b, t) in getattr(self, "dropped", {}).items():
            r.U[n] = (1 - t) * r.U[a] + t * r.U[b]

    def _check_mechanism(self, K, out, fixed):
        """A singular stiffness that SuperLU still factorised gives huge displacements: compare with the size of
        the model and the stiffest element."""
        L = max(np.ptp(self.X, axis=0).max(), 1e-3) if len(self.X) else 1.0
        for r in out:
            m = np.abs(r.U[:, :3]).max() if len(r.U) else 0.0
            if not np.isfinite(m) or m > 1e3 * L:
                raise FemError("model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)")

    def _post(self, r):
        U = r.U.reshape(-1)
        nb = len(self.beams)
        r.beam_end = np.zeros((nb, 12))
        r.beam_q = np.zeros((nb, 3))
        for bi, b in enumerate(self.beams):
            kl, T = self.beam_k(b)
            i, j = b["n"]
            ue = np.concatenate((U[6 * i:6 * i + 6], U[6 * j:6 * j + 6]))
            f = kl @ (T @ ue)
            fe = r.fe_beam.get(bi)
            if fe is not None:
                f = f - fe
                L = b["L"]
                r.beam_q[bi] = (fe[0] * 2 / L, fe[1] * 2 / L, fe[2] * 2 / L)
            r.beam_end[bi] = f
        ns = len(self.shells)
        r.shell = np.zeros((ns, 8))
        U6 = r.U.reshape(-1, 6)
        for g in self._shell_cache():
            ue = U6[g["conn"]].reshape(len(g["conn"]), -1)
            r.shell[g["idx"]] = shell_forces_batch(g["E"], g["nu"], g["t"], ue, g["data"])
        if len(self.tets):
            ne = len(self.tets)
            r.solid = np.zeros((ne, 10, 6))
            U3 = r.U[:, :3]
            groups = {}
            for e, p in enumerate(self.tet_p):              # elements of one material together
                groups.setdefault(id(p), (p, []))[1].append(e)
            for p, idx in groups.values():
                idx = np.asarray(idx)
                conn = self.tets[idx]
                r.solid[idx] = tet10_stress_batch(self.X[conn], iso_D(p["E"], p["nu"]),
                                                  U3[conn].reshape(len(idx), 30))

    # --- bar forces along a bar
    def beam_forces(self, r, bi, s):
        """Internal forces at the distance s [m] from the first node, local axes: N (+ tension), Vy, Vz, T, My, Mz
        (My, Mz positive – tension at the −z / −y fibres; dM/ds = V)."""
        f = r.beam_end[bi]
        q = r.beam_q[bi]
        cut = -f[:3] - q * s
        m = -f[3:6] - np.array([0.0, s * f[2] + s * s * q[2] / 2, -s * f[1] - s * s * q[1] / 2])
        return dict(N=cut[0], Vy=-cut[1], Vz=-cut[2], T=m[0], My=-m[1], Mz=m[2])


# ----------------------------------------------------------------------------------------------------------------
# nonlinear analysis of the bars: cables (tension only), compression-only bars, strengths (failure or yielding)
# ----------------------------------------------------------------------------------------------------------------
# The load grows in proportion (λ = 0 → 1) and the solution goes from event to event: between two events the model
# is linear (the stiffness of the current states), so every quantity is linear in λ and the next event – a cable
# going slack or taut, a strength reached, a yielded bar unloading – is found exactly. A broken bar (failure mode
# „zerwanie”) is removed: its forces are released onto the model in a separate step (μ = 0 → 1), which may break
# further bars (progressive collapse). A mechanism stops the analysis: the load factor reached is the capacity.

BAR_WORK = ("pręt", "przegubowy", "cięgno", "ściskany")   # bar behaviour of a layer (the last three – N only)
FAIL_MODES = ("zerwanie", "uplastycznienie")
LIMIT_KEYS = ("Nt", "Nc", "My", "Mz")                     # strengths: tension, compression [kN], moments [kNm]
# „fy” [MPa] – the yield strength of the steel: Nt = Nc = fy · A of each bar (when Nt / Nc are not given)

# element states
ST_EL, ST_SLACK, ST_YIELD, ST_HINGE, ST_BROKEN = 0, 1, 2, 3, 4
# released local DOF of the moment hinges: (end, axis) → local DOF
_HINGE_DOF = {(0, "My"): 4, (0, "Mz"): 5, (1, "My"): 10, (1, "Mz"): 11}


def condense(k, rel):
    """The stiffness k with the local DOF rel released (static condensation; their force stays zero)."""
    if not rel:
        return k
    r = sorted(rel)
    c = [i for i in range(len(k)) if i not in rel]
    krr = k[np.ix_(r, r)]
    out = np.zeros_like(k)
    if np.any(np.abs(krr) > 0):
        kcr = k[np.ix_(c, r)]
        kcc = k[np.ix_(c, c)] - kcr @ np.linalg.pinv(krr) @ kcr.T
        out[np.ix_(c, c)] = kcc
    else:
        out[np.ix_(c, c)] = k[np.ix_(c, c)]
    return out


def condense_load(k, f, rel):
    """The fixed-end vector f of a bar with the local DOF rel released."""
    if not rel:
        return f
    r = sorted(rel)
    c = [i for i in range(len(k)) if i not in rel]
    krr = k[np.ix_(r, r)]
    out = np.zeros_like(f)
    out[c] = f[c] - k[np.ix_(c, r)] @ np.linalg.pinv(krr) @ f[r] if np.any(np.abs(krr) > 0) else f[c]
    return out


def end_moments(f, q, L):
    """My, Mz at the first and at the second end of a bar from its end forces f (local, 12) and the uniform load q
    (local, 3) – the convention of FeModel.beam_forces. Linear in (f, q)."""
    my0, mz0 = f[4], -f[5]
    myl = f[4] + L * f[2] + L * L * q[2] / 2
    mzl = -f[5] + L * f[1] + L * L * q[1] / 2
    return my0, mz0, myl, mzl


class _Collapse(Exception):
    pass


def _nl_model(fe):
    """True when the model needs the nonlinear (incremental) analysis."""
    return any(b["p"].get("work", "pręt") in ("cięgno", "ściskany") or b["p"].get("limits") for b in fe.beams)


class Incremental:
    """The event-to-event solution of one load (a case or a combination) of a FeModel with nonlinear bars."""
    MAX_EVENTS = 3000

    def __init__(self, fe):
        import scipy.sparse as sp
        self.fe = fe
        nn = len(fe.X)
        self.N = 6 * nn
        nb = len(fe.beams)
        self.nb = nb
        self.kl0 = np.zeros((nb, 12, 12))
        self.T = np.zeros((nb, 12, 12))
        self.dofs = np.zeros((nb, 12), np.int64)
        for bi, b in enumerate(fe.beams):
            kl, T = fe.beam_k(b)
            self.kl0[bi], self.T[bi] = kl, T
            i, j = b["n"]
            self.dofs[bi] = [6 * i + k for k in range(6)] + [6 * j + k for k in range(6)]
        # the linear part (shells, solids, springs) once
        saved = fe.beams
        fe.beams = []
        try:
            Kl = fe.assemble()
            rot_lin = fe.rot_used.copy()
        finally:
            fe.beams = saved
        rows, cols, vals = [], [], []
        for n, k in fe.spring.items():
            d = [6 * n + q for q in range(6)]
            rows += d
            cols += d
            vals += list(k)
        Ks = sp.coo_matrix((vals, (rows, cols)), shape=(self.N, self.N)).tocsc() if vals else None
        self.K_lin = Kl
        self.K_spring = Ks
        rot_used = rot_lin
        for b in fe.beams:
            rot_used[list(b["n"])] = True
        fixed = np.zeros(self.N, bool)
        for n, f in fe.fix.items():
            fixed[6 * n:6 * n + 6] |= np.array(f, bool)
        self.fixed0 = fixed
        L = max(float(np.ptp(fe.X, axis=0).max()), 1e-3) if len(fe.X) else 1.0
        self.size = L

    # --- one load
    def run(self, F_nonbeam, fl, name=""):
        """F_nonbeam – the load vector without the bar loads (λ = 1), fl – {bar: local fixed-end vector}."""
        fe, nb = self.fe, self.nb
        self.F0 = F_nonbeam
        self.fl = np.zeros((nb, 12))
        for bi, v in fl.items():
            self.fl[bi] = v
        self.q_ref = np.zeros((nb, 3))
        for bi in range(nb):
            Lb = fe.beams[bi]["L"]
            self.q_ref[bi] = self.fl[bi][:3] * 2 / Lb
        self.state = np.zeros(nb, np.int64)
        self.rel = [set() for _ in range(nb)]
        self.hinges = [dict() for _ in range(nb)]     # (end, axis) → sign of the plastic moment
        self.ysign = np.zeros(nb)                     # sign of the yielded axial force
        self.removed = np.zeros(nb, bool)             # loads of broken bars no longer act
        self.U = np.zeros(self.N)
        self.f = np.zeros((nb, 12))                   # local end forces (FeModel convention: kl·d − λ·fl)
        self.delta = np.zeros(nb)                     # elongation (cables, compression-only bars)
        self.lam = 0.0
        self.events = []
        self.collapse = None
        self._fact = None
        work = [b["p"].get("work", "pręt") for b in fe.beams]
        self.work = work
        self.limits = [b["p"].get("limits") or {} for b in fe.beams]
        self.mode = [b["p"].get("fail", "zerwanie") for b in fe.beams]
        self.n_events = 0
        self.ke = self.kl0.copy()
        self.fle = self.fl.copy()
        try:
            self._advance(load=True)
        except _Collapse as e:
            self.collapse = str(e) or "mechanizm"
        return self._results(name)

    # --- the stiffness of the current states
    def _klocal(self, bi):
        if self.state[bi] == ST_BROKEN:
            return np.zeros((12, 12))
        return condense(self.kl0[bi], self.rel[bi])

    def _assemble(self):
        import scipy.sparse as sp
        if self._fact is not None:
            return
        nb = self.nb
        ke = self.ke
        Kg = np.swapaxes(self.T, 1, 2) @ ke @ self.T if nb else ke
        rows = np.repeat(self.dofs, 12, axis=1).reshape(-1)
        cols = np.tile(self.dofs, (1, 12)).reshape(-1)
        K = self.K_lin + sp.coo_matrix((Kg.reshape(-1), (rows, cols)), shape=(self.N, self.N)).tocsc()
        diag = K.diagonal()
        scale = max(np.abs(diag).max(), 1.0)
        fixed = self.fixed0 | (np.abs(diag) <= 1e-12 * scale)
        rot = np.zeros(self.N, bool)
        for k in (3, 4, 5):
            rot[k::6] = True
        rd = np.abs(diag[rot & ~fixed])
        eps = 1e-9 * (rd.max() if len(rd) else 0.0)
        if eps > 0:
            K = K + sp.diags(np.where(rot & ~fixed, eps, 0.0)).tocsr()
        free = np.nonzero(~fixed)[0]
        self.K, self.fixedm, self.free = K, fixed, free
        try:
            self._fact = factorise(K[free][:, free].tocsc())
        except FemError:
            raise _Collapse("mechanizm")

    def _rates(self, dF_extra=None, load=True):
        """dU and the rates of the bar forces for dλ = 1 (load) or dμ = 1 of the extra vector (release)."""
        self._assemble()
        dF = np.zeros(self.N)
        if load:
            dF += self.F0
            if self.nb:
                np.add.at(dF, self.dofs.reshape(-1), (np.swapaxes(self.T, 1, 2) @ self.fle[:, :, None]).reshape(-1))
        if dF_extra is not None:
            dF += dF_extra
        lost = self.fixedm & ~self.fixed0 & (np.abs(dF) > 1e-9 * max(np.abs(dF).max(), 1e-12))
        if np.any(lost):
            raise _Collapse("część konstrukcji odpadła")
        dU = np.zeros(self.N)
        dU[self.free] = self._fact.solve(dF[self.free])
        if not np.all(np.isfinite(dU)) or np.abs(dU[:].reshape(-1, 6)[:, :3]).max(initial=0.0) > 1e4 * self.size:
            raise _Collapse("mechanizm")
        dd = (self.T @ dU[self.dofs][:, :, None])[:, :, 0] if self.nb else np.zeros((0, 12))
        df = (self.ke @ dd[:, :, None])[:, :, 0] - (self.fle if load else 0.0)
        ddel = dd[:, 6] - dd[:, 0]
        dq = self.q_ref * (0.0 if not load else 1.0) * (~self.removed)[:, None]
        return dU, dd, df, ddel, dq

    def _set(self, bi, state=None, rel_add=(), rel_del=()):
        if state is not None:
            self.state[bi] = state
        self.rel[bi] |= set(rel_add)
        self.rel[bi] -= set(rel_del)
        self._refresh(bi)

    def _refresh(self, bi):
        """The stiffness and the equivalent load of a bar after a change of its state."""
        self.ke[bi] = self._klocal(bi)
        if self.removed[bi]:
            self.fle[bi] = 0.0
        else:                                         # (a released axial DOF keeps the load split to both ends)
            v = condense_load(self.kl0[bi], self.fl[bi], self.rel[bi] - {6})
            if 6 in self.rel[bi]:
                v[[0, 6]] = self.fl[bi][[0, 6]]
            self.fle[bi] = v
        self._fact = None

    def _event(self, bi, what):
        self.n_events += 1
        if self.n_events > self.MAX_EVENTS:
            raise _Collapse("zbyt wiele zmian stanu")
        self.events.append(dict(lam=self.lam, bar=bi, what=what))

    def _q_now(self):
        return self.q_ref * self.lam * (~self.removed)[:, None]

    def _immediate(self, dd, df, ddel, dq, load):
        """Changes of state that happen at once (a cable at N = 0 being compressed, a slack cable being
        stretched at δ = 0, a yielded bar unloading). True – something changed."""
        tolN = 1e-9
        ch = False
        for bi in range(self.nb):
            st, w = self.state[bi], self.work[bi]
            if st == ST_BROKEN:
                continue
            if w in ("cięgno", "ściskany"):
                sg = 1.0 if w == "cięgno" else -1.0
                N = (self.f[bi, 6] - self.f[bi, 0]) / 2       # the mean axial force (+ tension)
                dN = (df[bi, 6] - df[bi, 0]) / 2
                if st == ST_EL and sg * N <= tolN * max(1.0, abs(N)) and sg * dN < -1e-12:
                    self._set(bi, ST_SLACK, rel_add=(6,))
                    self._event(bi, "luzuje się")
                    ch = True
                elif st == ST_SLACK and sg * self.delta[bi] >= -1e-12 * self.fe.beams[bi]["L"] and sg * ddel[bi] > 1e-15:
                    self._set(bi, ST_EL, rel_del=(6,))
                    self._event(bi, "napina się")
                    ch = True
            if self.ysign[bi] and sg_rate_unload(self.ysign[bi], ddel[bi]):
                self.ysign[bi] = 0
                self._set(bi, ST_EL if not self.hinges[bi] else ST_HINGE, rel_del=(6,))
                self._event(bi, "odciążenie (sprężysty)")
                ch = True
        return ch

    def _advance(self, load=True, dF_extra=None):
        """Goes from t = 0 to 1 (λ for the load, μ for a release) event by event."""
        t = 0.0
        pending = []
        while t < 1.0 - 1e-12:
            for _ in range(60):
                dU, dd, df, ddel, dq = self._rates(dF_extra, load)
                if not self._immediate(dd, df, ddel, dq, load):
                    break
            else:
                raise _Collapse("stany cięgien nie ustalają się")
            # the nearest event
            best = (1.0 - t, None, None)
            qn = self._q_now()
            for bi in range(self.nb):
                st = self.state[bi]
                if st == ST_BROKEN:
                    continue
                w = self.work[bi]
                Lb = self.fe.beams[bi]["L"]
                N, dN = (self.f[bi, 6] - self.f[bi, 0]) / 2, (df[bi, 6] - df[bi, 0]) / 2
                if w in ("cięgno", "ściskany"):
                    sg = 1.0 if w == "cięgno" else -1.0
                    if st == ST_EL and sg * dN < 0 and sg * N > 0:
                        s = -N / dN
                        if s < best[0]:
                            best = (s, bi, "slack")
                    if st == ST_SLACK and sg * ddel[bi] > 0 and sg * self.delta[bi] < 0:
                        s = -self.delta[bi] / ddel[bi]
                        if s < best[0]:
                            best = (s, bi, "taut")
                lim = self.limits[bi]
                if not lim or st == ST_SLACK:
                    continue
                if not self.ysign[bi]:                # the axial force at both ends of the bar
                    for Ne, dNe in ((-self.f[bi, 0], -df[bi, 0]), (self.f[bi, 6], df[bi, 6])):
                        if lim.get("Nt") and dNe > 0:
                            s = (lim["Nt"] - Ne) / dNe
                            if s < best[0]:
                                best = (max(s, 0.0), bi, ("N", 1))
                        if lim.get("Nc") and dNe < 0:
                            s = (-lim["Nc"] - Ne) / dNe
                            if s < best[0]:
                                best = (max(s, 0.0), bi, ("N", -1))
                if self.work[bi] in ("pręt",):
                    m = end_moments(self.f[bi], qn[bi], Lb)
                    dm = end_moments(df[bi], dq[bi], Lb)
                    for k, (end, ax) in enumerate(((0, "My"), (0, "Mz"), (1, "My"), (1, "Mz"))):
                        Ml = lim.get(ax)
                        if not Ml or (end, ax) in self.hinges[bi]:
                            continue
                        for sgn in (1.0, -1.0):
                            if sgn * dm[k] > 0:
                                s = (sgn * Ml - m[k]) / dm[k]
                                if s < best[0]:
                                    best = (max(s, 0.0), bi, ("M", end, ax, sgn))
            s, bi, what = best
            # advance
            self.U += s * dU
            self.f += s * df
            self.delta += s * ddel
            if load:
                self.lam += s
            t += s
            if bi is None:
                break
            if what == "slack":
                self._set(bi, ST_SLACK, rel_add=(6,))
                m = (self.f[bi, 6] - self.f[bi, 0]) / 2  # the mean force is zero now
                self.f[bi, 0] += m
                self.f[bi, 6] -= m
                self._event(bi, "luzuje się")
            elif what == "taut":
                self._set(bi, ST_EL, rel_del=(6,))
                self._event(bi, "napina się")
            elif what[0] == "N":
                sg = what[1]
                if self.mode[bi] == "uplastycznienie":
                    self.ysign[bi] = sg
                    self._set(bi, ST_YIELD, rel_add=(6,))
                    self._event(bi, "uplastycznienie – rozciąganie" if sg > 0 else "uplastycznienie – ściskanie")
                else:
                    self._event(bi, "zerwanie – rozciąganie" if sg > 0 else "zniszczenie – ściskanie")
                    pending.append(bi)
            else:
                _, end, ax, sgn = what
                if self.mode[bi] == "uplastycznienie":
                    self.hinges[bi][(end, ax)] = sgn
                    if self.state[bi] == ST_EL:
                        self.state[bi] = ST_HINGE
                    self._set(bi, rel_add=(_HINGE_DOF[(end, ax)],))
                    self._event(bi, f"przegub plastyczny {ax} ({'początek' if end == 0 else 'koniec'} pręta)")
                else:
                    self._event(bi, f"zniszczenie – moment {ax}")
                    pending.append(bi)
            while pending:                            # broken bars: their forces released onto the model
                b2 = pending.pop(0)
                if self.state[b2] == ST_BROKEN:
                    continue
                rv = np.zeros(self.N)
                np.add.at(rv, self.dofs[b2], self.T[b2].T @ self.f[b2])
                self.state[b2] = ST_BROKEN
                self.removed[b2] = True
                self.f[b2] = 0.0
                self.rel[b2] = set(range(12))
                self._refresh(b2)
                self._release(rv)

    def _release(self, rv):
        """The forces of a broken bar applied to the rest of the model (μ = 0 → 1), events included."""
        lam = self.lam
        self._advance(load=False, dF_extra=rv)
        self.lam = lam

    def _results(self, name):
        fe = self.fe
        nn = len(fe.X)
        r = Results(name, self.U.reshape(nn, 6).copy(), np.zeros((nn, 6)))
        # reactions: internal forces at the supports − the applied load at the reached λ
        nb = self.nb
        Kl = self.K_lin
        Rv = Kl @ self.U
        if nb:
            np.add.at(Rv, self.dofs.reshape(-1), (np.swapaxes(self.T, 1, 2) @ self.f[:, :, None]).reshape(-1))
        Rv -= self.lam * self.F0
        Rv[~self.fixed0] = 0.0
        for n, k in fe.spring.items():
            Rv[6 * n:6 * n + 6] -= k * self.U[6 * n:6 * n + 6]
        r.R = Rv.reshape(nn, 6)
        F = self.lam * self.F0.copy()
        qn = self._q_now()
        for bi in range(nb):
            if not self.removed[bi]:
                np.add.at(F, self.dofs[bi], self.lam * (self.T[bi].T @ self.fl[bi]))
        r.F = F.reshape(nn, 6)
        r.fe_beam = {}
        fe._post(r)                                    # shells, solids (linear in U)
        r.beam_end = self.f.copy()
        r.beam_q = qn
        r.nonlinear = True
        r.lam = self.lam
        r.collapse = self.collapse
        r.state = self.state.copy()
        r.hinges = [dict(h) for h in self.hinges]
        r.events = self.events
        return r


def sg_rate_unload(ysign, ddel):
    """A yielded bar unloads when its elongation rate is against the yield (tension – shortening)."""
    return ysign * ddel < -1e-15


# ----------------------------------------------------------------------------------------------------------------
# cracking concrete: solids (TET10) and plates working as walls (the membrane state of the shells)
# ----------------------------------------------------------------------------------------------------------------
# A smeared, fixed crack in each element: when the largest principal stress at the centre of an uncracked element
# exceeds the tensile strength fct, the element cracks perpendicular to that direction (the frame of the principal
# directions is kept); a further crack may form in the other directions of the frame. An open crack (tensile strain
# across it) carries no normal stress (brittle – no tension softening, no tension stiffening), a closed one carries
# compression as before; the shear across a crack keeps CRACK_BETA of the shear modulus. The load grows in proportion
# in steps from the cracking load to the full load; in every step the secant stiffness is iterated until no element
# changes its state. The bars of such a model work in the same secant way: cables / compression-only bars, a strength
# reached – the force kept (yielding) or the bar removed (failure). Concrete in compression stays linear elastic.

CRACK_BETA = 0.1                      # shear retention of a crack
CRACK_ETA = 1e-5                      # the residual stiffness of an open crack / a slack or broken bar (× E)
CRACK_ZONE = 2.0                      # a new crack relieves the concrete beside it (along σ1) – within this many
                                      # nominal element sizes (the mesh size of the model, not of a refined part) no
                                      # second crack forms before the model is solved again; elements in the plane of
                                      # the crack (across σ1) crack together – the crack runs through them
CRACK_REFINE = 0                      # default passes of mesh refinement at the cracks (each: the size at the
                                      # cracked elements halved, the whole analysis again on the new mesh)
CRACK_HIST_ROWS = 24                  # load steps listed in the report (sampled)
CRACK_FLIPS = 3                       # a crack opened / closed this many times in one step stays open to its end
                                      # (an element at the border of open and closed can swap forever)
CRACK_MAXIT = 3000                    # iterations of one step (a crack grows by about one element per iteration)
_SHEAR_OF = {0: (3, 5), 1: (3, 4), 2: (4, 5)}     # Voigt shear terms involving a direction (xy, yz, xz)


def _crack_model(fe):
    return any(p.get("fct") for p in fe.tet_p) or any(s["p"].get("fct") for s in fe.shells)


def voigt_T3(Q):
    """Strain transformation (Voigt, engineering shear) to the frames Q (n×3×3, rows – the local axes): n×6×6."""
    n = len(Q)
    T = np.zeros((n, 6, 6))
    for k in range(6):
        E = np.zeros((3, 3))
        if k < 3:
            E[k, k] = 1.0
        else:
            a, b = ((0, 1), (1, 2), (0, 2))[k - 3]
            E[a, b] = E[b, a] = 0.5
        L = np.einsum("nia,ab,njb->nij", Q, E, Q)
        T[:, :, k] = np.stack((L[:, 0, 0], L[:, 1, 1], L[:, 2, 2], 2 * L[:, 0, 1], 2 * L[:, 1, 2], 2 * L[:, 0, 2]),
                              axis=1)
    return T


def voigt_T2(c, s):
    """Plane strain transformation to the axes turned by θ (c = cos θ, s = sin θ): n×3×3."""
    n = len(c)
    T = np.zeros((n, 3, 3))
    T[:, 0] = np.stack((c * c, s * s, c * s), axis=1)
    T[:, 1] = np.stack((s * s, c * c, -c * s), axis=1)
    T[:, 2] = np.stack((-2 * c * s, 2 * c * s, c * c - s * s), axis=1)
    return T


def cracked_D(D0, E, cracked, opened, shear_of):
    """Material matrices in the crack frames: D0 (m×m or n×m×m), E (n), cracked / opened – n×k bools."""
    n, k = cracked.shape
    D = (np.broadcast_to(D0, (n,) + D0.shape) if D0.ndim == 2 else D0).copy()
    for i in range(k):
        o = opened[:, i]
        if np.any(o):
            D[o, i, :] = 0.0
            D[o, :, i] = 0.0
            D[o, i, i] = CRACK_ETA * E[o]
    red = np.zeros((n, D.shape[1]), bool)            # shear terms crossing a crack (reduced once, not β²)
    for i in range(k):
        for j in shear_of[i]:
            red[:, j] |= cracked[:, i]
    for j in range(D.shape[1]):
        m = red[:, j]
        if np.any(m):
            d = D[m, j, j].copy()
            D[m, j, :] *= CRACK_BETA
            D[m, :, j] *= CRACK_BETA
            D[m, j, j] = d * CRACK_BETA
    return D


class _Diverged(Exception):
    pass


def _tensor(s):
    S = np.zeros((len(s), 3, 3))
    S[:, 0, 0], S[:, 1, 1], S[:, 2, 2] = s[:, 0], s[:, 1], s[:, 2]
    S[:, 0, 1] = S[:, 1, 0] = s[:, 3]
    S[:, 1, 2] = S[:, 2, 1] = s[:, 4]
    S[:, 0, 2] = S[:, 2, 0] = s[:, 5]
    return S


class Cracking:
    """The cracking analysis of a model (see above). run(F, fe_beam, name) → Results at the full load (or at the
    last load level reached when the structure fails)."""

    def __init__(self, fe):
        import scipy.sparse as sp
        self.sp = sp
        self.fe = fe
        nn = len(fe.X)
        self.K0 = fe.assemble().tocsr()
        diag = self.K0.diagonal()
        fixed = np.zeros(6 * nn, bool)
        for n, f in fe.fix.items():
            fixed[6 * n:6 * n + 6] |= np.array(f, bool)
        scale = max(np.abs(diag).max(), 1.0) if len(diag) else 1.0
        self.unused = np.abs(diag) <= 1e-12 * scale
        self.fixed = fixed | self.unused
        self.free = np.nonzero(~self.fixed)[0]
        rot = np.zeros(6 * nn, bool)
        for k in (3, 4, 5):
            rot[k::6] = True
        # a rotation no element resists (the twist of a bar inside a solid): a tiny spring, relative to the stiffest
        # DOF – the factorisations of the cracked states need a better conditioned matrix than the linear solve
        eps = 1e-9 * scale
        self.Keps = sp.diags(np.where(rot & ~self.fixed, eps, 0.0)).tocsr()
        self.size = max(float(np.ptp(fe.X, axis=0).max()), 1e-3)
        # cracking solids
        self.tc = np.array([e for e, p in enumerate(fe.tet_p) if p.get("fct")], np.int64)
        nt = len(self.tc)
        if nt:
            conn = fe.tets[self.tc]
            Xe = fe.X[conn]
            self.t_conn = conn
            self.t_dofs = (6 * conn[:, :, None] + np.arange(3)[None, None, :]).reshape(nt, 30)
            pr = [fe.tet_p[e] for e in self.tc]
            self.t_E = np.array([p["E"] for p in pr], float)
            self.t_fct = np.array([p["fct"] for p in pr], float)
            self.t_D0 = np.array([iso_D(p["E"], p["nu"]) for p in pr])
            self.t_Xe = Xe
            self.t_K0 = tet10_k_batch(Xe, self.t_D0)
            dL = tet10_dN(np.array([0.25, 0.25, 0.25, 0.25]))
            dNr = dL[:, 1:] - dL[:, [0]]
            J = np.einsum("na,enb->eab", dNr, Xe)
            self.t_d = np.linalg.solve(J, np.broadcast_to(dNr.T, (nt, 3, 10)))      # nt×3×10 ∂N/∂x at the centre
        # cracking shells (the membrane state)
        self.sc = []
        for g in fe._shell_cache():
            sel = np.array([m for m, si in enumerate(g["idx"]) if fe.shells[si]["p"].get("fct")], np.int64)
            if not len(sel):
                continue
            idx = g["idx"][sel]
            conn = g["conn"][sel]
            k = conn.shape[1]
            pr = [fe.shells[si]["p"] for si in idx]
            R, c, x, y = g["data"]
            E, nu, t = g["E"][sel], g["nu"][sel], g["t"][sel]
            self.sc.append(dict(idx=idx, conn=conn, k=k, P=fe.X[conn], E=E, nu=nu, t=t,
                                D0=np.array([plane_stress_D(a, b) for a, b in zip(E, nu)]),
                                dr=np.array([p.get("drill", 1e-2) for p in pr], float),
                                fct=np.array([p["fct"] for p in pr], float), K0=g["K"][sel],
                                data=(R[sel], c[sel], x[sel], y[sel]),
                                dofs=(6 * conn[:, :, None] + np.arange(6)[None, None, :]).reshape(len(idx), 6 * k)))
        # nonlinear bars (secant: slack, yielding; failure – removed)
        self.bars = [bi for bi, b in enumerate(fe.beams)
                     if b["p"].get("work", "pręt") in ("cięgno", "ściskany") or b["p"].get("limits")]
        self.bar_kl0 = {bi: fe.beam_k(fe.beams[bi]) for bi in self.bars}
        self.notes = []
        if any((fe.beams[bi]["p"].get("limits") or {}).keys() & {"My", "Mz"} for bi in self.bars):
            self.notes.append("nośność prętów na zginanie (My, Mz) nie jest uwzględniana w analizie z pękaniem betonu")
        self._geom_centres()
        hs = np.concatenate([self.t_hc] + [g["hc"] for g in self.sc])
        h0 = float(fe.info.get("mesh_size") or (np.median(hs) if len(hs) else 0.0))
        self.zone = CRACK_ZONE * max(h0, float(np.median(hs)) if len(hs) else 0.0)
        self.reset()

    def _geom_centres(self):
        """Centres and sizes of the cracking elements (for choosing one crack per neighbourhood)."""
        X = self.fe.X
        if len(self.tc):
            T = np.asarray(self.fe.tets)[self.tc][:, :4]
            P = X[T]
            self.t_cent = P.mean(axis=1)
            ed = [np.linalg.norm(P[:, i] - P[:, j], axis=1) for i in range(4) for j in range(i + 1, 4)]
            self.t_hc = np.mean(ed, axis=0)
        else:
            self.t_cent, self.t_hc = np.zeros((0, 3)), np.zeros(0)
        for g in self.sc:
            C, H = [], []
            for si in g["idx"]:
                P = X[list(self.fe.shells[si]["n"])]
                C.append(P.mean(axis=0))
                H.append(np.mean([np.linalg.norm(P[i] - P[(i + 1) % len(P)]) for i in range(len(P))]))
            g["cent"], g["hc"] = np.array(C).reshape(-1, 3), np.array(H)

    @staticmethod
    def pick_local(cent, ratio, normal, hc, zone):
        """Indices of the candidates that crack now: in the order of the stress ratio a candidate is taken; it
        holds back the candidates beside its crack (along its normal, farther than half an element and nearer than
        zone – the crack relieves them, known only after the next solution), not those in the plane of the crack."""
        from scipy.spatial import cKDTree
        order = np.argsort(-ratio)
        tree = cKDTree(cent)
        out = []
        free = np.ones(len(ratio), bool)
        for i in order:
            if not free[i]:
                continue
            out.append(i)
            nb = np.asarray(tree.query_ball_point(cent[i], zone), np.int64)
            if len(nb):
                dn = np.abs((cent[nb] - cent[i]) @ normal[i])
                free[nb[dn > 0.5 * hc[i]]] = False
        return np.array(out, np.int64)

    # --- state
    def reset(self):
        nt = len(self.tc)
        self.t_Q = np.zeros((nt, 3, 3))
        self.t_cr = np.zeros((nt, 3), bool)
        self.t_op = np.zeros((nt, 3), bool)
        self.t_nf = np.zeros((nt, 3), np.int32)         # open / closed switches in the current step
        self.t_lock = np.zeros((nt, 3), bool)           # kept open to the end of the step
        for g in self.sc:
            n = len(g["idx"])
            g["cs"] = np.zeros((n, 2))                  # cos, sin of the first crack normal (shell local axes)
            g["cs"][:, 0] = 1.0
            g["cr"] = np.zeros((n, 2), bool)
            g["op"] = np.zeros((n, 2), bool)
            g["nf"] = np.zeros((n, 2), np.int32)
            g["lock"] = np.zeros((n, 2), bool)
        self.kf = {bi: 1.0 for bi in self.bars}          # axial stiffness factor of a bar
        self.ny = {}                                     # a yielded bar: its constant axial force (+ tension)
        self.bst = {bi: ST_EL for bi in self.bars}
        self.broken = set()

    def snapshot(self):
        return (self.t_Q.copy(), self.t_cr.copy(), self.t_op.copy(),
                [(g["cs"].copy(), g["cr"].copy(), g["op"].copy()) for g in self.sc],
                dict(self.kf), dict(self.bst), set(self.broken), len(self.events), dict(self.ny))

    def restore(self, s):
        self.t_Q, self.t_cr, self.t_op = s[0].copy(), s[1].copy(), s[2].copy()
        for g, (a, b, c) in zip(self.sc, s[3]):
            g["cs"], g["cr"], g["op"] = a.copy(), b.copy(), c.copy()
        self.kf, self.bst, self.broken = dict(s[4]), dict(s[5]), set(s[6])
        del self.events[s[7]:]
        self.ny = dict(s[8])

    # --- material matrices of the current state
    def tet_D(self, e):
        """Global material matrices of the cracking solids e (indices into self.tc) and the frame data."""
        T = voigt_T3(self.t_Q[e])
        Dl = cracked_D(self.t_D0[e], self.t_E[e], self.t_cr[e], self.t_op[e], _SHEAR_OF)
        return np.einsum("nki,nkl,nlj->nij", T, Dl, T), T, Dl

    def shell_D(self, g, e):
        """Membrane material matrices (× t) of the cracking shells e of a group, the transforms and local D."""
        c, s = g["cs"][e, 0], g["cs"][e, 1]
        T = voigt_T2(c, s)
        Dl = cracked_D(g["D0"][e], g["E"][e], g["cr"][e], g["op"][e], {0: (2,), 1: (2,)})
        return np.einsum("nki,nkl,nlj->nij", T, Dl, T) * g["t"][e, None, None], T, Dl

    def bar_k(self, bi):
        kl, T = self.bar_kl0[bi]
        if bi in self.broken:
            return kl * CRACK_ETA, T
        f = self.kf[bi]
        if f == 1.0:
            return kl, T
        kl = kl.copy()
        for a in (0, 6):
            for b in (0, 6):
                kl[a, b] *= f
        return kl, T

    # --- the system
    def stiffness(self):
        rows, cols, vals = [], [], []
        if len(self.tc):
            e = np.nonzero(self.t_cr.any(axis=1))[0]
            if len(e):
                D, _, _ = self.tet_D(e)
                dK = tet10_k_batch(self.t_Xe[e], D) - self.t_K0[e]
                dofs = self.t_dofs[e]
                rows.append(np.repeat(dofs, 30, axis=1).reshape(-1))
                cols.append(np.tile(dofs, (1, 30)).reshape(-1))
                vals.append(dK.reshape(-1))
        for g in self.sc:
            e = np.nonzero(g["cr"].any(axis=1))[0]
            if not len(e):
                continue
            Dm, _, _ = self.shell_D(g, e)
            Kn, _ = shell_k_batch(g["P"][e], g["E"][e], g["nu"][e], g["t"][e], g["dr"][e], Dm=Dm)
            dK = Kn - g["K0"][e]
            m = 6 * g["k"]
            dofs = g["dofs"][e]
            rows.append(np.repeat(dofs, m, axis=1).reshape(-1))
            cols.append(np.tile(dofs, (1, m)).reshape(-1))
            vals.append(dK.reshape(-1))
        for bi in self.bars:
            if self.kf[bi] == 1.0 and bi not in self.broken:
                continue
            kl0, T = self.bar_kl0[bi]
            kl, _ = self.bar_k(bi)
            i, j = self.fe.beams[bi]["n"]
            dofs = np.array([6 * i + k for k in range(6)] + [6 * j + k for k in range(6)])
            rows.append(np.repeat(dofs, 12))
            cols.append(np.tile(dofs, 12))
            vals.append((T.T @ (kl - kl0) @ T).reshape(-1))
        K = self.K0
        if rows:
            N = K.shape[0]
            K = K + self.sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                                       shape=(N, N)).tocsr()
        return K + self.Keps

    def displacements(self, F):
        """The solution for the load F with the stiffness of the current state. With CHOLMOD the pattern of the
        free-free matrix never changes: its symbolic analysis is done once, every state only writes the values
        (the lower triangle) and refactorises."""
        fast = self._fast()
        U = np.zeros(len(F))
        free = self.free
        if fast is None:
            K = self.stiffness()
            try:
                lu = factorise(K[free][:, free])
            except Exception as ex:
                raise _Diverged() from ex
            U[free] = lu.solve(F[free])
        else:
            vals = fast["v0"].copy()
            for pos, dv in self.deltas():
                ok = pos >= 0
                vals += np.bincount(pos[ok], weights=dv[ok], minlength=len(vals))
            U[free] = self._solve_vals(fast, vals, F[free])
        if not np.all(np.isfinite(U)):
            raise _Diverged()
        return U

    def _solve_vals(self, fast, vals, b):
        """K x = b for the matrix with the lower-triangle values vals: the symbolic analysis kept, a numeric
        factorisation (conjugate gradients preconditioned by the previous factorisation were tried: a crack makes
        the old factor a poor preconditioner – no gain)."""
        from cvxopt import matrix, cholmod
        fast["M"].V = matrix(vals)
        try:
            if fast["Fs"] is None:
                fast["Fs"] = cholmod.symbolic(fast["M"], uplo="L")
            cholmod.numeric(fast["M"], fast["Fs"])
        except ArithmeticError as ex:
            raise _Diverged() from ex
        self.n_fact = getattr(self, "n_fact", 0) + 1
        x = matrix(np.ascontiguousarray(b, float).reshape(-1, 1))
        cholmod.solve(fast["Fs"], x)
        return np.array(x).ravel()

    def _fast(self):
        if getattr(self, "_fast_d", 0) != 0:
            return self._fast_d
        self._fast_d = None
        try:
            from cvxopt import spmatrix, matrix, cholmod
        except ImportError:
            return None
        cholmod.options["supernodal"] = 2
        cholmod.options["print"] = 0
        free = self.free
        n = len(free)
        fi = -np.ones(self.K0.shape[0], np.int64)
        fi[free] = np.arange(n)
        # the pattern: the lower triangle of K0 and of every element that may change (a sum of sparse matrices
        # drops the entries that happen to be zero – so the pattern is built from the keys, not from a sum)
        K = (self.K0 + self.Keps).tocoo()
        r_, c_ = fi[K.row], fi[K.col]
        ok = (r_ >= 0) & (c_ >= 0) & (r_ >= c_)
        kk = c_[ok] * n + r_[ok]
        keys = [kk]
        dof_sets = []
        if len(self.tc):
            dof_sets.append(self.t_dofs)
        for g in self.sc:
            dof_sets.append(g["dofs"])
        if self.bars:
            ends = np.array([self.fe.beams[bi]["n"] for bi in self.bars], np.int64)
            dof_sets.append(np.concatenate((6 * ends[:, :1] + np.arange(6), 6 * ends[:, 1:] + np.arange(6)), axis=1))
        for D_ in dof_sets:
            for c0 in range(0, len(D_), 20000):
                a = fi[D_[c0:c0 + 20000]]
                i, j = a[:, :, None], a[:, None, :]
                m = (i >= 0) & (j >= 0) & (i >= j)
                keys.append(np.unique(np.broadcast_to(j * n + i, m.shape)[m]))
        key = np.unique(np.concatenate(keys))
        v0 = np.zeros(len(key))
        np.add.at(v0, np.searchsorted(key, kk), K.data[ok])
        col, row = key // n, key % n
        self._fast_d = dict(key=key, v0=v0, fi=fi, n=n, Fs=None,
                            M=spmatrix(matrix(v0), matrix(row.astype(int)), matrix(col.astype(int)), (n, n)))
        return self._fast_d

    def positions(self, dofs):
        """Positions of the element matrix entries (m×k×k for the global DOF m×k) in the values of the lower
        triangle of the free-free matrix (−1 – a fixed DOF or the upper triangle)."""
        f = self._fast_d
        a = f["fi"][dofs]
        i, j = a[:, :, None], a[:, None, :]
        ok = (i >= 0) & (j >= 0) & (i >= j)
        key = np.broadcast_to(j * f["n"] + i, ok.shape)
        pos = np.full(ok.shape, -1, np.int64)
        pos[ok] = np.searchsorted(f["key"], key[ok])
        return pos

    def deltas(self):
        """(positions, value changes) of every element whose stiffness differs from the uncracked one."""
        out = []
        if len(self.tc):
            e = np.nonzero(self.t_cr.any(axis=1))[0]
            if len(e):
                if getattr(self, "t_pos", None) is None:
                    self.t_pos = np.full((len(self.tc), 30, 30), -2, np.int64)
                miss = e[self.t_pos[e, 0, 0] == -2]
                if len(miss):
                    self.t_pos[miss] = self.positions(self.t_dofs[miss])
                D, _, _ = self.tet_D(e)
                dK = tet10_k_batch(self.t_Xe[e], D) - self.t_K0[e]
                out.append((self.t_pos[e].reshape(-1), dK.reshape(-1)))
        for g in self.sc:
            e = np.nonzero(g["cr"].any(axis=1))[0]
            if not len(e):
                continue
            m = 6 * g["k"]
            if g.get("pos") is None:
                g["pos"] = np.full((len(g["idx"]), m, m), -2, np.int64)
            miss = e[g["pos"][e, 0, 0] == -2]
            if len(miss):
                g["pos"][miss] = self.positions(g["dofs"][miss])
            Dm, _, _ = self.shell_D(g, e)
            Kn, _ = shell_k_batch(g["P"][e], g["E"][e], g["nu"][e], g["t"][e], g["dr"][e], Dm=Dm)
            out.append((g["pos"][e].reshape(-1), (Kn - g["K0"][e]).reshape(-1)))
        for bi in self.bars:
            if self.kf[bi] == 1.0 and bi not in self.broken:
                continue
            kl0, T = self.bar_kl0[bi]
            kl, _ = self.bar_k(bi)
            i, j = self.fe.beams[bi]["n"]
            dofs = np.array([[6 * i + k for k in range(6)] + [6 * j + k for k in range(6)]])
            out.append((self.positions(dofs).reshape(-1), (T.T @ (kl - kl0) @ T).reshape(-1)))
        return out

    def tet_strain(self, U):
        ue = U.reshape(-1, 6)[self.t_conn, :3]                           # nt×10×3
        g_ = np.einsum("ean,enb->eab", self.t_d, ue)                     # ∂u_b/∂x_a
        return np.stack((g_[:, 0, 0], g_[:, 1, 1], g_[:, 2, 2], g_[:, 1, 0] + g_[:, 0, 1],
                         g_[:, 2, 1] + g_[:, 1, 2], g_[:, 2, 0] + g_[:, 0, 2]), axis=1)

    # --- states from a solution
    def update(self, U):
        """New cracks, opening / closing, the bar states; True when anything changed."""
        changed = False
        # the candidates for new cracks of all elements (tets, shells): only the most stressed one of each
        # neighbourhood cracks before the next solution (a crack relieves the concrete beside it)
        cand = []                                                       # (kind, group, local ids, ratio, centres, hc)
        tet_eig = None
        if len(self.tc):
            eps = self.tet_strain(U)
            un = np.nonzero(~self.t_cr.any(axis=1))[0]
            if len(un):
                s = np.einsum("nij,nj->ni", self.t_D0[un], eps[un])
                w, v = np.linalg.eigh(_tensor(s))
                tet_eig = (un, w, v)
                rt = w[:, 2] / self.t_fct[un]
                m = rt > 1.0 - 1e-6                                     # reached (the level found for it)
                if np.any(m):
                    cand.append(("t", None, np.nonzero(m)[0], rt[m], self.t_cent[un[m]], self.t_hc[un[m]],
                                 v[m][:, :, 2]))
        U6 = U.reshape(-1, 6)
        sh_s = {}
        for gi, g in enumerate(self.sc):
            ue = U6[g["conn"]].reshape(len(g["idx"]), -1)
            _, em = shell_forces_batch(g["E"], g["nu"], g["t"], ue, g["data"], strain=True)
            un = np.nonzero(~g["cr"].any(axis=1))[0]
            sh_s[gi] = (em, un)
            if len(un):
                s_ = np.einsum("nij,nj->ni", g["D0"][un], em[un])
                c_ = 0.5 * (s_[:, 0] + s_[:, 1])
                r_ = np.hypot(0.5 * (s_[:, 0] - s_[:, 1]), s_[:, 2])
                rt = (c_ + r_) / g["fct"][un]
                m = rt > 1.0 - 1e-6                                     # reached (the level found for it)
                if np.any(m):
                    th = 0.5 * np.arctan2(2 * s_[m, 2], s_[m, 0] - s_[m, 1])
                    Rl = g["data"][0][un[m]]                            # the local axes of the shells (rows)
                    nrm = np.cos(th)[:, None] * Rl[:, 0] + np.sin(th)[:, None] * Rl[:, 1]
                    cand.append(("s", gi, np.nonzero(m)[0], rt[m], g["cent"][un[m]], g["hc"][un[m]], nrm))
        take = {}
        if cand:
            ratio = np.concatenate([c[3] for c in cand])
            cent = np.concatenate([c[4] for c in cand])
            hc = np.concatenate([c[5] for c in cand])
            nrm = np.concatenate([c[6] for c in cand])
            sel = set(self.pick_local(cent, ratio, nrm, hc, self.zone).tolist())
            o = 0
            for c in cand:
                k = len(c[2])
                take[(c[0], c[1])] = np.array([c[2][i] for i in range(k) if o + i in sel], np.int64)
                o += k
        if len(self.tc):
            un = tet_eig[0] if tet_eig is not None else np.zeros(0, np.int64)
            new = np.zeros(len(un), bool)
            if ("t", None) in take:
                new[take[("t", None)]] = True
            if len(un):
                w, v = tet_eig[1], tet_eig[2]
                if np.any(new):
                    ids = un[new]
                    self.t_Q[ids] = np.swapaxes(v[new][:, :, ::-1], 1, 2)    # rows: σ1, σ2, σ3 directions
                    ww = w[new][:, ::-1]
                    for k in range(3):
                        m = (ww[:, k] > self.t_fct[ids]) | (k == 0)         # the chosen one cracks across σ1
                        self.t_cr[ids[m], k] = True
                        self.t_op[ids[m], k] = True
                    changed = True
            ids = np.nonzero(self.t_cr.any(axis=1))[0]
            ids = ids[~np.isin(ids, un[new] if len(un) and np.any(new) else [])] if len(ids) else ids
            if len(ids):
                D, T, Dl = self.tet_D(ids)
                el = np.einsum("nij,nj->ni", T, eps[ids])               # strains in the crack frames
                sl = np.einsum("nij,nj->ni", Dl, el)
                newop = self.t_cr[ids] & ((el[:, :3] > 0.0) | self.t_lock[ids])
                flip = newop != self.t_op[ids]
                if np.any(flip):
                    self.t_op[ids] = newop
                    self.t_nf[ids] += flip
                    self.t_lock[ids] |= self.t_nf[ids] >= CRACK_FLIPS
                    changed = True
                more = (~self.t_cr[ids]) & (sl[:, :3] > self.t_fct[ids, None])
                if np.any(more):
                    self.t_cr[ids] |= more
                    self.t_op[ids] |= more
                    changed = True
        for gi, g in enumerate(self.sc):
            em, un = sh_s[gi]
            fresh = np.zeros(0, np.int64)
            if len(un):
                s = np.einsum("nij,nj->ni", g["D0"][un], em[un])         # membrane stress [kPa]
                c_ = 0.5 * (s[:, 0] + s[:, 1])
                r_ = np.hypot(0.5 * (s[:, 0] - s[:, 1]), s[:, 2])
                s1, s2 = c_ + r_, c_ - r_
                new = np.zeros(len(un), bool)
                if ("s", gi) in take:
                    new[take[("s", gi)]] = True
                if np.any(new):
                    fresh = un[new]
                    th = 0.5 * np.arctan2(2 * s[new, 2], s[new, 0] - s[new, 1])
                    g["cs"][fresh] = np.column_stack((np.cos(th), np.sin(th)))
                    g["cr"][fresh, 0] = g["op"][fresh, 0] = True
                    m2 = s2[new] > g["fct"][fresh]
                    g["cr"][fresh[m2], 1] = g["op"][fresh[m2], 1] = True
                    changed = True
            ids = np.nonzero(g["cr"].any(axis=1))[0]
            ids = ids[~np.isin(ids, fresh)]
            if len(ids):
                _, T, Dl = self.shell_D(g, ids)
                el = np.einsum("nij,nj->ni", T, em[ids])
                sl = np.einsum("nij,nj->ni", Dl, el)
                newop = g["cr"][ids] & ((el[:, :2] > 0.0) | g["lock"][ids])
                flip = newop != g["op"][ids]
                if np.any(flip):
                    g["op"][ids] = newop
                    g["nf"][ids] += flip
                    g["lock"][ids] |= g["nf"][ids] >= CRACK_FLIPS
                    changed = True
                more = (~g["cr"][ids]) & (sl[:, :2] > g["fct"][ids, None])
                if np.any(more):
                    g["cr"][ids] |= more
                    g["op"][ids] |= more
                    changed = True
        for bi in self.bars:
            if bi in self.broken:
                continue
            b = self.fe.beams[bi]
            p = b["p"]
            kl0, T = self.bar_kl0[bi]
            i, j = b["n"]
            ul = T @ np.concatenate((U[6 * i:6 * i + 6], U[6 * j:6 * j + 6]))
            dl = ul[6] - ul[0]                                          # elongation
            Nel = kl0[6, 6] * dl                                        # the elastic axial force
            lim = p.get("limits") or {}
            work = p.get("work", "pręt")
            kf, st, ny = 1.0, ST_EL, None
            if work == "cięgno" and dl < 0 or work == "ściskany" and dl > 0:
                kf, st = CRACK_ETA, ST_SLACK
            else:
                cap = lim.get("Nt") if Nel > 0 else lim.get("Nc")
                if cap and abs(Nel) > cap * (1 + 1e-9):
                    if p.get("fail") == "uplastycznienie":
                        # yielding (N = k·δ up to the strength, then constant): no axial stiffness, the force N
                        # applied to the nodes – the same law as a secant stiffness, but settled at once
                        kf, st, ny = CRACK_ETA, ST_YIELD, cap if Nel > 0 else -cap
                    else:
                        self.broken.add(bi)
                        self.bst[bi] = ST_BROKEN
                        self.events.append(dict(lam=self.lam, bar=bi, what="zerwanie – rozciąganie" if Nel > 0
                                                else "zniszczenie – ściskanie"))
                        changed = True
                        continue
            if ny is None:
                self.ny.pop(bi, None)
            elif self.ny.get(bi) != ny:
                self.ny[bi] = ny
                changed = True
            if st != self.bst[bi] or abs(kf - self.kf[bi]) > 1e-4 * max(kf, self.kf[bi]):
                if st != self.bst[bi]:
                    what = {ST_SLACK: "luzuje się",
                            ST_YIELD: "uplastycznienie – rozciąganie" if Nel > 0 else "uplastycznienie – ściskanie",
                            ST_EL: "napina się" if work == "cięgno" else "odciążenie (sprężysty)"}[st]
                    self.events.append(dict(lam=self.lam, bar=bi, what=what))
                self.kf[bi], self.bst[bi] = kf, st
                changed = True
        return changed

    def n_cracked(self):
        return int(self.t_cr.any(axis=1).sum() + sum(int(g["cr"].any(axis=1).sum()) for g in self.sc))

    def yield_forces(self):
        """The nodal forces of the yielded bars (their constant axial forces) – global, as forces of the elements on
        the nodes (moved to the right-hand side: K U = λF − this)."""
        out = np.zeros(6 * len(self.fe.X))
        for bi, N in self.ny.items():
            kl, T = self.bar_kl0[bi]
            f = np.zeros(12)
            f[0], f[6] = -N, N
            i, j = self.fe.beams[bi]["n"]
            g = T.T @ f
            out[6 * i:6 * i + 6] += g[:6]
            out[6 * j:6 * j + 6] += g[6:]
        return out

    def unlock(self):
        """A new load level: the open / closed flags may change freely again (see CRACK_FLIPS)."""
        if len(self.tc):
            self.t_nf[:] = 0
            self.t_lock[:] = False
        for g in self.sc:
            g["nf"][:] = 0
            g["lock"][:] = False

    def solve_at(self, lam, F):
        """Iterations at the load lam · F from the current state: (U, converged)."""
        self.lam = lam
        self.unlock()
        U = None
        for it in range(CRACK_MAXIT):
            U = self.displacements(lam * F - self.yield_forces())
            if np.abs(U.reshape(-1, 6)[:, :3]).max() > 0.25 * self.size:
                raise _Diverged()                        # a mechanism: the structure falls apart
            if not self.update(U):
                return U, True
        return U, False

    def first_crack(self, U):
        """The load factor of the next crack of an uncracked element (solution U at λ = 1 with the present
        stiffness); ≥ 1 – no cracking."""
        lam = np.inf
        if len(self.tc):
            s = np.einsum("nij,nj->ni", self.t_D0, self.tet_strain(U))
            s1 = np.linalg.eigvalsh(_tensor(s))[:, 2]
            m = (s1 > 0) & ~self.t_cr.any(axis=1)
            if np.any(m):
                lam = min(lam, float((self.t_fct[m] / s1[m]).min()))
        U6 = U.reshape(-1, 6)
        for g in self.sc:
            ue = U6[g["conn"]].reshape(len(g["idx"]), -1)
            _, em = shell_forces_batch(g["E"], g["nu"], g["t"], ue, g["data"], strain=True)
            s = np.einsum("nij,nj->ni", g["D0"], em)
            s1 = 0.5 * (s[:, 0] + s[:, 1]) + np.hypot(0.5 * (s[:, 0] - s[:, 1]), s[:, 2])
            m = (s1 > 0) & ~g["cr"].any(axis=1)
            if np.any(m):
                lam = min(lam, float((g["fct"][m] / s1[m]).min()))
        return lam

    def run(self, F, fe_beam, name="", progress=None):
        import time
        t0 = time.time()
        self.events = []
        self.reset()
        self.lam = 0.0
        fe = self.fe
        try:
            U1 = self.displacements(F)
        except _Diverged as ex:
            raise FemError("model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)") from ex
        if np.abs(U1.reshape(-1, 6)[:, :3]).max() > 1e3 * self.size:
            raise FemError("model jest geometrycznie zmienny (za mało podpór lub nie połączone elementy)")
        lam_cr = self.first_crack(U1)
        hist, warn = [], []
        collapse = None
        # the load levels follow the cracks: the next level is where the most stressed uncracked element reaches
        # fct with the present stiffness (every crack forms at its own load, then relieves its surroundings)
        lam_ok, U_ok = 0.0, U1 * 0.0
        state_ok = self.snapshot()
        dl_min = 2e-3
        lam = min(1.0, lam_cr)
        tp = 0.0
        while True:
            try:
                U, conv = self.solve_at(lam, F)
            except _Diverged:
                U, conv = None, None
            if conv is None and lam - lam_ok > dl_min:
                # the structure falls apart: halve the step; at the smallest step the capacity is reached
                self.restore(state_ok)
                lam = lam_ok + 0.5 * (lam - lam_ok)
                continue
            if conv is None:
                collapse = "mechanizm"
                self.restore(state_ok)
                break
            if conv is False:
                warn.append(lam)
            lam_ok, state_ok, U_ok = lam, self.snapshot(), U
            hist.append(dict(lam=lam, cracked=self.n_cracked(), umax=float(np.abs(U.reshape(-1, 6)[:, :3]).max())))
            if progress and (time.time() - tp > 0.5 or lam >= 1.0):
                tp = time.time()
                progress(f"{name}: {lam * 100:.0f} % obciążenia – zarysowane elementy: {hist[-1]['cracked']}")
            if lam >= 1.0:
                break
            nxt = self.first_crack(U / lam) * (1 + 1e-7) if lam > 0 else lam_cr
            lam = min(1.0, max(nxt, lam + 1e-4))
        lam = lam_ok if collapse else 1.0
        Fy = self.yield_forces()
        if lam > 0:
            U = self.displacements(lam * F - Fy)         # the stiffness of the state kept
        else:
            U = U1 * 0.0
        self.K = self.stiffness()
        Fl = lam * F
        nn = len(fe.X)
        Rv = self.K @ U + Fy - Fl
        Rv[~self.fixed] = 0.0
        for n, kk in fe.spring.items():
            Rv[6 * n:6 * n + 6] -= kk * U[6 * n:6 * n + 6]
        Rv[self.unused] = 0.0
        r = Results(name, U.reshape(nn, 6), Rv.reshape(nn, 6))
        r.fe_beam = {bi: v * lam for bi, v in fe_beam.items()}
        r.F = Fl.reshape(nn, 6)
        fe._post(r)
        self.post(r)
        r.nonlinear = True
        r.cracking = True
        r.lam, r.lam_cr, r.collapse = lam, lam_cr, collapse
        if len(hist) > CRACK_HIST_ROWS:                 # the report: the first crack, evenly sampled, the end
            ix = np.unique(np.round(np.linspace(0, len(hist) - 1, CRACK_HIST_ROWS)).astype(int))
            hist = [hist[i] for i in ix]
        r.crack_hist = hist
        r.events = list(self.events)
        r.hinges = [[] for _ in fe.beams]
        st = np.zeros(len(fe.beams), np.int8)
        for bi in self.bars:
            st[bi] = self.bst[bi]
        r.state = st
        r.notes = list(self.notes)
        r.unsettled = warn                               # the load levels whose states did not settle
        r.time = time.time() - t0
        return r

    def post(self, r):
        """Forces / stresses of the elements whose stiffness changed, and the crack data for the view."""
        fe = self.fe
        U = r.U.reshape(-1)
        for bi in self.bars:
            kl, T = self.bar_k(bi)
            i, j = fe.beams[bi]["n"]
            f = kl @ (T @ np.concatenate((U[6 * i:6 * i + 6], U[6 * j:6 * j + 6])))
            if bi in self.ny:
                f[0] -= self.ny[bi]
                f[6] += self.ny[bi]
            fb = r.fe_beam.get(bi)
            r.beam_end[bi] = f - fb if fb is not None else f
        r.crack_tet = r.crack_shell = None
        if len(self.tc):
            e = np.nonzero(self.t_cr.any(axis=1))[0]
            if len(e) and r.solid is not None:
                D, _, _ = self.tet_D(e)
                r.solid[self.tc[e]] = tet10_stress_batch(self.t_Xe[e], D, r.U[self.t_conn[e], :3].reshape(len(e), 30))
            ne = len(fe.tets)
            Q, C, O = np.zeros((ne, 3, 3)), np.zeros((ne, 3), bool), np.zeros((ne, 3), bool)
            Q[self.tc], C[self.tc], O[self.tc] = self.t_Q, self.t_cr, self.t_op
            r.crack_tet = (Q, C, O)
        if self.sc:
            ns = len(fe.shells)
            V, C, O = np.zeros((ns, 2, 3)), np.zeros((ns, 2), bool), np.zeros((ns, 2), bool)
            for g in self.sc:
                e = np.arange(len(g["idx"]))
                Dm, _, _ = self.shell_D(g, e)
                ue = r.U[g["conn"]].reshape(len(e), -1)
                f = shell_forces_batch(g["E"], g["nu"], g["t"], ue, g["data"], Dm=Dm)
                r.shell[g["idx"], :3] = f[:, :3]
                R = g["data"][0]
                c, s = g["cs"][:, 0], g["cs"][:, 1]
                V[g["idx"], 0] = c[:, None] * R[:, 0] + s[:, None] * R[:, 1]
                V[g["idx"], 1] = -s[:, None] * R[:, 0] + c[:, None] * R[:, 1]
                C[g["idx"]], O[g["idx"]] = g["cr"], g["op"]
            r.crack_shell = (V, C, O)


# ----------------------------------------------------------------------------------------------------------------
# materials and sections
# ----------------------------------------------------------------------------------------------------------------

# name → E [kPa], ν, γ [kN/m³] (concrete: Ecm of EN 1992-1-1 Table 3.1; steel: EN 1993-1-1 3.2.6; timber: EN 338 /
# EN 14080 E0,mean, ν – an isotropic stand-in; soils – typical values only, change them to the geotechnical data)
MATERIALS = {
    "C12/15": (27e6, 0.2, 25.0), "C16/20": (29e6, 0.2, 25.0), "C20/25": (30e6, 0.2, 25.0),
    "C25/30": (31e6, 0.2, 25.0), "C30/37": (33e6, 0.2, 25.0), "C35/45": (34e6, 0.2, 25.0),
    "C40/50": (35e6, 0.2, 25.0), "C45/55": (36e6, 0.2, 25.0), "C50/60": (37e6, 0.2, 25.0),
    "B500": (200e6, 0.3, 78.5),
    "S235": (210e6, 0.3, 78.5), "S275": (210e6, 0.3, 78.5), "S355": (210e6, 0.3, 78.5), "S460": (210e6, 0.3, 78.5),
    "C24": (11e6, 0.3, 4.2), "GL24h": (11.5e6, 0.3, 4.2), "GL28h": (12.6e6, 0.3, 4.6),
    "grunt – glina": (20e3, 0.35, 20.0), "grunt – piasek średni": (60e3, 0.3, 18.5),
    "grunt – żwir": (120e3, 0.25, 20.0), "grunt – skała": (2e6, 0.25, 24.0),
}
MATERIAL_DEFAULT = "C30/37"
# mean tensile strength of concrete fctm [MPa] (EN 1992-1-1 Table 3.1) – the default strength of cracking concrete
FCTM = {"C12/15": 1.6, "C16/20": 1.9, "C20/25": 2.2, "C25/30": 2.6, "C30/37": 2.9, "C35/45": 3.2, "C40/50": 3.5,
        "C45/55": 3.8, "C50/60": 4.1}


def material(name, custom=None):
    """dict E, G, nu, gamma of a preset (or the custom dict when name is „własny”)."""
    if custom and (name not in MATERIALS):
        E, nu, g = float(custom["E"]), float(custom["nu"]), float(custom.get("gamma", 0.0))
    else:
        E, nu, g = MATERIALS.get(name, MATERIALS[MATERIAL_DEFAULT])
    return dict(E=E, nu=nu, G=E / (2 * (1 + nu)), gamma=g)


SECTION_TYPES = ("prostokąt", "koło", "rura", "dwuteownik", "rura prostokątna", "własny", "walec z rysunku")
SEC_CYL = "walec z rysunku"          # a round bar with the diameter of each cylinder of the drawing (reinforcement)


def section_props(sec):
    """Geometric properties of a bar section dict(typ, …) in metres: A, Iy (about the local y – bending in the
    xz plane, the „strong” axis of h), Iz, J, Asy, Asz."""
    t = sec.get("typ", "prostokąt")
    g = lambda k, d=0.0: float(sec.get(k, d) or 0.0)
    if t == "prostokąt":
        b, h = g("b", 0.3), g("h", 0.5)
        a_, b_ = max(b, h), min(b, h)
        J = a_ * b_ ** 3 * (1 / 3 - 0.21 * b_ / a_ * (1 - b_ ** 4 / (12 * a_ ** 4)))
        A = b * h
        return dict(A=A, Iy=b * h ** 3 / 12, Iz=h * b ** 3 / 12, J=J, Asy=A * 5 / 6, Asz=A * 5 / 6, h=h, b=b)
    if t in ("koło", SEC_CYL):
        d = g("d", 0.3 if t == "koło" else 0.016)
        A = math.pi * d * d / 4
        I = math.pi * d ** 4 / 64
        return dict(A=A, Iy=I, Iz=I, J=2 * I, Asy=0.9 * A, Asz=0.9 * A, h=d, b=d)
    if t == "rura":
        D, tt = g("d", 0.2), g("t", 0.01)
        di = max(D - 2 * tt, 0.0)
        A = math.pi * (D * D - di * di) / 4
        I = math.pi * (D ** 4 - di ** 4) / 64
        return dict(A=A, Iy=I, Iz=I, J=2 * I, Asy=0.5 * A, Asz=0.5 * A, h=D, b=D)
    if t == "dwuteownik":
        h, b, tw, tf = g("h", 0.3), g("b", 0.15), g("tw", 0.0071), g("tf", 0.0107)
        hw = h - 2 * tf
        A = 2 * b * tf + hw * tw
        Iy = (b * h ** 3 - (b - tw) * hw ** 3) / 12
        Iz = 2 * tf * b ** 3 / 12 + hw * tw ** 3 / 12
        J = (2 * b * tf ** 3 + hw * tw ** 3) / 3
        return dict(A=A, Iy=Iy, Iz=Iz, J=J, Asy=2 * b * tf * 5 / 6, Asz=h * tw, h=h, b=b)
    if t == "rura prostokątna":
        h, b, tt = g("h", 0.2), g("b", 0.1), g("t", 0.008)
        A = b * h - (b - 2 * tt) * (h - 2 * tt)
        Iy = (b * h ** 3 - (b - 2 * tt) * (h - 2 * tt) ** 3) / 12
        Iz = (h * b ** 3 - (h - 2 * tt) * (b - 2 * tt) ** 3) / 12
        Am = (b - tt) * (h - tt)
        J = 4 * Am * Am * tt / (2 * ((b - tt) + (h - tt)))
        return dict(A=A, Iy=Iy, Iz=Iz, J=J, Asy=2 * b * tt, Asz=2 * h * tt, h=h, b=b)
    A = g("A", 0.01)
    return dict(A=A, Iy=g("Iy", 1e-4), Iz=g("Iz", 1e-4), J=g("J", 1e-5), Asy=g("Asy", 0.0), Asz=g("Asz", 0.0),
                h=g("h", 0.0), b=g("b", 0.0))


# ----------------------------------------------------------------------------------------------------------------
# import of the AutoCAD drawing
# ----------------------------------------------------------------------------------------------------------------

UNITS = {"m": 1.0, "cm": 0.01, "mm": 0.001}
INSUNITS = {1: "in", 2: "ft", 4: "mm", 5: "cm", 6: "m"}


def dwg_converter():
    """The program that turns a DWG into a DXF on this computer: ('oda', path) – ODA File Converter, ('acad',
    path) – the AutoCAD console, or None."""
    import glob
    cands = []
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            cands += sorted(glob.glob(os.path.join(base, "ODA", "ODAFileConverter*", "ODAFileConverter.exe")),
                            reverse=True)
        oda = [c for c in cands if os.path.exists(c)]
        if oda:
            return ("oda", oda[0])
        acad = sorted(glob.glob(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Autodesk",
                                             "AutoCAD 20*", "accoreconsole.exe")), reverse=True)
        if acad:
            return ("acad", acad[0])
    elif sys_platform() == "darwin":
        p = "/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter"
        if os.path.exists(p):
            return ("oda", p)
    else:
        for p in ("/usr/bin/ODAFileConverter", "/usr/local/bin/ODAFileConverter"):
            if os.path.exists(p):
                return ("oda", p)
    return None


def sys_platform():
    import sys
    return sys.platform


def dwg_to_dxf(path, outdir):
    """DWG → DXF (2018) in outdir; returns the DXF path or raises FemError."""
    import subprocess
    conv = dwg_converter()
    if conv is None:
        raise FemError("plik DWG wymaga programu ODA File Converter (bezpłatny) albo AutoCADa na tym komputerze – "
                       "albo zapisz rysunek w AutoCADzie jako DXF")
    kind, exe = conv
    base = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(outdir, base + ".dxf")
    # (in the temporary folder: the converters write their logs into the working folder)
    kw = dict(capture_output=True, timeout=300, cwd=outdir)
    if os.name == "nt":
        kw["creationflags"] = 0x08000000
    import shutil
    src = os.path.join(outdir, "in")
    os.makedirs(src, exist_ok=True)
    copy = os.path.join(src, os.path.basename(path))      # a copy: the drawing itself never opened or locked
    shutil.copy2(path, copy)
    if kind == "oda":
        subprocess.run([exe, src, outdir, "ACAD2018", "DXF", "0", "1", os.path.basename(path)], **kw)
    else:
        scr = os.path.join(outdir, "save.scr")
        with open(scr, "w", encoding="utf-8") as f:
            f.write('(command "_.SAVEAS" "_DXF" "_V" "2018" "16" "%s")\n' % out.replace("\\", "/"))
        subprocess.run([exe, "/i", copy, "/s", scr], **kw)
    if not os.path.exists(out):
        raise FemError("nie udało się zamienić pliku DWG na DXF – zapisz rysunek w AutoCADzie jako DXF")
    return out


_ACIS_READY = False


def _acis_setup():
    """ezdxf ACIS reader made fit for AutoCAD solids: the transform of a newer SAB (AutoCAD 2013+) is stored as
    vectors, not as a text; the ellipse curves and cone surfaces of cylinders are read (centre, normal, major axis)."""
    global _ACIS_READY
    if _ACIS_READY:
        return
    from ezdxf.acis import sab, entities as en, const

    def read_transform(self):
        tok = self.data[self.index]
        if tok.tag in (sab.Tags.LOCATION_VEC, sab.Tags.DIRECTION_VEC):
            rows = [self.read_vec3() for _ in range(4)]
            k = 1.0
            t = self.data[self.index] if self.index < len(self.data) else None
            if t is not None and t.tag == sab.Tags.DOUBLE:
                k = float(t.value)
                self.index += 1
            return [v * k for r in rows[:3] for v in r] + list(rows[3])
        return _orig(self)
    _orig = sab.SabDataLoader.read_transform
    sab.SabDataLoader.read_transform = read_transform

    class Ellipse(en.Curve):
        type = "ellipse-curve"
        centre = normal = major = None
        ratio = 1.0

        def restore_common(self, loader, entity_factory):
            super().restore_common(loader, entity_factory)
            try:
                self.centre = np.array(loader.read_vec3(), float)
                self.normal = np.array(loader.read_vec3(), float)
                self.major = np.array(loader.read_vec3(), float)
                self.ratio = float(loader.read_double())
            except Exception:
                pass

        def restore_data(self, loader):               # the rest of the record (bounds) is not needed
            pass

    class Cone(en.Surface):
        type = "cone-surface"

        def restore_data(self, loader):
            pass

        def evaluate(self, u, v):
            raise NotImplementedError
    for cls in (Ellipse, Cone):
        en.ENTITY_TYPES[cls.type] = cls
    _ACIS_READY = True


def _acis_cylinder(body):
    """A circular cylinder (AutoCAD CYLINDER, an extruded circle): (centre of one base, centre of the other, radius) in
    the drawing units, or None for any other body."""
    faces = [f for lump in body.lumps() for sh in lump.shells() for f in sh.faces()]
    if len(faces) != 3:
        return None
    planes = [f for f in faces if f.surface.type == "plane-surface"]
    if len(planes) != 2 or sum(1 for f in faces if f.surface.type == "cone-surface") != 1:
        return None
    circles = []
    for f in planes:
        edges = [ce.edge for lp in f.loops() for ce in lp.coedges()]
        if len(edges) != 1 or edges[0].curve.type != "ellipse-curve":
            return None
        c = edges[0].curve
        if c.centre is None or abs(c.ratio - 1.0) > 1e-6:
            return None
        circles.append(c)
    m = None if body.transform.is_none else body.transform.matrix
    cs = [c.centre for c in circles]
    r = [float(np.linalg.norm(c.major)) for c in circles]
    if m is not None:
        cs = [np.array(q, float) for q in m.transform_vertices(cs)]
        r = [float(np.linalg.norm(m.transform_direction(c.major))) for c in circles]
    ax = cs[1] - cs[0]
    L = float(np.linalg.norm(ax))
    if L <= 0 or abs(r[0] - r[1]) > 1e-6 * max(r) or r[0] <= 0:
        return None
    for c in circles:
        nn = c.normal if m is None else np.array(m.transform_direction(c.normal), float)
        if abs(abs(np.dot(nn, ax)) / (np.linalg.norm(nn) * L) - 1) > 1e-6:
            return None                                # an oblique cut – not a right cylinder
    return tuple(cs[0]), tuple(cs[1]), r[0]


def _acis_faces(body):
    """Planar faces of an ACIS body: [[outer loop, inner loops…]] (points), or raises FemError for curved faces."""
    out = []
    m = None if body.transform.is_none else body.transform.matrix
    for lump in body.lumps():
        for shell in lump.shells():
            for face in shell.faces():
                if face.surface.type != "plane-surface":
                    raise FemError("bryła ma zakrzywione ściany – obsługiwane są bryły o płaskich ścianach "
                                   "(np. prostopadłościany, wyciągnięcia wielokątów, warstwy gruntu) i walce")
                loops = []
                for loop in face.loops():
                    pts = []
                    for ce in loop.coedges():
                        edge = ce.edge
                        if edge.curve.type != "straight-curve":
                            raise FemError("bryła ma krawędzie łukowe – obsługiwane są bryły o prostych krawędziach")
                        v = edge.end_vertex if ce.sense else edge.start_vertex
                        pts.append(tuple(v.point.location))
                    if m is not None:
                        pts = [tuple(q) for q in m.transform_vertices(pts)]
                    if len(pts) >= 3:
                        loops.append(pts)
                if loops:
                    out.append(loops)
    return out


def read_drawing(path, units=None, flatten=0.01, progress=None):
    """The model drawing → raw geometry in metres: dict(lines=[(layer, a, b)], polys=[(layer, pts, closed)],
    faces=[(layer, [loops])], solids=[(layer, [faces])], points=[(layer, p)], units, insunits, layers, warnings).
    units – „m” / „cm” / „mm” (None – from $INSUNITS, metres when not set). Blocks are exploded; arcs flattened
    with the chord error `flatten` [m]."""
    import tempfile
    import ezdxf
    from ezdxf import path as ezpath
    warnings = []
    if path.lower().endswith(".dwg"):
        tmp = tempfile.mkdtemp(prefix="kayenn_dwg_")
        path = dwg_to_dxf(path, tmp)
    try:
        doc = ezdxf.readfile(path)
    except IOError as e:
        raise FemError(f"nie można odczytać pliku: {e}") from e
    except ezdxf.DXFStructureError:
        try:
            from ezdxf import recover
            doc, _ = recover.readfile(path)
            warnings.append("plik DXF był uszkodzony – odczytano po naprawie")
        except Exception as e:
            raise FemError("plik DXF jest uszkodzony") from e
    ins = INSUNITS.get(int(doc.header.get("$INSUNITS", 0) or 0))
    if units is None:
        units = ins if ins in UNITS else "m"
    s = UNITS.get(units, 1.0)
    tol = flatten / s                                # chord error in drawing units
    raw = dict(lines=[], polys=[], faces=[], solids=[], cyls=[], points=[], units=units, insunits=ins,
               warnings=warnings)
    msp = doc.modelspace()

    def P(v):
        return (float(v[0]) * s, float(v[1]) * s, float(v[2]) * s)

    def entities(ents, depth=0):
        for e in ents:
            if e.dxftype() == "INSERT" and depth < 8:
                try:
                    yield from entities(e.virtual_entities(), depth + 1)
                except Exception:
                    warnings.append("nie rozbito bloku " + str(e.dxf.get("name", "")))
                continue
            yield e
    n_skip = {}
    for e in entities(msp):
        t = e.dxftype()
        layer = e.dxf.get("layer", "0")
        try:
            if t == "LINE":
                a, b = P(e.dxf.start), P(e.dxf.end)
                if a != b:
                    raw["lines"].append((layer, a, b))
            elif t == "POINT":
                raw["points"].append((layer, P(e.dxf.location)))
            elif t in ("LWPOLYLINE", "POLYLINE", "CIRCLE", "ARC", "ELLIPSE", "SPLINE"):
                if t == "POLYLINE" and (e.is_poly_face_mesh or e.is_polygon_mesh):
                    from ezdxf.render import MeshBuilder
                    mb = MeshBuilder.from_polyface(e) if e.is_poly_face_mesh else None
                    if mb is None:
                        n_skip[t] = n_skip.get(t, 0) + 1
                        continue
                    _mesh_to_raw(raw, layer, [P(v) for v in mb.vertices], mb.faces)
                    continue
                pth = ezpath.make_path(e)
                pts = [P(v) for v in pth.flattening(tol)]
                closed = (t in ("CIRCLE",) or (t == "ELLIPSE" and abs(e.dxf.end_param - e.dxf.start_param -
                                                                       2 * math.pi) < 1e-9) or
                          (t in ("LWPOLYLINE", "POLYLINE") and e.is_closed) or
                          (t == "SPLINE" and e.closed))
                if len(pts) > 1 and np.linalg.norm(np.subtract(pts[0], pts[-1])) < 1e-9 * max(1.0, s):
                    closed = True
                    pts = pts[:-1]
                if len(pts) >= 2:
                    raw["polys"].append((layer, pts, closed and len(pts) >= 3))
            elif t == "3DFACE":
                vs = [P(v) for v in e.wcs_vertices()]
                loop = []
                for v in vs:
                    if not loop or np.linalg.norm(np.subtract(v, loop[-1])) > 1e-12:
                        loop.append(v)
                if len(loop) > 1 and loop[0] == loop[-1]:
                    loop.pop()
                if len(loop) >= 3:
                    raw["faces"].append((layer, [loop]))
            elif t == "MESH":
                _mesh_to_raw(raw, layer, [P(v) for v in e.vertices], list(e.faces))
            elif t in ("3DSOLID", "REGION", "BODY", "SURFACE", "PLANESURFACE"):
                from ezdxf.acis import api as acis
                _acis_setup()
                for body in acis.load_dxf(e):
                    cyl = _acis_cylinder(body) if t == "3DSOLID" else None
                    if cyl is not None:                 # a cylinder: a reinforcing bar or a round solid
                        raw["cyls"].append((layer, P(cyl[0]), P(cyl[1]), cyl[2] * s))
                        continue
                    faces = _acis_faces(body)
                    faces = [[[P(v) for v in lp] for lp in f] for f in faces]
                    if t == "3DSOLID":
                        raw["solids"].append((layer, faces))
                    else:
                        for f in faces:
                            raw["faces"].append((layer, f))
            else:
                n_skip[t] = n_skip.get(t, 0) + 1
        except FemError as ex:
            warnings.append(f"{t} na warstwie {layer}: {ex}")
        except Exception as ex:                       # one bad entity does not stop the import
            warnings.append(f"{t} na warstwie {layer}: nie odczytano ({type(ex).__name__})")
    ignored = {"TEXT", "MTEXT", "DIMENSION", "HATCH", "LEADER", "MULTILEADER", "ATTDEF", "ATTRIB", "VIEWPORT",
               "IMAGE", "WIPEOUT", "XLINE", "RAY", "TABLE", "ACAD_TABLE", "OLE2FRAME", "LIGHT", "SUN"}
    other = {k: v for k, v in n_skip.items() if k not in ignored}
    if other:
        warnings.append("pominięto: " + ", ".join(f"{k} ×{v}" for k, v in sorted(other.items())))
    layers = {}
    for key in ("lines", "polys", "faces", "solids", "cyls", "points"):
        for it in raw[key]:
            d = layers.setdefault(it[0], dict(lines=0, polys=0, closed=0, faces=0, solids=0, cyls=0, points=0))
            d[key] += 1
            if key == "polys" and it[2]:
                d["closed"] += 1
    raw["layers"] = layers
    if not layers:
        raise FemError("rysunek nie zawiera elementów modelu (linii, polilinii, ścian 3D, brył, punktów)")
    return raw


def _mesh_to_raw(raw, layer, V, faces):
    """A MESH / polyface: closed (every edge in two faces) → a solid, otherwise → surface faces (plates)."""
    edges = {}
    for f in faces:
        for i in range(len(f)):
            k = tuple(sorted((f[i], f[(i + 1) % len(f)])))
            edges[k] = edges.get(k, 0) + 1
    loops = [[V[i] for i in f] for f in faces if len(f) >= 3]
    if edges and all(c == 2 for c in edges.values()):
        raw["solids"].append((layer, [[lp] for lp in loops]))
    else:
        for lp in loops:
            raw["faces"].append((layer, [lp]))


ROLES = ("pręty", "płyty", "bryły", "podpory", "obciążenia", "otwory", "zagęszczenie", "pomiń")


def guess_role(name, kinds):
    """The default role of a layer from its name and the kinds of its entities."""
    n = name.lower()
    solid_only = (kinds.get("solids") or kinds.get("cyls")) and not (kinds.get("lines") or kinds.get("polys")
                                                                       or kinds.get("faces"))
    for words, role in ((("podp", "supp", "utwier"), "podpory"), (("obc", "load", "sił"), "obciążenia"),
                        (("otw", "open", "hole"), "otwory"), (("zag", "refin", "mesh"), "zagęszczenie"),
                        (("grunt", "soil", "bryl", "bryła", "solid"), "bryły"),
                        (("plyt", "płyt", "strop", "ścian", "scian", "slab", "wall", "shell"), "płyty"),
                        (("pret", "pręt", "bel", "słup", "slup", "żebr", "zebr", "beam", "colu", "bar", "rygl",
                          "zbroj", "rebar", "reinf", "strzem"), "pręty")):
        if any(w in n for w in words):
            if solid_only and role == "płyty" or solid_only and role == "pręty" and kinds.get("solids"):
                return "bryły"                         # e.g. a beam or a wall drawn as a solid
            return role
    if kinds.get("cyls") and not kinds.get("solids"):
        return "pręty"                                   # cylinders alone – reinforcing bars
    if kinds.get("solids") or kinds.get("cyls"):
        return "bryły"
    if kinds.get("faces") or (kinds.get("closed") and kinds.get("closed") == kinds.get("polys")
                              and not kinds.get("lines")):
        return "płyty"
    if kinds.get("lines") or kinds.get("polys"):
        return "pręty"
    return "pomiń"


# ----------------------------------------------------------------------------------------------------------------
# the model: geometry (raw from read_drawing) + layer properties → one conforming mesh (Gmsh) → FeModel
# ----------------------------------------------------------------------------------------------------------------

def default_spec(raw):
    """A new calculation: layers with the guessed roles and default properties, one load case (self weight)."""
    layers = {}
    for name, kinds in sorted(raw["layers"].items()):
        role = guess_role(name, kinds)
        layers[name] = d = layer_defaults(role)
        n = name.lower()
        if role == "pręty" and kinds.get("cyls") and not (kinds.get("lines") or kinds.get("polys")):
            d.update(mat="B500", sec=dict(typ=SEC_CYL))   # bars drawn as cylinders – reinforcement
        elif role == "bryły" and any(w in n for w in ("beton", "concr", "żelbet", "zelbet", "belk", "beam", "słup",
                                                       "slup", "column", "ścian", "scian", "wall", "stop", "ław",
                                                       "law", "fund", "footing", "płyt", "plyt", "slab", "wieniec",
                                                       "rdzeń", "rdzen")):
            d.update(mat="C30/37")
    soil = any(d["role"] == "bryły" and str(d.get("mat", "")).startswith("grunt") for d in layers.values())
    # the element size: 0.5 m, smaller for a thin solid (about a third of its smallest dimension – a beam needs a few
    # elements through its depth), rounded down to 1 / 2 / 5 · 10ⁿ
    size = 0.5
    for layer, faces in raw.get("solids", []):
        if layers.get(layer, {}).get("role") == "bryły":
            P = np.array([q for f in faces for lp in f for q in lp], float)
            if len(P):
                size = min(size, float(np.ptp(P, axis=0).min()) / 3)
    for layer, a, b, rad in raw.get("cyls", []):
        if layers.get(layer, {}).get("role") == "bryły":
            size = min(size, 2 * rad / 3)
    if size < 0.5 and size > 0:
        e = 10 ** math.floor(math.log10(size))
        size = max(m * e for m in (1, 2, 5) if m * e <= size + 1e-12)
    return dict(geom=raw, layers=layers,
                mesh=dict(size=size, quads=True, tol=0.001, order2=True),
                cases=[dict(name="Ciężar własny", gravity=1.0)],
                combos=[], layer_loads=[], auto_soil=soil)    # the boundaries of soil supported, not of a beam


def layer_defaults(role):
    d = dict(role=role)
    if role == "pręty":
        d.update(mat="C30/37", sec=dict(typ="prostokąt", b=0.3, h=0.5), angle=0.0, ey=0.0, ez=0.0, praca="pręt")
    elif role == "płyty":
        d.update(mat="C30/37", t=0.2)
    elif role == "bryły":
        d.update(mat="grunt – piasek średni")
    elif role == "podpory":
        d.update(fix=[1, 1, 1, 0, 0, 0], k=[0.0] * 6)
    elif role == "obciążenia":
        d.update(loads={})
    elif role == "zagęszczenie":
        d.update(size=0.1, radius=1.0)
    return d


def _plane(pts):
    """Best-fit plane of points: (centre, normal, u, v) and the largest distance from it."""
    P = np.asarray(pts, float)
    c = P.mean(axis=0)
    _, sv, vt = np.linalg.svd(P - c)
    n = vt[2]
    dev = np.abs((P - c) @ n).max()
    return c, n, vt[0], vt[1], dev


def _poly_area2d(uv):
    x, y = uv[:, 0], uv[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _inside2d(pt, uv):
    x, y = pt
    inside = False
    n = len(uv)
    for i in range(n):
        x1, y1 = uv[i]
        x2, y2 = uv[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


MESH_GROWTH = 0.3          # the element size grows by this part of the distance from a small feature / a crack


def _feature_sizes(gmsh, h, floor, skip=()):
    """The local feature size of the geometry (after the fragmentation): every curve sampled; at every sample the
    distance to the nearest curve that does not touch it (a narrow strip, a short edge between two others, a bar
    near an edge). [(x, y, z, size)] only where it is smaller than h; not below floor. skip – curves left out (bars
    inside a solid: their distance to its edges is the cover, not a feature of the solid)."""
    from scipy.spatial import cKDTree
    curves = [t for _, t in gmsh.model.getEntities(1) if t not in skip]
    if len(curves) < 2:
        return np.zeros((0, 4))
    ends = {}
    P, C = [], []
    for t in curves:
        try:
            b = gmsh.model.getBoundary([(1, t)], oriented=False)
            ends[t] = {abs(q) for _, q in b}
            lo, hi = gmsh.model.getParametrizationBounds(1, t)
            a_, c_ = gmsh.model.getValue(1, t, [lo[0]]), gmsh.model.getValue(1, t, [hi[0]])
            ln = float(np.linalg.norm(np.subtract(c_, a_)))
            try:
                ln = max(ln, float(gmsh.model.occ.getMass(1, t)))
            except Exception:
                pass
            n = int(min(max(math.ceil(ln / (h / 4.0)), 1), 4000)) + 1
            u = np.linspace(lo[0], hi[0], n)
            xyz = np.asarray(gmsh.model.getValue(1, t, list(u)), float).reshape(-1, 3)
        except Exception:
            continue
        P.append(xyz)
        C.append(np.full(len(xyz), t))
    if not P:
        return np.zeros((0, 4))
    P, C = np.concatenate(P), np.concatenate(C)
    tree = cKDTree(P)
    k = min(48, len(P))
    d, idx = tree.query(P, k=k, distance_upper_bound=h)
    out = []
    for s_ in range(len(P)):
        c0 = C[s_]
        e0 = ends.get(c0, set())
        for dd, j in zip(d[s_], idx[s_]):
            if not np.isfinite(dd) or j >= len(P):
                break
            c1 = C[j]
            if c1 == c0 or (e0 & ends.get(c1, set())):
                continue                               # the same curve or one touching it
            if dd < h:
                out.append((*P[s_], max(dd, floor)))
            break
    return np.asarray(out, float).reshape(-1, 4)


def plate_regions(loops, tol):
    """Closed planar loops of one layer → plates [(outer, [holes])]: loops in the same plane nested in each other –
    the odd levels are holes."""
    info = []
    for lp in loops:
        c, n, u, v, dev = _plane(lp)
        if n[2] < -1e-9 or (abs(n[2]) <= 1e-9 and (n[0] < -1e-9 or (abs(n[0]) <= 1e-9 and n[1] < 0))):
            n = -n
        info.append((lp, c, n, dev))
    out = []
    used = set()
    groups = []
    for i, (lp, c, n, dev) in enumerate(info):
        for g in groups:
            j = g[0]
            cj, nj = info[j][1], info[j][2]
            if abs(abs(n @ nj) - 1) < 1e-6 and abs((c - cj) @ nj) < max(tol, 1e-9):
                g.append(i)
                break
        else:
            groups.append([i])
    for g in groups:
        c0, n0 = info[g[0]][1], info[g[0]][2]
        ref = np.array([1.0, 0.0, 0.0]) if abs(n0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        u = ref - n0 * (ref @ n0)
        u /= np.linalg.norm(u)
        v = np.cross(n0, u)
        uvs = {i: np.array([[(np.asarray(p) - c0) @ u, (np.asarray(p) - c0) @ v] for p in info[i][0]]) for i in g}
        area = {i: abs(_poly_area2d(uvs[i])) for i in g}
        depth = {}
        parent = {}
        order = sorted(g, key=lambda i: -area[i])
        for k, i in enumerate(order):
            par = None
            for j in order[:k]:
                if area[j] > area[i] and _inside2d(uvs[i].mean(axis=0), uvs[j]) and \
                        all(_inside2d(q, uvs[j]) for q in uvs[i][:: max(1, len(uvs[i]) // 8)]):
                    par = j                          # the smallest enclosing one wins (later in the order)
            parent[i] = par
            depth[i] = 0 if par is None else depth[par] + 1
        for i in order:
            if depth[i] % 2 == 0:
                holes = [info[j][0] for j in order if parent[j] == i and depth[j] % 2 == 1]
                out.append((info[i][0], holes))
        used.update(g)
    return out


class MeshData:
    """The result of meshing: nodes X (nn×3), elements with their layers, supports / loads on nodes, the
    display data. Built by build_mesh."""

    def __init__(self):
        self.X = None
        self.beams = []                  # (i, j, layer)
        self.beam_d = []                 # the diameter of the cylinder a bar segment comes from (None – a line)
        self.shells = []                 # (nodes tuple, layer)
        self.tets = []                   # (10 nodes, layer)
        self.layer_nodes = {}            # layer → {"points": [n], "lines": [(i, j, length)], "areas": {n: area},
        #                                            "beams_on": [beam index], "shells_on": [shell index]}
        self.warnings = []
        self.stats = {}


MESH_MAX_ELEMS = 20e6       # a mesh larger than this is refused (usually wrong units of the drawing)
MESH_ENGINES = ("auto", "kayenn", "gmsh")   # auto – the own mesher (kayenn_mesh) for bars and plates, Gmsh with solids


def _kayenn_mesh():
    """The own mesher (Rust module kayenn_mesh) or None."""
    try:
        import kayenn_mesh
        return kayenn_mesh
    except ImportError:
        return None


def mesh_engine(spec):
    """Which mesher builds the model: „kayenn” (own, bars and plates) or „gmsh” (also solids)."""
    raw, L = spec["geom"], spec["layers"]
    want = (spec.get("mesh") or {}).get("engine", "auto")
    if want == "gmsh" or _kayenn_mesh() is None:
        return "gmsh"
    solids = any(L.get(layer, {}).get("role") == "bryły" for layer, *_ in raw.get("solids", []) + raw.get("cyls", []))
    return "gmsh" if solids else "kayenn"


def build_mesh(spec, progress=None):
    """One conforming mesh of the model: the own mesher (bars and plates) or Gmsh (models with solids)."""
    if mesh_engine(spec) == "kayenn":
        return build_mesh_kayenn(spec, progress)
    return build_mesh_gmsh(spec, progress)


def _orient_shells(md):
    """The shell normals along +Z (horizontal), else +X, else +Y."""
    X = md.X
    for kk in (3, 4):
        ks = [k for k, (nd, _) in enumerate(md.shells) if len(nd) == kk]
        if not ks:
            continue
        P = X[np.array([md.shells[k][0] for k in ks])]
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) if kk == 3 else np.cross(P[:, 2] - P[:, 0],
                                                                                 P[:, 3] - P[:, 1])
        a = np.abs(n)
        j = np.where(a[:, 2] >= 0.7 * a.max(axis=1), 2, np.where(a[:, 0] >= a[:, 1], 0, 1))
        for k in np.asarray(ks)[n[np.arange(len(ks)), j] < 0]:
            nd, layer = md.shells[k]
            md.shells[k] = (tuple(reversed(nd)) if len(nd) == 3 else (nd[0], nd[3], nd[2], nd[1]), layer)


def build_mesh_kayenn(spec, progress=None):
    """The own mesher (kayenn_mesh, Rust): bars and plates of every layer in one conforming mesh – the plates
    grouped by planes, the intersection lines of plates, the crossings of bars and edges, points on lines / in plates
    joined; openings removed; the size field of the layers, the refinements, the local feature size and the cracks;
    frontal–Delaunay plates, quadrilaterals along the boundary directions. Returns MeshData."""
    km = _kayenn_mesh()
    raw, L, mo = spec["geom"], spec["layers"], spec["mesh"]
    tol = float(mo.get("tol", 0.001) or 0.001)
    h = float(mo.get("size", 0.5) or 0.5)
    md = MeshData()
    warn = md.warnings

    def role(layer):
        return L.get(layer, {}).get("role", "pomiń")
    owners = []                                       # (kind, layer, mass, diameter)

    def owner(kind, layer, mass, diam=None):
        owners.append((kind, layer, float(mass), diam))
        return len(owners) - 1
    lines, polys, points, refine = [], [], [], []

    def ref_size(layer):
        pr = L[layer]
        return min(float(pr.get("size", h / 4) or h / 4), h), max(float(pr.get("radius", 1.0) or 0.0), 0.0)
    # lines: bars, line supports / loads; refinement lines
    segs = []
    for layer, a, b in raw["lines"]:
        segs.append((layer, a, b, None))
    for layer, p_, closed in raw["polys"]:
        r = role(layer)
        if r == "pręty" or (r in ("podpory", "obciążenia", "zagęszczenie") and not closed):
            for i in range(len(p_) - (0 if closed else 1)):
                segs.append((layer, p_[i], p_[(i + 1) % len(p_)], None))
    for layer, a, b, rad in raw.get("cyls", []):
        if role(layer) == "pręty":
            segs.append((layer, a, b, 2 * rad))
    for layer, a, b, d_ in segs:
        r = role(layer)
        a, b = tuple(map(float, a)), tuple(map(float, b))
        if r == "zagęszczenie":
            s_, rad = ref_size(layer)
            refine.append((1, [a, b], s_, rad))
        elif r in ("pręty", "podpory", "obciążenia"):
            kind = {"pręty": "bar", "podpory": "sup", "obciążenia": "load"}[r]
            lines.append((a, b, owner(kind, layer, np.linalg.norm(np.subtract(b, a)), d_)))
    # areas: plates, surface supports / loads, openings; refinement areas
    loops_by = {}
    for layer, p_, closed in raw["polys"]:
        if closed and role(layer) in ("płyty", "podpory", "obciążenia", "otwory", "zagęszczenie"):
            loops_by.setdefault(layer, []).append(p_)
    regions = []
    for layer, lps in loops_by.items():
        for outer, holes in plate_regions(lps, tol):
            regions.append((layer, [outer] + holes))
    for layer, loops in raw["faces"]:
        if role(layer) in ("płyty", "podpory", "obciążenia", "otwory", "zagęszczenie"):
            regions.append((layer, loops))
    for layer, loops in regions:
        c, n, u, v, dev = _plane([q for lp in loops for q in lp])
        if dev > 10 * tol:
            warn.append(f"warstwa {layer}: pominięto powierzchnię (wielokąt nie jest płaski)")
            continue
        lps = [[tuple(float(x) for x in (np.asarray(q, float) - n * ((np.asarray(q, float) - c) @ n))) for q in lp]
               for lp in loops]
        r = role(layer)
        if r == "zagęszczenie":
            s_, rad = ref_size(layer)
            refine.append((2, lps[0], s_, rad))
            continue
        uv = np.array([[(np.asarray(q) - c) @ u, (np.asarray(q) - c) @ v] for q in lps[0]])
        area = abs(_poly_area2d(uv))
        kind = {"płyty": "plate", "podpory": "sup", "obciążenia": "load", "otwory": "open"}[r]
        polys.append((lps, owner(kind, layer, area), kind == "open"))
    for layer, p_ in raw["points"]:
        r = role(layer)
        p_ = tuple(map(float, p_))
        if r == "zagęszczenie":
            s_, rad = ref_size(layer)
            refine.append((0, [p_], s_, rad))
        elif r in ("podpory", "obciążenia"):
            points.append((p_, owner({"podpory": "sup", "obciążenia": "load"}[r], layer, 0.0)))
    if not any(k in ("bar", "plate") for k, *_ in owners):
        raise FemError("model nie zawiera elementów konstrukcji – nadaj warstwom rolę pręty, płyty lub bryły")
    osize = [float(L[o[1]].get("mesh") or 0.0) if o[0] in ("bar", "plate") else 0.0 for o in owners]
    est = sum(o[2] / max(min(h, osize[i] or h), 1e-9) ** 2 for i, o in enumerate(owners) if o[0] == "plate") + \
        sum(o[2] / max(min(h, osize[i] or h), 1e-9) for i, o in enumerate(owners) if o[0] == "bar")
    if est > MESH_MAX_ELEMS:
        raise FemError(f"siatka miałaby około {est:,.0f} elementów – rozmiar elementu jest za mały względem modelu "
                       "(sprawdź jednostki rysunku)".replace(",", " "))
    cp = mo.get("_crack_pts")
    size_pts = [tuple(map(float, q)) for q in np.asarray(cp, float).reshape(-1, 4)] if cp else []
    if progress:
        progress("geometria zbudowana")
    try:
        res = km.mesh_surfaces(lines, polys, points, osize, refine, size_pts, h, tol, growth=MESH_GROWTH,
                               quads=bool(mo.get("quads", True)), full_quad=bool(mo.get("full_quad", False)),
                               features=bool(mo.get("features", True)), smooth=5)
    except Exception as ex:
        raise FemError(f"siatkowanie nie powiodło się ({ex}) – sprawdź geometrię lub zmień rozmiar elementu") from ex
    if progress:
        progress("siatka wygenerowana")
    X = np.frombuffer(res["X"], np.float64).reshape(-1, 3).copy()
    bars = np.frombuffer(res["bars"], np.uint32).reshape(-1, 3)
    faces = np.frombuffer(res["faces"], np.uint32).reshape(-1, 5)
    pts = np.frombuffer(res["points"], np.uint32).reshape(-1, 2)
    regs = res["regions"]
    warn.extend(res["warnings"])
    md.X = X

    def ln_of(layer):
        return md.layer_nodes.setdefault(layer, dict(points=[], lines=[], areas={}, beams_on=[], shells_on=[]))
    rbar, rline = {}, {}
    for i, ow in enumerate(regs):
        cand = [owners[o] for o in ow if owners[o][0] == "bar"]
        if cand:
            rbar[i] = min(cand, key=lambda c: c[2])
        rline[i] = [owners[o][1] for o in ow if owners[o][0] in ("sup", "load")]
    for a, b, r in bars:
        a, b, r = int(a), int(b), int(r)
        if r in rbar:
            md.beams.append((a, b, rbar[r][1]))
            md.beam_d.append(rbar[r][3])
        for layer in rline.get(r, ()):
            l_ = float(np.linalg.norm(X[a] - X[b]))
            ln_of(layer)["lines"].append(([(a, b)], {a: l_ / 2, b: l_ / 2}))
    rplate, rarea = {}, {}
    for i, ow in enumerate(regs):
        cand = [owners[o] for o in ow if owners[o][0] == "plate"]
        if cand:
            rplate[i] = min(cand, key=lambda c: c[2])[1]
        rarea[i] = [owners[o][1] for o in ow if owners[o][0] in ("sup", "load")]
    tri = faces[:, 3] == 0xFFFFFFFF
    fr = faces[:, 4].astype(np.int64)
    for k, f in enumerate(faces[:, :4].tolist()):
        layer = rplate.get(fr[k])
        if layer is not None:
            md.shells.append((tuple(f[:3]) if tri[k] else tuple(f), layer))
    if any(rarea.values()):                          # surface supports / loads: the area per node
        q4 = np.where(tri[:, None], faces[:, [0, 1, 2, 0]], faces[:, :4]).astype(np.int64)
        P = X[q4]
        A = np.where(tri, 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1),
                     0.5 * np.linalg.norm(np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]), axis=1))
        for r, layers in rarea.items():
            if not layers:
                continue
            sel = np.nonzero(fr == r)[0]
            for k in sel:
                nd = q4[k, :3] if tri[k] else q4[k]
                w = A[k] / len(nd)
                for layer in layers:
                    aw = ln_of(layer)["areas"]
                    for qn in nd.tolist():
                        aw[qn] = aw.get(qn, 0.0) + w
    for n_, r in pts:
        for o in regs[int(r)]:
            if owners[o][0] in ("sup", "load"):
                ln_of(owners[o][1])["points"].append(int(n_))
    _orient_shells(md)
    md.stats = dict(nodes=len(X), beams=len(md.beams), shells=len(md.shells), tets=0, order2=False,
                    engine="kayenn", time=dict(res["stats"]).get("total", 0.0))
    return md


def build_mesh_gmsh(spec, progress=None):
    """Gmsh: the geometry of every layer in one model, fragmented so that everything that touches is connected
    (a rib in a slab, a slab on soil, a column ending on a slab), meshed with the sizes of the layers and the
    refinements; returns MeshData."""
    import gmsh
    raw, L, mo = spec["geom"], spec["layers"], spec["mesh"]
    tol = float(mo.get("tol", 0.001) or 0.001)
    h = float(mo.get("size", 0.5) or 0.5)
    md = MeshData()
    warn = md.warnings

    def role(layer):
        return L.get(layer, {}).get("role", "pomiń")
    if gmsh.isInitialized():
        gmsh.finalize()
    gmsh.initialize(readConfigFiles=False, interruptible=False)   # (a background thread: no SIGINT handler)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("General.Verbosity", 1)
        gmsh.model.add("kayenn")
        occ = gmsh.model.occ
        gmsh.option.setNumber("Geometry.Tolerance", tol * 0.1)
        gmsh.option.setNumber("Geometry.ToleranceBoolean", tol)
        gmsh.option.setNumber("Geometry.OCCParallel", 1)
        pts = {}

        def point(p, share=True):
            if share:
                key = tuple(int(round(c / tol)) for c in p)
                t = pts.get(key)
                if t is None:
                    t = pts[key] = occ.addPoint(*p)
                return t
            return occ.addPoint(*p)
        lines_ = {}
        slines_ = {}

        def line(a, b, cache=lines_):
            k = (min(a, b), max(a, b))
            t = cache.get(k)
            if t is None:
                t = cache[k] = occ.addLine(a, b)
                return t
            return t if k[0] == a else -t

        def surface(loops):
            """Plane surface from loops (outer first) – the points projected on the best-fit plane."""
            c, n, u, v, dev = _plane([q for lp in loops for q in lp])
            if dev > 10 * tol:
                raise FemError("wielokąt nie jest płaski")
            wires = []
            for lp in loops:
                P = [np.asarray(q, float) - n * ((np.asarray(q, float) - c) @ n) for q in lp]
                tags = []
                for q in P:
                    t = point(tuple(q))
                    if not tags or tags[-1] != t:
                        tags.append(t)
                if len(tags) > 1 and tags[0] == tags[-1]:
                    tags.pop()
                if len(tags) < 3:
                    raise FemError("zdegenerowany wielokąt")
                # (the edges of the surfaces apart from the bars: a bar reused in a wire made OCC fail to fix it –
                # the fragmentation joins them anyway)
                cl = [line(tags[i], tags[(i + 1) % len(tags)], slines_) for i in range(len(tags))]
                wires.append(occ.addCurveLoop(cl))
            return occ.addPlaneSurface(wires)

        inputs = []                                   # (dim, tag, kind, layer)
        # bars: LINEs and edges of polylines on bar layers
        segs = []
        for layer, a, b in raw["lines"]:
            if role(layer) in ("pręty", "podpory", "obciążenia", "zagęszczenie"):
                segs.append((layer, a, b))
        for layer, p_, closed in raw["polys"]:
            r = role(layer)
            if r in ("pręty",) or (r in ("podpory", "obciążenia", "zagęszczenie") and not closed):
                for i in range(len(p_) - (0 if closed else 1)):
                    segs.append((layer, p_[i], p_[(i + 1) % len(p_)]))
        diam = {}                                     # (1, curve) of a bar drawn as a cylinder → its diameter
        for layer, a, b, rad in raw.get("cyls", []):
            if role(layer) == "pręty":
                segs.append((layer, a, b, 2 * rad))
        for sg in segs:
            layer, a, b = sg[:3]
            r = role(layer)
            ta, tb = (point(a), point(b)) if r == "pręty" else (point(a, False), point(b, False))
            if ta == tb:
                continue
            kind = {"pręty": "bar", "podpory": "sup", "obciążenia": "load", "zagęszczenie": "ref"}[r]
            t = occ.addLine(ta, tb) if r != "pręty" else abs(line(ta, tb))
            inputs.append((1, t, kind, layer))
            if len(sg) > 3:
                diam[(1, t)] = sg[3]
        # plates and surface supports / loads / openings: closed polylines and faces
        loops_by = {}
        for layer, p_, closed in raw["polys"]:
            if closed and role(layer) in ("płyty", "podpory", "obciążenia", "otwory", "zagęszczenie"):
                loops_by.setdefault(layer, []).append(p_)
        regions = []
        for layer, lps in loops_by.items():
            for outer, holes in plate_regions(lps, tol):
                regions.append((layer, [outer] + holes))
        for layer, loops in raw["faces"]:
            if role(layer) in ("płyty", "podpory", "obciążenia", "otwory", "zagęszczenie"):
                regions.append((layer, loops))
        for layer, loops in regions:
            try:
                t = surface(loops)
            except Exception as ex:
                warn.append(f"warstwa {layer}: pominięto powierzchnię ({ex})")
                continue
            r = role(layer)
            inputs.append((2, t, {"płyty": "plate", "podpory": "sup", "obciążenia": "load", "otwory": "open",
                                     "zagęszczenie": "ref"}[r],
                           layer))
        # solids
        for layer, faces in raw["solids"]:
            if role(layer) != "bryły":
                continue
            try:
                ft = [surface(f) for f in faces]
                sl = occ.addSurfaceLoop(ft, sewing=True)
                v = occ.addVolume([sl])
                inputs.append((3, v, "solid", layer))
            except Exception as ex:
                warn.append(f"warstwa {layer}: pominięto bryłę ({ex})")
        for layer, a, b, rad in raw.get("cyls", []):
            if role(layer) != "bryły":
                continue
            d_ = np.subtract(b, a)
            v = occ.addCylinder(*a, *d_, rad)
            inputs.append((3, v, "solid", layer))
        # points
        for layer, p_ in raw["points"]:
            r = role(layer)
            if r in ("podpory", "obciążenia", "zagęszczenie"):
                inputs.append((0, point(p_, False), {"podpory": "sup", "obciążenia": "load",
                                                     "zagęszczenie": "ref"}[r], layer))
        if not any(k in ("bar", "plate", "solid") for _, _, k, _ in inputs):
            raise FemError("model nie zawiera elementów konstrukcji – nadaj warstwom rolę pręty, płyty lub bryły")
        occ.synchronize()
        if progress:
            progress("geometria zbudowana")
        # one conforming model
        obj = [(d, t) for d, t, _, _ in inputs]
        uniq = list(dict.fromkeys(obj))
        in_mass = {}
        for dt in uniq:
            try:
                in_mass[dt] = occ.getMass(*dt) if dt[0] else 0.0
            except Exception:
                in_mass[dt] = 0.0
        out, omap = occ.fragment(uniq, [], removeObject=True, removeTool=True)
        occ.synchronize()
        own = {}
        pos = {dt: i for i, dt in enumerate(uniq)}
        for d, t, kind, layer in inputs:
            for dt in omap[pos[(d, t)]]:
                own.setdefault(tuple(dt), []).append((kind, layer, (d, t)))
        # openings: the pieces of plates (and of surface supports / loads) inside an opening are removed; their
        # boundary curves stay (shared with the plate around). Done after the fragmentation, not by cutting
        # before it: a cut replaces the plate and would delete its edges that are bars too (a rib on the edge).
        holes = [dt for dt, owners in own.items() if dt[0] == 2 and any(k == "open" for k, _, _ in owners)]
        if holes:
            occ.remove(holes, recursive=False)
            occ.synchronize()
            for dt in holes:
                own.pop(dt, None)
        if progress:
            progress("geometria połączona")
        # which output entities carry elements, and their layers (the smallest owner wins for overlaps)
        ent_layer = {}
        ent_diam = {}
        for dt, owners in own.items():
            for kind, want in (("bar", 1), ("plate", 2), ("solid", 3)):
                if dt[0] != want:
                    continue
                cand = [(layer, src) for k, layer, src in owners if k == kind]
                if not cand:
                    continue
                best = min(cand, key=lambda c: in_mass.get(c[1], 0.0))
                ent_layer[dt] = best[0]
                if want == 1 and best[1] in diam:
                    ent_diam[dt] = diam[best[1]]
        # sizes
        gmsh.option.setNumber("Mesh.MeshSizeMax", h)
        gmsh.option.setNumber("Mesh.MeshSizeMin", min(h, tol * 10) * 0.5)
        gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
        gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
        gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        fields = []
        fld = gmsh.model.mesh.field
        by_layer = {}
        for dt, layer in ent_layer.items():
            by_layer.setdefault(layer, []).append(dt)
        for layer, dts in by_layer.items():
            s = L[layer].get("mesh")
            if s:
                f = fld.add("Constant")
                fld.setNumber(f, "VIn", float(s))
                fld.setNumber(f, "VOut", 1e22)
                fld.setNumber(f, "IncludeBoundary", 1)
                for d, key in ((1, "CurvesList"), (2, "SurfacesList"), (3, "VolumesList")):
                    tags = [t for dd, t in dts if dd == d]
                    if tags:
                        fld.setNumbers(f, key, tags)
                fields.append(f)
        for dt, owners in own.items():
            for kind, layer, _ in owners:
                if kind != "ref":
                    continue
                # the size s up to the distance r from the point / line / area of the layer (inside an area – 0),
                # then growing gently (about a third of the distance) to the size of the model
                pr = L[layer]
                s = min(float(pr.get("size", h / 4) or h / 4), h)
                rad = max(float(pr.get("radius", 1.0) or 0.0), 0.0)
                dist = fld.add("Distance")
                fld.setNumbers(dist, ("PointsList", "CurvesList", "SurfacesList")[dt[0]], [dt[1]])
                if dt[0] == 2:
                    a_ = max(occ.getMass(*dt), s * s)
                    fld.setNumber(dist, "Sampling", int(min(max(math.sqrt(a_) / s * 2, 20), 400)))
                else:
                    ln_ = occ.getMass(*dt) if dt[0] == 1 else 0.0
                    fld.setNumber(dist, "Sampling", int(min(max(ln_ / s * 2, 20), 2000)))
                th = fld.add("Threshold")
                fld.setNumber(th, "InField", dist)
                fld.setNumber(th, "SizeMin", s)
                fld.setNumber(th, "SizeMax", h)
                fld.setNumber(th, "DistMin", rad)
                fld.setNumber(th, "DistMax", rad + 3.0 * (h - s))
                fields.append(th)
        if fields:
            mn = fld.add("Min")
            fld.setNumbers(mn, "FieldsList", fields)
            fld.setAsBackgroundMesh(mn)
        # the size at small features of the geometry (a narrow strip between an opening and the edge, a short edge,
        # a bar near a corner): the local feature size, growing gently away from it – no long thin elements there;
        # and at the cracks of the previous pass (x, y, z, size)
        sp_ = []
        inside = set()                               # entities embedded in solids (bars in concrete …)
        for _, v_ in gmsh.model.getEntities(3):
            try:
                inside |= {tuple(e) for e in gmsh.model.mesh.getEmbedded(3, v_)}
            except Exception:
                pass
        if mo.get("features", True):
            sp_.append(_feature_sizes(gmsh, h, max(h / 12.0, 20.0 * tol),
                                      skip={t for d_, t in inside if d_ == 1}))
        cp = mo.get("_crack_pts")
        if cp:
            sp_.append(np.asarray(cp, float).reshape(-1, 4))
        sp_ = [a for a in sp_ if len(a)]
        if sp_:
            from scipy.spatial import cKDTree
            cp = np.concatenate(sp_)
            tree = cKDTree(cp[:, :3])
            kk = min(12, len(cp))

            def local_size(dim, tag, x, y, z, lc):
                d, i = tree.query((x, y, z), k=kk)
                d, i = np.atleast_1d(d), np.atleast_1d(i)
                sz = cp[i, 3]
                return float(min(lc, np.min(sz + np.maximum(d - sz, 0.0) * MESH_GROWTH)))
            gmsh.model.mesh.setSizeCallback(local_size)
        has_vol = any(d == 3 for d, _ in ent_layer)
        quads = bool(mo.get("quads", True))
        if quads:
            for (d, t), layer in ent_layer.items():
                if d == 2:
                    up, _ = gmsh.model.getAdjacencies(2, t)
                    if not len(up):
                        gmsh.model.mesh.setRecombine(2, t)
            gmsh.option.setNumber("Mesh.RecombinationAlgorithm", 1)
        gmsh.option.setNumber("Mesh.Algorithm", 8 if quads else 6)
        gmsh.option.setNumber("Mesh.Algorithm3D", 1)
        gmsh.option.setNumber("Mesh.Smoothing", 5)
        gmsh.option.setNumber("Mesh.Optimize", 1)
        # the tetrahedra improved by the Netgen optimiser (not with entities embedded in a solid – it crashes there)
        gmsh.option.setNumber("Mesh.OptimizeNetgen", 0 if inside else 1)
        gmsh.option.setNumber("Mesh.ElementOrder", 1)
        dim = max(d for d, _ in gmsh.model.getEntities()) if gmsh.model.getEntities() else 1
        try:
            gmsh.model.mesh.generate(dim)
        except Exception as ex:
            raise FemError(f"siatkowanie nie powiodło się ({ex}) – sprawdź geometrię (przecinające się "
                           "elementy, bardzo krótkie krawędzie) lub zmień rozmiar elementu") from ex
        order2 = has_vol and bool(mo.get("order2", True))
        if order2:
            gmsh.option.setNumber("Mesh.SecondOrderLinear", 1)
            gmsh.model.mesh.setOrder(2)
        if progress:
            progress("siatka wygenerowana")
        ntags, coords, _ = gmsh.model.mesh.getNodes()
        X = np.asarray(coords, float).reshape(-1, 3)
        ntags = np.asarray(ntags, np.int64)
        lut = np.full(int(ntags.max()) + 1 if len(ntags) else 1, -1, np.int64)   # node tag → row of X
        lut[ntags] = np.arange(len(ntags))
        # coincident nodes: OpenCASCADE does not always glue a support / load point to a vertex where many
        # entities meet (a frame corner with a plate) – the elements would be split between two nodes there
        if len(X) > 1:
            from scipy.spatial import cKDTree
            pairs = cKDTree(X).query_pairs(tol * 0.1, output_type="ndarray")
            if len(pairs):
                rep = np.arange(len(X))

                def root(i):
                    while rep[i] != i:
                        rep[i] = rep[rep[i]]
                        i = rep[i]
                    return i
                for a_, b_ in pairs:
                    ra, rb = root(a_), root(b_)
                    if ra != rb:
                        rep[max(ra, rb)] = min(ra, rb)
                rep = np.array([root(i) for i in range(len(X))])
                keep = np.unique(rep)
                new = np.full(len(X), -1, np.int64)
                new[keep] = np.arange(len(keep))
                ok = lut >= 0
                lut[ok] = new[rep[lut[ok]]]
                X = X[keep]
        md.X = X

        def elems(dt):
            types, _, ntg = gmsh.model.mesh.getElements(dt[0], dt[1])
            out = []
            for ty, nt in zip(types, ntg):
                props = gmsh.model.mesh.getElementProperties(ty)
                nn = props[3]
                arr = np.asarray(nt, np.int64).reshape(-1, nn)
                out.append((int(ty), lut[arr] if len(arr) else arr))
            return out
        SPLIT = {8: [(0, 2), (2, 1)],                                     # LINE3
                 9: [(0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)],         # TRI6
                 10: [(0, 4, 8, 7), (4, 1, 5, 8), (8, 5, 2, 6), (7, 8, 6, 3)]}   # QUAD9
        ent_elems = {}
        for dt, layer in ent_layer.items():
            for ty, arr in elems(dt):
                if dt[0] == 1 and ty in (1, 8):
                    for e in arr:
                        for a, b in SPLIT.get(ty, [(0, 1)]):
                            md.beams.append((int(e[a]), int(e[b]), layer))
                            md.beam_d.append(ent_diam.get(dt))
                            ent_elems.setdefault(dt, []).append(("b", len(md.beams) - 1))
                elif dt[0] == 2 and ty in (2, 3, 9, 10):
                    for e in arr:
                        for sub in SPLIT.get(ty, [tuple(range(len(e)))]):
                            md.shells.append((tuple(int(e[k]) for k in sub), layer))
                            ent_elems.setdefault(dt, []).append(("s", len(md.shells) - 1))
                elif dt[0] == 3 and ty == 11:
                    for e in arr:
                        md.tets.append((tuple(int(k) for k in e), layer))
                elif dt[0] == 3 and ty == 4:
                    raise FemError("bryły wymagają elementów drugiego rzędu")
        _orient_shells(md)
        # supports / loads / refinements: nodes of their entities
        for dt, owners in own.items():
            for kind, layer, _ in owners:
                if kind not in ("sup", "load"):
                    continue
                ln = md.layer_nodes.setdefault(layer, dict(points=[], lines=[], areas={}, beams_on=[],
                                                           shells_on=[]))
                if dt[0] == 0:
                    nt, _, _ = gmsh.model.mesh.getNodes(0, dt[1])
                    ln["points"] += [int(lut[int(t)]) for t in nt]
                elif dt[0] == 1:
                    for ty, arr in elems(dt):
                        for e in arr:
                            if ty == 8:                    # LINE3: consistent weights 1/6, 2/3, 1/6
                                a, b, c = int(e[0]), int(e[1]), int(e[2])
                                l_ = float(np.linalg.norm(X[a] - X[c]) + np.linalg.norm(X[c] - X[b]))
                                ln["lines"].append(([(a, c), (c, b)], {a: l_ / 6, c: 2 * l_ / 3, b: l_ / 6}))
                            else:
                                a, b = int(e[0]), int(e[1])
                                l_ = float(np.linalg.norm(X[a] - X[b]))
                                ln["lines"].append(([(a, b)], {a: l_ / 2, b: l_ / 2}))
                elif dt[0] == 2:
                    up, _ = gmsh.model.getAdjacencies(2, dt[1])
                    on_solid = len(up) > 0
                    aw = ln["areas"]
                    for ty, arr in elems(dt):
                        for e in arr:
                            nd = [int(k) for k in e]
                            if on_solid and ty in (9, 10):
                                # a face of quadratic solids: consistent weights (TRI6: corners 0, mids 1/3;
                                # QUAD9: 1/36, 1/9, 4/9)
                                P = X[nd[:4] if ty == 10 else nd[:3]]
                                if ty == 9:
                                    A = 0.5 * np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0]))
                                    w = [0.0] * 3 + [A / 3] * 3
                                else:
                                    A = 0.5 * np.linalg.norm(np.cross(P[2] - P[0], P[3] - P[1]))
                                    w = [A / 36] * 4 + [A / 9] * 4 + [4 * A / 9]
                                for q, wq in zip(nd, w):
                                    aw[q] = aw.get(q, 0.0) + wq
                                continue
                            for sub in SPLIT.get(ty, [tuple(range(len(e)))]):
                                sn = [nd[k] for k in sub]
                                P = X[sn]
                                if len(sn) == 3:
                                    A = 0.5 * np.linalg.norm(np.cross(P[1] - P[0], P[2] - P[0]))
                                else:
                                    A = 0.5 * np.linalg.norm(np.cross(P[2] - P[0], P[3] - P[1]))
                                for q in sn:
                                    aw[q] = aw.get(q, 0.0) + A / len(sn)
        md.stats = dict(nodes=len(X), beams=len(md.beams), shells=len(md.shells), tets=len(md.tets),
                        order2=order2, engine="gmsh")
        return md
    finally:
        gmsh.finalize()


def layer_fct(pr):
    """The tensile strength [MPa] of a cracking concrete layer (key „pekanie”: on, fct – empty → fctm of the class),
    or None."""
    pk = pr.get("pekanie") or {}
    if not pk.get("on"):
        return None
    v = pk.get("fct")
    if v not in (None, ""):
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = 0.0
        return v if v > 0 else None
    return FCTM.get(pr.get("mat"))


def layer_material(pr):
    return material(pr.get("mat", MATERIAL_DEFAULT), pr.get("mat_custom"))


BOND_K = 30.0                         # bond stiffness τ / slip [MPa/mm] – a secant of the bond-slip law of fib
                                      # Model Code 2010 (good bond, τmax = 2.5 √fck) for slips of about 0.1–0.3 mm


def bond_slip(fe, L):
    """Bars inside cracking concrete get their own nodes, joined to the concrete nodes by bond springs: along the
    bar k = kb · π d · l (kb [MPa/mm] – layer key „przyczepnosc”, l – the bar length per node), across it stiff.
    The bar can slip – the force goes back to the concrete over a transfer length, so the cracks form at a spacing
    instead of in every element beside a crack (with shared nodes the bond is perfect). Layer key „poslizg”: False
    – shared nodes."""
    conc = set()
    for e, p in enumerate(fe.tet_p):
        if p.get("fct"):
            conc.update(int(n) for n in fe.tets[e])
    for sh in fe.shells:
        if sh["p"].get("fct"):
            conc.update(sh["n"])
    if not conc:
        return
    acc = {}                                         # node → [Σ k·l (per unit kb), Σ direction, bars]
    for bi, b in enumerate(fe.beams):
        pr = L.get(fe.layer_of_beam[bi]) or {}
        if pr.get("poslizg", True) is False:
            continue
        kb = float(pr.get("przyczepnosc") or BOND_K) * 1e6          # [kPa/m]
        d = math.sqrt(4.0 * b["p"]["A"] / math.pi)
        t = (fe.X[b["n"][1]] - fe.X[b["n"][0]]) / b["L"]
        for n in b["n"]:
            if n not in conc:
                continue
            a = acc.setdefault(n, [0.0, np.zeros(3), []])
            a[0] += kb * math.pi * d * b["L"] / 2.0
            a[1] += t if a[1] @ t >= 0 else -t
            a[2].append(bi)
    if not acc:
        return
    X = list(fe.X)
    new = {}
    for n in sorted(acc):
        new[n] = len(X)
        X.append(fe.X[n].copy())
    fe.X = np.asarray(X, float)
    for bi, b in enumerate(fe.beams):
        if any(n in new and bi in acc[n][2] for n in b["n"]):
            b["n"] = tuple(new[n] if n in new and bi in acc[n][2] else n for n in b["n"])
    fe.bond_node = {}
    for n, (k, t, _) in acc.items():
        t = t / max(np.linalg.norm(t), 1e-12)
        tt = np.outer(t, t)
        fe.links.append(dict(n=(n, new[n]), K=k * tt + 10.0 * k * (np.eye(3) - tt)))
        fe.bond_node[new[n]] = n


def crack_points(fe, results):
    """(x, y, z, size) of the cracked elements of the results – where the next mesh is refined (the size halved)."""
    out = {}
    X = fe.X
    for r in results:
        ct = getattr(r, "crack_tet", None)
        if ct is not None:
            for e in np.nonzero(ct[1].any(axis=1))[0]:
                P = X[np.asarray(fe.tets[e])[:4]]
                h = np.mean([np.linalg.norm(P[i] - P[j]) for i in range(4) for j in range(i + 1, 4)])
                out[("t", int(e))] = (*P.mean(axis=0), 0.5 * h)
        cs = getattr(r, "crack_shell", None)
        if cs is not None:
            for e in np.nonzero(cs[1].any(axis=1))[0]:
                P = X[list(fe.shells[e]["n"])]
                h = np.mean([np.linalg.norm(P[i] - P[(i + 1) % len(P)]) for i in range(len(P))])
                out[("s", int(e))] = (*P.mean(axis=0), 0.5 * h)
    return [list(map(float, v)) for v in out.values()]


# ---------------------------------------------------------------------------------------------- linear buckling
# (K + α·K_G(σ)) φ = 0: K_G – the geometric stiffness of the forces of a linear solution (bars: the axial force,
# shells: the membrane forces, solids: the stresses); α_cr – the factor of that load at which the structure buckles
# (EN 1993-1-1 5.2.1: αcr), φ – the buckling mode. Solved as the largest μ = 1/α of −K_G φ = μ K φ (K positive
# definite – Lanczos with the factorised K).
BUCKLING_MODES = (0, 1, 3, 5, 10)


def beam_kg_local(L, N, A=0.0, Iy=0.0, Iz=0.0, full=True):
    """12×12 geometric stiffness of a bar with the axial force N (+ tension) in its local axes (cubic deflection –
    the consistent matrix); full=False – a pin-ended bar (N only): the straight-chord matrix of the translations."""
    k = np.zeros((12, 12))
    if not full:
        for d in (1, 2):
            k[np.ix_([d, 6 + d], [d, 6 + d])] = N / L * np.array([[1.0, -1.0], [-1.0, 1.0]])
        return k
    c = N / (30.0 * L)
    m = np.array([[36, 3 * L, -36, 3 * L], [3 * L, 4 * L * L, -3 * L, -L * L],
                  [-36, -3 * L, 36, -3 * L], [3 * L, -L * L, -3 * L, 4 * L * L]], float) * c
    k[np.ix_([1, 5, 7, 11], [1, 5, 7, 11])] = m                    # v, θz
    sg = np.array([1.0, -1.0, 1.0, -1.0])
    k[np.ix_([2, 4, 8, 10], [2, 4, 8, 10])] = m * np.outer(sg, sg)  # w, θy
    if A > 0:
        ip = (Iy + Iz) / A                                           # the twist (Wagner term of a centric bar)
        k[np.ix_([3, 9], [3, 9])] = N * ip / L * np.array([[1.0, -1.0], [-1.0, 1.0]])
    return k


def geometric_stiffness(fe, r):
    """The sparse geometric stiffness (6nn × 6nn) of the forces of the result r."""
    import scipy.sparse as sp
    nn = len(fe.X)
    rows, cols, vals = [], [], []

    def put(dofs, K):
        dofs = np.asarray(dofs)
        rows.append(np.repeat(dofs, len(dofs)))
        cols.append(np.tile(dofs, len(dofs)))
        vals.append(np.asarray(K).reshape(-1))
    for bi, b in enumerate(fe.beams):
        p = b["p"]
        f = r.beam_end[bi]
        N = -f[0] - r.beam_q[bi][0] * b["L"] / 2.0               # the mean axial force (+ tension)
        if abs(N) < 1e-12:
            continue
        full = p.get("work", "pręt") == "pręt"
        kg = beam_kg_local(b["L"], N, p.get("A", 0.0), p.get("Iy", 0.0), p.get("Iz", 0.0), full)
        _, T = fe.beam_k(b)
        i, j = b["n"]
        put([6 * i + k for k in range(6)] + [6 * j + k for k in range(6)], T.T @ kg @ T)
    I3 = np.eye(3)
    for g in fe._shell_cache():
        idx, conn = g["idx"], g["conn"]
        R, c, x, y = g["data"]
        nm = r.shell[idx, :3]                                     # nx, ny, nxy [kN/m] in the element axes
        S = np.zeros((len(idx), 2, 2))
        S[:, 0, 0], S[:, 1, 1] = nm[:, 0], nm[:, 1]
        S[:, 0, 1] = S[:, 1, 0] = nm[:, 2]
        k = conn.shape[1]
        G = np.zeros((len(idx), k, k))
        X2 = np.stack((x, y), axis=2)
        if k == 3:
            dN = np.array([[-1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]])
            J = np.einsum("ak,nkc->nac", dN, X2)
            d = np.linalg.solve(J, np.broadcast_to(dN, (len(idx), 2, 3)))
            A_ = 0.5 * np.abs(np.linalg.det(J))
            G = np.einsum("nai,nab,nbj->nij", d, S, d) * A_[:, None, None]
        else:
            gp = 1.0 / math.sqrt(3.0)
            for xi in (-gp, gp):
                for eta in (-gp, gp):
                    _, dN = q4_shape(xi, eta)
                    J = np.einsum("ak,nkc->nac", dN, X2)
                    d = np.linalg.solve(J, np.broadcast_to(dN, (len(idx), 2, 4)))
                    G += np.einsum("nai,nab,nbj->nij", d, S, d) * np.abs(np.linalg.det(J))[:, None, None]
        Kg = np.einsum("nij,ab->niajb", G, I3).reshape(len(idx), 3 * k, 3 * k)    # the same for u, v, w
        dofs = (6 * conn[:, :, None] + np.arange(3)[None, None, :]).reshape(len(idx), 3 * k)
        m = 3 * k
        rows.append(np.repeat(dofs, m, axis=1).reshape(-1))
        cols.append(np.tile(dofs, (1, m)).reshape(-1))
        vals.append(Kg.reshape(-1))
    if len(fe.tets) and getattr(r, "solid", None) is not None:
        ne = len(fe.tets)
        Xe = fe.X[fe.tets]
        sig = r.solid                                             # ne×10×6 at the nodes
        Kg = np.zeros((ne, 10, 10))
        for L in TET4_GP:
            Nn = np.zeros(10)
            for i in range(4):
                Nn[i] = L[i] * (2 * L[i] - 1)
            for m_, (i, j) in enumerate(TET10_EDGES):
                Nn[4 + m_] = 4 * L[i] * L[j]
            s6 = np.einsum("k,ekc->ec", Nn, sig)                  # the stress at the Gauss point
            S = np.zeros((ne, 3, 3))
            S[:, 0, 0], S[:, 1, 1], S[:, 2, 2] = s6[:, 0], s6[:, 1], s6[:, 2]
            S[:, 0, 1] = S[:, 1, 0] = s6[:, 3]
            S[:, 1, 2] = S[:, 2, 1] = s6[:, 4]
            S[:, 0, 2] = S[:, 2, 0] = s6[:, 5]
            dL = tet10_dN(L)
            dNr = dL[:, 1:] - dL[:, [0]]
            J = np.einsum("na,enb->eab", dNr, Xe)
            d = np.linalg.solve(J, np.broadcast_to(dNr.T, (ne, 3, 10)))     # ne×3×10
            Kg += np.einsum("eai,eab,ebj->eij", d, S, d) * (np.linalg.det(J) / 24.0)[:, None, None]
        Kg30 = np.einsum("eij,ab->eiajb", Kg, I3).reshape(ne, 30, 30)
        dofs = (6 * fe.tets[:, :, None] + np.arange(3)[None, None, :]).reshape(ne, 30)
        rows.append(np.repeat(dofs, 30, axis=1).reshape(-1))
        cols.append(np.tile(dofs, (1, 30)).reshape(-1))
        vals.append(Kg30.reshape(-1))
    N_ = 6 * nn
    if not rows:
        return sp.csc_matrix((N_, N_))
    return sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                         shape=(N_, N_)).tocsc()


def buckling(fe, loads, nmodes=3, progress=None):
    """The buckling modes of every load: loads – [Results] (cases and combinations of a linear solution). Returns
    [Results] of the modes: U – the mode (the largest translation 1 mm), r.buckling = dict(alpha, load, mode);
    a load with no compression – no modes (r.buckling of a None alpha)."""
    import scipy.sparse as sp
    import scipy.sparse.linalg as sla
    nn = len(fe.X)
    K = fe.K if getattr(fe, "K", None) is not None else fe.assemble()
    diag = K.diagonal()
    fixed = np.zeros(6 * nn, bool)
    for n, f in fe.fix.items():
        fixed[6 * n:6 * n + 6] |= np.array(f, bool)
    scale = max(np.abs(diag).max(), 1.0)
    fixed |= np.abs(diag) <= 1e-12 * scale
    rot = np.zeros(6 * nn, bool)
    for k in (3, 4, 5):
        rot[k::6] = True
    rd = np.abs(diag[rot & ~fixed])
    eps = 1e-9 * (rd.max() if len(rd) else 0.0)
    if eps > 0:
        K = K + sp.diags(np.where(rot & ~fixed, eps, 0.0)).tocsr()
    free = np.nonzero(~fixed)[0]
    Kff = K[free][:, free].tocsc()
    lu = factorise(Kff)
    n = len(free)
    Minv = sla.LinearOperator((n, n), matvec=lambda v: lu.solve(np.asarray(v, float).reshape(-1)), dtype=float)
    out = []
    nb, ns = len(fe.beams), len(fe.shells)
    for r in loads:
        if progress:
            progress(f"analiza wyboczeniowa: {r.name}")
        Kg = geometric_stiffness(fe, r)[free][:, free]
        A = -Kg
        k = int(min(max(nmodes, 1), max(n - 2, 1)))
        try:
            mu, phi = sla.eigsh(A, k=k, M=Kff, Minv=Minv, which="LA", ncv=min(n - 1, max(2 * k + 1, 24)),
                                tol=1e-8, maxiter=max(2000, 20 * n))
        except sla.ArpackNoConvergence as e:
            mu, phi = e.eigenvalues, e.eigenvectors
        except Exception:
            mu, phi = np.zeros(0), np.zeros((n, 0))
        order = np.argsort(-mu)
        got = 0
        for m_ in order:
            if mu[m_] <= 1e-12:
                continue
            got += 1
            U = np.zeros(6 * nn)
            U[free] = phi[:, m_]
            U6 = U.reshape(nn, 6)
            big = np.abs(U6[:, :3]).max()
            if big > 0:
                U6 *= 1e-3 / big                                 # the largest translation 1 mm
                i = np.unravel_index(np.argmax(np.abs(U6[:, :3])), (nn, 3))
                if U6[i] < 0:
                    U6 *= -1.0
            out_r = Results(f"αcr,{got} – {r.name}", U6.copy(), np.zeros((nn, 6)))
            out_r.F = np.zeros((nn, 6))
            out_r.fe_beam = {}
            out_r.beam_end = np.zeros((nb, 12))
            out_r.beam_q = np.zeros((nb, 3))
            out_r.shell = np.zeros((ns, 8))
            out_r.solid = None if not len(fe.tets) else np.zeros((len(fe.tets), 10, 6))
            out_r.buckling = dict(alpha=float(1.0 / mu[m_]), load=r.name, mode=got)
            fe._fill_dropped(out_r)
            out.append(out_r)
        if not got:
            fe.buckling_none = getattr(fe, "buckling_none", []) + [r.name]
    return out


def solve_model(spec, md=None, progress=None):
    """Mesh (unless md is given), build and solve the model: (md, fe, results). A model with cracking concrete is
    solved again on a mesh refined at the cracks of the previous pass (spec mesh "crack_refine" passes; the size at
    the cracked elements halved each time) – the cracks localise in small elements."""
    mo = spec.setdefault("mesh", {})
    passes = int(mo.get("crack_refine", CRACK_REFINE) or 0)
    for k in range(passes + 1):
        if md is None:
            md = build_mesh(spec, progress)
        fe = build_fe(spec, md)
        if progress:
            progress(f"model: {len(md.X)} węzłów" + (f" (zagęszczenie przy rysach {k}/{passes})" if k else ""))
        res = fe.solve(progress)
        if k == passes or not getattr(fe, "_crk", None):
            return md, fe, res + _buckling_of(spec, fe, res, progress)
        pts = crack_points(fe, [r for r in res if getattr(r, "cracking", False)])
        if not pts:
            return md, fe, res
        spec = dict(spec, mesh=dict(mo, _crack_pts=pts))
        mo = spec["mesh"]
        md = None
    return md, fe, res


# ---------------------------------------------------------------------------------------------- the results cache
# A solved model (mesh, element model, results) is kept on the disk under a key made of the model spec and the code
# of this module: opening a calculation that was solved before and not changed since shows the results at once.
CACHE_VER = "1"


def _code_tag():
    try:
        with open(__file__, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()[:16]
    except Exception:
        return "v" + CACHE_VER


def cache_key(spec):
    """The key of the results of a model: the spec (sorted JSON) and the code that solves it."""
    txt = json.dumps(spec, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256((CACHE_VER + _code_tag() + txt).encode("utf-8")).hexdigest()[:32]


def _plain(obj):
    """A copy of an object without the attributes that cannot be stored (the solver, the cracking state)."""
    o = object.__new__(type(obj))
    for k, v in vars(obj).items():
        if k == "_crk" or k.startswith("_fact"):
            continue
        try:
            pickle.dumps(v, protocol=5)
        except Exception:
            continue
        setattr(o, k, v)
    return o


def cache_save(folder, spec, md, fe, res, limit=2 * 1024 ** 3):
    """Store the solved model; the oldest files go when the folder grows over limit bytes."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, cache_key(spec) + ".pkl")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump(dict(ver=CACHE_VER, md=md, fe=_plain(fe), res=res), f, protocol=5)
    os.replace(tmp, path)
    files = []
    for n in os.listdir(folder):
        q = os.path.join(folder, n)
        try:
            st = os.stat(q)
            files.append((st.st_mtime, st.st_size, q))
        except OSError:
            pass
    tot = sum(s for _, s, _ in files)
    for _, s, q in sorted(files):
        if tot <= limit or q == path:
            continue
        try:
            os.remove(q)
            tot -= s
        except OSError:
            pass
    return path


def cache_load(folder, spec):
    """(md, fe, res) of the spec solved before, or None."""
    path = os.path.join(folder, cache_key(spec) + ".pkl")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            d = pickle.load(f)
        if d.get("ver") != CACHE_VER:
            return None
        os.utime(path)                                  # (recently used – kept longest)
        return d["md"], d["fe"], d["res"]
    except Exception:
        return None


def _buckling_of(spec, fe, res, progress=None):
    """The buckling modes asked for in the spec (spec["buckling"]["modes"]) of every case and combination of a
    linear model; a nonlinear model (cables, strengths, cracking) – none, with a note."""
    nm = int((spec.get("buckling") or {}).get("modes", 0) or 0)
    if nm <= 0 or not res:
        return []
    if getattr(res[0], "nonlinear", False) or getattr(res[0], "cracking", False):
        fe.buckling_none = ["nonlinear"]
        return []
    loads = list(res)
    for cmb in spec.get("combos", []):
        try:
            loads.append(combine(fe, res, cmb["name"], cmb.get("f") or {}))
        except Exception:
            pass
    return buckling(fe, loads, nm, progress)


def build_fe(spec, md):
    """The finite element model of the mesh: element properties from the layers, supports, load cases."""
    L = spec["layers"]
    fe = FeModel(md.X)
    fe.layer_of_beam = []
    fe.layer_of_shell = []
    fe.layer_of_tet = []
    cache = {}

    def props(layer, d=None):
        sec = L[layer].get("sec") or {}
        key = (layer, d if sec.get("typ") == SEC_CYL else None)
        if key in cache:
            return cache[key]
        pr = L[layer]
        m = layer_material(pr)
        r = pr["role"]
        if r == "pręty":
            sp = section_props(dict(sec, d=key[1]) if key[1] else sec)
            work = pr.get("praca", "pręt")
            if work not in BAR_WORK:
                work = "pręt"
            truss = work != "pręt"
            p = dict(E=m["E"], G=m["G"], gamma=m["gamma"], angle=math.radians(float(pr.get("angle", 0.0) or 0.0)),
                     ey=0.0 if truss else float(pr.get("ey", 0.0) or 0.0),
                     ez=0.0 if truss else float(pr.get("ez", 0.0) or 0.0), work=work, **sp)
            ns = pr.get("nosnosc") or {}
            lim = {k: float(ns[k]) for k in LIMIT_KEYS if ns.get(k) not in (None, "") and float(ns[k]) > 0}
            if ns.get("fy") not in (None, "") and float(ns["fy"]) > 0:      # the yield strength [MPa] → N [kN]
                for k in ("Nt", "Nc"):
                    lim.setdefault(k, float(ns["fy"]) * 1000.0 * sp["A"])
            if truss:
                lim.pop("My", None)
                lim.pop("Mz", None)
            if lim:
                p["limits"] = lim
                p["fail"] = ns.get("po") if ns.get("po") in FAIL_MODES else "zerwanie"
        elif r == "płyty":
            p = dict(E=m["E"], nu=m["nu"], t=float(pr.get("t", 0.2) or 0.2), gamma=m["gamma"])
        else:
            p = dict(E=m["E"], nu=m["nu"], gamma=m["gamma"])
        if r in ("płyty", "bryły"):
            fct = layer_fct(pr)
            if fct:
                p["fct"] = fct * 1000.0                 # [kPa]
        cache[key] = p
        return p
    fe.seg_beam = []                                  # md.beams segment → fe bar
    fe.dropped = {}                                   # node inside a straight cable → (end a, end b, t)
    chains = _truss_chains(md, L, lambda lay: props(lay).get("work", "pręt") != "pręt")
    bd = list(getattr(md, "beam_d", None) or []) + [None] * len(md.beams)
    for si, (i, j, layer) in enumerate(md.beams):
        if (i, j, layer) in chains["skip"]:
            fe.seg_beam.append(chains["skip"][(i, j, layer)])
            continue
        fe.seg_beam.append(len(fe.beams))
        fe.add_beam(i, j, props(layer, bd[si]))
        fe.layer_of_beam.append(layer)
    for (a, b, layer), segs in chains["merged"].items():
        k = len(fe.beams)
        fe.add_beam(a, b, props(layer, bd[segs[0]]))
        fe.layer_of_beam.append(layer)
        for sg in segs:
            fe.seg_beam[sg] = k
    for n, v in chains["dropped"].items():
        fe.dropped[n] = v
    for nd, layer in md.shells:
        fe.add_shell(nd, props(layer))
        fe.layer_of_shell.append(layer)
    if md.tets:
        by = {}
        for nd, layer in md.tets:
            by.setdefault(layer, []).append(nd)
        fe.layer_of_tet = []
        for layer, conn in by.items():
            fe.add_tets(conn, props(layer))
            fe.layer_of_tet += [layer] * len(conn)
    bond_slip(fe, L)
    fe.info["mesh_size"] = float((spec.get("mesh") or {}).get("size") or 0.0)
    # supports
    for layer, pr in L.items():
        if pr.get("role") != "podpory" or layer not in md.layer_nodes:
            continue
        ln = md.layer_nodes[layer]
        fix = [bool(v) for v in (pr.get("fix") or [1, 1, 1, 0, 0, 0])]
        k = np.array([float(v or 0.0) for v in (pr.get("k") or [0.0] * 6)])
        springs = np.any(k > 0)
        for n in ln["points"]:
            fe.support(n, fix, k if springs else None)
        trib = {}
        for _, w in ln["lines"]:
            for n, l_ in w.items():
                trib[n] = trib.get(n, 0.0) + l_
        for n, l_ in trib.items():
            fe.support(n, fix, k * l_ if springs else None)
        for n, a in ln["areas"].items():
            fe.support(n, fix, k * a if springs else None)
    if spec.get("auto_soil") and len(fe.tets):
        tn = np.unique(fe.tets.reshape(-1))
        P = md.X[tn]
        lo, hi = P.min(axis=0), P.max(axis=0)
        tol = max(float(spec["mesh"].get("tol", 0.001)), 1e-6 * float(np.ptp(P, axis=0).max()))
        for n, p in zip(tn, P):
            f = [False] * 6
            if p[2] - lo[2] < tol:
                f[0] = f[1] = f[2] = True
            if p[0] - lo[0] < tol or hi[0] - p[0] < tol:
                f[0] = True
            if p[1] - lo[1] < tol or hi[1] - p[1] < tol:
                f[1] = True
            if any(f):
                fe.support(int(n), f)
    if not fe.fix and not fe.spring:
        raise FemError("model nie ma podpór – nadaj warstwie rolę „podpory” albo włącz podparcie brzegów brył")
    # load cases
    beam_pairs = {}
    for si, (i, j, _) in enumerate(md.beams):
        beam_pairs[(i, j)] = beam_pairs[(j, i)] = fe.seg_beam[si]
    for c in spec["cases"]:
        lc = LoadCase(c["name"], float(c.get("gravity", 0.0) or 0.0))
        for layer, pr in L.items():
            if pr.get("role") != "obciążenia" or layer not in md.layer_nodes:
                continue
            v = (pr.get("loads") or {}).get(c["name"])
            if not v or not any(float(x or 0.0) for x in v):
                continue
            v = np.array([float(x or 0.0) for x in (list(v) + [0.0] * 6)[:6]])
            ln = md.layer_nodes[layer]
            for n in ln["points"]:
                lc.add_force(n, v)
            for pairs, w in ln["lines"]:
                bis = [beam_pairs.get(pq) for pq in pairs]
                if all(bi is not None for bi in bis):
                    lc.beam_q += [(bi, v[:3]) for bi in dict.fromkeys(bis)]
                else:
                    for n, l_ in w.items():
                        lc.add_force(n, np.concatenate((v[:3] * l_, [0, 0, 0])))
            for n, a in ln["areas"].items():
                lc.add_force(n, np.concatenate((v[:3] * a, [0, 0, 0])))
        for ll in spec.get("layer_loads", []):
            if ll.get("case") != c["name"]:
                continue
            q = np.array([float(x or 0.0) for x in ll.get("q", [0, 0, 0])][:3])
            if not np.any(q):
                continue
            lc.beam_q += [(bi, q) for bi, lay in enumerate(fe.layer_of_beam) if lay == ll.get("layer")]
            lc.shell_q += [(si, q) for si, lay in enumerate(fe.layer_of_shell) if lay == ll.get("layer")]
        for n, (a, b, t) in fe.dropped.items():     # a force on a node inside a straight cable → its ends
            v = lc.nodal.pop(n, None)
            if v is not None:
                lc.add_force(a, (1 - t) * v)
                lc.add_force(b, t * v)
        fe.cases.append(lc)
    return fe


def _truss_chains(md, L, is_truss):
    """Straight runs of pinned bars / cables of one layer whose inner nodes touch nothing else: one bar each (a chain
    of pinned bars would be a mechanism across its axis). Runs crossing at a node where only such straight runs meet
    (X bracing) pass each other – they are not connected there. Returns skip – {segment: None (filled later)},
    merged – {(first node, last node, layer): [segment indices]}, dropped – {inner node: (a, b, t)}."""
    deg = {}
    for i, j, _ in md.beams:
        deg[i] = deg.get(i, 0) + 1
        deg[j] = deg.get(j, 0) + 1
    busy = set()
    for nd, _ in md.shells:
        busy |= set(nd)
    for nd, _ in md.tets:
        busy |= set(nd)
    for layer, pr in L.items():
        if pr.get("role") == "podpory" and layer in md.layer_nodes:
            ln = md.layer_nodes[layer]
            busy |= set(ln["points"]) | set(ln["areas"]) | {n for _, w in ln["lines"] for n in w}
    by_node = {}
    for si, (i, j, lay) in enumerate(md.beams):
        if is_truss(lay):
            by_node.setdefault(i, []).append(si)
            by_node.setdefault(j, []).append(si)
    X = md.X

    def other(si, n):
        a, b, _ = md.beams[si]
        return b if a == n else a

    def unit(si, n):                                  # the direction of a segment away from the node n
        d = X[other(si, n)] - X[n]
        return d / max(float(np.linalg.norm(d)), 1e-30)
    partner = {}                                      # node → {segment: the segment straight across the node}
    for n, segs in by_node.items():
        if n in busy or deg.get(n, 0) != len(segs) or len(segs) % 2:
            continue
        pairs = {}
        for a in segs:
            if a in pairs:
                continue
            for b in segs:
                if b != a and b not in pairs and md.beams[a][2] == md.beams[b][2] and \
                        float(np.dot(unit(a, n), unit(b, n))) < -1 + 1e-6:
                    pairs[a], pairs[b] = b, a
                    break
        if len(pairs) == len(segs):
            partner[n] = pairs
    used = set()
    out = dict(skip={}, merged={}, dropped={})
    for si, (i, j, lay) in enumerate(md.beams):
        if si in used or not is_truss(lay) or (i not in partner and j not in partner):
            continue
        used.add(si)
        ends = []
        for start in (i, j):
            n, prev, path = start, si, []
            while n in partner and prev in partner[n]:
                nxt = partner[n][prev]
                if nxt in used:
                    break
                used.add(nxt)
                path.append((n, nxt))
                n, prev = other(nxt, n), nxt
            ends.append((n, path))
        (ea, pa), (eb, pb) = ends
        if ea == eb:
            continue
        segs = [x for _, x in reversed(pa)] + [si] + [x for _, x in pb]
        La = float(np.linalg.norm(X[eb] - X[ea]))
        for n in [m for m, _ in pa] + [m for m, _ in pb]:
            if n not in out["dropped"]:
                out["dropped"][n] = (ea, eb, float(np.linalg.norm(X[n] - X[ea])) / max(La, 1e-30))
        out["merged"][(ea, eb, lay)] = segs
        for x in segs:
            out["skip"][md.beams[x]] = None
    return out


def combine(fe, results, name, factors):
    """A combination: the sum of the results of the cases with factors {case name: factor} (linear analysis); a model
    with nonlinear bars solves the summed load instead."""
    if results and getattr(results[0], "nonlinear", False):
        return fe.solve_combination(name, factors)
    out = None
    for r in results:
        f = float(factors.get(r.name, 0.0) or 0.0)
        if not f:
            continue
        if out is None:
            out = Results(name, r.U * f, r.R * f)
            out.F = r.F * f
            out.beam_end = r.beam_end * f
            out.beam_q = r.beam_q * f
            out.shell = r.shell * f
            out.solid = None if r.solid is None else r.solid * f
            continue
        out.U = out.U + r.U * f
        out.R = out.R + r.R * f
        out.F = out.F + r.F * f
        out.beam_end = out.beam_end + r.beam_end * f
        out.beam_q = out.beam_q + r.beam_q * f
        out.shell = out.shell + r.shell * f
        if r.solid is not None:
            out.solid = out.solid + r.solid * f
    if out is None:
        r = results[0]
        out = Results(name, r.U * 0, r.R * 0)
        out.F, out.beam_end, out.beam_q, out.shell = r.F * 0, r.beam_end * 0, r.beam_q * 0, r.shell * 0
        out.solid = None if r.solid is None else r.solid * 0
    return out


def analyse(spec, progress=None):
    """Mesh + model + solution: (MeshData, FeModel, [Results])."""
    md = build_mesh(spec, progress)
    fe = build_fe(spec, md)
    if progress:
        progress(f"model: {len(md.X)} węzłów, {len(fe.beams)} prętów, {len(fe.shells)} elementów płytowych, "
                 f"{len(fe.tets)} elementów bryłowych")
    res = fe.solve(progress)
    return md, fe, res
