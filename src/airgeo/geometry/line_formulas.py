"""Công thức theo từng đường phụ (geometry/extra_lines.py), như các bài tập SGK: đường cao -> diện tích, Py-ta-go,
hệ thức lượng trong tam giác vuông; trung tuyến -> độ dài; phân giác -> tính chất chia cạnh đối; đường trung bình;
đoạn song song -> Ta-lét; hình vuông / chữ nhật: đường chéo (Py-ta-go, a√2, S = d²/2), đoạn nối trung điểm.
Thế số bằng chính số làm tròn như hiện trên bảng, kết quả tính từ các số đó."""
import math

from airgeo.geometry.construct import complete
from airgeo.geometry.extra_lines import _par_edges, ends, kind, point_names
from airgeo.geometry.units import to_units, trim

L = "ABCD"


def _right(pts, v):
    """Góc tại đỉnh v vuông (lệch < 0.5°)."""
    n, a = len(pts), pts[v]
    p, q = pts[v - 1], pts[(v + 1) % n]
    u, w = (p[0] - a[0], p[1] - a[1]), (q[0] - a[0], q[1] - a[1])
    return abs(u[0] * w[0] + u[1] * w[1]) <= math.hypot(*u) * math.hypot(*w) * math.sin(math.radians(0.5))


def _items(shape, i):
    """[(key, nhãn nút, công thức, tính(n) -> (thế số, giá trị, lũy thừa đơn vị), các đoạn sáng)]."""
    line, pts, n = shape["lines"][i], shape["pts"], len(shape["pts"])
    X, Y = point_names(shape)[i]
    x, y = ends(shape, line)
    k, d = kind(shape, line), math.dist

    def edge(a, b):                   # tên cạnh đúng như trên hình (CA chứ không AC)
        return L[a] + L[b] if b == (a + 1) % n else L[b] + L[a]

    def t(v):
        return trim(v)

    if k == "diagonal":                   # VY: đỉnh -> đỉnh đối diện, P là đỉnh kề giữa (tam giác vuông VPY)
        v = line["v"]
        V, P = pts[v], pts[(v + 1) % n]
        VP, PY, VY = edge(v, (v + 1) % n), edge((v + 1) % n, (v + 2) % n), L[v] + Y
        vp, py = d(V, P), d(P, y)
        out = [("d_py", f"Pytago {L[v]}{L[(v + 1) % n]}{Y}", f"{VY} = √({VP}² + {PY}²)",
                lambda f: (f"√({t(f(vp))}² + {t(f(py))}²)", math.hypot(f(vp), f(py)), 1), [(V, P), (P, y), (V, y)])]
        if math.isclose(vp, py, rel_tol=1e-3):                   # hình vuông
            out += [("d_sq", f"{VY} = {VP}√2", f"{VY} = {VP} · √2",
                     lambda f: (f"{t(f(vp))} · √2", f(vp) * math.sqrt(2), 1), [(V, y), (V, P)]),
                    ("d_area", "Diện tích", f"S = {VY}² / 2",            # thế d = a√2 (không làm tròn) -> S = a²
                     lambda f: (f"({t(f(vp))}√2)² / 2", f(vp) ** 2, 2), [(V, y)])]
        return out
    if "v" in line:
        v, e = line["v"], line["e"]
        P, Q = pts[e], pts[(e + 1) % n]
        V, Pn, Qn, Vn = pts[v], L[e], L[(e + 1) % n], L[v]
        VP, VQ, PQ, VY = edge(v, e), edge(v, (e + 1) % n), edge(e, (e + 1) % n), Vn + Y
        vp, vq, pq, vy, py, yq = d(V, P), d(V, Q), d(P, Q), d(V, y), d(P, y), d(y, Q)
        right = n == 3 and _right(pts, v)
        out = []
        if k == "height":
            if n == 3:
                out.append(("h_area", "Diện tích", f"S = ½ · {PQ} · {VY}",
                            lambda f: (f"½ · {t(f(pq))} · {t(f(vy))}", f(pq) * f(vy) / 2, 2), [(P, Q), (V, y)]))
            out += [("h_py1", f"Pytago {Vn}{Pn}{Y}", f"{VY} = √({VP}² − {Pn}{Y}²)",
                     lambda f: (f"√({t(f(vp))}² − {t(f(py))}²)", math.sqrt(max(f(vp) ** 2 - f(py) ** 2, 0)), 1),
                     [(V, P), (P, y), (V, y)]),
                    ("h_py2", f"Pytago {Vn}{Qn}{Y}", f"{VY} = √({VQ}² − {Y}{Qn}²)",
                     lambda f: (f"√({t(f(vq))}² − {t(f(yq))}²)", math.sqrt(max(f(vq) ** 2 - f(yq) ** 2, 0)), 1),
                     [(V, Q), (y, Q), (V, y)])]
            if right:
                out += [("h_sq", f"{VY}² = {Pn}{Y}·{Y}{Qn}", f"{VY} = √({Pn}{Y} · {Y}{Qn})",
                         lambda f: (f"√({t(f(py))} · {t(f(yq))})", math.sqrt(f(py) * f(yq)), 1),
                         [(P, y), (y, Q), (V, y)]),
                        ("h_leg", f"{VP}² = {Pn}{Y}·{PQ}", f"{VP} = √({Pn}{Y} · {PQ})",
                         lambda f: (f"√({t(f(py))} · {t(f(pq))})", math.sqrt(f(py) * f(pq)), 1),
                         [(V, P), (P, y), (P, Q)]),
                        ("h_prod", f"{VY}·{PQ} = {VP}·{VQ}", f"{VY} = {VP} · {VQ} / {PQ}",
                         lambda f: (f"{t(f(vp))} · {t(f(vq))} / {t(f(pq))}", f(vp) * f(vq) / f(pq), 1),
                         [(V, y), (V, P), (V, Q)])]
        elif k == "median":
            out.append(("m_len", f"Độ dài {VY}", f"{VY} = √((2{VP}² + 2{VQ}² − {PQ}²) / 4)",
                        lambda f: (f"√((2 · {t(f(vp))}² + 2 · {t(f(vq))}² − {t(f(pq))}²) / 4)",
                                   math.sqrt(max(2 * f(vp) ** 2 + 2 * f(vq) ** 2 - f(pq) ** 2, 0) / 4), 1),
                        [(V, y), (V, P), (V, Q), (P, Q)]))
            if right:
                out.append(("m_half", f"{VY} = ½{PQ}", f"{VY} = {PQ} / 2",
                            lambda f: (f"{t(f(pq))} / 2", f(pq) / 2, 1), [(V, y), (P, Q)]))
        elif k == "bisector":
            out += [("b_ratio", "Tỉ lệ", f"{Pn}{Y} / {Y}{Qn} = {VP} / {VQ}",
                     lambda f: (f"{t(f(vp))} / {t(f(vq))}", f(vp) / f(vq), 0), [(P, y), (y, Q), (V, P), (V, Q)]),
                    ("b_p", f"Tính {Pn}{Y}", f"{Pn}{Y} = {PQ} · {VP} / ({VP} + {VQ})",
                     lambda f: (f"{t(f(pq))} · {t(f(vp))} / ({t(f(vp))} + {t(f(vq))})",
                                f(pq) * f(vp) / (f(vp) + f(vq)), 1), [(P, y), (V, P), (V, Q)]),
                    ("b_q", f"Tính {Y}{Qn}", f"{Y}{Qn} = {PQ} · {VQ} / ({VP} + {VQ})",
                     lambda f: (f"{t(f(pq))} · {t(f(vq))} / ({t(f(vp))} + {t(f(vq))})",
                                f(pq) * f(vq) / (f(vp) + f(vq)), 1), [(y, Q), (V, P), (V, Q)])]
        return out
    e1, e2 = line["p"][0], line["q"][0]
    ks = _par_edges(shape, e1, e2)
    XY = X + Y
    if k == "midline" and n == 3:
        a, b = pts[ks[0]], pts[(ks[0] + 1) % n]
        return [("mid", f"Độ dài {XY}", f"{XY} = ½ · {edge(ks[0], (ks[0] + 1) % n)}",
                 lambda f: (f"½ · {t(f(d(a, b)))}", f(d(a, b)) / 2, 1), [(x, y), (a, b)])]
    if k == "midline" and shape["kind"] == "rect" and ks:      # nối trung điểm 2 cạnh đối: bằng cạnh kia
        a, b = pts[ks[0]], pts[(ks[0] + 1) % n]
        return [("mid", f"Độ dài {XY}", f"{XY} = {edge(ks[0], (ks[0] + 1) % n)}",
                 lambda f: (t(f(d(a, b))), f(d(a, b)), 1), [(x, y), (a, b)])]
    if k == "midline" and shape["kind"] == "rect":               # 2 cạnh kề: đường trung bình tam giác -> ½ đường chéo
        o = ({e1, (e1 + 1) % n} & {e2, (e2 + 1) % n}).pop()      # đỉnh chung
        p_, q_ = ({e1, (e1 + 1) % n} - {o}).pop(), ({e2, (e2 + 1) % n} - {o}).pop()
        A, O, C = pts[p_], pts[o], pts[q_]
        AC, AO, OC = L[min(p_, q_)] + L[max(p_, q_)], edge(*sorted((p_, o))), edge(*sorted((o, q_)))
        return [("mid", f"Độ dài {XY}", f"{XY} = ½ · {AC} = ½ · √({AO}² + {OC}²)",
                 lambda f: (f"½ · √({t(f(d(A, O)))}² + {t(f(d(O, C)))}²)", math.hypot(f(d(A, O)), f(d(O, C))) / 2, 1),
                 [(x, y), (A, C)])]
    if k == "midline":
        (a, b), (c, g) = [(pts[j], pts[(j + 1) % n]) for j in ks]
        return [("mid", f"Độ dài {XY}", f"{XY} = ({edge(ks[0], (ks[0] + 1) % n)} + {edge(ks[1], (ks[1] + 1) % n)}) / 2",
                 lambda f: (f"({t(f(d(a, b)))} + {t(f(d(c, g)))}) / 2", (f(d(a, b)) + f(d(c, g))) / 2, 1),
                 [(x, y), (a, b), (c, g)])]
    if k == "parallel" and n == 3:
        o = ({e1, (e1 + 1) % 3} & {e2, (e2 + 1) % 3}).pop()        # đỉnh chung của 2 cạnh
        b, c = (({e1, (e1 + 1) % 3} - {o}).pop(), ({e2, (e2 + 1) % 3} - {o}).pop())
        A, B, C, An = pts[o], pts[b], pts[c], L[o]
        AB, AC, BC = An + L[b], An + L[c], edge(b, c)
        return [("thales", "Ta-lét", f"{An}{X} / {AB} = {An}{Y} / {AC}",
                 lambda f: (f"{t(f(d(A, x)))} / {t(f(d(A, B)))} = {t(f(d(A, y)))} / {t(f(d(A, C)))}",
                            f(d(A, x)) / f(d(A, B)), 0), [(A, x), (A, B), (A, y), (A, C)]),
                ("thales_len", f"Tính {XY}", f"{XY} = {BC} · {An}{X} / {AB}",
                 lambda f: (f"{t(f(d(B, C)))} · {t(f(d(A, x)))} / {t(f(d(A, B)))}",
                            f(d(B, C)) * f(d(A, x)) / f(d(A, B)), 1), [(x, y), (B, C), (A, B)])]
    return []


def options(shape, i):
    """[(key, nhãn nút)] – các công thức của đường phụ thứ i (đoạn thường, đoạn vuông góc: chưa có)."""
    return [(key, label) for key, label, *_ in _items(shape, i)]


def line_formula(shape, i, key, scale, unit):
    """(công thức, thế số, kết quả, các đoạn sáng [(điểm, điểm)]); chưa có tỉ lệ / chưa nhập đủ số đo: (công thức,
    None, None, đoạn sáng).
    None nếu đường không có công thức đó."""
    for k, _, expr, calc, lit in _items(shape, i):
        if k != key:
            continue
        if scale is None or not complete(shape):
            return expr, None, None, lit
        sub, val, power = calc(lambda px: float(trim(to_units(px, unit, scale))))
        return expr, sub, trim(round(val, 9)) + ("" if power == 0 else f" {unit}" + ("²" if power == 2 else "")), lit
    return None
