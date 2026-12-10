"""Tìm đỉnh nét vẽ theo Sezgin, Stahovich & Davis, "Sketch Based Interfaces: Early Processing for Sketch
Understanding" (PUI 2001), mục 3.1.1 (docs/Sezgin2001Sketchbased.pdf).

1. Hướng d (theo độ dài cung s), độ cong |Δd| / Δs và tốc độ vẽ v = Δs / Δt dọc nét (cần timestamp: tay chậm lại ở
   góc – đây là chỗ khác hẳn approxPolyDP, vốn chỉ nhìn hình dạng).
2. Lọc theo trung bình (average based filtering): ngưỡng độ cong = trung bình, ngưỡng tốc độ = 90% trung bình; chia nét
   thành các vùng vượt ngưỡng (độ cong cao / tốc độ thấp), mỗi vùng lấy 1 cực trị -> ứng viên Fd (độ cong), Fs (tốc độ).
3. Độ tin cậy: ứng viên độ cong |d(i-k) - d(i+k)| / l (l = độ dài cung từ S(i-k) tới S(i+k)); ứng viên tốc độ
   1 - v(i) / vmax.
4. Ghép lai: H0 = 2 đầu nét + (Fd ∩ Fs); mỗi vòng thử thêm ứng viên tốt nhất còn lại của Fs và của Fd, giữ cách cho sai
   số bình phương trung bình (khoảng cách vuông góc tới đường gấp khúc) nhỏ hơn -> dãy H0, H1, ...
5. Chọn Hf: ít đỉnh nhất mà sai số dưới ngưỡng (ở đây: tỉa dần từ fit cuối, xem dưới).
6. Làm đẹp (mục 3.2): mỗi cạnh khớp 1 đường thẳng, đỉnh = giao 2 đường thẳng kề nhau (đỉnh lấy đúng 1 điểm mẫu
   thì lệch tới 1 bước lấy mẫu, ~15 px).

Khác bài báo 1 chỗ: cực đại độ cong và cực tiểu tốc độ ở cùng 1 góc thường lệch nhau 1–2 điểm mẫu (nét tay trên không
rung), nên khi thêm ứng viên vào fit, ứng viên cách đỉnh đã có <= K điểm mẫu coi là cùng 1 đỉnh, bỏ qua – không thì
1 góc ra 2 đỉnh sát nhau. H0 vẫn là giao đúng Fd ∩ Fs như bài báo.

Phần thêm cho nét kín (bài báo không nói): đầu = cuối nên bỏ điểm cuối, rồi lần lượt bỏ đỉnh nào bỏ đi mà sai số vẫn
dưới ngưỡng (ít đỉnh nhất – đúng tinh thần bước 5): điểm đầu nét khi bắt đầu vẽ giữa cạnh, đỉnh rác trong H0 (nhiễu
trùng hợp vừa ở Fd vừa ở Fs). Tỉa từ fit cuối (đủ mọi ứng viên) chứ không từ Hf đầu tiên dưới ngưỡng: nét dày,
rung, không timestamp thì Hf đầu tiên có thể đã chứa 1 đỉnh rác mà thiếu 1 góc thật (thang -> "free"); tỉa từ fit đầy
đủ giữ được đủ góc thật (thử hình thang rung 2–5 px: đúng loại bằng hoặc hơn approxPolyDP ở mọi góc).
Đường cong (Bézier, mục 3.1.2) không cần: bảng chỉ có
đa giác và hình tròn (hình tròn nhận bằng độ tròn ở recognize.py).
"""
import functools

import numpy as np

K = 2               # nửa lân cận k khi tính độ cong / độ tin cậy (bài báo: "số nguyên nhỏ")
SPEED_FRAC = 0.9    # ngưỡng tốc độ = 90% trung bình (chú thích 2 của bài báo); ngưỡng độ cong = trung bình
# Ngưỡng sai số (bước 5; bài báo không cho số): căn sai số bình phương trung bình <= ERR_FRAC x đường chéo khung bao và
# <= ERR_PX px (hình mảnh: đường chéo dài nhưng cắt mất cạnh ngắn chỉ lệch vài chục px). Chọn bằng thử trên nét giả
# rung 1.5–5 px, phình 0–15 px, chậm ở góc: đếm đúng đỉnh 91% (approxPolyDP cũ: 84%; chữ nhật 500x50 bắt đầu giữa
# cạnh 27% -> 73%). Giới hạn: chữ nhật mảnh hơn ~10:1 thì cắt 1 góc chỉ lệch ít điểm, sai số vẫn dưới ngưỡng -> 3 đỉnh.
ERR_FRAC = 0.05
ERR_PX = 15.0
END_SKIP = 2        # ứng viên sát 2 đầu nét bỏ qua (2 đầu nét luôn có trong fit)


def _prep(points):
    xy = np.array([(p[0], p[1]) for p in points], float)
    t = np.array([p[2] if len(p) > 2 else i / 30 for i, p in enumerate(points)], float)
    keep = np.r_[True, np.linalg.norm(np.diff(xy, axis=0), axis=1) > 1e-6]      # bỏ điểm trùng (đứng yên)
    xy, t = xy[keep], t[keep]
    if len(t) > 1 and not np.all(np.diff(t) > 0):
        t = np.arange(len(xy)) / 30                     # không có thời gian hợp lệ: coi như đều 30 Hz
    return xy, t


def _regions(mask):
    """Các đoạn liên tiếp chỉ số có mask True: [(đầu, cuối + 1)]."""
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(edges[::2], edges[1::2]))


def features(points):
    """Đại lượng của bước 1–3: tốc độ, độ cong, ngưỡng, ứng viên Fs / Fd (đã xếp theo độ tin cậy giảm dần)."""
    xy, t = _prep(points)
    n = len(xy)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    g = np.gradient(xy, axis=0)
    d = np.unwrap(np.arctan2(g[:, 1], g[:, 0]))
    lo, hi = np.maximum(np.arange(n) - K, 0), np.minimum(np.arange(n) + K, n - 1)
    curv = np.abs(d[hi] - d[lo]) / np.maximum(s[hi] - s[lo], 1e-9)
    speed = np.gradient(s, t)
    curv_thr, speed_thr = curv.mean(), SPEED_FRAC * speed.mean()
    inner = range(END_SKIP, n - END_SKIP)
    fd = {a + int(np.argmax(curv[a:b])) for a, b in _regions(curv > curv_thr)} & set(inner)
    fs = {a + int(np.argmin(speed[a:b])) for a, b in _regions(speed < speed_thr)} & set(inner)
    vmax = speed.max() or 1.0
    return {"xy": xy, "speed": speed, "curv": curv, "curv_thr": curv_thr, "speed_thr": speed_thr,
            "Fd": sorted(fd, key=lambda i: -curv[i]), "Fs": sorted(fs, key=lambda i: -(1 - speed[i] / vmax))}


def _sq(p, a, b):
    """Bình phương khoảng cách vuông góc từ các điểm p tới đoạn ab."""
    ab = b - a
    L = ab @ ab
    u = np.clip(((p - a) @ ab) / L, 0, 1) if L else np.zeros(len(p))
    return ((p - (a + u[:, None] * ab)) ** 2).sum(1)


def _seg_cost(xy):
    """seg(a, b): tổng bình phương khoảng cách của đoạn nét từ đỉnh a tới đỉnh b tới dây ab (b <= a: vòng qua chỗ nối
    đầu-cuối nét). Có nhớ: các fit / bước tỉa dùng lại cùng 1 cạnh rất nhiều lần.
    Sai số của 1 fit (bài báo) = tổng seg các cạnh / số điểm."""
    return functools.cache(lambda a, b: _sq(xy[a:b + 1] if a < b else np.r_[xy[a:], xy[:b + 1]], xy[a], xy[b]).sum())


def hybrid_fits(f):
    """Bước 4: dãy fit H0, H1, ... (mỗi fit là danh sách chỉ số đỉnh tăng dần, có 2 đầu nét)."""
    xy, n = f["xy"], len(f["xy"])
    seg = _seg_cost(xy)

    def new(c, h):                     # ứng viên còn lại: không sát đỉnh đã có (cùng 1 góc)
        return [i for i in c if min(abs(i - j) for j in h) > K]

    h = sorted({0, n - 1} | (set(f["Fd"]) & set(f["Fs"])))
    fits = [h]
    rd, rs = new(f["Fd"], h), new(f["Fs"], h)
    while rd or rs:
        h = min((sorted(h + [r[0]]) for r in (rs, rd) if r), key=lambda c: sum(seg(a, b) for a, b in zip(c, c[1:])))
        rd, rs = new(rd, h), new(rs, h)
        fits.append(h)
    return fits


def _line(p):
    """Đường thẳng khớp các điểm p (bình phương tối thiểu toàn phần): (điểm trên đường, hướng đơn vị)."""
    c = p.mean(0)
    return c, np.linalg.svd(p - c)[2][0]


def _refine(xy, verts):
    """Mục 3.2: đỉnh = giao đường thẳng khớp 2 cạnh kề (bỏ 20% điểm sát 2 đầu mỗi cạnh). Cạnh quá ít điểm hoặc 2
    đường gần song song (giao ra xa) thì giữ đỉnh cũ."""
    m, n = len(verts), len(xy)
    lines = []
    for a, b in zip(verts, verts[1:] + verts[:1]):
        idx = np.arange(a, b + 1) if b > a else np.r_[np.arange(a, n), np.arange(0, b + 1)]
        cut = len(idx) // 5
        lines.append(_line(xy[idx[cut:len(idx) - cut]]) if len(idx) - 2 * cut >= 3 else None)
    out = []
    for i, v in enumerate(verts):
        l1, l2 = lines[i - 1], lines[i]
        p = xy[v]
        if l1 and l2:
            (c1, d1), (c2, d2) = l1, l2
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) > 0.1:                                   # lệch > ~6°
                s = ((c2[0] - c1[0]) * d2[1] - (c2[1] - c1[1]) * d2[0]) / den
                q = c1 + s * d1
                p = q if np.linalg.norm(q - xy[v]) < 0.15 * np.linalg.norm(xy.max(0) - xy.min(0)) else p
        out.append(tuple(map(float, p)))
    return out


def corners(points, n=None):
    """Đỉnh của nét kín [(x, y)] theo thứ tự vẽ. n: lấy fit kín có đúng n đỉnh, sai số nhỏ nhất (học sinh đã chọn
    loại hình) – không có thì []. Nét quá ngắn / ít điểm: []."""
    xy, _ = _prep(points)
    if len(xy) < 2 * END_SKIP + 3:
        return []
    f = features(points)
    thr = min(ERR_PX, ERR_FRAC * np.linalg.norm(xy.max(0) - xy.min(0))) ** 2
    seg = _seg_cost(xy)
    err = lambda c: sum(seg(a, b) for a, b in zip(c, c[1:] + c[:1])) / len(xy)   # sai số đa giác kín

    def prune(v, stop):                # bỏ dần đỉnh làm sai số tăng ít nhất, tới khi stop(đa giác sau khi bỏ)
        while len(v) > 3:
            m = len(v)              # bỏ v[i] chỉ đổi 2 cạnh kề nó -> chỉ tính phần sai số tăng thêm
            i = min(range(m), key=lambda i: seg(v[i - 1], v[(i + 1) % m]) - seg(v[i - 1], v[i])
                    - seg(v[i], v[(i + 1) % m]))
            cut = v[:i] + v[i + 1:]
            if stop(cut):
                break
            v = cut
        return v

    fits = hybrid_fits(f)
    if n is not None:                  # loại hình đã chọn: từ fit đủ mọi ứng viên bỏ dần còn đúng n đỉnh
        v = prune(fits[-1][:-1], lambda c: len(c) < n)
        return _refine(xy, v) if len(v) == n else []
    return _refine(xy, prune(fits[-1][:-1], lambda c: err(c) > thr))
