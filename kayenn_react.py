"""The reactions of the single supports of a calculation (no Qt).

The core gives the reactions of the nodes; here they are given to the supports of the model: a point support – its node, a support of an edge or
a line – the nodes along it, of a face – the nodes of the face. Global axes, the forces of the support ON the structure (Rz > 0 – pushes up);
the moments of a line or a face – about its middle.

A node that belongs to several supports (the corner of two walls): in every direction the reaction goes to the supports that block it there –
to a point support if there is one, else in the proportion of the lengths / areas; springs – in the proportion of their stiffness. At the common edge
of two faces held rigidly each of them goes on with the values beside the edge and only the rest is divided evenly (else both had one mean value
there – teeth along the edge). The sum over the supports is always the reaction of the node."""
import numpy as np
from scipy.sparse import csr_matrix


class Reactions:
    """sup – [dict(layer, ref (None – the automatic supports of the ground), kind "point" | "line" | "area", at – its middle, e – its entries,
    pairs – the pieces of a line as places in e)]; an entry – a node of a support: node, w – its length / area (0 – a point), P – its place."""

    def __init__(self, fe, md):
        self.fe = fe
        E, self.sup, at = [], [], {}
        for la, n, fx, sp in fe.sups:
            ln = md.layer_nodes.get(la) or {}
            s = at.get(la)
            if s is None:
                kind = "area" if ln.get("areas") else "line" if ln.get("lines") else "point"
                s = at[la] = dict(layer=la, ref=None if la is None else str(la).partition(":")[2], kind="area" if la is None else kind, nodes={}, w={}, seg=[])
                self.sup.append(s)
                if kind == "area":
                    s["w"] = {int(k): float(v) for k, v in ln["areas"].items()}
                elif kind == "line":
                    for pq, w in ln["lines"]:
                        s["seg"] += [(int(a), int(b)) for a, b in pq]
                        for k, v in w.items():
                            s["w"][int(k)] = s["w"].get(int(k), 0.0) + float(v)
            q = s["nodes"].setdefault(int(n), [np.zeros(6, bool), np.zeros(6)])
            q[0] |= np.array(fx, bool)
            if sp is not None:
                q[1] += np.asarray(sp, float)
        for s in self.sup:
            nd = list(s["nodes"])
            s["e"] = np.arange(len(E), len(E) + len(nd))
            E += [(n, s["w"].get(n, 0.0), *s["nodes"][n]) for n in nd]
            k = {n: i for i, n in enumerate(nd)}
            s["pairs"] = np.array([(k[a], k[b]) for a, b in s.pop("seg") if a in k and b in k], int).reshape(-1, 2)
            P, w = fe.X[nd], np.array([s["w"].get(n, 0.0) for n in nd])
            s["at"] = (P * w[:, None]).sum(axis=0) / w.sum() if w.sum() > 0 else P.mean(axis=0)
            del s["nodes"], s["w"]
        self.node = np.array([q[0] for q in E], int)
        self.w = np.array([q[1] for q in E], float)
        self.fix = np.array([q[2] for q in E], bool).reshape(-1, 6)
        self.k = np.array([q[3] for q in E], float).reshape(-1, 6)
        self.P = np.asarray(fe.X, float)[self.node].reshape(-1, 3)
        self.of_sup = np.concatenate([np.full(len(s["e"]), i) for i, s in enumerate(self.sup)]) if self.sup else np.zeros(0, int)
        self.nodes, self.of_node = np.unique(self.node, return_inverse=True)       # (every node once, whatever supports it belongs to)
        self.of_node = self.of_node.reshape(-1)
        self._share, self._edge, self._near = {}, {}, None

    def near(self):
        """The entries of faces beside each other: pairs (of one support, in one element of the mesh)."""
        if self._near is None:
            at, out = np.full(len(self.fe.X), -1), []
            els = [np.asarray(self.fe.tets, int).reshape(-1, 10)] if len(self.fe.tets) else []
            for k in {len(x["n"]) for x in self.fe.shells}:
                els.append(np.array([x["n"] for x in self.fe.shells if len(x["n"]) == k], int))
            for s in self.sup:
                if s["kind"] != "area":
                    continue
                at[:] = -1
                at[self.node[s["e"]]] = s["e"]
                for N in els:
                    a = at[N]
                    a = a[(a >= 0).sum(axis=1) > 1]
                    i, j = np.nonzero(~np.eye(N.shape[1], dtype=bool))
                    p = np.column_stack([a[:, i].reshape(-1), a[:, j].reshape(-1)])
                    out.append(p[(p >= 0).all(axis=1)])
            self._near = np.unique(np.concatenate(out), axis=0) if out else np.zeros((0, 2), int)
        return self._near

    def edges(self, on=None):
        """For every direction the matrix giving the entries of the common edges of faces from the reactions divided by `shares` (None – no such edges)."""
        key = None if on is None else frozenset(on)
        if key not in self._edge:
            S, m = self.shares(on), len(self.node)
            area = np.array([s["kind"] == "area" for s in self.sup], bool)[self.of_sup] & (self.w > 0)
            big = np.zeros(len(self.sup))
            np.maximum.at(big, self.of_sup, self.w)
            area &= self.w > 1e-6 * big[self.of_sup]
            out = []
            for d in range(6):
                have = (S[:, d] > 0) & self.fix[:, d]
                many = np.bincount(self.node, have, len(self.fe.X))[self.node] > 1
                ok = np.bincount(self.node, have & ~area, len(self.fe.X))[self.node] == 0
                mine, free = have & many & ok, have & ~many & area
                if not mine.any():
                    out.append(None)
                    continue
                a, b = self.near().T
                a, b = (x[mine[a] & free[b]] for x in (a, b))
                n = np.bincount(a, minlength=m)
                mine &= np.bincount(self.node, mine & (n == 0), len(self.fe.X))[self.node] == 0      # (every face has something beside the edge)
                if not mine.any():
                    out.append(None)
                    continue
                k = mine[a]
                a, b = a[k], b[k]
                H = csr_matrix((1.0 / (n[a] * self.w[b]), (a, b)), shape=(m, m))                     # the mean value beside the edge
                i = np.nonzero(mine)[0]
                W = np.bincount(self.node[i], self.w[i], len(self.fe.X))
                N = csr_matrix((np.ones(len(i)), (self.node[i], i)), shape=(len(self.fe.X), m))
                P = csr_matrix((self.w[i] / W[self.node[i]], (i, self.node[i])), shape=(m, len(self.fe.X)))
                D = csr_matrix((self.w[i], (i, i)), shape=(m, m)) @ H
                rest = csr_matrix((np.ones(m - len(i)), (np.nonzero(~mine)[0],) * 2), shape=(m, m))
                out.append(rest + D - P @ (N @ D) + P @ N)
            self._edge[key] = out
        return self._edge[key]

    def shares(self, on=None):
        """The part of the reaction of its node every entry takes (entries × 6); on – the layers of the supports there (a stage), None – all."""
        key = None if on is None else frozenset(on)
        if key not in self._share:
            there = np.array([on is None or s["layer"] is None or s["layer"] in key for s in self.sup], bool)[self.of_sup]
            pt = np.array([s["kind"] == "point" for s in self.sup], bool)[self.of_sup]
            auto = np.array([s["layer"] is None for s in self.sup], bool)[self.of_sup]
            nn, out = len(self.fe.X), np.zeros((len(self.node), 6))
            for d in range(6):
                f = self.fix[:, d] & there
                # what is held rigidly: a point, then lines and faces, then the ground by itself; else the springs
                rank = np.where(f, np.where(pt, 4, np.where(auto, 2, 3)), np.where((self.k[:, d] > 0) & there, 1, 0))
                top = np.zeros(nn, int)
                np.maximum.at(top, self.node, rank)
                w = np.where((rank > 0) & (rank == top[self.node]), np.where(rank == 1, self.k[:, d], np.where(rank == 3, self.w + 1e-9, 1.0)), 0.0)
                s = np.bincount(self.node, w, nn)
                out[:, d] = w / np.where(s > 0, s, 1.0)[self.node]
            self._share[key] = out
        return self._share[key]

    def entries(self, r):
        """The reactions of the entries of the result r (entries × 6) [kN, kNm]."""
        R = np.array(r.R, float)
        for n, q in self.fe.own.items():                 # (bars with a slip: their own nodes held with the place)
            if n in self.fe.fix:
                for k, _ in q:
                    if not (self.node == k).any():
                        R[n] += R[k]
        st = getattr(r, "stage", None)
        st = None if st is None else st["sup"]
        F = R[self.node] * self.shares(st)
        for d, A in enumerate(self.edges(st)):
            if A is not None:
                F[:, d] = A @ F[:, d]
        return F

    def totals(self, F):
        """The resultants of the supports (supports × 6) of the entries F; the moments – about the middle of each."""
        C = np.array([s["at"] for s in self.sup]).reshape(-1, 3)
        G = F.copy()
        G[:, 3:] += np.cross(self.P - C[self.of_sup], F[:, :3])
        out = np.zeros((len(self.sup), 6))
        np.add.at(out, self.of_sup, G)
        return out

    def per_unit(self, F):
        """The entries per metre / square metre (a point – as it is; nan – a corner of a second-order face, without an area of its own)."""
        pt = np.array([s["kind"] == "point" for s in self.sup], bool)[self.of_sup]
        big = np.zeros(len(self.sup))
        np.maximum.at(big, self.of_sup, self.w)
        ok = pt | (self.w > 1e-6 * big[self.of_sup])
        return np.where(ok[:, None], F / np.where(pt | ~ok, 1.0, self.w)[:, None], np.nan)

    def values(self, r):
        """The resultants, the entries per unit, the nodes, in one array ((supports + entries + nodes) × 6) – linear in the load, so also for envelopes."""
        F = self.entries(r)
        N = np.zeros((len(self.nodes), 6))
        np.add.at(N, self.of_node, F)
        return np.vstack([self.totals(F), self.per_unit(F), N])
