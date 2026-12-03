"""Công cụ Vẽ: chụm = vẽ, nhả = kết thúc nét (nhận dạng trong Board.add_stroke).

Cột "Vẽ hình" bên phải (chỗ cột Tính, áp 2 ngón để bấm): chọn trước loại tứ giác – Tự nhận / Hình vuông /
Chữ nhật / Hình thang. Đã chọn thì nét kín nào cũng ép về loại đó (recognize want); giữ tới khi đổi."""
from airgeo.geometry.extra_lines import NAMES, foot_names, from_stroke
from airgeo.tools.select import MENU_GAP, MENU_H, MENU_W

KINDS = {"auto": "Tự nhận", "square": "Hình vuông", "rect": "Chữ nhật", "trap": "Hình thang"}


class DrawTool:
    def __init__(self, menu_x=None, menu_y=None):
        self.cur = None     # nét đang vẽ: [(x_filt, y_filt, t)]
        self.kind = "auto"  # loại hình chọn trước khi vẽ
        self.menu_x, self.menu_y = menu_x, menu_y

    def menu(self):
        """[(loại, (x0, y0, x1, y1))] – nút cột "Vẽ hình", cùng chỗ cột Tính của công cụ Chọn."""
        if self.menu_x is None:
            return []
        return [(k, (self.menu_x, self.menu_y + i * (MENU_H + MENU_GAP),
                     self.menu_x + MENU_W, self.menu_y + i * (MENU_H + MENU_GAP) + MENU_H)) for i, k in enumerate(KINDS)]

    def menu_at(self, pos):
        return next((k for k, (x0, y0, x1, y1) in self.menu() if x0 <= pos[0] <= x1 and y0 <= pos[1] <= y1), None)

    def on_event(self, ev, ctl):
        if ev.kind == "down" and (k := self.menu_at(ev.pos)):
            self.kind, self.cur = k, None
        elif ev.kind == "down":
            self.cur = [(ev.pos[0], ev.pos[1], ev.t)]
        elif ev.kind == "move" and self.cur is not None:
            self.cur.append((ev.pos[0], ev.pos[1], ev.t))
        elif ev.kind == "up":
            self.end(ctl, select=True)

    def end(self, ctl, select=False):
        """Kết thúc nét đang vẽ (khi nhả, hoặc khi đổi công cụ giữa chừng). Nét < 2 điểm bị bỏ.
        Nét không ra hình bị bỏ + thông báo; hình mới thay hình cũ, được phóng to ra giữa; nhả tay thì chuyển sang
        Chọn hình đó (đổi công cụ giữa chừng thì chỉ giữ hình)."""
        raw, self.cur = self.cur, None
        if raw is None or len(raw) < 2:
            return
        shape = ctl.board.add_stroke(raw, None if self.kind == "auto" else self.kind)
        t = raw[-1][2]
        if shape["kind"] == "free":
            # nét thẳng từ 1 đỉnh tới cạnh đối diện của hình đang có: đường phụ (đường cao, trung tuyến...)
            for s in ctl.board.shapes:
                line = from_stroke(s, raw)
                if line:
                    ctl.board.add_line(s["id"], line)
                    s = ctl.board.get(s["id"])
                    ctl.notify(f'{NAMES[line["snap"]]} {"ABCD"[line["v"]]}{foot_names(s)[-1]}', t)
                    return
            ctl.notify("Không nhận ra hình – vẽ lại", t)
        else:
            ctl.board.fit(shape["id"], ctl.fit_box)     # hình ra giữa, to rõ cho học sinh (tên hình ở cột Tính)
            if not select:
                return
            ctl.set_tool("select")      # chọn luôn để đo / kéo / sửa số
            ctl.tools["select"].selected = shape["id"]
