"""Nhận dạng nét vẽ thành hình và chuẩn hóa thành hình chính xác.

!!! BẢN TẠM THỜI CHO DEMO !!!
Dùng heuristic hình học của OpenCV (approxPolyDP + circularity). Giai đoạn sau sẽ thay
bằng thuật toán tìm góc dựa trên tốc độ + độ cong của Sezgin, Stahovich & Davis (PUI 2001).
Vì vậy recognize() đã nhận điểm kèm timestamp (x, y, t) dù hiện tại chưa dùng t.

Kết quả là dict:
  {"kind": "circle" | "triangle" | "rect" | "trap" | "free", "pts": [(x, y), ...]}   (nét hở: "free")
  trap (hình thang): 4 đỉnh, cạnh 0 và cạnh 2 là 2 đáy; shapes.tidy xếp lại A B C D.
  circle có thêm "center", "radius".
"""
import math

import cv2
import numpy as np

from airgeo.geometry.shapes import _square

MIN_CIRCULARITY = 0.1   # nét kín có độ tròn thấp hơn coi như không bao diện tích
MIN_LENGTH = 60        # nét ngắn hơn (px) coi như chấm/nhiễu do chụm chập chờn, giữ nguyên
CLOSED_GAP = 0.20       # khoảng hở 2 đầu mút / độ dài nét, nhỏ hơn -> nét kín
APPROX_EPS = 0.04       # epsilon của approxPolyDP, tính theo chu vi
CIRCLE_STRONG = 0.85    # circularity >= ngưỡng này -> hình tròn (trừ khi là tam giác)
CIRCLE_WEAK = 0.75      # circularity >= ngưỡng này và >= 5 đỉnh -> hình tròn
PARALLEL_DEG = 12.0     # 2 cạnh đối lệch hướng <= bấy nhiêu độ coi như song song
TRAP_LEG_DEG = 22.0     # hình thang: cặp đáy song song, 2 cạnh bên lệch nhau > bấy nhiêu độ (giữa 2 ngưỡng: chữ nhật
                        # vẽ run tay, lệch 15° vẫn là chữ nhật)


def _line_diff(p, q, r, s):
    """Góc lệch (độ, 0..90) giữa đường thẳng pq và rs."""
    a = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]) - math.atan2(s[1] - r[1], s[0] - r[0])) % 180
    return min(a, 180 - a)


def recognize(points, want=None):
    """points: danh sách (x, y, t). Trả về dict hình đã chuẩn hóa.
    want: loại tứ giác học sinh chọn trước khi vẽ ("square" | "rect" | "trap"): nét kín nào cũng ép về loại đó,
    bỏ qua ngưỡng tự nhận (thang vuông góc nhọn 75° tự nhận ra chữ nhật, đáy trên ngắn tự nhận ra tam giác)."""
    xy = np.array([(p[0], p[1]) for p in points], dtype=np.float32)
    info = {}  # các đại lượng dùng để quyết định, hiển thị lên HUD để chỉnh ngưỡng
    free = {"kind": "free", "pts": [tuple(p) for p in xy], "info": info}
    if len(xy) < 5:
        return free

    length = float(np.sum(np.linalg.norm(np.diff(xy, axis=0), axis=1)))
    if length < MIN_LENGTH:
        return free
    gap = float(np.linalg.norm(xy[-1] - xy[0]))
    info["ho"] = round(gap / length, 2)  # tỉ lệ hở 2 đầu mút

    if gap / length > CLOSED_GAP:
        return free  # nét hở (thẳng hay cong) không phải hình: bảng chỉ giữ tam giác, chữ nhật, tròn

    # Nét kín: đếm đỉnh bằng approxPolyDP + độ tròn 4*pi*A/P^2
    cnt = xy.reshape(-1, 1, 2)
    perim = cv2.arcLength(cnt, True)
    area = abs(cv2.contourArea(cnt))
    circularity = 4 * math.pi * area / (perim * perim) if perim > 0 else 0
    approx = cv2.approxPolyDP(cnt, APPROX_EPS * perim, True).reshape(-1, 2)
    v = len(approx)
    info.update(tron=round(circularity, 2), dinh=v)

    # Nét quay lại đúng đường cũ: "kín" nhưng gần như không bao diện tích -> không phải hình
    # (chữ nhật dài 20:1 vẫn có tròn ~0.14)
    if circularity < MIN_CIRCULARITY:
        return free

    if want in ("square", "rect"):
        box = [tuple(map(float, p)) for p in cv2.boxPoints(cv2.minAreaRect(cnt))]
        return {"kind": "rect", "pts": _square(box, 1.0) if want == "square" else box, "info": info}
    if want == "trap":
        # đếm lại đỉnh với epsilon nhỏ dần tới khi ra 4 (góc đáy trên ngắn bị approxPolyDP cắt mất)
        quad = next((q for e in (APPROX_EPS, 0.03, 0.02, 0.05, 0.015, 0.06)
                     if len(q := cv2.approxPolyDP(cnt, e * perim, True).reshape(-1, 2)) == 4), None)
        if quad is None:
            return free
        a = [(float(x), float(y)) for x, y in quad]
        d0, d1 = _line_diff(a[0], a[1], a[3], a[2]), _line_diff(a[1], a[2], a[0], a[3])
        return {"kind": "trap", "pts": a if d0 <= d1 else a[1:] + a[:1], "info": info}   # cặp song song nhất là 2 đáy
    if v == 3:
        return {"kind": "triangle", "pts": [tuple(p) for p in approx], "info": info}
    if circularity >= CIRCLE_STRONG or (v >= 5 and circularity >= CIRCLE_WEAK):
        return {**_fit_circle(cnt, xy), "info": info}
    if v == 4:
        a = [(float(x), float(y)) for x, y in approx]
        d0, d1 = _line_diff(a[0], a[1], a[3], a[2]), _line_diff(a[1], a[2], a[0], a[3])
        if min(d0, d1) <= PARALLEL_DEG and max(d0, d1) > TRAP_LEG_DEG:     # đúng 1 cặp cạnh đối song song
            return {"kind": "trap", "pts": a if d0 <= d1 else a[1:] + a[:1], "info": info}
        box = cv2.boxPoints(cv2.minAreaRect(cnt))
        return {"kind": "rect", "pts": [tuple(p) for p in box], "info": info}
    return free


def _fit_circle(cnt, xy):
    # Tâm = trọng tâm vùng kín (moments) thay vì trung bình các điểm, vì điểm dày ở chỗ
    # vẽ chậm sẽ kéo lệch trung bình. Bán kính = khoảng cách trung bình từ tâm tới nét.
    m = cv2.moments(cnt)
    if m["m00"] != 0:
        center = np.array([m["m10"] / m["m00"], m["m01"] / m["m00"]], dtype=np.float32)
    else:
        center = xy.mean(axis=0)
    radius = float(np.mean(np.linalg.norm(xy - center, axis=1)))
    return {"kind": "circle", "pts": [], "center": (float(center[0]), float(center[1])), "radius": radius}
