"""Đường tròn ngoại tiếp / nội tiếp tam giác (dựng từng bước ở ui/render.py: draw_circle_steps).

Ngoại tiếp: tâm O là giao 3 đường trung trực, R = OA = OB = OC (= abc / 4S).
Nội tiếp: tâm I là giao 3 đường phân giác, r = khoảng cách từ I tới mỗi cạnh (= S / p).
"""
import math


def circumcircle(pts):
    """((x, y) tâm O, R). Tam giác suy biến (3 đỉnh thẳng hàng): None."""
    (ax, ay), (bx, by), (cx, cy) = pts
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9:
        return None
    a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    o = ((a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d, (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d)
    return o, math.dist(o, pts[0])


def incircle(pts):
    """((x, y) tâm I, r): I = (a·A + b·B + c·C) / (a + b + c) với a, b, c là cạnh đối diện A, B, C; r = 2S / chu vi."""
    A, B, C = pts
    a, b, c = math.dist(B, C), math.dist(C, A), math.dist(A, B)
    p = a + b + c
    if p == 0:
        return None
    i = ((a * A[0] + b * B[0] + c * C[0]) / p, (a * A[1] + b * B[1] + c * C[1]) / p)
    area = abs((B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0])) / 2
    return i, 2 * area / p


def touch_point(i, p, q):
    """Tiếp điểm trên cạnh pq: chân đường vuông góc từ tâm nội tiếp I."""
    l2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1.0
    t = ((i[0] - p[0]) * (q[0] - p[0]) + (i[1] - p[1]) * (q[1] - p[1])) / l2
    return p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])


def construction(pts, which, step, avoid=()):
    """Các đoạn dựng đường tròn ngoại ("circum") / nội tiếp ("incircle") tới bước step (1..4):
    (tâm, bán kính, đường dựng [(đầu, tâm)], bán kính vẽ [(tâm, điểm)]) – None nếu tam giác suy biến.
    Đường dựng (trung trực từ trung điểm cạnh / phân giác từ đỉnh) dừng ở tâm, không kéo dài qua – không chồng lên bán
    kính. Bán kính chỉ có ở bước 4: ngoại tiếp 1 bán kính tới đỉnh đầu tiên không thuộc avoid (đỉnh có đường phụ),
    nội tiếp 3 bán kính tới 3 tiếp điểm."""
    found = circumcircle(pts) if which == "circum" else incircle(pts)
    if found is None:
        return None
    c, r = found
    if which == "circum":
        starts = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(pts, pts[1:] + pts[:1])]
    else:
        starts = list(pts)
    builds = [(s, c) for s in starts[:min(step, 3)]]
    if step < 4:
        return c, r, builds, []
    if which == "circum":
        v = next((i for i in range(3) if i not in avoid), 0)
        return c, r, builds, [(c, pts[v])]
    return c, r, builds, [(c, touch_point(c, p, q)) for p, q in zip(pts, pts[1:] + pts[:1])]
