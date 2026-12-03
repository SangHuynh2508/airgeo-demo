"""Nắn hình vẽ tay gần đặc biệt cho đúng luôn, và gọi tên hình như sách giáo khoa.

Tên hình phải khớp số đo hiện ra (không gọi "tam giác vuông" khi góc ghi 87°), nên lúc nhận dạng (tidy):
chữ nhật 2 cạnh lệch <= SIDE_TOL -> hình vuông; tam giác gần đều / gần vuông / gần cân -> nắn đúng;
hình thang: 2 đáy song song tuyệt đối, cạnh bên gần vuông đáy -> thang vuông, 2 cạnh bên gần bằng -> thang cân.
shape_name xét với dung sai rất nhỏ trên hình đã nắn hoặc hình dựng lại từ số đo nhập vào.
"""
import math

from airgeo.geometry.measure import centroid, polygon_metrics

SIDE_TOL, DEG_TOL = 0.08, 8.0           # nắn: cạnh lệch <= 8%, góc lệch 90° <= 8° (cùng ngưỡng hít thẳng trục)
NAME_SIDE_TOL, NAME_DEG_TOL = 1e-4, 0.5       # hình đã nắn / dựng từ số nhập là chính xác; số hiện 2 chữ số lẻ


def _close(a, b, tol):
    return abs(a - b) <= tol * max(a, b)


def is_right(angle):
    return abs(angle - 90) <= NAME_DEG_TOL


def _unit(p, q):
    d = math.dist(p, q) or 1.0
    return (q[0] - p[0]) / d, (q[1] - p[1]) / d


def _toward(p, q, v):
    """Pháp tuyến đơn vị của đoạn pq, quay về phía điểm v."""
    ux, uy = _unit(p, q)
    n = (-uy, ux)
    m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    return n if n[0] * (v[0] - m[0]) + n[1] * (v[1] - m[1]) >= 0 else (-n[0], -n[1])


def _square(pts, tol=SIDE_TOL):
    """Chữ nhật 2 cạnh lệch <= tol -> hình vuông cùng tâm, cùng hướng (tol = 1: luôn ép vuông)."""
    w, h = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
    if not _close(w, h, tol):
        return pts
    s, (ux, uy), (vx, vy) = (w + h) / 4, _unit(pts[0], pts[1]), _unit(pts[1], pts[2])
    cx, cy = centroid(pts)
    return [(cx + a * s * ux + b * s * vx, cy + a * s * uy + b * s * vy) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _triangle(pts):
    m = polygon_metrics(pts)
    sides, angles = m["sides"], m["angles"]
    if _close(max(sides), min(sides), SIDE_TOL):                       # đều: giữ cạnh AB, dựng C
        a, b, c = pts
        L = sum(sides) / 3
        mid, u, n = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), _unit(a, b), _toward(a, b, c)
        h = L * math.sqrt(3) / 2
        return [(mid[0] - u[0] * L / 2, mid[1] - u[1] * L / 2), (mid[0] + u[0] * L / 2, mid[1] + u[1] * L / 2),
                (mid[0] + n[0] * h, mid[1] + n[1] * h)]
    # đỉnh j có 2 cạnh kề sides[j - 1], sides[j] gần bằng nhau nhất (ứng viên tam giác cân)
    j = min(range(3), key=lambda k: abs(sides[k - 1] - sides[k]) / max(sides[k - 1], sides[k]))
    iso = _close(sides[j - 1], sides[j], SIDE_TOL)
    i = min(range(3), key=lambda k: abs(angles[k] - 90))
    # vuông, trừ khi là tam giác cân đỉnh hẹp (góc đáy ~85° gần vuông nhưng cân ở đỉnh khác) -> nắn cân
    if abs(angles[i] - 90) <= DEG_TOL and not (iso and j != i):          # đỉnh lên đường tròn đường kính huyền
        p, v, q = pts[i - 1], pts[i], pts[(i + 1) % 3]
        mid, r = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), math.dist(p, q) / 2
        if _close(math.dist(v, p), math.dist(v, q), SIDE_TOL):          # vuông cân: đỉnh trên trung trực
            d = _toward(p, q, v)
        else:
            d = _unit(mid, v)
        out = list(pts)
        out[i] = (mid[0] + d[0] * r, mid[1] + d[1] * r)
        return out
    if not iso:                                                          # cân: chiếu đỉnh j lên trung trực đáy
        return pts
    i = j
    p, v, q = pts[i - 1], pts[i], pts[(i + 1) % 3]
    mid, n = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), _toward(p, q, v)
    h = n[0] * (v[0] - mid[0]) + n[1] * (v[1] - mid[1])
    out = list(pts)
    out[i] = (mid[0] + n[0] * h, mid[1] + n[1] * h)
    return out


def _trap(pts):
    """pts: cạnh 0 và cạnh 2 là 2 đáy (recognize). Trả về A B C D: A trái-dưới, B phải-dưới, C phải-trên, D trái-trên."""
    bottom, top = sorted([(pts[0], pts[1]), (pts[3], pts[2])], key=lambda e: e[0][1] + e[1][1], reverse=True)
    (a, b), (d, c) = sorted(bottom), top
    u1 = _unit(a, b)
    if (c[0] - d[0]) * u1[0] + (c[1] - d[1]) * u1[1] < 0:            # đáy trên cùng chiều đáy dưới (đáy gần dọc:
        d, c = c, d                                                   # xếp theo x thì 2 hướng ngược nhau, triệt tiêu)
    u2 = _unit(d, c)
    u = _unit((0, 0), (u1[0] + u2[0], u1[1] + u2[1]))                # hướng chung của 2 đáy

    def onto(m, p):                                                   # chiếu p lên đường qua m theo hướng u
        t = (p[0] - m[0]) * u[0] + (p[1] - m[1]) * u[1]
        return m[0] + u[0] * t, m[1] + u[1] * t
    mb, mt = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ((d[0] + c[0]) / 2, (d[1] + c[1]) / 2)
    a, b, d, c = onto(mb, a), onto(mb, b), onto(mt, d), onto(mt, c)
    t = (mt[0] - mb[0]) * u[0] + (mt[1] - mb[1]) * u[1]
    n = (mt[0] - mb[0] - u[0] * t, mt[1] - mb[1] - u[1] * t)       # đường cao: từ đáy dưới lên đáy trên

    def off_normal(p, q):                                             # cạnh bên pq lệch phương đường cao (độ)
        h = math.hypot(*n) or 1.0
        cos = abs((q[0] - p[0]) * n[0] + (q[1] - p[1]) * n[1]) / ((math.dist(p, q) or 1.0) * h)
        return math.degrees(math.acos(min(1.0, cos)))
    if off_normal(a, d) <= DEG_TOL:                                   # thang vuông tại A
        d = (a[0] + n[0], a[1] + n[1])
    elif off_normal(b, c) <= DEG_TOL:                                 # thang vuông tại B
        c = (b[0] + n[0], b[1] + n[1])
    elif _close(math.dist(a, d), math.dist(b, c), SIDE_TOL):          # thang cân: đáy trên giữa trên đáy dưới
        s = (d[0] + c[0]) / 2 - mb[0] - n[0], (d[1] + c[1]) / 2 - mb[1] - n[1]
        d, c = (d[0] - s[0], d[1] - s[1]), (c[0] - s[0], c[1] - s[1])
    return [a, b, c, d]


def tidy(shape):
    if shape["kind"] == "trap":
        shape["pts"] = _trap(shape["pts"])
    elif shape["kind"] == "rect":
        shape["pts"] = _square(shape["pts"])
    elif shape["kind"] == "triangle":
        shape["pts"] = _triangle(shape["pts"])
    return shape


def shape_name(shape):
    kind = shape["kind"]
    if kind == "circle":
        return "Hình tròn"
    if kind not in ("rect", "triangle", "trap"):
        return ""
    m = polygon_metrics(shape["pts"])
    sides = m["sides"]
    if kind == "trap":
        if any(is_right(a) for a in m["angles"]):
            return "Hình thang vuông"
        return "Hình thang cân" if _close(sides[1], sides[3], NAME_SIDE_TOL) else "Hình thang"
    if kind == "rect":
        return "Hình vuông" if _close(sides[0], sides[1], NAME_SIDE_TOL) else "Hình chữ nhật"
    if _close(max(sides), min(sides), NAME_SIDE_TOL):
        return "Tam giác đều"
    iso = any(_close(sides[k - 1], sides[k], NAME_SIDE_TOL) for k in range(3))
    if any(is_right(a) for a in m["angles"]):
        return "Tam giác vuông cân" if iso else "Tam giác vuông"
    return "Tam giác cân" if iso else "Tam giác thường"
