"""Vẽ lên khung hình: nét, hình đã chuẩn hóa, số đo, vết so sánh, bàn tay, con trỏ, nút bấm.

Cách trộn lớp canvas lên khung hình webcam (addWeighted) lấy từ paint.py của
AI-Virtual-Painter (MIT, Sagnik Barman): https://github.com/hanessn1/AI-Virtual-Painter
"""
import math

import cv2
import numpy as np

from airgeo.geometry.construct import complete, edges, known, trap_height
from airgeo.geometry.extra_lines import describe, ends, handles, kind, point_names
from airgeo.geometry.formulas import formula, triangle_height
from airgeo.geometry.hit import _segment_distance, bbox, contains, distance_to_shape
from airgeo.geometry.line_formulas import line_formula, options
from airgeo.geometry.measure import POLYGONS, centroid, measure
from airgeo.geometry.rotate import edge_angle
from airgeo.geometry.shapes import is_right, shape_name
from airgeo.geometry.units import round_sum, to_units, trim
from airgeo.gesture.pinch import draw_point
from airgeo.geometry.circles import construction
from airgeo.tools.select import CIRCLES, HANDLE_R, MENU_W, STEPS
from airgeo.tracking.hand_tracker import CONNECTIONS
from airgeo.ui.text import put_text, text_size

FREE_COLOR = (255, 255, 255)
SHAPE_COLOR = (0, 220, 255)
RAW_COLOR = (160, 160, 160)
FILT_COLOR = (0, 255, 0)
HOLD_COLOR = (0, 165, 255)       # cam: đang giữ nét, frame bị bỏ qua
SKELETON_COLOR = (255, 0, 255)
ANGLE_COLOR = (180, 255, 180)
BUTTON_ON = (160, 90, 0)         # nền nút đang bật
BUTTON_EDGE = (200, 200, 200)
BUTTON_HOVER = (0, 255, 255)     # viền nút dưới con trỏ


def ip(p):
    return int(round(p[0])), int(round(p[1]))


def text(img, s, org, scale=0.5, color=(255, 255, 255)):
    # Viền đen để chữ đọc được trên mọi nền. OpenCV không vẽ được tiếng Việt có dấu.
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def fit_size(labels, width, size):
    """Cỡ chữ lớn nhất (<= size, >= 12) để mọi nhãn vừa nút rộng width."""
    while size > 12 and max(text_size([s], size)[0] for s in labels) > width - 8:
        size -= 1
    return size


def draw_button(img, rect, label, on=False, hover=False, scale=0.6, primary=False):
    """Nút chữ nhật dùng chung (dải trạng thái, cột Tính, bàn phím số, nhãn cạnh). Nền tối riêng để chữ đọc được
    trên mọi nền camera (tường trắng), nền xanh khi đang bật, viền vàng dày khi con trỏ ở trên.
    primary: nút chính (OK) – viền trắng dày, không tô nền xanh (nền xanh là ô / nút đang chọn).
    Chữ Pillow (có dấu), cỡ theo scale, tự thu nhỏ cho vừa nút; label là list thì mỗi phần tử 1 dòng."""
    x0, y0, x1, y1 = (int(round(v)) for v in rect)
    roi = img[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)]
    roi[:] = BUTTON_ON if on else (roi * 0.3).astype(np.uint8)
    edge = BUTTON_HOVER if hover else (255, 255, 255) if primary else BUTTON_EDGE
    cv2.rectangle(img, (x0, y0), (x1, y1), edge, 5 if primary else 3 if hover else 1)
    if label:
        lines = label if isinstance(label, list) else [label]
        size = fit_size(lines, x1 - x0, round(scale * 36))
        w, h = text_size(lines, size)
        put_text(img, lines, ((x0 + x1 - w) // 2, (y0 + y1 - h) // 2 + 2), size)


def draw_shape(img, s, color=None, thickness=4):
    kind = s["kind"]
    if color is None:
        color = FREE_COLOR if kind == "free" else SHAPE_COLOR
    if kind == "circle":
        cv2.circle(img, ip(s["center"]), int(round(s["radius"])), color, thickness, cv2.LINE_AA)
        return
    pts = np.array([ip(p) for p in s["pts"]], dtype=np.int32)
    cv2.polylines(img, [pts], kind in POLYGONS, color, thickness, cv2.LINE_AA)


HALO = 6       # quầng đen dày hơn nét chừng này px (mỗi bên 3): nét sáng không bạc màu trên tường trắng


def draw_shape_halo(img, s, color, thickness):
    """Nét vẽ thẳng lên khung hình (viền hình đang chọn / sắp xóa) có quầng tối bên dưới."""
    draw_shape(img, s, (0, 0, 0), thickness + HALO)
    draw_shape(img, s, color, thickness)


VALUE_SIZE = 28                       # cỡ chữ số đo trên hình (cạnh, góc, bán kính): đọc được từ cuối lớp
LABEL_GAP = 10                        # px giữa nét cạnh và mép viên số
LETTER_GAP = 6                        # px giữa đỉnh và mép khung chữ tên đỉnh
OUTLINE = 3                           # viền tối quanh chữ số trên hình (không nền đen: không che hình)
ANGLE_R, RIGHT_MARK = 26, 16          # bán kính cung góc / cạnh ô vuông góc vuông (px)


def _outward(a, b, g):
    """Pháp tuyến đơn vị của cạnh ab, hướng ra xa điểm g (trọng tâm hình)."""
    d = math.dist(a, b) or 1.0
    nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
    return (nx, ny) if nx * ((a[0] + b[0]) / 2 - g[0]) + ny * ((a[1] + b[1]) / 2 - g[1]) >= 0 else (-nx, -ny)


def edge_labels(s, scale, unit, selected=False, editing=None, frame=None):
    """Số ghi thẳng trên từng cạnh: [(ô, chữ, tâm, (nửa rộng, nửa cao))] theo thứ tự cạnh – nhìn là biết số của cạnh
    nào (A —3— B), không ghi "AB =". Ô đã nhập: chỉ số (đơn vị ở viên công cụ góc dưới trái); chưa nhập: "?" trên hình
    đang chọn (chỗ bấm để nhập), hình khác không ghi – không hiện số suy ra từ nét vẽ tay. Cạnh bên hình thang (không
    phải ô nhập) có số khi đã nhập đủ. editing = (ô đang nhập, {ô: chữ đã gõ}): ô đang nhập hiện "7_",
    ô khác hiện số đã gõ (chưa OK). frame = (W, H): viên không ra ngoài khung (chọn và bấm dùng cùng khung).
    Tâm viên: giữa cạnh, đẩy ra ngoài vừa đủ để cả viên cách nét LABEL_GAP; công cụ Chọn bấm theo đúng khung này."""
    if s["kind"] == "circle":
        (cx, cy), r = s["center"], s["radius"]
        items = [("r", r, None)]
    else:
        g = centroid(s["pts"])
        items = [(f, math.dist(a, b), (a, b)) for f, a, b in edges(s)]
        if s["kind"] == "trap" and selected:            # đường cao hình thang là 1 ô nhập: "h = 4" bấm sửa được
            top, foot, hpx = trap_height(s["pts"])
            items.append(("h", hpx, "h"))
    out, given = [], known(s)
    for f, length, ab in items:
        if editing and f in editing[1]:
            t = editing[1][f] + "_" if f == editing[0] else editing[1][f] or "?"
        elif scale is not None and (f in given if f else complete(s)):
            t = trim(to_units(length, unit, scale))
        elif selected and f:
            t = "?"
        else:
            continue
        t = "h = " + t if f == "h" else t
        w, h = text_size([t], VALUE_SIZE)
        hw, hh = w / 2 + 10, h / 2 + 5                  # khung bấm (rộng hơn chữ cho dễ trúng)
        if ab is None:                                  # hình tròn: trên giữa bán kính vẽ ngang
            x, y = cx + r / 2, cy - LABEL_GAP - hh
        elif ab == "h":                                 # cạnh đường cao, lệch theo AB vào phía trong hình
            a, b = s["pts"][:2]
            ux, uy = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)
            m = ((top[0] + foot[0]) / 2, (top[1] + foot[1]) / 2)
            side = 1 if (g[0] - m[0]) * ux + (g[1] - m[1]) * uy >= 0 else -1
            x, y = m[0] + side * ux * (hw + 10), m[1] + side * uy * (hw + 10)
        else:
            (a, b), (nx, ny) = ab, _outward(*ab, g)
            off = LABEL_GAP + hw * abs(nx) + hh * abs(ny)
            x, y = (a[0] + b[0]) / 2 + nx * off, (a[1] + b[1]) / 2 + ny * off
        W, H = frame or (math.inf, math.inf)
        out.append((f, t, (min(max(x, hw + 4), W - hw - 4), min(max(y, hh + 4), H - hh - 4)), (hw, hh)))  # sát mép
    return out


def _value(img, s, center, color=(255, 255, 255)):
    """Số đo s (chữ Pillow có dấu) viền tối, không nền, tâm ở center."""
    w, h = text_size([s], VALUE_SIZE)
    put_text(img, [s], (int(center[0] - w / 2), int(center[1] - h / 2)), VALUE_SIZE, color, outline=OUTLINE)


def angle_chip_center(v, b, hw, hh, W, H, top=0, leader=LETTER_GAP):
    """Tâm viên tên đỉnh / số đo góc (nửa khung hw x hh) ở đỉnh v, b = phân giác trong (đơn vị): trên phân giác
    ngoài, cách đỉnh leader px, giữ trong vùng vẽ (top = mép trên: không chui dưới dải nút). Đỉnh sát mép (bị kẹp ngược
    về đè đỉnh) thì đặt ngay trên / dưới đỉnh phía ngoài hình, không được thì ngang đỉnh phía ngoài, cuối cùng mới
    phía trong."""
    bx, by = b
    reach = min(hw / max(abs(bx), 1e-3), hh / max(abs(by), 1e-3)) + leader
    x = min(max(v[0] - bx * reach, hw + 4), W - hw - 4)
    y = min(max(v[1] - by * reach, top + hh + 4), H - hh - 4)
    if abs(x - v[0]) < hw + 6 and abs(y - v[1]) < hh + 6:
        out = 1 if -by > 0.1 else -1                            # phía ngoài hình theo chiều dọc
        side = (v[0] + (hw + 16) * (1 if bx <= 0 else -1), min(max(v[1], top + hh + 4), H - hh - 4))
        for x, y in ((x, v[1] + out * (hh + leader)), side, (x, v[1] - out * (hh + leader))):
            if hw + 4 <= x <= W - hw - 4 and top + hh + 4 <= y <= H - hh - 4:
                break
    return x, y


def _bisector(v, p, n):
    """Phân giác trong (đơn vị) của góc tại đỉnh v, 2 cạnh tới p, n."""
    d1, d2 = math.dist(v, p) or 1.0, math.dist(v, n) or 1.0
    bx, by = (p[0] - v[0]) / d1 + (n[0] - v[0]) / d2, (p[1] - v[1]) / d1 + (n[1] - v[1]) / d2
    b = math.hypot(bx, by) or 1.0
    return bx / b, by / b


def right_mark(img, v, p, n, color, s=RIGHT_MARK):
    """Ô vuông nhỏ ký hiệu góc vuông tại v, 2 cạnh hướng về p và n."""
    d1, d2 = math.dist(v, p) or 1.0, math.dist(v, n) or 1.0
    u1 = ((p[0] - v[0]) / d1, (p[1] - v[1]) / d1)
    u2 = ((n[0] - v[0]) / d2, (n[1] - v[1]) / d2)
    corner = [(v[0] + s * u1[0], v[1] + s * u1[1]), (v[0] + s * (u1[0] + u2[0]), v[1] + s * (u1[1] + u2[1])),
              (v[0] + s * u2[0], v[1] + s * u2[1])]
    cv2.polylines(img, [np.array([ip(q) for q in corner], np.int32)], False, color, 2, cv2.LINE_AA)


def foot_mark(img, top, foot, a, b, color):
    """Góc vuông ở chân đường cao top-foot trên đường thẳng ab (về phía đầu mút xa chân hơn: chân ngoài đoạn thì
    ô vuông nằm trên phần kéo dài, phía hình)."""
    if math.dist(top, foot) >= 1:
        right_mark(img, foot, max((a, b), key=lambda q: math.dist(q, foot)), top, color)


def draw_angle(img, v, p, n, angle):
    """Ký hiệu góc tại đỉnh v (2 cạnh tới p, n) như SGK: góc vuông = ô vuông nhỏ, góc khác = cung tròn nhỏ."""
    d1, d2 = math.dist(v, p) or 1.0, math.dist(v, n) or 1.0
    u1 = ((p[0] - v[0]) / d1, (p[1] - v[1]) / d1)
    u2 = ((n[0] - v[0]) / d2, (n[1] - v[1]) / d2)
    if is_right(angle):
        right_mark(img, v, p, n, ANGLE_COLOR)
    else:
        a1, a2 = math.degrees(math.atan2(u1[1], u1[0])), math.degrees(math.atan2(u2[1], u2[0]))
        sweep = (a2 - a1) % 360
        start = a1 if sweep <= 180 else a2
        cv2.ellipse(img, ip(v), (ANGLE_R, ANGLE_R), 0, start, start + min(sweep, 360 - sweep), ANGLE_COLOR, 2,
                    cv2.LINE_AA)


def shown_angles(s):
    """Số đo góc hiện cho học sinh: làm tròn mà tổng vẫn đúng 180° / 360° (không 179 / 181)."""
    return round_sum(measure(s)["angles"], 180 * (len(s["pts"]) - 2))


def draw_angles(img, s):
    """Ký hiệu góc ở mọi đỉnh (tam giác, chữ nhật, thang). Số đo ghi trong góc (angle_values)."""
    if s["kind"] not in POLYGONS:
        return
    pts, angles = s["pts"], measure(s)["angles"]
    for i in range(len(pts)):
        draw_angle(img, pts[i], pts[i - 1], pts[(i + 1) % len(pts)], angles[i])


def vertex_labels(img, s, top=0, right=None, color=(255, 255, 255)):
    """Tên đỉnh A B C (D) sát đỉnh phía ngoài (theo phân giác ngoài), chữ 28 viền tối – luôn hiện, cả khi bật Góc.
    Trả về khung các chữ."""
    if s["kind"] not in POLYGONS:
        return []
    pts, rects = s["pts"], []
    for i, v in enumerate(pts):
        name = "ABCD"[i]
        w, h = text_size([name], VALUE_SIZE)
        hw, hh = w / 2 + 10, h / 2 + 5
        c = angle_chip_center(v, _bisector(v, pts[i - 1], pts[(i + 1) % len(pts)]), hw, hh,
                              right or img.shape[1], img.shape[0], top)
        _value(img, name, c, color)
        rects.append((c[0] - hw, c[1] - hh, c[0] + hw, c[1] + hh))
    return rects


def _overlaps(r, rects):
    return any(r[0] < a[2] and a[0] < r[2] and r[1] < a[3] and a[1] < r[3] for a in rects)


def angle_values(img, s, avoid=(), top=0, right=None):
    """Số đo góc như hình vẽ SGK: "37°" nằm trong góc, ngay ngoài cung (cùng màu cung). Góc hẹp không đủ chỗ: số ra
    ngoài hình cạnh đỉnh (né chữ đỉnh / số cạnh trong avoid), đường đứt nét trỏ từ cung ra số. Góc vuông không ghi
    (ô vuông đã nói 90°), nên chữ nhật không có số nào. Trả về [(chữ, khung, ra ngoài?)]."""
    if s["kind"] not in POLYGONS:
        return []
    pts, out, taken = s["pts"], [], list(avoid)
    W, H = right or img.shape[1], img.shape[0]
    for i, (v, a, raw) in enumerate(zip(pts, shown_angles(s), measure(s)["angles"])):
        if is_right(raw):                                    # cùng điều kiện vẽ ô vuông (draw_angle)
            continue
        p, n = pts[i - 1], pts[(i + 1) % len(pts)]
        t = f"{trim(a)}°"
        w, h = text_size([t], VALUE_SIZE)
        hw, hh = w / 2 + 4, h / 2 + 2

        def box(d, ux, uy):                                  # khung chữ, mép gần đỉnh cách đỉnh d theo hướng u
            reach = min(hw / max(abs(ux), 1e-3), hh / max(abs(uy), 1e-3))
            cx, cy = v[0] + ux * (d + reach), v[1] + uy * (d + reach)
            return cx - hw, cy - hh, cx + hw, cy + hh

        def ok(r):
            return hw <= r[0] and r[2] <= W - 4 and top + 4 <= r[1] and r[3] <= H - 4 and not _overlaps(r, taken)
        bx, by = _bisector(v, p, n)
        corners = lambda r: ((r[0], r[1]), (r[2], r[1]), (r[0], r[3]), (r[2], r[3]))   # noqa: E731
        inside = [box(d, bx, by) for d in range(ANGLE_R + 4, int(0.6 * min(math.dist(v, p), math.dist(v, n))), 4)]
        rect = next((r for r in inside if ok(r) and all(contains(q, s) for q in corners(r))), None)
        outside = rect is None
        if outside:                                          # quanh đỉnh phía ngoài, lệch khỏi chữ đỉnh (phân giác ngoài)
            cands = [box(d, math.cos(math.atan2(-by, -bx) + math.radians(rot)),
                         math.sin(math.atan2(-by, -bx) + math.radians(rot)))
                     for d in (ANGLE_R + 14, ANGLE_R + 44) for rot in (55, -55, 90, -90, 125, -125)]
            rect = next((r for r in cands if ok(r) and not any(contains(q, s) for q in corners(r))
                         and distance_to_shape(((r[0] + r[2]) / 2, (r[1] + r[3]) / 2), s) >= hh), cands[0])
            arc = (v[0] + bx * ANGLE_R, v[1] + by * ANGLE_R)
            tip = (min(max(arc[0], rect[0]), rect[2]), min(max(arc[1], rect[1]), rect[3]))
            dashed_line(img, arc, tip, ANGLE_COLOR, 6)
        put_text(img, [t], (int(rect[0] + 4), int(rect[1] + 2)), VALUE_SIZE, ANGLE_COLOR, outline=OUTLINE)
        taken.append(rect)
        out.append((t, rect, outside))
    return out


def draw_labels(img, s, scale, unit, selected=False, editing=None, angles=False, top=0, right=None, lit=((), None)):
    """Số trên cạnh, chữ đỉnh (+ số đo góc trong góc nếu angles) của 1 hình. lit = (cạnh đang dùng trong công thức,
    màu): số trên các cạnh đó cùng màu cạnh. Trả về khung mọi chữ (tay cầm xoay, công thức tránh)."""
    rects = []
    frame = (img.shape[1], img.shape[0])
    for i, (_, t, c, (hw, hh)) in enumerate(edge_labels(s, scale, unit, selected, editing, frame)):
        color = PRESS_COLOR if editing and t.endswith("_") else lit[1] if i in lit[0] else (255, 255, 255)
        _value(img, t, c, color)
        rects.append((c[0] - hw, c[1] - hh, c[0] + hw, c[1] + hh))
    rects += vertex_labels(img, s, top, right)
    if angles and (complete(s) or s["kind"] == "rect"):      # góc chữ nhật luôn 90°, hình khác phải nhập đủ
        rects += [r for _, r, _ in angle_values(img, s, rects, top, right)]
    return rects


def draw_canvas(frame, shapes, cur):
    """Vẽ các nét lên lớp canvas đen rồi trộn lên khung hình. Số đo chỉ vẽ khi được yêu cầu
    (cột "Tinh:" của công cụ Chọn, xem draw_tool_overlay).
    Dưới mỗi nét, video được tô đen dày hơn HALO px: phép cộng không làm nét bạc màu trên tường sáng."""
    canvas, frame = np.zeros_like(frame), frame.copy()
    for s in shapes:
        draw_shape(frame, s, (0, 0, 0), 4 + HALO)
        draw_shape(canvas, s, None, 4)
    if cur and len(cur) >= 2:
        line = [np.array([ip(p) for p in cur], dtype=np.int32)]
        cv2.polylines(frame, line, False, (0, 0, 0), 3 + HALO, cv2.LINE_AA)
        cv2.polylines(canvas, line, False, FREE_COLOR, 3, cv2.LINE_AA)
    return cv2.addWeighted(frame, 0.6, canvas, 1, 0)


def draw_trails(img, raw_trail, filt_trail):
    """Chế độ so sánh (phím M): vết điểm thô (xám) và điểm đã lọc (xanh)."""
    if raw_trail:
        cv2.polylines(img, [np.array([ip(p) for p in raw_trail], np.int32)], False, RAW_COLOR, 1, cv2.LINE_AA)
        cv2.polylines(img, [np.array([ip(p) for p in filt_trail], np.int32)], False, FILT_COLOR, 2, cv2.LINE_AA)


CURSOR_R = 14
PRESS_COLOR = (0, 255, 255)      # vàng: đang chụm / bấm (đỏ chỉ dành cho xóa)


def draw_hand(img, hand, res, show_skeleton, gesture="pinch", tool=None):
    """Con trỏ to cho học sinh nhìn từ xa, hình dạng cho biết cách bấm ở chỗ đó (gesture: cử chỉ đang chờ):
    vòng mảnh + chấm tâm = chụm cái + trỏ (vẽ), vòng đôi = áp 2 ngón; công cụ Xóa vòng đỏ;
    đang chụm / bấm tô đặc vàng. tool None: màn bài đo K."""
    if hand and show_skeleton:
        for a, b in CONNECTIONS:
            cv2.line(img, ip(hand["pts"][a]), ip(hand["pts"][b]), SKELETON_COLOR, 1, cv2.LINE_AA)
    if hand:
        cv2.circle(img, ip(hand["p4"]), 5, RAW_COLOR, -1)
        cv2.circle(img, ip(hand["p8"]), 5, RAW_COLOR, -1)
    if res.fpt:
        c, color = ip(res.fpt), ERASE_COLOR if tool == "erase" else FILT_COLOR
        if res.pinched:
            cv2.circle(img, c, CURSOR_R, PRESS_COLOR, -1, cv2.LINE_AA)
        elif gesture == "two_finger":
            cv2.circle(img, c, CURSOR_R, color, 3, cv2.LINE_AA)
            cv2.circle(img, c, CURSOR_R - 6, color, 2, cv2.LINE_AA)
        else:
            cv2.circle(img, c, CURSOR_R, color, 2, cv2.LINE_AA)
            cv2.circle(img, c, 3, color, -1, cv2.LINE_AA)
    elif res.holding and hand:
        cv2.circle(img, ip(draw_point(hand, gesture)), CURSOR_R, HOLD_COLOR, 3, cv2.LINE_AA)


SELECT_COLOR = (255, 200, 0)     # xanh dương nhạt: hình đang chọn
ERASE_COLOR = (0, 0, 255)        # đỏ: hình sắp bị xóa
MEASURE_LABELS = {"angles": "Góc", "perimeter": "Chu vi", "area": "Diện tích", "circum": "Ngoại tiếp",
                  "incircle": "Nội tiếp"}


def draw_rotation_handle(img, shape, tool):
    """Chấm tay cầm xoay nối với góc khung bao; đang xoay thì vẽ đường từ tâm tới tay + góc nghiêng cạnh đầu."""
    h = tool.handle(shape)
    if h is None:
        return
    rot = tool.rotation if tool._dragging else None
    if rot:
        dashed_line(img, rot["pivot"], rot["pos"], SELECT_COLOR)
        h = rot["pos"]
        a = (edge_angle(*shape["pts"][:2]) + 90) % 180 - 90
        _label_chip(img, [f"{abs(a):.0f}°"], (int(h[0]) + 24, int(h[1]) - 14), 22, bold=True)
    else:
        xs, ys = [p[0] for p in shape["pts"]], [p[1] for p in shape["pts"]]
        corner = (min(max(h[0], min(xs)), max(xs)), min(max(h[1], min(ys)), max(ys)))
        cv2.line(img, ip(corner), ip(h), SELECT_COLOR, 1, cv2.LINE_AA)
    cv2.circle(img, ip(h), HANDLE_R, (40, 40, 40), -1, cv2.LINE_AA)
    cv2.circle(img, ip(h), HANDLE_R, SELECT_COLOR, 2, cv2.LINE_AA)
    cv2.ellipse(img, ip(h), (10, 10), 0, -60, 210, SELECT_COLOR, 2, cv2.LINE_AA)      # mũi tên vòng
    tip = (h[0] + 10 * math.cos(math.radians(-60)), h[1] + 10 * math.sin(math.radians(-60)))
    cv2.circle(img, ip(tip), 4, SELECT_COLOR, -1, cv2.LINE_AA)


def draw_zoom_handle(img, shape, tool):
    """Tay cầm phóng to / thu nhỏ: mũi tên chéo 2 đầu; đang kéo thì đi theo tay."""
    h = tool.zoom["pos"] if tool.zoom and tool._dragging else tool.zoom_handle(shape)
    if h is None:
        return
    cv2.circle(img, ip(h), HANDLE_R, (40, 40, 40), -1, cv2.LINE_AA)
    cv2.circle(img, ip(h), HANDLE_R, SELECT_COLOR, 2, cv2.LINE_AA)
    a, b = (h[0] - 9, h[1] - 9), (h[0] + 9, h[1] + 9)
    cv2.arrowedLine(img, ip(h), ip(a), SELECT_COLOR, 2, cv2.LINE_AA, tipLength=0.5)
    cv2.arrowedLine(img, ip(h), ip(b), SELECT_COLOR, 2, cv2.LINE_AA, tipLength=0.5)


def draw_trash(img, near=False):
    """Vùng xóa ở góc trên trái (chỉ hiện khi đang kéo hình): kéo hình vào là xóa. near: tay sắp vào – vùng to thêm
    20 px, đỏ tươi hơn, viền trắng dày (vùng bấm vẫn là TRASH_R)."""
    from airgeo.tools.select import TRASH_R
    r = TRASH_R + 20 if near else TRASH_R
    roi = img[:r + 1, :r + 1]
    disk = roi.copy()
    cv2.circle(disk, (0, 0), r, (0, 0, 230) if near else (0, 0, 170), -1, cv2.LINE_AA)
    roi[:] = cv2.addWeighted(roi, 0.25, disk, 0.75, 0)
    edge = (255, 255, 255)
    cv2.circle(img, (0, 0), r, edge if near else ERASE_COLOR, 5 if near else 3, cv2.LINE_AA)
    # biểu tượng thùng rác (nắp + quai, thân hình thang, 3 vạch), cỡ 0.8, giữa 1/4 hình tròn
    ox, oy, k = 54, 56, 0.8

    def q(dx, dy):
        return int(round(ox + dx * k)), int(round(oy + dy * k))
    cv2.line(img, q(-22, -16), q(22, -16), edge, 3, cv2.LINE_AA)
    cv2.rectangle(img, q(-7, -22), q(7, -16), edge, 2, cv2.LINE_AA)
    body = np.array([q(-17, -10), q(17, -10), q(13, 22), q(-13, 22)], np.int32)
    cv2.polylines(img, [body], True, edge, 3, cv2.LINE_AA)
    for dx in (-6, 0, 6):
        cv2.line(img, q(dx, -4), q(dx, 16), edge, 2, cv2.LINE_AA)


LINE_COLOR = (255, 140, 230)          # đường phụ học sinh vẽ thêm (tím hồng, BGR) – khác màu hình, góc, công thức
DIM_LINE_COLOR = (150, 120, 140)      # đường phụ mờ đi khi đang dựng đường tròn (đường dựng nổi lên, không lẫn)
TICK = 9                              # nửa chiều dài vạch ký hiệu 2 đoạn bằng nhau (trung tuyến)


def _unit_vec(p, q):
    d = math.dist(p, q) or 1.0
    return (q[0] - p[0]) / d, (q[1] - p[1]) / d


def _tick(img, a, b, color, n=1):
    """n vạch nhỏ vuông góc ở giữa đoạn ab (ký hiệu đoạn bằng nhau; cặp đoạn khác nhau thì số vạch khác nhau)."""
    ux, uy = _unit_vec(a, b)
    for k in range(n):
        d = (k - (n - 1) / 2) * 5
        m = ((a[0] + b[0]) / 2 + ux * d, (a[1] + b[1]) / 2 + uy * d)
        cv2.line(img, ip((m[0] - uy * TICK, m[1] + ux * TICK)), ip((m[0] + uy * TICK, m[1] - ux * TICK)), color, 2,
                 cv2.LINE_AA)


def _arc(img, v, p, q, r, color):
    """Cung tròn bán kính r tại v, từ hướng v->p tới v->q (đi đường ngắn)."""
    a1 = math.degrees(math.atan2(p[1] - v[1], p[0] - v[0]))
    a2 = math.degrees(math.atan2(q[1] - v[1], q[0] - v[0]))
    if (a2 - a1) % 360 > 180:
        a1, a2 = a2, a1
    cv2.ellipse(img, ip(v), (r, r), 0, a1, a1 + (a2 - a1) % 360, color, 2, cv2.LINE_AA)


def _chevron(img, a, b, color, s=9):
    """Mũi tên nhỏ ">" giữa đoạn ab, chỉ theo hướng a -> b (ký hiệu 2 đường song song)."""
    ux, uy = _unit_vec(a, b)
    tip = ((a[0] + b[0]) / 2 + ux * s / 2, (a[1] + b[1]) / 2 + uy * s / 2)
    wing = [(tip[0] - ux * s + sgn * uy * s * 0.7, tip[1] - uy * s - sgn * ux * s * 0.7) for sgn in (1, -1)]
    cv2.polylines(img, [np.array([ip(wing[0]), ip(tip), ip(wing[1])], np.int32)], False, color, 2, cv2.LINE_AA)


def _past_edge(img, end, p, q, color):
    """Đầu đường nằm ngoài đoạn cạnh pq (đường cao tam giác tù): kéo dài cạnh tới đó bằng nét đứt."""
    if math.dist(p, end) + math.dist(end, q) > math.dist(p, q) + 1:
        dashed_line(img, min((p, q), key=lambda x: math.dist(x, end)), end, color)


def draw_lines(img, shape, scale=None, unit="cm", selected=False, pick=None, dim=False):
    """Đường phụ vẽ thêm trên hình (geometry/extra_lines.py), ký hiệu như SGK: đường cao có ô vuông ở chân H,
    trung tuyến có 2 vạch bằng nhau ở chân M, phân giác có 2 cung bằng nhau ở đỉnh (chân K); đoạn song song có mũi
    tên ">" trên nó và trên cạnh song song, đoạn vuông góc có ô vuông, đường trung bình có vạch ở 2 nửa mỗi cạnh.
    Đầu ngoài cạnh: kéo dài cạnh bằng nét đứt. Hình đang chọn: đầu đường có chấm tròn để cầm kéo dọc cạnh; đường
    pick (đang chọn) sáng viền và ghi độ dài. dim: đang dựng đường tròn – đường phụ mờ, mảnh."""
    pts, lines = shape.get("pts", []), shape.get("lines", [])
    col = DIM_LINE_COLOR if dim else LINE_COLOR
    if not lines:
        return
    n, g = len(pts), centroid(pts)
    for i, (line, names) in enumerate(zip(lines, point_names(shape))):
        a, b = ends(shape, line)
        k = kind(shape, line)
        sides = [line["e"]] if "v" in line else [line["p"][0], line["q"][0]]
        if i == pick:
            cv2.line(img, ip(a), ip(b), SELECT_COLOR, 9, cv2.LINE_AA)
        for e, end in zip(sides, (b,) if "v" in line else (a, b)):
            _past_edge(img, end, pts[e], pts[(e + 1) % n], col)
        cv2.line(img, ip(a), ip(b), col, 2 if dim else 3, cv2.LINE_AA)
        if "v" in line:
            p, q = pts[line["e"]], pts[(line["e"] + 1) % n]
            if k == "height":
                foot_mark(img, a, b, p, q, col)
            elif k == "median":
                _tick(img, p, b, col)
                _tick(img, b, q, col)
            elif k == "bisector":
                _arc(img, a, p, b, ANGLE_R + 14, col)
                _arc(img, a, b, q, ANGLE_R + 14, col)
        elif k == "midline":
            for m, (e, end) in enumerate(zip(sides, (a, b)), 1):      # 1 vạch ở 2 nửa cạnh này, 2 vạch cạnh kia
                _tick(img, pts[e], end, col, m)
                _tick(img, end, pts[(e + 1) % n], col, m)
        elif k == "parallel":
            c, d = pts[line["k"]], pts[(line["k"] + 1) % n]
            s, t = (a, b) if (b[0] - a[0]) * (d[0] - c[0]) + (b[1] - a[1]) * (d[1] - c[1]) >= 0 else (b, a)
            _chevron(img, s, t, col)
            _chevron(img, c, d, col)
        elif k == "perp":
            e = line["k"]
            top, foot = (a, b) if e == line["q"][0] else (b, a)
            foot_mark(img, top, foot, pts[e], pts[(e + 1) % n], col)
        if selected:
            for _, h in handles(shape, line):
                cv2.circle(img, ip(h), 8, col, -1, cv2.LINE_AA)
        # tên đầu mút trên cạnh: phía trong hình, lệch dọc cạnh khỏi đường – phía ngoài là chỗ số đo cạnh
        named = [] if k == "diagonal" else names[-1:] if "v" in line else names      # đường chéo: đầu là đỉnh, có tên
        for e, end, other, name in zip(sides, (b,) if "v" in line else (a, b), (a,) if "v" in line else (b, a), named):
            p, q = pts[e], pts[(e + 1) % n]
            ux, uy = _unit_vec(p, q)
            nx, ny = -uy, ux
            if nx * (g[0] - end[0]) + ny * (g[1] - end[1]) < 0:
                nx, ny = -nx, -ny
            along = (other[0] - end[0]) * ux + (other[1] - end[1]) * uy
            side = (-1 if along > 0 else 1) if abs(along) > 5 else (1 if math.dist(end, q) >= math.dist(end, p) else -1)
            _value(img, name, (end[0] + nx * 22 + ux * 18 * side, end[1] + ny * 22 + uy * 18 * side), col)
        if i == pick and scale:                                        # độ dài đường đang chọn, giữa đường
            ux, uy = _unit_vec(a, b)
            _value(img, trim(to_units(math.dist(a, b), unit, scale)),
                   ((a[0] + b[0]) / 2 - uy * 24, (a[1] + b[1]) / 2 + ux * 24), SELECT_COLOR)


CIRCLE_COLOR = (255, 190, 70)         # đường tròn ngoại / nội tiếp và các bước dựng (xanh da trời, BGR)


def draw_circle_steps(img, shape, which, step):
    """Dựng đường tròn ngoại tiếp ("circum") / nội tiếp ("incircle") tam giác tới bước step (1..STEPS), như SGK:
    ngoại tiếp – bước 1..3 lần lượt trung trực AB, BC, CA (ô vuông ở trung điểm, vạch đoạn bằng nhau), từ bước 2 có
    giao điểm O (3 đường đồng quy), bước 4 đường tròn tâm O bán kính R = OA;
    nội tiếp – bước 1..3 phân giác góc A, B, C (2 cung bằng nhau), giao điểm I, bước 4 hạ vuông góc từ I xuống 3
    cạnh (tiếp điểm, ô vuông) và đường tròn tâm I bán kính r. Trả về khung đường tròn khi đã vẽ (công thức tránh).
    Tách bạch (góp ý giảng viên): đường dựng nét đứt chỉ từ trung điểm / đỉnh tới tâm, bán kính nét liền có chữ R / r
    ngay trên nó, R kẻ tới đỉnh không có đường phụ (geometry/circles.construction)."""
    pts, col = shape["pts"], CIRCLE_COLOR
    found = construction(pts, which, step, {ln["v"] for ln in shape.get("lines", []) if "v" in ln})
    if found is None:
        return None
    c, r, builds, radii = found
    segs = [ends(shape, ln) for ln in shape.get("lines", [])] + builds + radii + list(zip(pts, pts[1:] + pts[:1]))

    def free(cands):                                                # chỗ đặt chữ xa mọi nét nhất (không đè đường phụ)
        return max(cands, key=lambda p: min(_segment_distance(p, a, b) for a, b in segs))
    for i, (s, _) in enumerate(builds):
        p, q = pts[i], pts[(i + 1) % 3]
        dashed_line(img, s, c, col)
        if which == "circum":                                       # trung trực cạnh pq: ô vuông phía đi tới O
            ux, uy = _unit_vec(p, q)
            nx, ny = -uy, ux
            o = c if math.dist(s, c) > 1 else pts[(i + 2) % 3]      # vuông: O nằm ngay trung điểm cạnh huyền
            if nx * (o[0] - s[0]) + ny * (o[1] - s[1]) < 0:
                nx, ny = -nx, -ny
            right_mark(img, s, q, (s[0] + nx * 20, s[1] + ny * 20), col, 10)
            _tick(img, p, s, col, i + 1)
            _tick(img, s, q, col, i + 1)
        else:                                                       # phân giác góc tại đỉnh i
            _arc(img, s, pts[i - 1], c, ANGLE_R + 10 + 4 * i, col)
            _arc(img, s, c, q, ANGLE_R + 10 + 4 * i, col)
    if step >= 2:
        cv2.circle(img, ip(c), 5, col, -1, cv2.LINE_AA)
        _value(img, "O" if which == "circum" else "I",
               free([(c[0] + dx * 20, c[1] + dy * 20) for dx in (-1, 1) for dy in (-1, 1)]), col)
    if step < STEPS:
        return None
    for i, (a, b) in enumerate(radii):
        cv2.line(img, ip(a), ip(b), col, 2, cv2.LINE_AA)
        if which == "incircle":
            foot_mark(img, a, b, pts[i], pts[(i + 1) % 3], col)
    spots = []                                                      # chữ R / r cạnh giữa 1 bán kính
    for a, b in radii:
        ux, uy = _unit_vec(a, b)
        spots += [((a[0] + b[0]) / 2 + uy * k, (a[1] + b[1]) / 2 - ux * k) for k in (-16, 16)]
    _value(img, "R" if which == "circum" else "r", free(spots), col)
    cv2.circle(img, ip(c), int(round(r)), col, 2, cv2.LINE_AA)
    return c[0] - r, c[1] - r, c[0] + r, c[1] + r


def draw_tool_overlay(img, ctl):
    """Nhãn mọi hình trên bảng (chữ đỉnh, số trên cạnh – không cần chọn mới thấy); hình đang chọn (công cụ Chọn) có
    thêm viền, góc, cột Tính, công thức; hình dưới con trỏ sắp bị xóa (công cụ Xóa) viền đỏ."""
    tool, b = ctl.tools[ctl.tool], ctl.board
    if ctl.tool == "draw":                    # cột "Vẽ hình": chọn loại tứ giác trước khi vẽ
        from airgeo.tools.draw import KINDS
        _label_chip(img, ["Vẽ hình"], (tool.menu_x + MENU_W - text_size(["Vẽ hình"], 22, True)[0] - 10,
                                       tool.menu_y - 40), 22, bold=True)
        for k, rect in tool.menu():
            draw_button(img, rect, KINDS[k], on=k == tool.kind)
    sel = tool.selected if ctl.tool == "select" else None
    hov = getattr(tool, "hovered", None) if ctl.tool == "erase" else None
    for shape in b.shapes:
        building = shape["id"] == sel and shape["kind"] == "triangle" and bool(tool.show & set(CIRCLES))
        draw_lines(img, shape, b.scale if complete(shape) else None, b.unit, shape["id"] == sel,
                   tool.line(shape) if shape["id"] == sel else None, building)
        if shape["id"] == sel:
            _draw_selected(img, ctl, tool, shape)
            continue
        if shape["id"] == hov:
            draw_shape_halo(img, shape, ERASE_COLOR, 6)
        draw_labels(img, shape, b.scale, b.unit, top=ctl.bounds[1])


def _draw_selected(img, ctl, tool, shape):
    b, p = ctl.board, ctl.panel
    draw_shape_halo(img, shape, ERASE_COLOR if tool.near_trash else SELECT_COLOR, 6)
    if shape["kind"] == "circle":
        c, r = shape["center"], shape["radius"]
        cv2.line(img, ip(c), ip((c[0] + r, c[1])), SELECT_COLOR, 2, cv2.LINE_AA)
        cv2.circle(img, ip(c), 4, SELECT_COLOR, -1, cv2.LINE_AA)
    key = next((k for k in ("perimeter", "area") if k in tool.show), None)
    lit = lit_edges(shape, key)
    for i in lit[0]:                          # cạnh dùng trong công thức sáng màu của phép tính
        if shape["kind"] == "circle":
            c, r = shape["center"], shape["radius"]
            cv2.line(img, ip(c), ip((c[0] + r, c[1])), lit[1], 4, cv2.LINE_AA)
        elif i < len(shape["pts"]):           # chỉ số sau cạnh cuối là đường cao (hình thang)
            pts = shape["pts"]
            cv2.line(img, ip(pts[i]), ip(pts[(i + 1) % len(pts)]), lit[1], 6, cv2.LINE_AA)
    angles = "angles" in tool.show
    if angles:
        draw_angles(img, shape)
    circle = next((k for k in CIRCLES if k in tool.show), None) if shape["kind"] == "triangle" else None
    circle_box = draw_circle_steps(img, shape, circle, tool.step) if circle else None
    if shape["kind"] == "triangle" and key == "area":
        draw_height(img, shape["pts"], b.scale if complete(shape) else None, b.unit, AREA_COLOR)
    if shape["kind"] == "trap":               # đường cao hình thang luôn hiện khi chọn (h là ô nhập)
        top, foot, _ = trap_height(shape["pts"])
        hc = AREA_COLOR if key == "area" else SELECT_COLOR
        dashed_line(img, top, foot, hc)
        foot_mark(img, top, foot, shape["pts"][0], shape["pts"][1], hc)
    editing = (p.focus, p.values) if p.is_open and p.shape_id == shape["id"] else None
    if editing:                               # cạnh đang nhập sáng vàng (chữ nhật: cả 2 cạnh cùng ô)
        if shape["kind"] == "circle":
            c, r = shape["center"], shape["radius"]
            cv2.line(img, ip(c), ip((c[0] + r, c[1])), PRESS_COLOR, 4, cv2.LINE_AA)
        for f, a, q in edges(shape):
            if f == p.focus:
                cv2.line(img, ip(a), ip(q), PRESS_COLOR, 6, cv2.LINE_AA)
    # khung các viên + dòng công thức giữ lại để tay cầm xoay không đè lên
    tool.avoid = draw_labels(img, shape, b.scale, b.unit, True, editing, angles, ctl.bounds[1], tool.menu_x, lit)
    if circle_box:                            # công thức đặt ngoài đường tròn
        tool.avoid.append(circle_box)
    li = tool.line(shape)                     # đường phụ đang chọn: cột Tính là công thức của nó
    if not p.is_open:                         # bàn phím số mở thì nằm đúng chỗ cột Tính
        name = shape_name(shape) if li is None else describe(shape, li)    # tiêu đề cột Tính, căn phải theo cột
        w, _ = text_size([name], 22, True)
        _label_chip(img, [name], (tool.menu_x + MENU_W - w - 10, tool.menu_y - 40), 22, bold=True)
        labels = dict(options(shape, li)) if li is not None else {}
        for k, rect in tool.menu(shape):
            if li is not None:
                draw_button(img, rect, labels[k], on=k == tool.line_show)
                continue
            label = MEASURE_LABELS[k] + (f" {tool.step}/{STEPS}" if k in CIRCLES and k in tool.show else "")
            draw_button(img, rect, label, on=k in tool.show)
    lf = line_formula(shape, li, tool.line_show, b.scale, b.unit) if li is not None and tool.line_show else None
    if lf:                                    # đoạn dùng trong công thức sáng màu công thức
        for a, q in lf[3]:
            cv2.line(img, ip(a), ip(q), LINE_FORMULA_COLOR, 5, cv2.LINE_AA)
        tool.avoid.append(draw_formula(img, shape, None, b.scale, b.unit, tool.avoid, tool.menu_x, ctl.bounds[1],
                                       lf[:3], LINE_FORMULA_COLOR))
    fkey = key or (circle if circle and tool.step >= STEPS else None)
    if fkey and li is None:
        tool.avoid.append(draw_formula(img, shape, fkey, b.scale, b.unit, tool.avoid, tool.menu_x, ctl.bounds[1]))
    draw_rotation_handle(img, shape, tool)
    draw_zoom_handle(img, shape, tool)
    if tool._dragging and not (tool.rotation or tool.zoom):
        draw_trash(img, tool.near_trash)


PERIM_COLOR, AREA_COLOR = (0, 165, 255), (80, 220, 80)     # cam: chu vi, xanh lá: diện tích (BGR)
LINE_FORMULA_COLOR = (0, 215, 255)                         # vàng cam: công thức của đường phụ đang chọn
KEY_COLOR = {"perimeter": PERIM_COLOR, "area": AREA_COLOR, "circum": (255, 190, 70), "incircle": (255, 190, 70)}
# S = ½·AB·h, S = AB·BC, S = πr² (bán kính), S = ½·(AB + CD)·h (chỉ số 4: viên đường cao, sau 4 cạnh)
AREA_EDGES = {"triangle": [0], "rect": [0, 1], "circle": [0], "trap": [0, 2, 4]}
FORMULA_SIZE, FORMULA_GAP = 30, 14   # cỡ chữ công thức (kết quả +6, đậm); khoảng cách tới hình / nhãn
NEED_SCALE = "(nhập số đo để tính)"
CHIP_CLEAR = 60                      # dải dưới cùng bên trái: viên công cụ "Vẽ · cm"


def lit_edges(s, key):
    """(chỉ số cạnh dùng trong công thức đang bật, màu): chu vi = mọi cạnh, diện tích theo AREA_EDGES."""
    if key is None:
        return (), None
    n = 1 if s["kind"] == "circle" else len(s["pts"])
    return (range(n) if key == "perimeter" else AREA_EDGES.get(s["kind"], [])), KEY_COLOR[key]


def dashed_line(img, p, q, color, dash=8):
    n = max(1, int(math.dist(p, q) // dash))
    for i in range(0, n, 2):
        a = (p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n)
        b = (p[0] + (q[0] - p[0]) * (i + 1) / n, p[1] + (q[1] - p[1]) * (i + 1) / n)
        cv2.line(img, ip(a), ip(b), color, 2, cv2.LINE_AA)


def draw_height(img, pts, scale=None, unit="cm", color=SELECT_COLOR):
    """Đường cao nét đứt từ C xuống AB; chân ngoài đoạn AB (tam giác tù) thì kéo dài AB bằng nét đứt.
    Viên "h = 4 cm" (chưa có tỉ lệ: "h"); tam giác vuông tại B / A thì đường cao chính là cạnh: "h = BC" / "h = CA"."""
    c, foot, h = triangle_height(pts)
    if h < 1:
        return
    a, b = pts[0], pts[1]
    if math.dist(a, foot) + math.dist(foot, b) > math.dist(a, b) + 1:
        dashed_line(img, min((a, b), key=lambda p: math.dist(p, foot)), foot, color)
    dashed_line(img, c, foot, color)
    foot_mark(img, c, foot, a, b, color)
    label = ("h = BC" if math.dist(foot, b) < 1 else "h = CA" if math.dist(foot, a) < 1
             else "h" if scale is None else f"h = {trim(to_units(h, unit, scale))}")
    # viên nằm cạnh đường cao, lệch theo AB vào phía trong tam giác: đường cao trùng cạnh thì không đè nhãn cạnh
    m = ((c[0] + foot[0]) / 2, (c[1] + foot[1]) / 2)
    g = centroid(pts)
    ux, uy = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)
    side = 1 if (g[0] - m[0]) * ux + (g[1] - m[1]) * uy >= 0 else -1
    reach = side * (text_size([label], VALUE_SIZE)[0] / 2 + 20)        # nửa viên (cả lề nền 10) + 10 px
    _value(img, label, (m[0] + ux * reach, m[1] + uy * reach), color if color != SELECT_COLOR else (255, 255, 255))


def draw_formula(img, shape, key, scale, unit, avoid=(), right=None, top=0, f=None, color=None):
    """1 dòng công thức ngay dưới hình (dưới cả nhãn cạnh / đỉnh trong avoid), canh giữa theo hình:
    "P = AB + BC + CA = " màu phép tính, "3 + 4 + 5 = " trắng, "12 cm" đậm to. Chưa có tỉ lệ: công thức + lời
    nhắc. Dưới không đủ chỗ (hình kéo xuống thấp) thì đặt trên hình. Trả về khung dòng (x0, y0, x1, y1).
    f, color: (công thức, thế số, kết quả) và màu cho sẵn (công thức đường phụ) thay cho formula(shape, key)."""
    expr, sub, res = f or formula(shape, key, scale, unit)
    color = color or KEY_COLOR[key]
    H, right = img.shape[0], right or img.shape[1]

    def parts(size):
        if sub is None:
            return [(expr, size, color, False), ("  " + NEED_SCALE, size - 6, (200, 200, 200), False)]
        return [(expr + " = ", size, color, False), (sub + " = ", size, (255, 255, 255), False),
                (res, size + 6, (255, 255, 255), True)]
    for size in range(FORMULA_SIZE, 17, -2):          # thu chữ tới khi vừa bề ngang vùng vẽ
        segs = parts(size)
        dims = [text_size([t], sz, b) for t, sz, _, b in segs]
        w, h = sum(d[0] for d in dims), max(d[1] for d in dims)
        if w <= right - 40:
            break
    x0, y0, x1, y1 = bbox(shape)
    boxes = [(x0, y0, x1, y1), *avoid]
    cx = min(max((x0 + x1) / 2 - w / 2, 20), right - 20 - w)
    below, above = max(r[3] for r in boxes) + FORMULA_GAP, min(r[1] for r in boxes) - FORMULA_GAP - h

    def fits(x, y):                                   # trong khung, không lấn viên công cụ góc dưới trái
        return top + 8 <= y and y + h + 8 <= H - (CHIP_CLEAR if x - 12 < 200 else 8) and x + w <= right - 20
    # dưới hình canh giữa -> dưới hình lệch phải qua viên công cụ -> trên hình (hình bị kéo xuống thấp)
    x, y = next((c for c in ((cx, below), (max(cx, 212), below), (cx, above)) if fits(*c)), (cx, max(above, top + 8)))
    x, y = int(x), int(y)
    roi = img[max(y - 8, 0):y + h + 8, max(x - 12, 0):x + w + 12]
    roi[:] = (roi * 0.25).astype(np.uint8)            # nền tối: chữ đọc được trên tường sáng
    for (t, sz, color, b), (tw, th) in zip(segs, dims):
        put_text(img, [t], (x, y + h - th), sz, color, b)     # chung chân chữ
        x += tw
    return x - w - 12, y - 8, x + 12, y + h + 8


POSE_LABELS = {"draw": "Vẽ", "select": "Chọn", "erase": "Xóa", "undo": "Hoàn tác", "menu": "Menu"}


def _label_chip(img, lines, org, size, bold=False, color=(255, 255, 255)):
    """Khối chữ trên nền tối (đọc được trên mọi nền camera)."""
    w, h = text_size(lines, size, bold)
    x, y = org
    roi = img[max(y - 6, 0):max(y + h + 4, 0), max(x - 10, 0):max(x + w + 10, 0)]
    roi[:] = (roi * 0.25).astype(np.uint8)
    put_text(img, lines, (x, y), size, color, bold)


def draw_pose_progress(img, pos, progress):
    """Vòng tiến độ quanh đầu ngón khi đang giữ một tư thế + tên lệnh sắp chạy. Giữ chưa tới 20% thì chưa vẽ
    (tay đang chuyển tư thế thoáng qua, không nên nhấp nháy)."""
    if progress is None or pos is None or progress[1] < 0.2:
        return
    action, frac = progress
    c = ip(pos)
    cv2.circle(img, c, 30, (70, 70, 70), 6, cv2.LINE_AA)
    cv2.ellipse(img, c, (30, 30), -90, 0, 360 * frac, BUTTON_HOVER, 6, cv2.LINE_AA)
    w, h = text_size([POSE_LABELS[action]], 22, True)
    x = c[0] + 46 if c[0] + 46 + w + 10 <= img.shape[1] else c[0] - 46 - w     # gần mép phải: lật sang trái
    _label_chip(img, [POSE_LABELS[action]], (x, c[1] - h // 2), 22, bold=True)


def draw_radial_menu(img, menu, board, t, cursor, bar_on=False):
    """Menu tròn: 6 mục quanh tâm, mục dưới con trỏ viền vàng; Xóa hết đã bấm 1 lần nền đỏ.
    board, bar_on: để ghi đơn vị hiện tại và chữ Hiện / Ẩn của mục dải nút."""
    from airgeo.interaction.radial_menu import ITEM_R
    armed = menu.clear_armed(t)
    labels = {"unit": ["Đơn vị", board.unit], "bar": ["Ẩn nút" if bar_on else "Hiện", "" if bar_on else "nút"],
              "clear": ["Chắc", "chưa?"] if armed else ["Xóa", "hết"], "close": ["Đóng"],
              "redo": ["Làm", "lại"], "help": ["Gợi ý"]}
    hover = menu.hit(cursor) if cursor is not None else None
    for a, p in menu.positions():
        cx, cy = ip(p)
        x0, y0 = max(cx - ITEM_R, 0), max(cy - ITEM_R, 0)
        roi = img[y0:cy + ITEM_R + 1, x0:cx + ITEM_R + 1]
        disk = roi.copy()
        fill = (0, 0, 170) if a == "clear" and armed else (0, 0, 0)
        cv2.circle(disk, (cx - x0, cy - y0), ITEM_R, fill, -1, cv2.LINE_AA)
        roi[:] = cv2.addWeighted(roi, 0.1, disk, 0.9, 0)      # phủ ~90%: chữ đọc được cả trên nền rối
        cv2.circle(img, (cx, cy), ITEM_R, BUTTON_HOVER if a == hover else BUTTON_EDGE, 3 if a == hover else 1,
                   cv2.LINE_AA)
        lh = round(18 * 1.3)                     # canh giữa từng dòng
        for i, s in enumerate(labels[a]):
            w, _ = text_size([s], 18, True)
            put_text(img, [s], (cx - w // 2, cy - lh * len(labels[a]) // 2 + i * lh), 18, bold=True)
    cv2.circle(img, ip(menu.center), 5, BUTTON_EDGE, -1, cv2.LINE_AA)


def draw_fitts(img, task):
    """Bài đo bấm mục tiêu (phím K): nền tối, mục tiêu xám, mục tiêu cần bấm tô vàng; xong thì bảng kết quả."""
    img[:] = (img * 0.45).astype(np.uint8)
    if task.done:
        lines = ["Kết quả bài đo (đã lưu data/fitts_*.csv) – K: thoát"] + [
            f"D={b['D']:.0f} W={b['W']:.0f}: {b['tp']:.2f} bit/s, trượt {b['error_rate'] * 100:.0f}%, "
            f"MT {b['mt_ms']:.0f} ms" for b in task.summary()]
        w, h = text_size(lines, 22)
        _label_chip(img, lines, ((img.shape[1] - w) // 2, (img.shape[0] - h) // 2), 22)
        return
    W = task.blocks[task.block][1]
    for i, p in enumerate(task.targets()):
        if i == task.current:
            cv2.circle(img, ip(p), int(W / 2), BUTTON_HOVER, -1, cv2.LINE_AA)
        cv2.circle(img, ip(p), int(W / 2), BUTTON_EDGE, 2, cv2.LINE_AA)
    D, Wb = task.blocks[task.block]
    bam = "áp 2 ngón" if task.gesture == "two_finger" else "chụm"
    lines = [f"Bài đo: khối {task.block + 1}/{len(task.blocks)}  D={D:.0f} W={Wb:.0f}  lần {task.step}/{task.n}",
             f"Bấm vào hình tròn vàng ({bam}, B: đổi)  ·  S: ổn định điểm bấm  ·  K: thoát"]
    w, _ = text_size(lines, 20)
    _label_chip(img, lines, ((img.shape[1] - w) // 2, 16), 20)
