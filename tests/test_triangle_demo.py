"""Phần demo tam giác: góc vuông ở chân đường cao, chọn loại hình trước khi vẽ, đường phụ (đường cao / trung tuyến /
phân giác) vẽ lên hình, đường tròn ngoại tiếp / nội tiếp dựng từng bước."""
import numpy as np

from airgeo.config import Config
from airgeo.interaction.controller import Controller

TRI = {"kind": "triangle", "pts": [(300.0, 500.0), (700.0, 500.0), (400.0, 200.0)]}     # chân đường cao (400, 500)
TRAP = {"kind": "trap", "pts": [(200.0, 500.0), (700.0, 500.0), (560.0, 300.0), (260.0, 300.0)]}   # chân (260, 500)


def _selected(shape, show=()):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(shape, id=1))
    c.board.scale = 100.0
    c.do("select")
    sel = c.tools["select"]
    sel.selected, sel.show = 1, set(show)
    return c, sel


def _frame(c):
    from airgeo.ui.render import draw_tool_overlay
    f = np.zeros((720, 1280, 3), np.uint8)
    draw_tool_overlay(f, c)
    return f


def test_triangle_altitude_foot_has_a_right_angle_mark():
    c, _ = _selected(TRI, {"area"})
    f = _frame(c)
    assert f[486:491, 414:419].any()          # cạnh đứng của ô vuông nhỏ: x = 400 + 16, ngay trên chân (400, 500)


def test_trapezoid_altitude_foot_has_a_right_angle_mark():
    c, _ = _selected(TRAP)
    f = _frame(c)
    assert f[486:491, 274:279].any()          # chân (260, 500): ô vuông về phía B


# ---- Chọn loại hình trước khi vẽ ----
def _closed(corners, n=12):
    pts = [(a[0] + (b[0] - a[0]) * k / n + (k % 2) * 1.5, a[1] + (b[1] - a[1]) * k / n - (k % 3) * 1.0)
           for a, b in zip(corners, corners[1:] + corners[:1]) for k in range(n)] + [corners[0]]
    return [(x, y, i * 0.01) for i, (x, y) in enumerate(pts)]


RIGHT_TRAP_75 = [(300, 500), (700, 500), (646, 300), (300, 300)]     # thang vuông, góc nhọn 75°: tự nhận ra chữ nhật


def test_auto_takes_a_steep_right_trapezoid_for_a_rectangle_but_trap_choice_keeps_it():
    from airgeo.document.board import make_shape
    assert make_shape(_closed(RIGHT_TRAP_75))["kind"] == "rect"
    s = make_shape(_closed(RIGHT_TRAP_75), want="trap")
    assert s["kind"] == "trap"
    from airgeo.geometry.shapes import shape_name
    assert shape_name(s) == "Hình thang vuông"


def test_square_choice_makes_equal_sides():
    import math
    from airgeo.document.board import make_shape
    s = make_shape(_closed([(300, 500), (600, 500), (600, 330), (300, 330)]), want="square")
    a, b, c, _ = s["pts"]
    assert s["kind"] == "rect" and math.dist(a, b) == __import__("pytest").approx(math.dist(b, c))


def test_trap_choice_finds_four_corners_when_the_top_base_is_short():
    from airgeo.document.board import make_shape
    corners = [(300, 500), (700, 500), (530, 300), (470, 300)]          # đáy trên 60 px: tự nhận ra tam giác
    assert make_shape(_closed(corners))["kind"] == "triangle"
    assert make_shape(_closed(corners), want="trap")["kind"] == "trap"


def test_draw_column_buttons_pick_the_kind_and_do_not_draw(press, stroke):
    c = Controller(Config(), 1280, 720)
    draw = c.tools["draw"]
    assert draw.kind == "auto"
    rect = dict(draw.menu())["trap"]
    mid = ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
    assert c.gesture_for(mid) == "two_finger"                   # nút bấm bằng áp 2 ngón, như cột Tính
    press(c, mid)
    assert draw.kind == "trap" and c.board.shapes == []
    pts = [p[:2] for p in _closed(RIGHT_TRAP_75)]
    stroke(c, pts)
    assert c.board.shapes[0]["kind"] == "trap"


def test_draw_column_is_drawn_with_the_chosen_kind_lit(monkeypatch):
    import airgeo.ui.render as render
    calls = []
    real = render.draw_button
    monkeypatch.setattr(render, "draw_button", lambda img, rect, label, on=False, **kw: (calls.append((label, on)),
                                                                                          real(img, rect, label, on, **kw)))
    c = Controller(Config(), 1280, 720)
    c.tools["draw"].kind = "square"
    _frame(c)
    assert ("Hình vuông", True) in calls and ("Tự nhận", False) in calls and ("Hình thang", False) in calls
