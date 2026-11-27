"""Đo đạc hình: độ dài cạnh (px), góc trong (độ), chu vi (px), diện tích (px^2)."""
import math

POLYGONS = ("triangle", "rect", "trap")      # hình nhiều cạnh (đỉnh A B C D theo thứ tự)


def polygon_metrics(pts):
    """pts: các đỉnh theo thứ tự. Diện tích theo công thức shoelace."""
    n = len(pts)
    sides = [math.dist(pts[i], pts[(i + 1) % n]) for i in range(n)]
    angles = []
    for i in range(n):
        (px, py), (cx, cy), (nx, ny) = pts[i - 1], pts[i], pts[(i + 1) % n]
        ax, ay, bx, by = px - cx, py - cy, nx - cx, ny - cy
        denom = math.hypot(ax, ay) * math.hypot(bx, by)
        cos = (ax * bx + ay * by) / denom if denom else 1.0
        angles.append(math.degrees(math.acos(max(-1.0, min(1.0, cos)))))
    area = abs(sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))) / 2
    return {"sides": sides, "angles": angles, "perimeter": sum(sides), "area": area}


def centroid(pts):
    """Trọng tâm các đỉnh (trung bình cộng)."""
    n = len(pts)
    return sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n


def measure(shape):
    kind = shape["kind"]
    if kind == "circle":
        r = shape["radius"]
        return {"radius": r, "perimeter": 2 * math.pi * r, "area": math.pi * r * r}
    if kind in POLYGONS:
        return polygon_metrics(shape["pts"])
    return {}
