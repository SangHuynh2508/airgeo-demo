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
