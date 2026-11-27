"""Khoảng cách từ con trỏ tới hình, để biết đang chạm hình nào (công cụ Chọn / Xóa)."""
import math

from airgeo.geometry.measure import POLYGONS


def _segment_distance(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    u = 0.0 if length2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    return math.hypot(px - (ax + u * dx), py - (ay + u * dy))


def contains(pos, shape):
    """Điểm nằm trong hình kín (tam giác, chữ nhật, thang, tròn) – để bấm giữa hình cũng cầm được."""
    if shape["kind"] == "circle":
        return math.dist(pos, shape["center"]) <= shape["radius"]
    if shape["kind"] not in POLYGONS:
        return False
    x, y = pos
    pts, inside = shape["pts"], False
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):   # đếm số cạnh tia ngang cắt qua
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def distance_to_shape(pos, shape):
    if shape["kind"] == "circle":
        return abs(math.dist(pos, shape["center"]) - shape["radius"])
    pts = shape["pts"]
    return min(_segment_distance(pos, a, b) for a, b in zip(pts, pts[1:] + pts[:1]))   # cả cạnh đóng hình


def bbox(s):
    """Khung bao (x0, y0, x1, y1)."""
    if s["kind"] == "circle":
        (cx, cy), r = s["center"], s["radius"]
        return cx - r, cy - r, cx + r, cy + r
    xs, ys = [p[0] for p in s["pts"]], [p[1] for p in s["pts"]]
    return min(xs), min(ys), max(xs), max(ys)
