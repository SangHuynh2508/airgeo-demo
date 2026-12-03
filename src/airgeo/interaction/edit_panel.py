"""Bàn phím số nhập số đo (logic và bố cục; vẽ ở ui/edit_panel.py).

Áp 2 ngón vào số trên cạnh -> bàn phím 3x4 (7 8 9 / 4 5 6 / 1 2 3 / . 0 ←) + OK / Hủy mở ở bên phải (chỗ cột Tính).
Số đang gõ hiện ngay trên cạnh. Áp vào số trên cạnh khác thì chuyển sang nhập cạnh đó. Bàn phím máy tính cũng
gõ được: số, dấu chấm, Backspace, Enter = OK, Tab = ô kế, Esc = Hủy.

Bảng có đủ các ô của hình (tam giác AB BC CA, chữ nhật dai rong, tròn r) để dựng hình 1 lần. Ô trống giữ tỉ lệ
cạnh như đang vẽ (chưa có tỉ lệ: ô đầu tiên có số làm chuẩn) nhưng không hiện số – chỉ ô đã nhập mới có số
(shape["given"]); bảng mở lại chỉ điền sẵn các ô đó. Dựng xong hình được phóng to ra giữa vùng vẽ
(construct.fit) – tỉ lệ px/cm nhân theo nên số đo giữ đúng số đã nhập.
(Viết số trên không – gesture/digits.py – để dành cho việc "viết số ngay tại cạnh" sau này.)
"""
from airgeo.geometry.construct import FIELD_LABELS, build, current_lengths, field_names, fit, known
from airgeo.geometry.units import fmt_length, to_px, to_units, trim

MAX_LEN = 8
GAP = 10
KEYS = ["7", "8", "9", "4", "5", "6", "1", "2", "3", ".", "0", "<-"]


class EditPanel:
    def __init__(self, config, width, height):
        self.W, self.H = width, height
        self.is_open = False
        self.kind, self.fields, self.values = None, [], {}
        self.focus, self.fresh, self.error = None, False, ""
        self._layout(config.toolbar_height)

    def _layout(self, top):
        """Lưới 3x4 + cột OK / Hủy sát mép phải, dưới dải nút trên cùng (chừa dòng tiêu đề), đáy <= 0.6 H:
        tay đưa thấp hơn thì cổ tay ra khỏi khung hình, MediaPipe mất tay."""
        g = GAP
        y0 = top + 46
        k = min(80, int((0.6 * self.H - y0 - 3 * g) / 4))      # cao phím (720p: phím vuông 80)
        kw = max(k, 48)                                          # khung 480: phím thấp thì rộng ra cho dễ trúng
        ok_w = int(kw * 1.4)
        x0 = self.W - 10 - ok_w - g - 3 * kw - 2 * g
        self.left = x0                                           # mép trái bàn phím (vùng đặt hình chừa ra)
        self.key_rects = {ch: (x0 + (i % 3) * (kw + g), y0 + (i // 3) * (k + g),
                               x0 + (i % 3) * (kw + g) + kw, y0 + (i // 3) * (k + g) + k) for i, ch in enumerate(KEYS)}
        ax = x0 + 3 * (kw + g)
        self.key_rects["cancel"] = (ax, y0, ax + ok_w, y0 + 2 * k + g)
        self.key_rects["ok"] = (ax, y0 + 2 * (k + g), ax + ok_w, y0 + 4 * k + 3 * g)
        self.title_pos = (x0, y0 - 40)
        self.error_pos = (x0, y0 + 4 * k + 3 * g + 8)

    # ---- Mở / đóng ----
    def open(self, shape, field, board):
        self.shape_id, self.kind = shape["id"], shape["kind"]
        self.fields = field_names(self.kind)
        cur, given = current_lengths(shape), known(shape)
        self.values = {f: trim(to_units(cur[f], board.unit, board.scale)) if board.scale and f in given else ""
                       for f in self.fields}
        self.focus_field(field)
        self.error, self.is_open = "", True

    def close(self):
        self.is_open = False

    # ---- Nhập số ----
    def focus_field(self, f):
        self.focus, self.fresh = f, True

    def next_field(self):
        i = self.fields.index(self.focus)
        self.focus_field(self.fields[(i + 1) % len(self.fields)])

    def type(self, ch):
        """Phím số, ".", "<-". Phím đầu tiên sau khi chọn ô thay hẳn số điền sẵn."""
        v = self.values[self.focus]
        if self.fresh and ch != "<-":
            v = ""
        self.fresh = False
        if ch == "<-":
            v = v[:-1]
        elif ch == "." and "." in v:
            pass
        elif len(v) < MAX_LEN:
            v += ch
        self.values[self.focus] = v
        self.error = ""

    # ---- OK ----
    def submit(self, board, box):
        shape = board.get(self.shape_id)
        if shape is None or shape["kind"] != self.kind:
            self.close()                # hình đã bị xóa / Undo mất trong lúc bảng mở
            return False
        scale = board.scale
        entered = {}
        for f in self.fields:
            s = self.values[f]
            if s == "":
                continue                # ô trống giữ tỉ lệ cạnh hiện tại, không hiện số
            try:
                v = float(s)
            except ValueError:
                v = 0.0
            if v <= 0:
                self.error = f"Số đo {FIELD_LABELS.get(f, f)} không hợp lệ"
                return False
            entered[f] = v
        if not entered:
            self.error = "Chưa nhập số nào"
            return False
        cur, unit = current_lengths(shape), board.unit
        if scale is None:
            first = next(f for f in self.fields if f in entered)
            scale = cur[first] / to_px(entered[first], unit, 1.0)
        lengths = {f: to_px(entered[f], unit, scale) if f in entered else cur[f] for f in self.fields}
        try:
            new = build(shape, lengths, lambda px: fmt_length(px, scale, unit))    # phóng to / thu nhỏ sau
        except ValueError as e:
            self.error = str(e)
            return False
        new["given"] = sorted(entered)
        new, k = fit(new, box)
        board.apply_edit(self.shape_id, new, scale * k)
        self.close()
        return True

    # ---- Con trỏ / bàn phím ----
    def hit(self, pos):
        return next((n for n, r in self.key_rects.items() if r[0] <= pos[0] <= r[2] and r[1] <= pos[1] <= r[3]), None)

    def on_event(self, ev, ctl):
        """Khi bảng mở, mọi lần áp 2 ngón thuộc về bảng; chỉ lúc bắt đầu (down) mới bấm. Ngoài phím: số trên cạnh
        khác của hình thì chuyển sang ô đó, chỗ khác bỏ qua."""
        if ev.kind != "down":
            return
        name = self.hit(ev.pos)
        if name == "ok":
            self.submit(ctl.board, ctl.fit_box)
        elif name == "cancel":
            self.close()
        elif name:
            self.type(name)
        else:
            from airgeo.ui.render import edge_labels    # render nhập controller -> nhập muộn tránh vòng lặp
            shape = ctl.board.get(self.shape_id)
            labels = edge_labels(shape, ctl.board.scale, ctl.board.unit, True, frame=(self.W, self.H)) if shape else []
            for f, _, (x, y), (hw, hh) in labels:
                if f in self.fields and abs(ev.pos[0] - x) <= hw and abs(ev.pos[1] - y) <= hh:
                    self.focus_field(f)
                    return

    def key(self, code, ctl):
        """Bàn phím máy tính khi bảng mở. Trả về True nếu đã dùng phím."""
        if 0 <= code < 128 and chr(code) in "0123456789.":
            self.type(chr(code))
        elif code == 8:
            self.type("<-")
        elif code == 13:
            self.submit(ctl.board, ctl.fit_box)
        elif code == 27:
            self.close()                # Esc = Hủy, không thoát app
        elif code == 9:
            self.next_field()
        else:
            return False
        return True
