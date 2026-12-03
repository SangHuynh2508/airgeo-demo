"""Công thức tính (công thức -> thế số -> kết quả) cho Chu vi / Diện tích của hình cơ bản.
Số lấy từ measure() / current_lengths(); ở đây chỉ đổi đơn vị và định dạng."""
import math

from airgeo.geometry.construct import complete, current_lengths
from airgeo.geometry.measure import polygon_metrics
from airgeo.geometry.units import to_units, trim


def triangle_height(pts):
    """Đường cao từ C xuống đường thẳng AB: (C, chân đường cao, h px). Chân có thể nằm ngoài đoạn AB."""
    (ax, ay), (bx, by), c = pts
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return c, c, 0.0
    u = ((c[0] - ax) * dx + (c[1] - ay) * dy) / l2
    foot = (ax + u * dx, ay + u * dy)
    return c, foot, math.dist(c, foot)


# tên cạnh theo tên đỉnh (chữ nhật ABCD: AB = dài, BC = rộng), khớp số ghi trên cạnh
_FORMULAS = {"triangle": {"perimeter": "P = AB + BC + CA", "area": "S = ½ · AB · h",
                          "circum": "R = AB · BC · CA / 4S", "incircle": "r = S / p"},
             "rect": {"perimeter": "P = 2 · (AB + BC)", "area": "S = AB · BC"},
             "circle": {"perimeter": "C = 2πr", "area": "S = πr²"},
             "trap": {"perimeter": "P = AB + BC + CD + DA", "area": "S = ½ · (AB + CD) · h"}}


def formula(shape, key, scale, unit):
    """(công thức, thế số, kết quả) – render ghép thành 1 dòng "P = AB + BC + CA = 3 + 4 + 5 = 12 cm".
    None nếu hình / phép tính không có công thức. Chưa có tỉ lệ hoặc chưa nhập đủ số đo: (công thức, None, None) –
    không hiện số px, không tính từ số suy ra nét vẽ tay."""
    kind = shape["kind"]
    if key not in _FORMULAS.get(kind, {}):
        return None
    if scale is None or not complete(shape):
        return _FORMULAS[kind][key], None, None

    def n(px):                       # độ dài px -> số đã làm tròn đúng như hiện trên bảng
        return float(trim(to_units(px, unit, scale)))

    # kết quả tính từ chính các số đang hiện ở dòng thế số: học sinh bấm máy tính lại ra đúng số đó
    cur, per = current_lengths(shape), key == "perimeter"
    if kind == "triangle" and key in ("circum", "incircle"):
        # S lấy đúng như dòng Diện tích (½ · AB · h với số đã làm tròn), p = nửa chu vi
        a, b, c, h = n(cur["AB"]), n(cur["BC"]), n(cur["CA"]), n(triangle_height(shape["pts"])[2])
        s = float(trim(round(a * h / 2, 9)))
        if key == "circum":
            sub, val = f"{trim(a)} · {trim(b)} · {trim(c)} / (4 · {trim(s)})", a * b * c / (4 * s)
        else:
            p = (a + b + c) / 2
            sub, val = f"{trim(s)} / {trim(p)}", s / p
        return _FORMULAS[kind][key], sub, f"{trim(round(val, 9))} {unit}"
    if kind == "triangle":
        a, b, c, h = n(cur["AB"]), n(cur["BC"]), n(cur["CA"]), n(triangle_height(shape["pts"])[2])
        sub, val = (f"{trim(a)} + {trim(b)} + {trim(c)}", a + b + c) if per else (f"½ · {trim(a)} · {trim(h)}",
                                                                                  a * h / 2)
    elif kind == "trap":
        if per:
            sides = [n(s) for s in polygon_metrics(shape["pts"])["sides"]]
            sub, val = " + ".join(trim(s) for s in sides), sum(sides)
        else:
            a, c, h = n(cur["AB"]), n(cur["CD"]), n(cur["h"])
            sub, val = f"½ · ({trim(a)} + {trim(c)}) · {trim(h)}", (a + c) * h / 2
    elif kind == "rect":
        a, b = n(cur["dai"]), n(cur["rong"])
        sub, val = (f"2 · ({trim(a)} + {trim(b)})", 2 * (a + b)) if per else (f"{trim(a)} · {trim(b)}", a * b)
    else:
        r = n(cur["r"])
        sub, val = (f"2π · {trim(r)}", 2 * math.pi * r) if per else (f"π · {trim(r)}²", math.pi * r * r)
    # round(…, 9): bỏ sai số nhị phân (½ · 3.38 · 4.5 = 7.6049999… -> 7.61); phép cộng giữ đủ chữ số lẻ số hạng
    dec = max(len(x.partition(".")[2]) for x in sub.replace("(", " ").replace(")", " ").split() if x[0].isdigit())
    return _FORMULAS[kind][key], sub, f"{trim(round(val, 9), dec if per else 0)} {unit}" + ("" if per else "²")
