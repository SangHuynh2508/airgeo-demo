"""Công thức 1 dòng ngay dưới hình, cạnh liên quan sáng màu khác; Chu vi / Diện tích bật cái này tắt cái kia
(góp ý giảng viên 1)."""
import numpy as np

from airgeo.config import Config
from airgeo.interaction.controller import Controller

TRI_345 = {"kind": "triangle", "pts": [(300.0, 500.0), (600.0, 500.0), (600.0, 100.0)]}   # tỉ lệ 100: 3, 4, 5
RECT = {"kind": "rect", "pts": [(300.0, 200.0), (700.0, 200.0), (700.0, 400.0), (300.0, 400.0)]}


def _selected(shape, show=(), scale=100.0):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(shape, id=1))
    c.board.scale = scale
    c.do("select")
    sel = c.tools["select"]
    sel.selected, sel.show = 1, set(show)
    return c, sel


def _spy(monkeypatch):
    import airgeo.ui.render as render
    calls, real = [], render.put_text

    def spy(img, lines, org, size=20, color=(255, 255, 255), bold=False, **kw):
        calls.append((" ".join(lines), size, tuple(color), bold))
        return real(img, lines, org, size, color, bold)
    monkeypatch.setattr(render, "put_text", spy)
    return calls


def _draw(c):
    from airgeo.ui.render import draw_tool_overlay
    frame = np.zeros((720, 1280, 3), np.uint8)
    draw_tool_overlay(frame, c)
    return frame


def test_perimeter_and_area_turn_each_other_off(press):
    c, sel = _selected(TRI_345)
    rects = dict(sel.menu(c.board.get(1)))

    def tap(k):
        x0, y0, x1, y1 = rects[k]
        press(c, ((x0 + x1) / 2, (y0 + y1) / 2))
    for k in ("angles", "perimeter", "area"):
        tap(k)
    assert sel.show == {"angles", "area"}
    tap("perimeter")
    assert sel.show == {"angles", "perimeter"}
    tap("perimeter")
    assert sel.show == {"angles"}


def test_formula_is_one_line_with_a_big_bold_result(monkeypatch):
    from airgeo.ui.render import PERIM_COLOR
    c, _ = _selected(TRI_345, {"perimeter"})
    calls = _spy(monkeypatch)
    _draw(c)
    texts = {t: (sz, col, b) for t, sz, col, b in calls}
    assert texts["P = AB + BC + CA = "][1] == PERIM_COLOR                 # công thức màu nhấn
    assert texts["3 + 4 + 5 = "][1] == (255, 255, 255)                     # thế số trắng
    assert texts["12 cm"][2] and texts["12 cm"][0] > texts["3 + 4 + 5 = "][0] >= 28   # kết quả đậm, to hơn


def test_formula_sits_right_below_the_shape_and_its_labels():
    from airgeo.ui.render import draw_formula, draw_labels
    for shape in (TRI_345, RECT):
        c, sel = _selected(shape)
        img = np.zeros((720, 1280, 3), np.uint8)
        rects = draw_labels(img, shape, 100.0, "cm")
        x0, y0, x1, y1 = draw_formula(img, shape, "area", 100.0, "cm", rects, sel.menu_x)
        bottom = max(r[3] for r in rects + [(0, 0, 0, max(p[1] for p in shape["pts"]))])
        assert bottom < y0 < bottom + 40, (shape["kind"], y0, bottom)
        xs = [p[0] for p in shape["pts"]]
        assert x0 < (min(xs) + max(xs)) / 2 < x1 and x1 <= sel.menu_x       # canh giữa theo hình, trái cột nút
        assert y1 <= 720 and (x0 >= 200 or y1 <= 660)                      # không đè viên công cụ góc dưới trái


def test_formula_goes_above_a_shape_dragged_low():
    from airgeo.ui.render import draw_formula, draw_labels
    low = {"kind": "triangle", "pts": [(300.0, 660.0), (600.0, 660.0), (450.0, 520.0)]}
    img = np.zeros((720, 1280, 3), np.uint8)
    rects = draw_labels(img, low, 100.0, "cm")
    x0, y0, x1, y1 = draw_formula(img, low, "perimeter", 100.0, "cm", rects, 1120, top=60)
    assert y1 < min(r[1] for r in rects) and y0 >= 60


def test_without_scale_formula_asks_for_measurements(monkeypatch):
    c, _ = _selected(TRI_345, {"area"}, scale=None)
    calls = _spy(monkeypatch)
    _draw(c)
    texts = [t.strip() for t, *_ in calls]
    assert "S = ½ · AB · h" in texts and "(nhập số đo để tính)" in texts


def test_related_edges_and_numbers_light_up(monkeypatch):
    from airgeo.ui.render import AREA_COLOR, PERIM_COLOR

    def mid(pts, i):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        return int((a[1] + b[1]) / 2), int((a[0] + b[0]) / 2)
    c, sel = _selected(TRI_345, {"perimeter"})
    f = _draw(c)
    assert all(tuple(f[mid(TRI_345["pts"], i)]) == PERIM_COLOR for i in range(3))     # chu vi: mọi cạnh
    sel.show = {"area"}
    calls = _spy(monkeypatch)
    f = _draw(c)
    assert tuple(f[mid(TRI_345["pts"], 0)]) == AREA_COLOR                  # diện tích tam giác: đáy AB (+ h)
    assert tuple(f[mid(TRI_345["pts"], 2)]) != AREA_COLOR                  # CA không dùng
    colors = {t: col for t, _, col, _ in calls}
    assert colors["3"] == AREA_COLOR and colors["5"] == (255, 255, 255)    # số trên AB cùng màu, CA trắng
    c, _ = _selected(RECT, {"area"})
    f = _draw(c)
    lit = [tuple(f[mid(RECT["pts"], i)]) == AREA_COLOR for i in range(4)]
    assert lit == [True, True, False, False]                               # S = AB · BC


def test_no_formula_panel_under_the_measure_column():
    c, sel = _selected(TRI_345, {"perimeter"})
    f = _draw(c)
    below = int(sel.menu(c.board.get(1))[-1][1][3]) + 10
    assert not f[below:690, sel.menu_x - 20:1270].any()
