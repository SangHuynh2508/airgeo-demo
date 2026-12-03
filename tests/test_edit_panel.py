"""Bàn phím số nhập số đo (góp ý giảng viên 6): 3x4 phím + OK / Hủy bên phải, gần trong suốt, số đang gõ hiện
ngay trên cạnh."""
from types import SimpleNamespace

import numpy as np
import pytest

from airgeo.config import Config
from airgeo.document.board import Board
from airgeo.geometry.measure import polygon_metrics
from airgeo.interaction.controller import Controller
from airgeo.interaction.edit_panel import KEYS, EditPanel
from airgeo.interaction.pointer import PointerEvent as E

BOX = (110, 110, 1010, 610)
TRI = {"kind": "triangle", "pts": [(490.0, 450.0), (790.0, 450.0), (640.0, 250.0)]}   # AB 300, BC = CA = 250 px


def _setup(scale=None, unit="cm", W=1280, H=720):
    board = Board()
    board.shapes.append(dict(TRI, raw=[], id=1))
    board.scale, board.unit = scale, unit
    panel = EditPanel(Config(), W, H)
    panel.open(board.shapes[0], "AB", board)
    return board, panel, SimpleNamespace(board=board, fit_box=BOX)


def _center(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def _fill(panel, values):
    for f, v in values.items():
        panel.focus_field(f)
        for ch in v:
            panel.type(ch)


def _press(panel, ctl, name):
    pos = _center(panel.key_rects[name])
    panel.on_event(E("down", pos, 0.0), ctl)
    panel.on_event(E("up", pos, 0.1), ctl)


def test_open_without_scale_is_empty_and_with_scale_prefilled():
    _, p, _ = _setup()
    assert p.values == {"AB": "", "BC": "", "CA": ""} and p.focus == "AB"
    _, p, _ = _setup(scale=50.0, unit="cm")
    assert p.values == {"AB": "6", "BC": "5", "CA": "5"}


def test_keypad_has_digits_dot_back_ok_cancel():
    _, p, _ = _setup()
    assert KEYS == ["7", "8", "9", "4", "5", "6", "1", "2", "3", ".", "0", "<-"]
    assert set(p.key_rects) == set(KEYS) | {"ok", "cancel"}


def test_keys_type_into_the_focused_field_replacing_prefill():
    _, p, ctl = _setup(scale=50.0)
    for k in ("1", "2", "<-", "5", ".", ".", "5"):
        _press(p, ctl, k)
    assert p.values["AB"] == "15.5" and p.values["BC"] == "5"


def test_ok_builds_3_4_5_and_enlarges_into_box():
    board, p, ctl = _setup()
    _fill(p, {"AB": "3", "BC": "4", "CA": "5"})
    _press(p, ctl, "ok")
    assert not p.is_open
    m = polygon_metrics(board.shapes[0]["pts"])
    assert m["angles"][1] == pytest.approx(90) and m["sides"][0] / board.scale == pytest.approx(3)


def test_cancel_closes_without_changing_the_shape():
    board, p, ctl = _setup()
    before = list(board.shapes[0]["pts"])
    _press(p, ctl, "9")
    _press(p, ctl, "cancel")
    assert not p.is_open and board.shapes[0]["pts"] == before and board.scale is None


def test_errors_keep_panel_open():
    board, p, ctl = _setup()
    p.submit(board, BOX)
    assert p.is_open and p.error == "Chưa nhập số nào"
    _fill(p, {"AB": "10", "BC": "3", "CA": "4"})
    p.submit(board, BOX)
    assert p.is_open and p.error.startswith("AB phải nhỏ hơn BC + CA")
    board, p, ctl = _setup(scale=50.0)
    p.focus_field("BC")
    _press(p, ctl, "<-")
    assert p.submit(board, BOX)                     # xóa trống 1 ô: được, ô đó thành chưa nhập (không hiện số)
    assert board.shapes[0]["given"] == ["AB", "CA"]


def test_scale_from_first_entered_field_keeps_ratio_of_blank_ones():
    board, p, ctl = _setup()
    _fill(p, {"AB": "6"})
    p.submit(board, BOX)
    m = polygon_metrics(board.shapes[0]["pts"])["sides"]
    assert m[0] / board.scale == pytest.approx(6) and m[1] / board.scale == pytest.approx(5)


def test_undo_after_ok_restores_shape_and_scale():
    board, p, ctl = _setup()
    before = list(board.shapes[0]["pts"])
    _fill(p, {"AB": "3", "BC": "4", "CA": "5"})
    p.submit(board, BOX)
    board.undo()
    assert board.shapes[0]["pts"] == before and board.scale is None


def test_submit_after_shape_deleted_closes_panel():
    board, p, _ = _setup()
    board.shapes = []
    assert not p.submit(board, BOX) and not p.is_open


def test_errors_use_readable_field_names():
    board = Board()
    board.shapes.append({"kind": "rect", "pts": [(100.0, 100.0), (400.0, 100.0), (400.0, 300.0), (100.0, 300.0)],
                         "raw": [], "id": 1})
    board.scale = 50.0
    p = EditPanel(Config(), 1280, 720)
    p.open(board.shapes[0], "dai", board)
    p.values["dai"] = "0"
    p.submit(board, BOX)
    assert p.error == "Số đo dài không hợp lệ"


@pytest.mark.parametrize("W,H", [(1280, 720), (640, 480)])
def test_keypad_fits_frame_on_the_right_and_stays_reachable(W, H):
    _, p, _ = _setup(W=W, H=H)
    rects = list(p.key_rects.values())
    for x0, y0, x1, y1 in rects:
        assert 0 <= x0 < x1 <= W and Config().toolbar_height <= y0 < y1 <= 0.6 * H   # tay không hạ sát mép dưới
    for i, a in enumerate(rects):                                                      # phím không chồng nhau
        assert not any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3] for b in rects[i + 1:])
    assert min(r[0] for r in rects) > W / 2                                            # bên phải, chỗ cột Tính
    assert min(r[2] - r[0] for r in rects) >= 44 if H < 600 else 70                    # phím đủ to để áp 2 ngón


def _ctl_with_open_panel(press):
    from airgeo.ui.render import edge_labels
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append(dict(TRI, raw=[], id=1))
    c.do("select")
    c.tools["select"].selected = 1

    def label(f):
        return next(p for g, _, p, _ in edge_labels(c.board.get(1), c.board.scale, "cm", True) if g == f)
    press(c, label("AB"))
    assert c.panel.is_open and c.panel.focus == "AB"
    return c, label


def test_pressing_another_edge_number_switches_field_and_elsewhere_does_nothing(press):
    c, label = _ctl_with_open_panel(press)
    press(c, label("CA"))
    assert c.panel.is_open and c.panel.focus == "CA"
    press(c, (300, 650))                                   # chỗ trống: bàn phím vẫn mở
    assert c.panel.is_open and c.panel.focus == "CA"


def test_open_keypad_takes_two_finger_presses_everywhere(press):
    c, _ = _ctl_with_open_panel(press)
    assert c.gesture_for((400, 400)) == "two_finger" == c.gesture_for(_center(c.panel.key_rects["5"]))


def test_keys_are_see_through_and_errors_show_below():
    from airgeo.ui.edit_panel import draw_edit_panel
    _, p, _ = _setup()
    p.error = "Chưa nhập số nào"
    frame = np.full((720, 1280, 3), 200, np.uint8)
    draw_edit_panel(frame, p, "cm", None)
    x0, y0, x1, y1 = (int(v) for v in p.key_rects["7"])
    assert tuple(frame[y0 + 8, x0 + 8]) == (150, 150, 150)          # video tối nhẹ x0.75, không phủ đen
    gx = int(p.key_rects["8"][0]) - 3                                # khe giữa 2 phím: video giữ nguyên
    assert tuple(frame[y0 + 30, gx]) == (200, 200, 200)
    bottom = int(max(r[3] for r in p.key_rects.values()))
    assert (frame[bottom + 4:bottom + 40, x0:] != 200).any()         # dòng lỗi dưới bàn phím


def test_measure_column_hides_and_edited_edge_lights_up_while_typing(press, monkeypatch):
    import airgeo.ui.render as render
    from airgeo.ui.render import PRESS_COLOR, draw_tool_overlay
    c, _ = _ctl_with_open_panel(press)
    calls, real = [], render.draw_button
    monkeypatch.setattr(render, "draw_button", lambda img, rect, label, **kw: calls.append(label))
    frame = np.zeros((720, 1280, 3), np.uint8)
    draw_tool_overlay(frame, c)
    assert calls == []                                               # cột Tính ẩn: bàn phím nằm chỗ đó
    assert tuple(frame[450, 600]) == PRESS_COLOR                     # cạnh AB đang sửa sáng vàng


def test_hand_is_drawn_after_the_keypad():
    import inspect
    from airgeo import app
    src = inspect.getsource(app)
    assert src.index("draw_edit_panel(frame") < src.index("draw_hand(frame")



def test_fitted_shape_and_its_labels_stay_clear_of_the_keypad():
    from airgeo.ui.render import edge_labels, vertex_labels
    c = Controller(Config(), 1280, 720)
    c.board.shapes.append({"kind": "triangle", "pts": [(100.0, 500.0), (700.0, 500.0), (700.0, 200.0)], "id": 1})
    c.board.fit(1, c.fit_box)
    s = c.board.get(1)
    left = min(r[0] for r in c.panel.key_rects.values())
    rects = vertex_labels(np.zeros((720, 1280, 3), np.uint8), s)
    rects += [(x - hw, y - hh, x + hw, y + hh) for _, _, (x, y), (hw, hh) in edge_labels(s, None, "cm", True)]
    assert max(r[2] for r in rects) < left
