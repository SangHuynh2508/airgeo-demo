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


# ---- Đường phụ vẽ lên hình ----
import math  # noqa: E402

import pytest  # noqa: E402


def _line(p, q, n=20):
    """Nét hở gần thẳng từ p tới q (rung tay nhỏ)."""
    return [(p[0] + (q[0] - p[0]) * k / n + (k % 2) * 1.2, p[1] + (q[1] - p[1]) * k / n, k * 0.03) for k in range(n + 1)]


def _tri():
    return dict(TRI, id=1)


def test_line_from_a_vertex_close_to_perpendicular_snaps_to_the_altitude():
    from airgeo.geometry.extra_lines import from_stroke, line_end
    s = _tri()
    a = from_stroke(s, _line((403, 206), (393, 494)))              # từ C xuống AB, lệch ~2°
    assert a["v"] == 2 and a["e"] == 0 and a["snap"] == "height"
    assert line_end(s, a) == pytest.approx((400, 500))


def test_line_to_near_the_midpoint_snaps_to_the_median():
    from airgeo.geometry.extra_lines import from_stroke, line_end
    s = _tri()
    a = from_stroke(s, _line((400, 200), (490, 498)))
    assert a["snap"] == "median" and line_end(s, a) == pytest.approx((500, 500))


def test_line_near_the_bisector_snaps_to_it():
    from airgeo.geometry.extra_lines import from_stroke, line_end
    s = _tri()
    ca, cb = math.dist((400, 200), (300, 500)), math.dist((400, 200), (700, 500))
    foot = (300 + 400 * ca / (ca + cb), 500)                          # chân phân giác chia AB theo tỉ lệ CA : CB
    a = from_stroke(s, _line((400, 200), (foot[0] + 6, 497)))
    assert a["snap"] == "bisector" and line_end(s, a) == pytest.approx(foot)


def test_other_lines_stay_where_drawn_and_strokes_away_from_a_vertex_are_not_lines():
    from airgeo.geometry.extra_lines import from_stroke, line_end
    s = _tri()
    a = from_stroke(s, _line((400, 200), (640, 498)))
    assert a["snap"] is None and line_end(s, a) == pytest.approx((640, 500), abs=3)
    assert from_stroke(s, _line((450, 300), (640, 498))) is None       # không bắt đầu ở đỉnh
    assert from_stroke(s, _line((400, 200), (640, 300))) is None       # không tới cạnh đối diện


def test_drawing_a_line_on_the_board_adds_it_to_the_shape_and_undo_removes_it(stroke):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(_tri())
    stroke(c, [p[:2] for p in _line((403, 206), (393, 494))])
    s = c.board.shapes[0]
    assert s["id"] == 1 and len(s["lines"]) == 1 and "Đường cao" in c.message
    c.do("undo")
    assert not c.board.shapes[0].get("lines")


def test_lines_follow_the_shape_when_numbers_are_entered():
    from airgeo.geometry.construct import build
    from airgeo.geometry.extra_lines import line_end
    from airgeo.geometry.formulas import triangle_height
    s = dict(_tri(), lines=[{"v": 2, "e": 0, "t": 0.25, "snap": "height"}])
    new = build(s, {"AB": 500.0, "BC": 400.0, "CA": 300.0})
    assert line_end(new, new["lines"][0]) == pytest.approx(triangle_height(new["pts"])[1])


def test_dragging_the_foot_along_the_side_snaps_onto_the_altitude(press):
    from airgeo.geometry.extra_lines import line_end
    from airgeo.interaction.pointer import PointerEvent
    c, sel = _selected(dict(TRI, lines=[{"v": 2, "e": 0, "t": 0.6, "snap": None}]))
    s = c.board.get(1)
    start = line_end(s, s["lines"][0])                                 # (540, 500)
    c.dispatch(PointerEvent("down", start, 0.0))
    c.dispatch(PointerEvent("move", (470, 505), 0.1))
    c.dispatch(PointerEvent("move", (406, 503), 0.2))                  # gần chân đường cao (400, 500): hít vào
    c.dispatch(PointerEvent("up", (406, 503), 0.3))
    line = c.board.get(1)["lines"][0]
    assert line["snap"] == "height" and line_end(c.board.get(1), line) == pytest.approx((400, 500))
    assert c.board.get(1)["pts"] == TRI["pts"]                          # kéo chân đường, không kéo hình
    c.do("undo")
    assert c.board.get(1)["lines"][0]["snap"] is None


def test_altitude_line_is_drawn_with_its_foot_letter_and_right_angle(monkeypatch):
    import airgeo.ui.render as render
    calls, real = [], render.put_text
    monkeypatch.setattr(render, "put_text", lambda img, lines, *a, **kw: (calls.append(" ".join(lines)),
                                                                          real(img, lines, *a, **kw))[1])
    c, _ = _selected(dict(TRI, lines=[{"v": 2, "e": 0, "t": 0.0, "snap": "height"},
                                      {"v": 0, "e": 1, "t": 0.5, "snap": "median"}]))
    c.do("draw")
    f = _frame(c)
    assert "H" in calls and "M" in calls
    assert f[486:491, 414:419].any()                                   # ô vuông ở chân H


# ---- Đường tròn ngoại tiếp / nội tiếp, dựng từng bước ----
TRI_345 = {"kind": "triangle", "pts": [(300.0, 500.0), (600.0, 500.0), (600.0, 100.0)]}   # AB 3, BC 4, CA 5 (100 px/cm)


def test_circumcenter_and_incenter():
    from airgeo.geometry.circles import circumcircle, incircle
    (o, r) = circumcircle(TRI_345["pts"])
    assert o == pytest.approx((450, 300)) and r == pytest.approx(250)     # vuông: tâm là trung điểm cạnh huyền
    (i, ri) = incircle(TRI_345["pts"])
    assert i == pytest.approx((500, 400)) and ri == pytest.approx(100)
    (o2, r2) = circumcircle(TRI["pts"])
    assert all(math.dist(o2, p) == pytest.approx(r2) for p in TRI["pts"])


def test_circle_formulas_reuse_the_numbers_on_the_board():
    from airgeo.geometry.formulas import formula
    s = dict(TRI_345, id=1)
    assert formula(s, "circum", 100.0, "cm") == ("R = AB · BC · CA / 4S", "3 · 4 · 5 / (4 · 6)", "2.5 cm")
    assert formula(s, "incircle", 100.0, "cm") == ("r = S / p", "6 / 6", "1 cm")
    assert formula(s, "circum", None, "cm") == ("R = AB · BC · CA / 4S", None, None)


def _press_menu(c, sel, key, press):
    rect = dict(sel.menu(c.board.get(1)))[key]
    press(c, ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2))


def test_circle_buttons_step_through_the_construction_then_turn_off(press):
    c, sel = _selected(TRI, {"angles", "area"})
    for step in (1, 2, 3, 4):
        _press_menu(c, sel, "circum", press)
        assert "circum" in sel.show and sel.step == step
    assert "area" not in sel.show and "angles" in sel.show          # 1 dòng công thức dưới hình
    _press_menu(c, sel, "circum", press)
    assert "circum" not in sel.show
    _press_menu(c, sel, "circum", press)
    _press_menu(c, sel, "incircle", press)
    assert sel.show == {"angles", "incircle"} and sel.step == 1
    _press_menu(c, sel, "perimeter", press)
    assert sel.show == {"angles", "perimeter"}


def test_circumcircle_that_would_leave_the_board_shrinks_the_shape_keeping_numbers(press):
    from airgeo.geometry.circles import circumcircle
    from airgeo.geometry.construct import current_lengths
    wide = {"kind": "triangle", "pts": [(200.0, 520.0), (900.0, 520.0), (420.0, 450.0)]}   # tù: tâm O xa dưới
    c, sel = _selected(wide)
    before = {k: v / c.board.scale for k, v in current_lengths(c.board.get(1)).items()}
    _press_menu(c, sel, "circum", press)
    (ox, oy), r = circumcircle(c.board.get(1)["pts"])
    x0, y0, x1, y1 = c.fit_box
    assert x0 - 1 <= ox - r and ox + r <= x1 + 1 and y0 - 1 <= oy - r and oy + r <= y1 + 1
    after = {k: v / c.board.scale for k, v in current_lengths(c.board.get(1)).items()}
    assert after == pytest.approx(before)


def test_circumcircle_steps_are_drawn(monkeypatch):
    import airgeo.ui.render as render
    calls, real = [], render.put_text
    monkeypatch.setattr(render, "put_text", lambda img, lines, *a, **kw: (calls.append(" ".join(lines)),
                                                                          real(img, lines, *a, **kw))[1])
    buttons, real_b = [], render.draw_button
    monkeypatch.setattr(render, "draw_button", lambda img, rect, label, *a, **kw: (buttons.append(label),
                                                                                  real_b(img, rect, label, *a, **kw)))
    c, sel = _selected(TRI_345, {"circum"})
    sel.step = 1
    _frame(c)
    assert "O" not in calls and "Ngoại tiếp 1/4" in buttons
    sel.step = 4
    calls.clear()
    f = _frame(c)
    assert "O" in calls and "R = AB · BC · CA / 4S = " in calls
    assert f[46:55, 445:456].any()                                     # đỉnh đường tròn (450, 50)


def test_incircle_last_step_marks_the_right_angles_at_the_touch_points(monkeypatch):
    c, sel = _selected(TRI_345, {"incircle"})
    sel.step = 4
    f = _frame(c)
    assert f[396:404, 396:404].any()                                   # đỉnh trái đường tròn (400, 400)
    assert f[486:491, 482:487].any()                                   # ô vuông tại tiếp điểm (500, 500), về phía A


def test_each_foot_gets_its_own_letter():
    from airgeo.geometry.extra_lines import foot_names
    s = dict(TRI, lines=[{"v": 0, "e": 1, "t": 0, "snap": "bisector"}, {"v": 1, "e": 2, "t": 0, "snap": "bisector"},
                         {"v": 2, "e": 0, "t": 0, "snap": "height"}, {"v": 2, "e": 0, "t": 0.3, "snap": None}])
    names = foot_names(s)
    assert names[0] == "K" and names[2] == "H" and len(set(names)) == 4
    assert not set(names) & set("ABCOI")                                # không trùng tên đỉnh, tâm O / I


def test_drawing_a_second_bisector_reports_its_own_letter(stroke):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(TRI, id=1, lines=[{"v": 0, "e": 1, "t": 0, "snap": "bisector"}]))
    ca, cb = math.dist((400, 200), (300, 500)), math.dist((400, 200), (700, 500))
    fx = 300 + 400 * ca / (ca + cb)
    stroke(c, [p[:2] for p in _line((400, 200), (fx + 4, 497))])
    assert c.message == "Phân giác CD"
