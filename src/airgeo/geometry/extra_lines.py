"""Đường phụ học sinh vẽ thêm lên hình: đoạn từ 1 đỉnh tới cạnh đối diện (đường cao, trung tuyến, phân giác...).

Lưu trong hình: shape["lines"] = [{"v": đỉnh, "e": cạnh (nối đỉnh e với e+1), "t": vị trí chân trên cạnh (0..1),
"snap": "height" | "median" | "bisector" | None}]. Đã hít (snap) thì chân tính lại từ hình mỗi lần dùng, nên kéo, xoay,
nhập số đo xong vẫn đúng là đường cao / trung tuyến / phân giác; đường thường giữ t.
Vẽ lệch <= SNAP_DEG so với đường đặc biệt thì hít vào nó; kéo chân đường dọc cạnh tới gần (MAGNET px) cũng hít.
Trung tuyến, phân giác chỉ có ở tam giác; tứ giác chỉ hít đường cao.
"""
import math

from airgeo.geometry.measure import POLYGONS

VERTEX_R = 45       # đầu nét cách đỉnh <= bấy nhiêu px thì coi như bắt đầu từ đỉnh
EDGE_R = 40         # đầu kia cách đường thẳng chứa cạnh <= bấy nhiêu px
SNAP_DEG = 10.0     # lệch hướng <= bấy nhiêu độ so với đường đặc biệt thì hít vào
MAGNET = 15         # kéo chân đường tới cách chân đường đặc biệt <= bấy nhiêu px thì hít vào
NAMES = {"height": "Đường cao", "median": "Trung tuyến", "bisector": "Phân giác", None: "Đoạn thẳng"}
FEET = {"height": "H", "median": "M", "bisector": "K", None: "E"}      # tên chân đường (AH, AM, AK như SGK)
SPARE = "DEFGNPQRSTUVXYZ"   # tên dự phòng khi tên ưu tiên đã dùng (không lấy H M K: dễ hiểu nhầm loại đường)


def foot_names(shape):
    """Tên chân từng đường phụ, không trùng nhau, không trùng tên đỉnh hay tâm O / I: đường đầu tiên mỗi loại lấy
    tên quen (H, M, K, E), đường sau cùng loại lấy tên dự phòng (2 phân giác: K và D)."""
    used, out = set("ABCD"[:len(shape["pts"])]) | {"O", "I"}, []
    for line in shape.get("lines", []):
        name = FEET[line["snap"]]
        if name in used:
            name = next(c for c in SPARE if c not in used)
        used.add(name)
        out.append(name)
    return out


def _ends(shape, e):
    pts = shape["pts"]
    return pts[e], pts[(e + 1) % len(pts)]


def special(shape, v, e):
    """{snap: t} – chân đường cao / trung tuyến / phân giác từ đỉnh v trên cạnh e (t theo đầu cạnh e)."""
    p, q = _ends(shape, e)
    a = shape["pts"][v]
    l2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1.0
    out = {"height": ((a[0] - p[0]) * (q[0] - p[0]) + (a[1] - p[1]) * (q[1] - p[1])) / l2}
    if shape["kind"] == "triangle":
        ap, aq = math.dist(a, p), math.dist(a, q)
        out["median"] = 0.5
        out["bisector"] = ap / (ap + aq)        # chân phân giác chia cạnh đối theo tỉ lệ 2 cạnh kề
    return out


def line_end(shape, line):
    """Chân đường phụ (điểm trên đường thẳng chứa cạnh e; đường cao tam giác tù thì ở phần kéo dài)."""
    t = special(shape, line["v"], line["e"])[line["snap"]] if line["snap"] else line["t"]
    p, q = _ends(shape, line["e"])
    return p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])


def _project(shape, e, pos):
    """(t, khoảng cách) của pos lên đường thẳng chứa cạnh e."""
    p, q = _ends(shape, e)
    l2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1.0
    t = ((pos[0] - p[0]) * (q[0] - p[0]) + (pos[1] - p[1]) * (q[1] - p[1])) / l2
    foot = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
    return t, math.dist(pos, foot)


def _angle(a, b, c):
    """Góc (độ) giữa 2 hướng a->b và a->c."""
    d = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]) - math.atan2(c[1] - a[1], c[0] - a[0])) % 360
    return min(d, 360 - d)


def from_stroke(shape, raw):
    """Nét hở gần thẳng, 1 đầu ở đỉnh, đầu kia trên cạnh không đi qua đỉnh đó -> đường phụ (dict) hoặc None."""
    if shape.get("kind") not in POLYGONS or len(raw) < 2:
        return None
    xy = [(p[0], p[1]) for p in raw]
    p0, p1 = xy[0], xy[-1]
    length = math.dist(p0, p1)
    if length < 40:
        return None
    ux, uy = (p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length
    if max(abs((x - p0[0]) * uy - (y - p0[1]) * ux) for x, y in xy) > max(12, 0.1 * length):
        return None                                   # nét cong: không phải đoạn thẳng
    pts, n, best = shape["pts"], len(shape["pts"]), None
    for s, f in ((p0, p1), (p1, p0)):                 # vẽ từ đỉnh xuống hay từ cạnh lên đều được
        v = min(range(n), key=lambda i: math.dist(pts[i], s))
        if math.dist(pts[v], s) > VERTEX_R:
            continue
        for e in range(n):
            if v in (e, (e + 1) % n):
                continue                              # cạnh đi qua chính đỉnh đó
            t, d = _project(shape, e, f)
            if d <= EDGE_R and -0.35 <= t <= 1.35 and (best is None or d < best[0]):
                best = (d, v, e, t)
    if best is None:
        return None
    _, v, e, t = best
    p, q = _ends(shape, e)
    end = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
    cands = special(shape, v, e)
    snap = min(cands, key=lambda k: _angle(pts[v], end, line_end(shape, {"v": v, "e": e, "snap": k})))
    if _angle(pts[v], end, line_end(shape, {"v": v, "e": e, "snap": snap})) > SNAP_DEG:
        snap = None
    return {"v": v, "e": e, "t": cands[snap] if snap else min(max(t, 0.0), 1.0), "snap": snap}


def drag(shape, line, pos):
    """Kéo chân đường tới pos (chiếu lên cạnh): gần chân đường đặc biệt <= MAGNET px thì hít vào, xa thì đường thường
    (chân trong đoạn cạnh)."""
    t, _ = _project(shape, line["e"], pos)
    p, q = _ends(shape, line["e"])
    size = math.dist(p, q)
    cands = special(shape, line["v"], line["e"])
    snap = min(cands, key=lambda k: abs(cands[k] - t))
    if abs(cands[snap] - t) * size > MAGNET:
        return dict(line, t=min(max(t, 0.0), 1.0), snap=None)
    return dict(line, t=cands[snap], snap=snap)
