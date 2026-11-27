"""Vẽ bàn phím số nhập số đo (logic ở interaction/edit_panel.py). Phím gần trong suốt (video chỉ tối nhẹ trong ô
phím): giáo viên vẫn thấy hình, bàn tay và con trỏ phía sau; số đang gõ hiện ngay trên cạnh (render.edge_labels)."""
import cv2
import numpy as np

from airgeo.geometry.construct import FIELD_LABELS
from airgeo.ui.render import AREA_COLOR, BUTTON_EDGE, BUTTON_HOVER, _label_chip
from airgeo.ui.text import put_text, text_size

KEY_LABELS = {"<-": "←", "cancel": "Hủy", "ok": "OK"}
ERROR_COLOR = (90, 90, 255)


def _key(img, rect, label, hover, primary):
    x0, y0, x1, y1 = (int(v) for v in rect)
    roi = img[y0:y1, x0:x1]
    roi[:] = (roi * 0.75).astype(np.uint8)
    edge = BUTTON_HOVER if hover else AREA_COLOR if primary else BUTTON_EDGE      # OK xanh lá, trỏ vào: vàng
    cv2.rectangle(img, (x0, y0), (x1, y1), edge, 3 if hover or primary else 2, cv2.LINE_AA)
    size = int(min(y1 - y0, x1 - x0) * (0.32 if len(label) > 1 else 0.5))
    w, h = text_size([label], size, True)
    org = ((x0 + x1 - w) // 2, (y0 + y1 - h) // 2)
    put_text(img, [label], (org[0] + 2, org[1] + 2), size, (0, 0, 0), True)    # bóng tối: đọc được trên tường sáng
    put_text(img, [label], org, size, (255, 255, 255), True)


def draw_edit_panel(img, panel, unit, cursor):
    """cursor: vị trí con trỏ để viền phím đang trỏ vào, None nếu không thấy tay."""
    hover = panel.hit(cursor) if cursor is not None else None
    _label_chip(img, [f"Nhập {FIELD_LABELS.get(panel.focus, panel.focus)} ({unit})"], panel.title_pos, 24, bold=True)
    for name, r in panel.key_rects.items():
        _key(img, r, KEY_LABELS.get(name, name), hover == name, name == "ok")
    if panel.error:
        _label_chip(img, [panel.error], (panel.error_pos[0] + 10, panel.error_pos[1] + 6), 22, bold=True,
                    color=ERROR_COLOR)
