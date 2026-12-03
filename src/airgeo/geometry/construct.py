"""Dựng lại hình từ số đo người dùng nhập (đơn vị px; quy đổi đơn vị làm ở interaction/edit_panel.py).

Mọi hình giữ trọng tâm và hướng cạnh đầu tiên của hình cũ, để không bị nhảy chỗ khi sửa số.
Tam giác dựng từ 3 cạnh bằng định lý cos; đỉnh C giữ cùng phía với cạnh AB như trước.
"""
import math

from airgeo.geometry.hit import bbox
from airgeo.geometry.measure import centroid, polygon_metrics
from airgeo.geometry.shapes import is_right

FIELDS = {"triangle": ["AB", "BC", "CA"], "rect": ["dai", "rong"], "circle": ["r"], "trap": ["AB", "CD", "h"]}
FIELD_LABELS = {"dai": "dài", "rong": "rộng"}     # chữ có dấu hiện cho học sinh (mã trường không dấu)


def field_names(kind):
    return FIELDS.get(kind, [])


def known(shape):
    """Các ô số đo người dùng đã tự nhập (shape["given"]). Chỉ những số này mới hiện; số suy từ nét vẽ tay thì không
    (tránh bị hỏi số ở đâu ra). Hình không có khóa "given" (hình cũ, test): coi như đã nhập đủ."""
    return set(shape["given"]) if "given" in shape else set(field_names(shape["kind"]))


def complete(shape):
    """Đã nhập đủ mọi ô: hình xác định hẳn, mới tính góc, chu vi, diện tích, đường phụ..."""
    return set(field_names(shape["kind"])) <= known(shape)


def current_lengths(shape):
    """Độ dài hiện tại (px) của từng ô. Cạnh thứ i nối đỉnh i với đỉnh i+1."""
    if shape["kind"] == "circle":
        return {"r": float(shape["radius"])}
    pts = shape["pts"]
    if shape["kind"] == "trap":
        return {"AB": math.dist(pts[0], pts[1]), "CD": math.dist(pts[2], pts[3]), "h": trap_height(pts)[2]}
    return {f: math.dist(pts[i], pts[(i + 1) % len(pts)]) for i, f in enumerate(field_names(shape["kind"]))}


def _unit(a, b):
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d else (1.0, 0.0)


EDGE_FIELDS = {"triangle": ["AB", "BC", "CA"], "rect": ["dai", "rong", "dai", "rong"],
               "trap": ["AB", None, "CD", None]}          # cạnh bên hình thang chỉ hiện số, không nhập


def trap_height(pts):
    """Đường cao hình thang ABCD: (đỉnh trên, chân trên đường AB, h px). Từ D; D thẳng trên A (thang vuông tại A,
    đường cao trùng cạnh AD) thì từ C."""
    a, b, c, d = pts
    u = _unit(a, b)
    for top in (d, c):
        t = (top[0] - a[0]) * u[0] + (top[1] - a[1]) * u[1]
        foot = (a[0] + u[0] * t, a[1] + u[1] * t)
        if math.dist(foot, a) >= 1 or top is c:
            return top, foot, math.dist(top, foot)


def edges(shape):
    """[(ô số đo hoặc None, đầu, cuối)] cho từng cạnh (cạnh i nối đỉnh i với i+1). Chữ nhật: cạnh 0, 2 là "dài",
    1, 3 là "rộng" – số ghi trên cả 4 cạnh, bấm cạnh nào cũng sửa đúng ô đó."""
    pts = shape["pts"]
    return [(f, pts[i], pts[(i + 1) % len(pts)]) for i, f in enumerate(EDGE_FIELDS.get(shape["kind"], []))]


def fit(shape, box, bounds=None):
    """Co giãn hình quanh tâm khung bao cho vừa khít box (x0, y0, x1, y1), giữ tỉ lệ, rồi dời vào giữa box
    (học sinh nhìn rõ: hình luôn to và ở giữa). bounds: khung cần vừa thay cho khung bao hình (vd. cả đường tròn
    ngoại tiếp). Trả về (hình mới, hệ số k)."""
    x0, y0, x1, y1 = bounds or bbox(shape)
    lo, hi = (x0, y0), (x1, y1)
    w, h = hi[0] - lo[0], hi[1] - lo[1]
    k = min((box[2] - box[0]) / w, (box[3] - box[1]) / h)
    c, bc = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2), ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

    def move(p):
        return (bc[0] + (p[0] - c[0]) * k, bc[1] + (p[1] - c[1]) * k)

    new = dict(shape, pts=[move(p) for p in shape["pts"]])
    if shape["kind"] == "circle":
        new["center"], new["radius"] = move(shape["center"]), shape["radius"] * k
    return new, k


def _check_triangle(lengths, fmt):
    names = FIELDS["triangle"]
    for f in names:
        o1, o2 = [g for g in names if g != f]
        if lengths[f] >= lengths[o1] + lengths[o2]:     # bất đẳng thức tam giác chặt
            raise ValueError(f"{f} phải nhỏ hơn {o1} + {o2} = {fmt(lengths[o1] + lengths[o2])}")


def build(shape, lengths, fmt=lambda px: f"{px:.0f}px"):
    """lengths: {tên ô: độ dài px}; fmt: định dạng số trong thông báo lỗi. Hình dựng xong được fit() vào vùng vẽ."""
    kind = shape["kind"]
    if kind == "circle":
        new = {"kind": "circle", "pts": [], "center": shape["center"], "radius": lengths["r"]}
    else:
        old = shape["pts"]
        u = _unit(old[0], old[1])                 # hướng cạnh đầu tiên
        n = (-u[1], u[0])                         # pháp tuyến
        if kind == "triangle":
            _check_triangle(lengths, fmt)
            c, a, b = lengths["AB"], lengths["BC"], lengths["CA"]
            x = (b * b + c * c - a * a) / (2 * c)
            y = math.sqrt(max(b * b - x * x, 0.0))
            (ax, ay), (bx, by), (cx, cy) = old
            side = 1 if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) >= 0 else -1
            local = [(0.0, 0.0), (u[0] * c, u[1] * c),
                     (u[0] * x + n[0] * y * side, u[1] * x + n[1] * y * side)]
        elif kind == "trap":
            ab, cd, h = lengths["AB"], lengths["CD"], lengths["h"]
            if abs(ab - cd) <= 1e-6 * max(ab, cd):
                raise ValueError("Hai đáy bằng nhau là hình bình hành, không phải hình thang")
            a, b, c, d = old
            up = n if n[0] * (d[0] - a[0]) + n[1] * (d[1] - a[1]) >= 0 else (-n[0], -n[1])   # phía đáy trên
            angles = polygon_metrics(old)["angles"]
            if is_right(angles[0]):              # thang vuông giữ vuông
                left = 0.0
            elif is_right(angles[1]):
                left = ab - cd
            else:                                # giữ tỉ lệ lệch tâm đáy trên so với đáy dưới (cân giữ cân)
                off = ((d[0] + c[0] - a[0] - b[0]) * u[0] + (d[1] + c[1] - a[1] - b[1]) * u[1]) / 2
                left = ab / 2 + off / math.dist(a, b) * ab - cd / 2
            local = [(0.0, 0.0), (u[0] * ab, u[1] * ab),
                     (u[0] * (left + cd) + up[0] * h, u[1] * (left + cd) + up[1] * h),
                     (u[0] * left + up[0] * h, u[1] * left + up[1] * h)]
        elif kind == "rect":
            w, h = lengths["dai"], lengths["rong"]
            v = _unit(old[1], old[2])             # hướng cạnh thứ hai, giữ đúng chiều xoay
            local = [(0.0, 0.0), (u[0] * w, u[1] * w),
                     (u[0] * w + v[0] * h, u[1] * w + v[1] * h), (v[0] * h, v[1] * h)]
        else:
            raise ValueError("Hinh nay khong sua so do duoc")
        (ox, oy), (lx, ly) = centroid(old), centroid(local)
        pts = [(x - lx + ox, y - ly + oy) for x, y in local]
        new = {"kind": kind, "pts": pts}
    new["id"] = shape["id"]
    if shape.get("lines"):                        # đường phụ theo đỉnh / cạnh nên giữ nguyên (đã hít thì tự tính lại)
        new["lines"] = [dict(a) for a in shape["lines"]]
    return new
