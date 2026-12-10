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
    assert from_stroke(s, _line((470, 380), (640, 498))) is None       # không bắt đầu ở đỉnh hay cạnh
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


# ---- Đoạn thẳng nối 2 cạnh (đầu mút không phải đỉnh) ----
# TRI: A(300,500) B(700,500) C(400,200); cạnh 0 = AB, 1 = BC (B->C), 2 = CA (C->A)


def _seg(s, p, q):
    from airgeo.geometry.extra_lines import from_stroke
    return from_stroke(s, _line(p, q))


def test_segment_between_two_midpoints_is_the_midline():
    from airgeo.geometry.extra_lines import describe, ends, kind
    s = _tri()
    line = _seg(s, (354, 352), (546, 347))                            # gần trung điểm CA (350,350) và BC (550,350)
    s["lines"] = [line]
    assert kind(s, line) == "midline" and describe(s, 0) == "Đường trung bình MN"
    p, q = ends(s, line)
    assert {tuple(map(round, p)), tuple(map(round, q))} == {(350, 350), (550, 350)}


def test_segment_close_to_parallel_with_the_third_side_snaps_parallel():
    from airgeo.geometry.extra_lines import describe, ends, kind
    s = _tri()
    line = _seg(s, (370, 290), (488, 295))                            # CA -> BC, lệch ~2.4° so với AB
    s["lines"] = [line]
    p, q = ends(s, line)
    assert kind(s, line) == "parallel" and p[1] == pytest.approx(q[1])
    assert q == pytest.approx((p[1] + 200, p[1]))                     # q nằm trên BC (x - y = 200)
    assert describe(s, 0) == "Đoạn song song MN"


def test_segment_close_to_perpendicular_snaps_perpendicular_and_others_stay_plain():
    from airgeo.geometry.extra_lines import ends, kind
    s = _tri()
    line = _seg(s, (452, 498), (447, 253))                            # AB -> BC, gần vuông góc AB
    p, q = ends(s, line)
    assert kind(s, line) == "perp" and p[0] == pytest.approx(q[0]) and q[0] - q[1] == pytest.approx(200)
    plain = _seg(s, (360, 500), (576, 376))                           # AB -> BC, không gần hướng đặc biệt
    assert kind(s, plain) is None
    p, q = ends(s, plain)
    assert p == pytest.approx((360, 500), abs=3) and q == pytest.approx((576, 376), abs=3)
    assert _seg(s, (360, 500), (420, 450)) is None                    # đầu kia không ở cạnh nào


def test_a_point_shared_by_two_lines_keeps_one_name():
    from airgeo.geometry.extra_lines import point_names
    s = dict(TRI, lines=[{"v": 2, "e": 0, "t": 0.5, "snap": "median"},
                         {"p": [0, 0.5], "q": [2, 0.5], "snap": None}])
    assert point_names(s) == [("C", "M"), ("M", "N")]


def test_parallel_segment_stays_parallel_when_numbers_are_entered():
    from airgeo.geometry.construct import build
    from airgeo.geometry.extra_lines import ends
    s = _tri()
    s["lines"] = [_seg(s, (370, 290), (488, 295))]
    new = build(s, {"AB": 500.0, "BC": 400.0, "CA": 300.0})
    (p, q), (a, b) = ends(new, new["lines"][0]), new["pts"][:2]
    assert (q[0] - p[0]) * (b[1] - a[1]) - (q[1] - p[1]) * (b[0] - a[0]) == pytest.approx(0, abs=1e-6)


def test_dragging_a_segment_end_snaps_to_the_midpoint_and_to_parallel():
    from airgeo.geometry.extra_lines import drag, ends, kind
    s = dict(TRI, lines=[{"p": [2, 0.3], "q": [1, 0.4], "snap": None}])
    line = drag(s, s["lines"][0], "q", (494, 292))                    # gần chỗ song song AB (490, 290)
    assert kind(s, line) == "parallel"
    p, q = ends(s, line)
    assert q == pytest.approx((490, 290))
    line = drag(s, line, "p", (356, 343))                             # gần trung điểm CA (350, 350)
    assert ends(s, line)[0] == pytest.approx((350, 350))
    line = drag(s, line, "q", (548, 352))                             # rồi trung điểm BC: đường trung bình
    assert kind(s, line) == "midline"


def test_drawing_a_midline_on_the_board_names_it(stroke):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(_tri())
    stroke(c, [p[:2] for p in _line((354, 352), (546, 347))])
    assert c.message == "Đường trung bình MN" and len(c.board.shapes[0]["lines"]) == 1


# ---- Công thức theo từng đường phụ ----
# TRI_345: A(300,500) B(600,500) C(600,100), AB 3, BC 4, CA 5, vuông tại B; cạnh 2 = CA (C -> A)


def _lf(lines, i, key, scale=100.0):
    from airgeo.geometry.line_formulas import line_formula
    return line_formula(dict(TRI_345, lines=lines), i, key, scale, "cm")[:3]


def test_altitude_to_the_hypotenuse_offers_the_right_triangle_formulas():
    from airgeo.geometry.line_formulas import options
    alt = [{"v": 1, "e": 2, "t": 0, "snap": "height"}]
    assert [k for k, _ in options(dict(TRI_345, lines=alt), 0)] == ["h_area", "h_py1", "h_py2", "h_sq", "h_leg",
                                                                      "h_prod"]
    assert _lf(alt, 0, "h_area") == ("S = ½ · CA · BH", "½ · 5 · 2.4", "6 cm²")
    assert _lf(alt, 0, "h_py1") == ("BH = √(BC² − CH²)", "√(4² − 3.2²)", "2.4 cm")
    assert _lf(alt, 0, "h_sq") == ("BH = √(CH · HA)", "√(3.2 · 1.8)", "2.4 cm")
    assert _lf(alt, 0, "h_leg") == ("BC = √(CH · CA)", "√(3.2 · 5)", "4 cm")
    assert _lf(alt, 0, "h_prod") == ("BH = BC · AB / CA", "4 · 3 / 5", "2.4 cm")
    assert _lf(alt, 0, "h_area", None) == ("S = ½ · CA · BH", None, None)


def test_altitude_in_a_triangle_without_a_right_angle_has_only_area_and_pythagoras():
    from airgeo.geometry.line_formulas import options
    s = dict(TRI, lines=[{"v": 2, "e": 0, "t": 0, "snap": "height"}])
    assert [k for k, _ in options(s, 0)] == ["h_area", "h_py1", "h_py2"]


def test_median_and_bisector_formulas():
    med = [{"v": 1, "e": 2, "t": 0.5, "snap": "median"}]
    assert _lf(med, 0, "m_len") == ("BM = √((2BC² + 2AB² − CA²) / 4)", "√((2 · 4² + 2 · 3² − 5²) / 4)", "2.5 cm")
    assert _lf(med, 0, "m_half") == ("BM = CA / 2", "5 / 2", "2.5 cm")
    bis = [{"v": 1, "e": 2, "t": 0, "snap": "bisector"}]
    assert _lf(bis, 0, "b_ratio") == ("CK / KA = BC / AB", "4 / 3", "1.33")
    assert _lf(bis, 0, "b_p") == ("CK = CA · BC / (BC + AB)", "5 · 4 / (4 + 3)", "2.86 cm")


def test_midline_and_thales_formulas():
    from airgeo.geometry.line_formulas import line_formula
    mid = [{"p": [0, 0.5], "q": [2, 0.5], "snap": None}]
    assert _lf(mid, 0, "mid") == ("MN = ½ · BC", "½ · 4", "2 cm")
    par = [{"p": [0, 2 / 3], "q": [2, 0.5], "snap": "parallel", "k": 1, "a": "p"}]   # MN // BC, AM = 2
    assert _lf(par, 0, "thales") == ("AM / AB = AN / AC", "2 / 3 = 3.33 / 5", "0.667")
    assert _lf(par, 0, "thales_len") == ("MN = BC · AM / AB", "4 · 2 / 3", "2.67 cm")
    lit = line_formula(dict(TRI_345, lines=par), 0, "thales_len", 100.0, "cm")[3]
    assert len(lit) == 3 and all(len(seg) == 2 for seg in lit)


# ---- Chọn 1 đường phụ: cột Tính thành các công thức của đường đó ----
ALT_C = {"v": 2, "e": 0, "t": 0, "snap": "height"}                    # CH, H(400, 500)


def test_pressing_a_line_selects_it_and_the_column_lists_its_formulas(press):
    c, sel = _selected(dict(TRI, lines=[ALT_C]))
    press(c, (404, 350))                                              # giữa đường cao CH
    assert sel.line_sel == 0 and [k for k, _ in sel.menu(c.board.get(1))] == ["h_area", "h_py1", "h_py2"]
    _press_menu(c, sel, "h_area", press)
    assert sel.line_show == "h_area"
    _press_menu(c, sel, "h_area", press)
    assert sel.line_show is None
    press(c, (560, 450))                                              # trong hình, xa đường: bỏ chọn đường
    assert sel.line_sel is None and sel.selected == 1
    assert [k for k, _ in sel.menu(c.board.get(1))] == ["angles", "perimeter", "area", "circum", "incircle"]


def test_dragging_a_segment_end_with_the_hand_moves_only_that_end(press):
    from airgeo.geometry.extra_lines import ends
    from airgeo.interaction.pointer import PointerEvent
    c, sel = _selected(dict(TRI, lines=[{"p": [2, 0.3], "q": [1, 0.4], "snap": None}]))
    c.dispatch(PointerEvent("down", (370, 290), 0.0))                 # đầu p trên CA
    c.dispatch(PointerEvent("move", (360, 320), 0.1))
    c.dispatch(PointerEvent("move", (353, 347), 0.2))                 # gần trung điểm CA: hít
    c.dispatch(PointerEvent("up", (353, 347), 0.3))
    s = c.board.get(1)
    p, q = ends(s, s["lines"][0])
    assert p == pytest.approx((350, 350)) and q == pytest.approx((580, 380)) and sel.line_sel == 0


def test_selected_line_shows_its_name_buttons_and_formula(monkeypatch):
    import airgeo.ui.render as render
    calls, real = [], render.put_text
    monkeypatch.setattr(render, "put_text", lambda img, lines, *a, **kw: (calls.append(" ".join(lines)),
                                                                          real(img, lines, *a, **kw))[1])
    buttons, real_b = [], render.draw_button
    monkeypatch.setattr(render, "draw_button", lambda img, rect, label, *a, **kw: (buttons.append(label),
                                                                                  real_b(img, rect, label, *a, **kw)))
    c, sel = _selected(dict(TRI, lines=[ALT_C]))
    sel.line_sel, sel.line_show = 0, "h_area"
    _frame(c)
    assert "Đường cao CH" in calls and "Diện tích" in buttons and "S = ½ · AB · CH = " in calls


def test_segments_are_drawn_with_their_marks():
    c, _ = _selected(dict(TRI, lines=[{"p": [2, 0.3], "q": [1, 0.5], "snap": "parallel", "k": 0, "a": "p"},
                                      {"p": [0, 0.5], "q": [2, 0.5], "snap": None}]))
    f = _frame(c)
    assert f[288:293, 420:440].any()                                  # MN // AB ở y = 290
    assert f[420:430, 420:430].any()                                  # đường trung bình từ (500,500) tới (350,350)


# ---- Cầm thân đường kéo đi: đoạn nối 2 cạnh trượt giữ hướng (dài / ngắn theo), đường từ đỉnh quay quanh đỉnh ----


def test_sliding_a_parallel_segment_keeps_it_parallel_and_it_grows_toward_the_base():
    from airgeo.geometry.extra_lines import ends, kind, slide
    s = dict(TRI, lines=[{"p": [2, 0.3], "q": [1, 0.5], "snap": "parallel", "k": 0, "a": "p"}])   # y = 290
    line = s["lines"][0]
    moved = slide(s, line, (430, 290), (430, 320))
    p, q = ends(s, moved)
    assert kind(s, moved) == "parallel" and p == pytest.approx((360, 320)) and q == pytest.approx((520, 320))
    assert kind(s, slide(s, line, (430, 290), (430, 346))) == "midline"         # gần trung điểm: hít
    assert slide(s, line, (430, 290), (430, 140)) is None                       # ra khỏi cạnh: không đi


def test_sliding_a_line_from_a_vertex_turns_it_about_the_vertex():
    from airgeo.geometry.extra_lines import slide
    s = dict(TRI, lines=[{"v": 2, "e": 0, "t": 0.6, "snap": None}])
    assert slide(s, s["lines"][0], (460, 350), (470, 400))["snap"] == "median"   # tia C -> (470,400) cắt AB ở (505,500)


def test_dragging_a_line_by_its_body_moves_the_line_not_the_shape():
    from airgeo.geometry.extra_lines import ends
    from airgeo.interaction.pointer import PointerEvent
    c, sel = _selected(dict(TRI, lines=[{"p": [0, 0.375], "q": [1, 0.8], "snap": "perp", "k": 0, "a": "p"}]))
    for kind_, pos, t in (("down", (452, 400), 0.0), ("move", (480, 400), 0.1), ("move", (530, 400), 0.2),
                          ("up", (530, 400), 0.3)):
        c.dispatch(PointerEvent(kind_, pos, t))
    s = c.board.get(1)
    p, q = ends(s, s["lines"][0])
    assert p == pytest.approx((528, 500)) and q == pytest.approx((528, 328)) and s["pts"] == TRI["pts"]
    assert sel.line_sel == 0
    c.do("undo")
    assert ends(c.board.get(1), c.board.get(1)["lines"][0])[0] == pytest.approx((450, 500))


# ---- Tắt Ngoại tiếp: hình về cỡ cũ ----


def test_turning_the_circumcircle_off_gives_the_shape_its_size_back(press):
    from airgeo.geometry.hit import bbox
    from airgeo.tools.select import STEPS
    wide = {"kind": "triangle", "pts": [(200.0, 520.0), (900.0, 520.0), (420.0, 450.0)]}
    c, sel = _selected(wide)
    c.board.fit(1, c.fit_box)
    size, scale = bbox(c.board.get(1)), c.board.scale
    _press_menu(c, sel, "circum", press)
    assert bbox(c.board.get(1))[2] - bbox(c.board.get(1))[0] < size[2] - size[0] - 50     # thu nhỏ
    for _ in range(STEPS):
        _press_menu(c, sel, "circum", press)
    assert "circum" not in sel.show
    assert bbox(c.board.get(1)) == pytest.approx(size) and c.board.scale == pytest.approx(scale)
    _press_menu(c, sel, "circum", press)
    _press_menu(c, sel, "incircle", press)                            # đổi sang Nội tiếp: cũng về cỡ cũ
    assert bbox(c.board.get(1)) == pytest.approx(size)



# ---- Chỉ hiện số đã nhập ----


def _entered(values):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(TRI_345, id=1, given=[]))              # hình vừa vẽ: chưa nhập gì
    p = c.panel
    p.open(c.board.get(1), "AB", c.board)
    p.values.update(values)
    assert p.submit(c.board, c.fit_box), p.error
    return c


def _texts(c, selected=True):
    from airgeo.ui.render import edge_labels
    return [t for _, t, _, _ in edge_labels(c.board.get(1), c.board.scale, "cm", selected)]


def test_only_numbers_the_user_entered_are_shown():
    from airgeo.geometry.formulas import formula
    c = _entered({"AB": "6"})
    assert _texts(c) == ["6", "?", "?"] and _texts(c, False) == ["6"]
    assert formula(c.board.get(1), "perimeter", c.board.scale, "cm")[1] is None      # chưa đủ số: chưa tính
    c.panel.open(c.board.get(1), "BC", c.board)
    assert c.panel.values == {"AB": "6", "BC": "", "CA": ""}          # ô chưa nhập không điền sẵn số từ hình vẽ
    c.panel.values["BC"] = "8"
    assert c.panel.submit(c.board, c.fit_box)                         # có tỉ lệ rồi vẫn được để trống ô
    assert _texts(c) == ["6", "8", "?"]
    c.panel.open(c.board.get(1), "CA", c.board)
    c.panel.values["CA"] = "10"
    assert c.panel.submit(c.board, c.fit_box)
    assert _texts(c) == ["6", "8", "10"]
    assert formula(c.board.get(1), "perimeter", c.board.scale, "cm") == ("P = AB + BC + CA", "6 + 8 + 10", "24 cm")


def test_angles_and_line_lengths_wait_for_all_numbers(monkeypatch):
    import airgeo.ui.render as render
    from airgeo.geometry.line_formulas import line_formula
    calls, real = [], render.put_text
    monkeypatch.setattr(render, "put_text", lambda img, lines, *a, **kw: (calls.append(" ".join(lines)),
                                                                          real(img, lines, *a, **kw))[1])
    c = _entered({"AB": "6"})
    s = c.board.get(1)
    s["lines"] = [{"v": 1, "e": 2, "t": 0, "snap": "height"}]
    c.do("select")
    sel = c.tools["select"]
    sel.selected, sel.show, sel.line_sel = 1, {"angles"}, 0
    _frame(c)
    assert not any("°" in t for t in calls)
    assert line_formula(s, 0, "h_area", c.board.scale, "cm")[1] is None


# ---- Góp ý: đường dựng đường tròn tách bạch với bán kính và đường phụ ----
def test_construction_lines_stop_at_the_center_and_radii_are_separate():
    from airgeo.geometry.circles import construction
    A, B, C = TRI_345["pts"]
    o, R, builds, radii = construction(TRI_345["pts"], "circum", 4)
    assert [s for s, _ in builds] == [(450, 500), (600, 300), (450, 300)]   # trung điểm 3 cạnh
    assert all(e == pytest.approx(o) for _, e in builds)                                  # dừng ở O, không kéo dài
    assert radii == [(o, A)] and math.dist(o, A) == pytest.approx(R)
    i, r, builds, radii = construction(TRI_345["pts"], "incircle", 4)
    assert [s for s, _ in builds] == [A, B, C] and all(e == pytest.approx(i) for _, e in builds)
    assert [tuple(round(x) for x in t) for _, t in radii] == [(500, 500), (600, 400), (420, 340)]    # 3 tiếp điểm
    assert len(construction(TRI_345["pts"], "incircle", 2)[2]) == 2 and not construction(TRI_345["pts"], "incircle", 2)[3]


def test_circumradius_goes_to_a_vertex_without_an_aux_line():
    from airgeo.geometry.circles import construction
    _, _, _, radii = construction(TRI_345["pts"], "circum", 4, avoid={0})
    assert radii[0][1] == TRI_345["pts"][1]


def test_aux_lines_fade_while_a_circle_is_being_built():
    from airgeo.ui.render import LINE_COLOR
    s = dict(TRI_345, lines=[{"v": 2, "e": 0, "t": 0.5, "snap": "median"}])     # C(600,100) -> M(450,500)
    c, sel = _selected(s)

    def pink(f):
        return (f[218:223, 553:558] == LINE_COLOR).all(-1).any()             # điểm (555, 220) trên CM
    assert pink(_frame(c))
    sel.show, sel.step = {"incircle"}, 2
    f = _frame(c)
    assert not pink(f) and f[218:223, 553:558].any()                          # vẫn thấy, nhưng mờ


@pytest.mark.parametrize("which, names", [("incircle", ("I", "r")), ("circum", ("O", "R"))])
def test_circle_letters_keep_clear_of_aux_lines(monkeypatch, which, names):
    import airgeo.ui.render as render
    from airgeo.geometry.extra_lines import ends
    from airgeo.geometry.hit import _segment_distance
    s = dict(TRI, lines=[{"v": 0, "e": 1, "t": 0.5, "snap": "bisector"}, {"v": 2, "e": 0, "t": 0.5, "snap": "height"}])
    c, sel = _selected(s, {which})
    sel.step = 4
    at, real = {}, render._value
    monkeypatch.setattr(render, "_value", lambda img, txt, center, *a: (at.setdefault(txt, center), real(img, txt, center, *a)))
    _frame(c)
    for name in names:
        assert min(_segment_distance(at[name], *ends(s, ln)) for ln in s["lines"]) > 20, name


# ---- Góp ý: tự phóng to / thu nhỏ hình (tay cầm góc), số đo cm giữ nguyên ----
def _zoom_drag(c, sel, stroke, factor):
    from airgeo.geometry.hit import bbox
    x0, y0, x1, y1 = bbox(c.board.get(1))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    h = sel.zoom_handle(c.board.get(1))
    to = (cx + (h[0] - cx) * factor, cy + (h[1] - cy) * factor)
    stroke(c, [h, ((h[0] + to[0]) / 2, (h[1] + to[1]) / 2), to])
    return (cx, cy), x1 - x0


@pytest.mark.parametrize("factor", [1.2, 0.7])
def test_zoom_handle_scales_the_shape_around_its_center_keeping_cm(stroke, factor):
    from airgeo.geometry.construct import current_lengths
    from airgeo.geometry.hit import bbox
    c, sel = _selected(TRI)
    cm = {k: v / c.board.scale for k, v in current_lengths(c.board.get(1)).items()}
    (cx, cy), w = _zoom_drag(c, sel, stroke, factor)
    x0, y0, x1, y1 = bbox(c.board.get(1))
    assert (x1 - x0) / w == pytest.approx(factor, rel=0.02)
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((cx, cy))
    assert {k: v / c.board.scale for k, v in current_lengths(c.board.get(1)).items()} == pytest.approx(cm)
    assert sel.selected == 1 and c.board._history                          # vẫn chọn hình, U lấy lại cỡ cũ


def test_zoom_stays_inside_the_board_and_not_too_small(stroke):
    from airgeo.geometry.hit import bbox
    c, sel = _selected(TRI)
    _zoom_drag(c, sel, stroke, 3.0)
    x0, y0, x1, y1 = bbox(c.board.get(1))
    assert x0 >= 0 and y0 >= sel.top and x1 <= sel.menu_x and y1 <= sel.height
    _zoom_drag(c, sel, stroke, 0.05)
    x0, y0, x1, y1 = bbox(c.board.get(1))
    assert max(x1 - x0, y1 - y0) >= 119


def test_circle_zooms_too(stroke):
    c, sel = _selected({"kind": "circle", "pts": [], "center": (500.0, 350.0), "radius": 100.0})
    _zoom_drag(c, sel, stroke, 1.5)
    assert c.board.get(1)["radius"] == pytest.approx(150, rel=0.03)


def test_zoom_handle_is_drawn_apart_from_the_rotation_handle():
    from airgeo.ui.render import SELECT_COLOR
    c, sel = _selected(TRI)
    h, rot = sel.zoom_handle(c.board.get(1)), sel.handle(c.board.get(1))
    assert math.dist(h, rot) > 70
    f = _frame(c)
    x, y = int(h[0]), int(h[1])
    assert (f[y - 21:y + 22, x - 21:x + 22] == SELECT_COLOR).all(-1).any()


@pytest.mark.parametrize("shape", [TRI, {"kind": "rect", "pts": [(350.0, 450.0), (650.0, 450.0), (650.0, 250.0),
                                                                  (350.0, 250.0)]}])
def test_zoom_handle_does_not_cover_a_vertex_letter(shape):
    c, sel = _selected(shape)
    _frame(c)                                                                 # render ghi sel.avoid như app
    h = sel.zoom_handle(c.board.get(1))
    assert all(math.dist(h, p) > 60 for p in shape["pts"])


# ---- Góp ý: đường trong hình vuông / chữ nhật ----
# SQ: A(300,500) B(600,500) C(600,200) D(300,200), cạnh 3 cm (100 px/cm); R43: AB 4, BC 3
SQ = {"kind": "rect", "pts": [(300.0, 500.0), (600.0, 500.0), (600.0, 200.0), (300.0, 200.0)], "id": 1}
R43 = {"kind": "rect", "pts": [(300.0, 500.0), (700.0, 500.0), (700.0, 200.0), (300.0, 200.0)], "id": 1}


def _rf(shape, lines, key):
    from airgeo.geometry.line_formulas import line_formula
    return line_formula(dict(shape, lines=lines), 0, key, 100.0, "cm")[:3]


def test_stroke_from_a_corner_to_the_opposite_corner_is_a_diagonal(stroke):
    from airgeo.geometry.extra_lines import describe, ends
    s = dict(SQ)
    line = _seg(s, (306, 494), (592, 212))
    s["lines"] = [line]
    assert line["snap"] == "diagonal" and describe(s, 0) == "Đường chéo AC"
    assert tuple(map(round, ends(s, line)[1])) == (600, 200)
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(SQ))
    stroke(c, [p[:2] for p in _line((594, 494), (308, 206))])              # B -> D
    assert c.message == "Đường chéo BD"


def test_square_diagonal_formulas():
    from airgeo.geometry.line_formulas import options
    d = [{"v": 0, "e": 1, "t": 1.0, "snap": "diagonal"}]
    assert [k for k, _ in options(dict(SQ, lines=d), 0)] == ["d_py", "d_sq", "d_area"]
    assert _rf(SQ, d, "d_py") == ("AC = √(AB² + BC²)", "√(3² + 3²)", "4.24 cm")
    assert _rf(SQ, d, "d_sq") == ("AC = AB · √2", "3 · √2", "4.24 cm")
    assert _rf(SQ, d, "d_area") == ("S = AC² / 2", "(3√2)² / 2", "9 cm²")


def test_rectangle_diagonal_is_pythagoras_only():
    from airgeo.geometry.line_formulas import options
    d = [{"v": 0, "e": 1, "t": 1.0, "snap": "diagonal"}]
    assert [k for k, _ in options(dict(R43, lines=d), 0)] == ["d_py"]
    assert _rf(R43, d, "d_py") == ("AC = √(AB² + BC²)", "√(4² + 3²)", "5 cm")


def test_segment_joining_midpoints_of_two_adjacent_sides_is_half_the_diagonal():
    from airgeo.geometry.extra_lines import describe, kind
    s = dict(SQ)
    line = _seg(s, (452, 497), (597, 352))                                   # trung điểm AB, BC
    s["lines"] = [line]
    assert kind(s, line) == "midline" and describe(s, 0) == "Đường trung bình MN"
    assert _rf(SQ, [line], "mid") == ("MN = ½ · AC = ½ · √(AB² + BC²)", "½ · √(3² + 3²)", "2.12 cm")


def test_segment_joining_midpoints_of_opposite_sides_of_a_rectangle_equals_the_other_side():
    mid = [{"p": [0, 0.5], "q": [2, 0.5], "snap": None}]                     # trung điểm AB, CD
    assert _rf(R43, mid, "mid") == ("MN = BC", "3", "3 cm")


def test_diagonal_end_reuses_the_vertex_letter_and_is_not_labelled_twice(monkeypatch):
    import airgeo.ui.render as render
    from airgeo.geometry.extra_lines import point_names
    s = dict(SQ, lines=[{"v": 0, "e": 1, "t": 1.0, "snap": "diagonal"}])
    assert point_names(s) == [("A", "C")]
    calls, real = [], render._value
    monkeypatch.setattr(render, "_value", lambda img, txt, *a: (calls.append(txt), real(img, txt, *a)))
    render.draw_lines(np.zeros((720, 1280, 3), np.uint8), s)
    assert "C" not in calls
