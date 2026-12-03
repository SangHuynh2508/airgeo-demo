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
