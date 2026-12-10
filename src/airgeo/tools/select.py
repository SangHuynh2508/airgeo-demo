"""Công cụ Chọn: chụm vào hình để chọn; chụm rồi kéo quá drag_threshold px thì hình đi theo tay.
Chụm vào nhãn cạnh (AB, BC, dai, r...) của hình đang chọn thì mở bảng nhập số đo.
Cột nút "Tinh:" ở mép phải: bấm nút nào thì mới hiện số đo đó (cạnh, góc, chu vi...) của hình đang chọn;
đổi / bỏ chọn hình thì tắt hết.

Tay cầm xoay (chấm ở góc trên phải khung bao hình đang chọn, trừ hình tròn): áp 2 ngón vào rồi kéo vòng quanh
hình thì hình xoay quanh tâm; cạnh gần trục lệch <= SNAP_DEG thì hít thẳng ngang / dọc.

Kéo hình vào vùng xóa ở góc trên trái (hiện ra khi đang kéo) là xóa ngay, không cần nhả (nhả sát mép dễ mất tay);
Undo trả hình về chỗ cũ. Tay tới gần (cách vùng < TRASH_WARN px) thì vùng to ra và hình tô đỏ để kịp rút tay.
Hình kéo không ra khỏi vùng vẽ (khung bao kẹp trong 0..W, top..H); tay quay lại thì hình theo tay như lúc cầm. Không để ở góc dưới: đưa tay xuống thì cổ tay ra khỏi khung hình, MediaPipe mất tay.

Áp 2 ngón vào 1 đường phụ (đường cao, đường trung bình...) của hình đang chọn: chọn đường đó, cột Tính thành
các công thức của đường (geometry/line_formulas.py); áp vào chỗ khác của hình thì về cột Tính của hình. Đầu đường
phụ có chấm tròn: cầm kéo dọc cạnh (gần chỗ đặc biệt thì hít). Cầm thân đường kéo đi: đoạn nối 2 cạnh trượt giữ
hướng (song song vẫn song song, dài / ngắn theo chỗ), đường từ đỉnh quay quanh đỉnh – vẽ lệch thì kéo cho đúng, khỏi
vẽ lại. Kéo đường vào vùng xóa là xóa đường.

Cả lần kéo / xoay là 1 bước Undo (begin() 1 lần lúc bắt đầu). Rung tay nhỏ hơn ngưỡng chỉ là chọn.
"""
import math

from airgeo.geometry.extra_lines import drag as drag_line, handles, slide
from airgeo.geometry.extra_lines import ends
from airgeo.geometry.hit import _segment_distance, bbox, contains, distance_to_shape
from airgeo.geometry.line_formulas import options
from airgeo.geometry.rotate import SNAP_DEG, center, rotate_points, snap_delta

# độ dài cạnh / bán kính luôn ghi trên cạnh (render.edge_labels) nên cột Tính chỉ còn góc, chu vi, diện tích
MEASURES = {"triangle": ["angles", "perimeter", "area", "circum", "incircle"],
            "rect": ["angles", "perimeter", "area"], "trap": ["angles", "perimeter", "area"],
            "circle": ["perimeter", "area"]}
MENU_W, MENU_H, MENU_GAP = 150, 44, 8
CIRCLES = ("circum", "incircle")      # đường tròn ngoại / nội tiếp tam giác: mỗi lần bấm hiện thêm 1 bước dựng
STEPS = 4                             # 3 đường (trung trực / phân giác) lần lượt -> đường tròn + công thức
FORMULA_KEYS = ("perimeter", "area") + CIRCLES     # mỗi lúc 1 dòng công thức dưới hình
HANDLE_OFFSET = 32
HANDLE_R, HANDLE_HIT = 20, 35     # bán kính vẽ / vùng bấm tay cầm xoay (px)
HANDLE_NEAR = 110                 # tay cầm cách nét hình không quá chừng này px (góc khung bao trống xa hình thì bỏ)
ZOOM_MIN = 120                    # thu nhỏ tới cạnh dài khung bao còn chừng này px
TRASH_R = 136                     # vùng xóa: 1/4 hình tròn bán kính chừng này px ở góc trên trái
TRASH_WARN = 60                   # dải cảnh báo "sắp xóa" quanh vùng xóa


class SelectTool:
    def __init__(self, config, width=1280, height=720):
        self.hit_radius = config.hit_radius
        self.label_radius = config.label_radius
        self.drag_threshold = config.drag_threshold
        self.menu_x = width - MENU_W - 10
        self.menu_y = config.toolbar_height + 40          # chừa chỗ chữ "Tinh:"
        self.width, self.height = width, height
        self.top = 0                # mép trên vùng vẽ: 0 khi dải nút ẩn (mặc định), Controller cập nhật khi bật / tắt
        self.trash = (0, 0)         # tâm vùng xóa (góc trên trái)
        self.near_trash = False     # đang kéo, tay sát vùng xóa: vùng to ra, hình tô đỏ
        self.avoid = []             # khung viên số đo góc vừa vẽ (render ghi mỗi frame): tay cầm xoay không đè lên
        self.rotation = None        # đang xoay: {"pivot", "a0", "pts0", "kind", "applied", "pos"}
        self.zoom = None            # đang phóng / thu: {"c" tâm khung bao, "half" nửa khung lúc cầm, "d0", "pos"}
        self.selected = None        # id hình đang chọn
        self.show = set()           # số đo đang hiện của hình đang chọn
        self.step = 1               # bước dựng đường tròn ngoại / nội tiếp đang hiện (1..STEPS)
        self._shrunk = False        # đã thu hình cho vừa đường tròn ngoại tiếp: tắt thì trả cỡ cũ
        self._grab = None           # điểm bắt đầu chụm trên hình (None = lần chụm này không kéo gì)
        self._last = None
        self._dragging = False
        self._snap = None           # bản sao Undo của lần kéo hiện tại
        self._clear_at = None       # điểm chạm vào chỗ trống: nhả tại đây thì bỏ chọn
        self._line = None           # đang kéo đầu nào của đường phụ thứ mấy: (i, "p" / "q" / "body")
        self._body = None           # kéo thân đường: (đường lúc cầm, điểm cầm)
        self.line_sel = None        # đường phụ đang chọn (chỉ số trong shape["lines"]): cột Tính là công thức của nó
        self.line_show = None       # công thức đường phụ đang hiện dưới hình

    def line(self, shape):
        """Đường phụ đang chọn của hình (None nếu không có / Undo gỡ mất)."""
        i = self.line_sel
        return i if shape is not None and i is not None and i < len(shape.get("lines", [])) else None

    def menu(self, shape):
        """[(số đo, (x0, y0, x1, y1))] – các nút trong cột "Tinh:" cho loại hình này, hoặc công thức của đường phụ
        đang chọn."""
        i = self.line(shape)
        keys = [k for k, _ in options(shape, i)] if i is not None else MEASURES.get(shape["kind"], [])
        return [(k, (self.menu_x, self.menu_y + j * (MENU_H + MENU_GAP),
                     self.menu_x + MENU_W, self.menu_y + j * (MENU_H + MENU_GAP) + MENU_H))
                for j, k in enumerate(keys)]

    def _line_at(self, shape, pos):
        """Đường phụ của hình có nét cách pos không quá hit_radius + 10 px (gần nhất)."""
        near = [(_segment_distance(pos, *ends(shape, ln)), i) for i, ln in enumerate(shape.get("lines", []))]
        d, i = min(near, default=(math.inf, None))
        return i if d <= self.hit_radius + 10 else None

    def handle(self, shape):
        """Vị trí tay cầm xoay, trong vùng vẽ, ngoài cột Tính; hình tròn không xoay. Ưu tiên góc trên phải khung bao (thử
        hết các khoảng cách). Góc đó bị đỉnh / viên số đo góc (self.avoid) chiếm thì lấy chỗ trống gần nó nhất quanh các
        đỉnh và các góc khung bao – sát hình, không nhảy ra góc khung bao trống xa hình (tam giác vuông bật Góc).
        Chỗ trống: cách đỉnh (tên đỉnh) > 60 px, không đè viên góc, ngoài hình, cách nét > HANDLE_HIT (không cướp
        lần cầm hình) nhưng không quá HANDLE_NEAR (góc khung bao trống – cạnh huyền đi xuống – cũng là xa hình)."""
        if shape is None or shape["kind"] == "circle":
            return None
        return self._place(shape, 1, -1)

    def _place(self, shape, sx, sy, away=None):
        """Chỗ trống cho tay cầm gần góc khung bao (sx, sy = +1 phải / dưới, -1 trái / trên) nhất; away: tay cầm
        khác, giữ cách > 2 vùng bấm."""
        spot, (x0, y0, x1, y1) = self._spot, bbox(shape)
        cx, cy = x1 if sx > 0 else x0, y1 if sy > 0 else y0

        def free(c):
            return self._free(c, shape) and (away is None or math.dist(c, away) > 2 * HANDLE_HIT)
        ideal = spot(cx + sx * HANDLE_OFFSET, cy + sy * HANDLE_OFFSET)
        for d in (HANDLE_OFFSET, HANDLE_OFFSET + 28):        # sát đỉnh thì ra xa hơn
            c = spot(cx + sx * d, cy + sy * d)
            if free(c):
                return c
        # ponytail: 12 hướng x 2 khoảng quanh mỗi đỉnh (~100 điểm); đủ cho tam giác / chữ nhật
        near = [spot(x + d * math.cos(math.radians(a)), y + d * math.sin(math.radians(a)))
                for x, y in shape["pts"] for d in (70, 100) for a in range(0, 360, 30)]
        near += [spot(x, y) for d in (HANDLE_OFFSET, HANDLE_OFFSET + 28)
                 for x in (x0 - d, x1 + d) for y in (y0 - d, y1 + d)]
        return min(filter(free, near), key=lambda c: math.dist(c, ideal), default=ideal)

    def _spot(self, x, y):
        """Kẹp vào vùng vẽ (dưới dải nút, ngoài cột Tính, không sát mép dưới)."""
        return min(max(x, 20), self.menu_x - 20), min(max(y, self.top + 40), self.height - 40)

    def _free(self, c, shape):
        """Chỗ trống cho tay cầm: cách đỉnh > 60 px, không đè viên góc, ngoài hình, cách nét > HANDLE_HIT (không cướp
        lần cầm hình) nhưng không quá HANDLE_NEAR."""
        r = HANDLE_R + 4
        return (all(math.dist(c, p) > 60 for p in shape["pts"])
                and HANDLE_HIT + 5 < distance_to_shape(c, shape) <= HANDLE_NEAR and not contains(c, shape)
                and not any(x0 - r <= c[0] <= x1 + r and y0 - r <= c[1] <= y1 + r for x0, y0, x1, y1 in self.avoid))

    def zoom_handle(self, shape):
        """Tay cầm phóng to / thu nhỏ (cả hình tròn): chỗ trống gần góc dưới phải khung bao nhất, xa tay cầm xoay."""
        return None if shape is None else self._place(shape, 1, 1, self.handle(shape))

    def _zoom(self, board, pos):
        """Co giãn quanh tâm khung bao theo tỉ lệ khoảng cách tay - tâm so với lúc cầm; board.fit nhân cả tỉ lệ px/cm
        nên số đo (cm) giữ nguyên. Không ra ngoài vùng vẽ, không nhỏ hơn ZOOM_MIN."""
        z = self.zoom
        (cx, cy), (hw, hh) = z["c"], z["half"]
        k = math.dist(pos, z["c"]) / z["d0"]
        k_max = min((cx - 0) / hw, (self.menu_x - cx) / hw, (cy - self.top) / hh, (self.height - cy) / hh)
        k = min(max(k, min(ZOOM_MIN / (2 * max(hw, hh)), 1.0)), max(k_max, 1.0))
        board.fit(self.selected, (cx - hw * k, cy - hh * k, cx + hw * k, cy + hh * k))
        z["pos"] = pos

    def _label_at(self, board, pos):
        """Ô số đo có viên nhãn dưới pos: cả mặt viên (khung do render dùng để vẽ), ít nhất label_radius quanh tâm.
        Viên sát nét cạnh: chụm gần nét hơn gần tâm viên thì là cầm hình, không mở bảng."""
        from airgeo.ui.render import edge_labels    # render dùng hằng số của file này: nhập muộn tránh vòng lặp
        shape = board.get(self.selected) if self.selected else None
        if shape is None:
            return None, None
        r = self.label_radius
        for f, _, (x, y), (hw, hh) in edge_labels(shape, board.scale, board.unit, True, frame=(self.width, self.height)):
            if (f and abs(pos[0] - x) <= max(hw, r) and abs(pos[1] - y) <= max(hh, r)
                    and math.dist(pos, (x, y)) < distance_to_shape(pos, shape)):
                return shape, f
        return shape, None

    def _menu_at(self, board, pos):
        shape = board.get(self.selected) if self.selected else None
        for k, (x0, y0, x1, y1) in self.menu(shape) if shape else []:
            if x0 <= pos[0] <= x1 and y0 <= pos[1] <= y1:
                return k
        return None

    def on_event(self, ev, ctl):
        board = ctl.board
        if ev.kind == "down":
            measure = self._menu_at(board, ev.pos)
            if measure:
                self._toggle(measure, ctl)
                self._grab = None
                return
            h = self.handle(board.get(self.selected)) if self.selected else None
            if h and math.dist(ev.pos, h) <= HANDLE_HIT:
                shape = board.get(self.selected)
                p = center(shape)
                self.rotation = {"pivot": p, "a0": math.atan2(ev.pos[1] - p[1], ev.pos[0] - p[0]), "pos": ev.pos,
                                 "pts0": list(shape["pts"]), "kind": shape["kind"], "applied": 0.0}
                self._grab, self._dragging = ev.pos, False
                return
            z = self.zoom_handle(board.get(self.selected)) if self.selected else None
            if z and math.dist(ev.pos, z) <= HANDLE_HIT:
                x0, y0, x1, y1 = bbox(board.get(self.selected))
                c = ((x0 + x1) / 2, (y0 + y1) / 2)
                self.zoom = {"c": c, "half": ((x1 - x0) / 2 or 1, (y1 - y0) / 2 or 1),
                             "d0": math.dist(ev.pos, c) or 1, "pos": ev.pos}
                self._grab, self._dragging = ev.pos, False
                return
            shape = board.get(self.selected) if self.selected else None
            for i, line in enumerate(shape.get("lines", []) if shape else []):
                for which, pt in handles(shape, line):             # đầu đường phụ: kéo dọc cạnh
                    if math.dist(ev.pos, pt) <= HANDLE_HIT:
                        self._line, self._grab, self._dragging = (i, which), ev.pos, False
                        self._pick_line(i)
                        return
            i = self._line_at(shape, ev.pos) if shape else None
            if i is not None:                                      # thân đường phụ: kéo cả đường
                self._line, self._body, self._grab, self._dragging = (i, "body"), (shape["lines"][i], ev.pos), ev.pos, False
                self._pick_line(i)
                return
            shape, field = self._label_at(board, ev.pos)
            if field:
                ctl.panel.open(shape, field, board)
                self._grab = None
                return
            cur = board.get(self.selected) if self.selected else None
            # áp vào đường phụ của hình đang chọn (cả đường ngoài hình: đường cao tam giác tù) là áp vào hình đó
            shape = cur if cur and self._line_at(cur, ev.pos) is not None else board.shape_at(ev.pos, self.hit_radius)
            self._dragging = False
            if shape is None:
                # Chỗ trống: chỉ bỏ chọn khi chạm rồi nhả tại chỗ. Lúc di tay tới cột "Tinh:", 2 ngón hay
                # vô tình áp sát -> "bấm" giữa đường; tay đang di chuyển thì không tính là bỏ chọn.
                self._grab, self._clear_at = None, ev.pos
                return
            if shape["id"] != self.selected:
                self.show = set()   # số đo chỉ tính khi được yêu cầu, cho từng lần chọn
            self.selected = shape["id"]
            self._pick_line(self._line_at(shape, ev.pos))     # vẫn kéo được hình khi cầm trúng đường
            self._grab = ev.pos
        elif ev.kind == "move" and self._clear_at is not None:
            if math.dist(ev.pos, self._clear_at) > self.drag_threshold:
                self._clear_at = None
        elif ev.kind == "move" and self._grab is not None:
            if not self._dragging:
                if math.dist(ev.pos, self._grab) <= self.drag_threshold:
                    return
                self._dragging, self._last = True, self._grab
                self._snap = board.begin()
            if self._line is not None:
                shape = board.get(self.selected)
                i, which = self._line
                if shape is None or i >= len(shape.get("lines", [])):
                    self._line, self._grab = None, None     # U gỡ mất đường giữa lúc kéo
                    return
                self.near_trash = math.dist(ev.pos, self.trash) <= TRASH_R + TRASH_WARN
                if math.dist(ev.pos, self.trash) <= TRASH_R:
                    del shape["lines"][i]                   # bản sao Undo đã lưu lúc bắt đầu kéo
                    self._pick_line(None)
                    self._line, self._grab, self._dragging, self.near_trash = None, None, False, False
                    ctl.notify("Đã xóa đường", ev.t)
                    return
                new = slide(shape, *self._body, ev.pos) if which == "body" else drag_line(shape, shape["lines"][i],
                                                                                          which, ev.pos)
                if new:                                    # ra khỏi cạnh thì đứng yên ở chỗ cuối còn hợp lệ
                    shape["lines"][i] = new
                return
            if self.zoom:
                self._zoom(board, ev.pos)
            elif self.rotation:
                self._rotate(board, ev.pos)
                self._last = ev.pos
            else:
                # phần bị kẹp không tính vào _last: tay quay lại thì hình theo tay đúng chỗ cầm
                dx, dy = self._clamp(board.get(self.selected), ev.pos[0] - self._last[0], ev.pos[1] - self._last[1])
                board.translate(self.selected, dx, dy)
                self._last = (self._last[0] + dx, self._last[1] + dy)
            shape = board.get(self.selected)       # None nếu U gỡ mất hình giữa lúc kéo
            gap = math.dist(ev.pos, self.trash) if shape is not None and not (self.rotation or self.zoom) else math.inf
            self.near_trash = gap <= TRASH_R + TRASH_WARN
            if gap <= TRASH_R:
                board.undo(self._snap)   # hình về chỗ cũ rồi mới xóa: Undo trả hình về đúng chỗ trước khi kéo
                board.remove(self.selected)
                self.selected, self.show, self._grab, self._dragging = None, set(), None, False
                self._pick_line(None)
                self.near_trash = False
                ctl.notify("Đã xóa hình", ev.t)
                return
        elif ev.kind == "up":
            if self._clear_at is not None:
                self.show = set()
                self._regrow(ctl)
                self.selected = None
                self._pick_line(None)
            self._grab, self._dragging, self._clear_at, self._line = None, False, None, None
            self.rotation, self.zoom, self.near_trash = None, None, False

    def _pick_line(self, i):
        if i != self.line_sel:
            self.line_sel, self.line_show = i, None

    def _toggle(self, measure, ctl):
        """Bật / tắt số đo (đường phụ đang chọn: công thức của đường, mỗi lúc 1). Đường tròn đang hiện thì bấm lại là sang bước dựng sau, hết bước thì tắt. Bật Ngoại tiếp
        mà đường tròn ra ngoài vùng đặt hình (tam giác tù) thì thu hình lại cho vừa – tỉ lệ đổi theo, số đo giữ."""
        if self.line_sel is not None:
            self.line_show = None if self.line_show == measure else measure
            return
        if measure in CIRCLES and measure in self.show:
            self.step += 1
            if self.step > STEPS:
                self.show = self.show - {measure}
            self._regrow(ctl)
            return
        on = measure not in self.show
        self.show = self.show ^ {measure}
        if on and measure in FORMULA_KEYS:
            self.show -= set(FORMULA_KEYS) - {measure}
        if on and measure in CIRCLES:
            self.step = 1
        if on and measure == "circum":
            from airgeo.geometry.circles import circumcircle
            c = circumcircle(ctl.board.get(self.selected)["pts"])
            box = ctl.fit_box
            if c:
                (ox, oy), r = c
                if not (box[0] <= ox - r and ox + r <= box[2] and box[1] <= oy - r and oy + r <= box[3]):
                    ctl.board.fit(self.selected, box, (ox - r, oy - r, ox + r, oy + r))
                    self._shrunk = True
        self._regrow(ctl)

    def _regrow(self, ctl):
        """Hết hiện đường tròn ngoại tiếp mà hình đã bị thu cho vừa nó: phóng hình to lại như lúc vẽ (số đo giữ)."""
        if self._shrunk and "circum" not in self.show:
            self._shrunk = False
            ctl.board.fit(self.selected, ctl.fit_box)

    def _clamp(self, shape, dx, dy):
        """Dời (dx, dy) sao cho khung bao hình vẫn trong vùng vẽ; hình đã lỡ ra ngoài thì chỉ không cho ra thêm."""
        if shape is None:
            return dx, dy
        x0, y0, x1, y1 = bbox(shape)
        return (min(max(dx, min(0, -x0)), max(0, self.width - x1)),
                min(max(dy, min(0, self.top - y0)), max(0, self.height - y1)))

    def _rotate(self, board, pos):
        r = self.rotation
        p = r["pivot"]
        delta = math.degrees(math.atan2(pos[1] - p[1], pos[0] - p[0]) - r["a0"])
        delta = (delta + 180) % 360 - 180
        target = delta + snap_delta({"kind": r["kind"], "pts": rotate_points(r["pts0"], delta, p)}, SNAP_DEG)
        board.rotate(self.selected, target - r["applied"], p)
        r["applied"], r["pos"] = target, pos

    def end(self, ctl):
        self.show = set()
        self._regrow(ctl)
        self.selected, self._grab, self._dragging, self._clear_at, self._line = None, None, False, None, None
        self.show, self.rotation, self.zoom, self.near_trash = set(), None, None, False
        self._pick_line(None)
