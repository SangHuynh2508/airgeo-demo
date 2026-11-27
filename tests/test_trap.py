"""Hình thang (góp ý giảng viên 7): nhận dạng, nắn (vuông / cân), tên, ô nhập AB, CD, h, công thức, nhãn."""
import math

import numpy as np
import pytest

from airgeo.config import Config
from airgeo.document.board import make_shape
from airgeo.geometry.construct import build, current_lengths, field_names
from airgeo.geometry.formulas import formula
from airgeo.geometry.hit import contains
from airgeo.geometry.measure import measure
from airgeo.geometry.shapes import shape_name
from airgeo.interaction.controller import Controller

TRAP = {"kind": "trap", "pts": [(200.0, 500.0), (700.0, 500.0), (560.0, 300.0), (260.0, 300.0)], "id": 1}
RIGHT = {"kind": "trap", "pts": [(200.0, 500.0), (700.0, 500.0), (560.0, 300.0), (200.0, 300.0)], "id": 1}


def _stroke(corners, n=12, start=0):
    """Nét kín đi qua các góc (bắt đầu ở góc start, như vẽ tay), có răng cưa nhỏ."""
    c = corners[start:] + corners[:start]
    pts = [(a[0] + (b[0] - a[0]) * k / n + (k % 2) * 1.5, a[1] + (b[1] - a[1]) * k / n - (k % 3) * 1.0)
           for a, b in zip(c, c[1:] + c[:1]) for k in range(n)] + [c[0]]
    return [(x, y, i * 0.01) for i, (x, y) in enumerate(pts)]


def _parallel(p, q, r, s, tol=1e-6):
    return abs((q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0])) <= tol * math.dist(p, q) * math.dist(r, s)


def test_one_parallel_pair_is_a_trapezoid_named_with_a_bottom_left():
    s = make_shape(_stroke([(350, 300), (650, 306), (700, 500), (200, 500)], start=2))   # đáy trên lệch ~1.1°
    assert s["kind"] == "trap"
    a, b, c, d = s["pts"]
    assert a[1] > d[1] and b[1] > c[1] and a[0] < b[0] and d[0] < c[0]              # A trái-dưới ... D trái-trên
    assert _parallel(a, b, d, c)                                                     # 2 đáy song song tuyệt đối
    assert shape_name(s) == "Hình thang"


def test_rectangles_and_squares_are_not_taken_by_the_trapezoid():
    for corners in ([(200, 200), (700, 200), (700, 450), (200, 450)], [(300, 200), (520, 205), (518, 420), (298, 418)]):
        assert make_shape(_stroke(corners))["kind"] == "rect"


def test_near_right_leg_and_near_equal_legs_are_tidied():
    s = make_shape(_stroke([(200, 500), (700, 500), (560, 300), (206, 300)]))        # cạnh AD lệch ~1.7°
    assert s["kind"] == "trap" and measure(s)["angles"][0] == pytest.approx(90)
    assert shape_name(s) == "Hình thang vuông"
    s = make_shape(_stroke([(200, 500), (700, 500), (575, 300), (335, 300)]))        # 2 cạnh bên lệch ~2%
    a, b, c, d = s["pts"]
    assert math.dist(a, d) == pytest.approx(math.dist(b, c)) and shape_name(s) == "Hình thang cân"


def test_fields_are_bases_and_height():
    assert field_names("trap") == ["AB", "CD", "h"]
    assert current_lengths(TRAP) == pytest.approx({"AB": 500, "CD": 300, "h": 200})


def test_build_keeps_top_base_offset_or_right_angle():
    new = build(TRAP, {"AB": 600.0, "CD": 200.0, "h": 300.0})
    a, b, c, d = new["pts"]
    assert current_lengths(new) == pytest.approx({"AB": 600, "CD": 200, "h": 300}) and _parallel(a, b, d, c)
    # tâm đáy trên lệch trái 40 / 500 đáy dưới -> giữ tỉ lệ: lệch 48 / 600
    assert ((d[0] + c[0]) / 2 - (a[0] + b[0]) / 2) == pytest.approx(-48)
    new = build(RIGHT, {"AB": 400.0, "CD": 300.0, "h": 250.0})
    assert measure(new)["angles"][0] == pytest.approx(90) and shape_name(new) == "Hình thang vuông"
    with pytest.raises(ValueError):
        build(TRAP, {"AB": 300.0, "CD": 300.0, "h": 200.0})                          # 2 đáy bằng nhau: hình bình hành


def test_angles_sum_to_360_and_inside_is_hit():
    assert sum(measure(TRAP)["angles"]) == pytest.approx(360)
    assert contains((450, 400), TRAP) and not contains((220, 320), TRAP)


def test_formulas():
    assert formula(TRAP, "perimeter", 100.0, "cm") == ("P = AB + BC + CD + DA", "5 + 2.44 + 3 + 2.09", "12.53 cm")
    assert formula(TRAP, "area", 100.0, "cm") == ("S = ½ · (AB + CD) · h", "½ · (5 + 3) · 2", "8 cm²")


def test_labels_on_all_edges_and_a_pressable_height(press):
    from airgeo.ui.render import edge_labels
    assert [(f, t) for f, t, _, _ in edge_labels(TRAP, 100.0, "cm")] == [("AB", "5"), (None, "2.44"), ("CD", "3"),
                                                                        (None, "2.09")]
    assert [(f, t) for f, t, _, _ in edge_labels(TRAP, None, "cm", selected=True)] == [("AB", "?"), ("CD", "?"),
                                                                                       ("h", "h = ?")]
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(TRAP))
    c.board.scale = 100.0
    c.do("select")
    c.tools["select"].selected = 1
    *_, (f, t, pos, _) = edge_labels(c.board.get(1), 100.0, "cm", selected=True)
    assert (f, t) == ("h", "h = 2")
    press(c, pos)
    assert c.panel.is_open and c.panel.focus == "h"


def test_area_lights_both_bases_and_angles_use_hats(monkeypatch):
    import airgeo.ui.render as render
    from airgeo.ui.render import AREA_COLOR, draw_tool_overlay
    calls, real = [], render.put_text

    def spy(img, lines, org, size=20, color=(255, 255, 255), bold=False, **kw):
        calls.append(" ".join(lines))
        return real(img, lines, org, size, color, bold)
    monkeypatch.setattr(render, "put_text", spy)
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(TRAP))
    c.board.scale = 100.0
    c.do("select")
    sel = c.tools["select"]
    sel.selected, sel.show = 1, {"angles", "area"}
    f = np.zeros((720, 1280, 3), np.uint8)
    draw_tool_overlay(f, c)
    assert tuple(f[500, 450]) == AREA_COLOR and tuple(f[300, 410]) == AREA_COLOR      # đáy AB, CD
    assert tuple(f[400, 630]) != AREA_COLOR                                          # cạnh bên BC
    angles = [s for s in calls if s.endswith("°")]
    assert len(angles) == 4 and sum(float(s[:-1]) for s in angles) == pytest.approx(360)
    assert {"A", "B", "C", "D"} <= set(calls)
    assert "h = 2" in calls and "S = ½ · (AB + CD) · h = " in calls



def test_sideways_trapezoid_keeps_its_size():
    from airgeo.geometry.shapes import _trap
    pts = _trap([(300.0, 100.0), (302.0, 500.0), (600.0, 380.0), (603.0, 220.0)])   # 2 đáy gần dọc, ngược chiều
    assert measure({"kind": "trap", "pts": pts})["area"] > 0.9 * (400 + 160) / 2 * 300


def test_slightly_skewed_rectangle_stays_a_rectangle():
    # cạnh phải lệch 15° (tay run), cặp trên / dưới song song: chưa đủ rõ để là hình thang
    assert make_shape(_stroke([(200, 200), (600, 200), (654, 450), (200, 450)]))["kind"] == "rect"
