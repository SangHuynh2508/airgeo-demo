"""Số đo ghi thẳng trên cạnh, chữ đỉnh, ký hiệu góc Â = 60° (góp ý giảng viên 2, 3, 4)."""
import math

import numpy as np

from airgeo.config import Config
from airgeo.geometry.hit import contains, distance_to_shape
from airgeo.interaction.controller import Controller

TRI = {"kind": "triangle", "pts": [(0.0, 0.0), (300.0, 0.0), (0.0, 400.0)]}          # tỉ lệ 100: AB 3, BC 5, CA 4
BIG = {"kind": "triangle", "pts": [(300.0, 500.0), (700.0, 500.0), (300.0, 200.0)]}  # vuông A, B ~37°, C ~53°
RECT = {"kind": "rect", "pts": [(100.0, 100.0), (550.0, 100.0), (550.0, 400.0), (100.0, 400.0)]}


def _texts(s, scale, **kw):
    from airgeo.ui.render import edge_labels
    return [(f, t) for f, t, _, _ in edge_labels(s, scale, "cm", **kw)]


def _spy(monkeypatch):
    import airgeo.ui.render as render
    calls, real = [], render.put_text

    def spy(img, lines, org, size=20, color=(255, 255, 255), bold=False, **kw):
        calls.append(" ".join(lines))
        return real(img, lines, org, size, color, bold)
    monkeypatch.setattr(render, "put_text", spy)
    return calls


def _board(shape, tool="draw", show=()):
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(shape, id=1))
    c.board.scale = 100.0
    c.do(tool)
    if tool == "select":
        c.tools["select"].selected, c.tools["select"].show = 1, set(show)
    return c


def test_edges_show_plain_numbers_without_names_or_units():
    assert _texts(TRI, 100.0) == [("AB", "3"), ("BC", "5"), ("CA", "4")]
    assert _texts(RECT, 50.0) == [("dai", "9"), ("rong", "6"), ("dai", "9"), ("rong", "6")]     # đủ 4 cạnh
    assert _texts({"kind": "circle", "pts": [], "center": (300.0, 300.0), "radius": 100.0}, 50.0) == [("r", "2")]


def test_number_sits_beside_the_middle_of_its_edge_outside_the_shape():
    from airgeo.ui.render import edge_labels
    pts = BIG["pts"]
    for i, (f, t, (x, y), (hw, hh)) in enumerate(edge_labels(BIG, 100.0, "cm")):
        a, b = pts[i], pts[(i + 1) % 3]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        assert not contains((x, y), BIG) and math.dist((x, y), mid) <= max(hw, hh) + 20, (f, (x, y), mid)
        assert distance_to_shape((x, y), BIG) >= min(hw, hh), f          # viên không đè lên nét cạnh


def test_without_scale_only_the_selected_shape_shows_question_marks():
    assert _texts(TRI, None) == []
    assert _texts(TRI, None, selected=True) == [("AB", "?"), ("BC", "?"), ("CA", "?")]


def test_value_being_typed_shows_on_its_edge():
    assert _texts(TRI, 100.0, editing=("BC", {"BC": "7"})) == [("AB", "3"), ("BC", "7_"), ("CA", "4")]
    assert _texts(TRI, None, selected=True, editing=("AB", {"AB": ""})) == [("AB", "_"), ("BC", "?"), ("CA", "?")]


def test_numbers_and_letters_stay_on_the_board_when_not_selected(monkeypatch):
    from airgeo.ui.render import draw_tool_overlay
    calls = _spy(monkeypatch)
    draw_tool_overlay(np.zeros((720, 1280, 3), np.uint8), _board(BIG))      # công cụ Vẽ, không chọn hình
    assert {"4", "5", "3", "A", "B", "C"} <= set(calls)


def test_angles_keep_vertex_letters_and_write_the_number_in_the_angle(monkeypatch):
    from airgeo.ui.render import draw_tool_overlay
    calls = _spy(monkeypatch)
    draw_tool_overlay(np.zeros((720, 1280, 3), np.uint8), _board(BIG, "select", {"angles"}))
    assert {"A", "B", "C", "37°", "53°"} <= set(calls)                         # bật Góc: chữ đỉnh vẫn A B C
    assert "90°" not in calls                                                   # góc vuông: ô vuông đủ, không ghi số
    assert not any(" = " in s and "°" in s for s in calls)


def test_angle_number_sits_inside_the_angle_when_it_fits():
    from airgeo.ui.render import angle_values
    out = angle_values(np.zeros((720, 1280, 3), np.uint8), BIG)
    assert [t for t, _, _ in out] == ["37°", "53°"]
    for t, (x0, y0, x1, y1), outside in out:
        assert not outside and all(contains(p, BIG) for p in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))), t


def test_narrow_angle_number_goes_outside_with_a_dashed_leader():
    from airgeo.ui.render import angle_values, vertex_labels
    thin = {"kind": "triangle", "pts": [(200.0, 400.0), (420.0, 400.0), (420.0, 360.0)]}   # A ~10°, cạnh BC 40 px
    img = np.zeros((720, 1280, 3), np.uint8)
    letters = vertex_labels(img, thin)
    out = angle_values(img, thin, letters)
    (t, (x0, y0, x1, y1), outside), = [o for o in out if o[0] == "10°"]
    assert outside and not any(contains(p, thin) for p in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)))
    assert not any(a[0] < x1 and x0 < a[2] and a[1] < y1 and y0 < a[3] for a in letters)   # không đè chữ đỉnh


def test_numbers_and_letters_have_no_dark_plate():
    from airgeo.ui.render import draw_labels, edge_labels
    img = np.full((720, 1280, 3), 128, np.uint8)
    draw_labels(img, BIG, 100.0, "cm")
    for _, _, (x, y), (hw, hh) in edge_labels(BIG, 100.0, "cm"):
        assert tuple(img[int(y - hh + 2), int(x - hw + 2)]) == (128, 128, 128)      # góc viên: video giữ nguyên


def test_vertex_labels_do_not_cover_the_shape():
    from airgeo.ui.render import vertex_labels
    for x0, y0, x1, y1 in vertex_labels(np.zeros((720, 1280, 3), np.uint8), BIG):
        assert distance_to_shape(((x0 + x1) / 2, (y0 + y1) / 2), BIG) >= min(x1 - x0, y1 - y0) / 2 - 2
        assert not contains(((x0 + x1) / 2, (y0 + y1) / 2), BIG)


def test_pressing_a_number_opens_the_panel_for_that_edge(press):
    from airgeo.ui.render import edge_labels
    for shape, i, field in ((BIG, 1, "BC"), (RECT, 2, "dai")):              # chữ nhật: cạnh dưới cũng là "dài"
        c = _board(shape, "select")
        _, _, (x, y), _ = edge_labels(c.board.get(1), 100.0, "cm", selected=True)[i]
        press(c, (x, y))
        assert c.panel.is_open and c.panel.focus == field, field



def test_labels_stay_inside_the_frame_on_every_side(press):
    from airgeo.ui.render import edge_labels
    low = {"kind": "rect", "pts": [(700.0, 520.0), (1270.0, 520.0), (1270.0, 718.0), (700.0, 718.0)]}
    for f, t, (x, y), (hw, hh) in edge_labels(low, 100.0, "cm", frame=(1280, 720)):
        assert hw <= x <= 1280 - hw and hh <= y <= 720 - hh, (f, x, y)
    tri = {"kind": "triangle", "pts": [(300.0, 718.0), (700.0, 718.0), (500.0, 500.0)]}   # kéo xuống sát đáy
    c = _board(tri, "select")
    _, _, (x, y), _ = edge_labels(c.board.get(1), 100.0, "cm", selected=True, frame=(1280, 720))[0]
    press(c, (x, y))
    assert c.panel.is_open and c.panel.focus == "AB"


def test_values_typed_in_other_fields_stay_on_their_edges():
    assert _texts(TRI, 100.0, editing=("BC", {"AB": "6", "BC": "", "CA": "4"})) == [("AB", "6"), ("BC", "_"), ("CA", "4")]
    assert _texts(TRI, None, selected=True, editing=("CA", {"AB": "6", "BC": "", "CA": "5"})) == [
        ("AB", "6"), ("BC", "?"), ("CA", "5_")]
