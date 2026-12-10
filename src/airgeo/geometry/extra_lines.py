"""Đường phụ học sinh vẽ thêm lên hình: đoạn từ 1 đỉnh tới cạnh đối diện (đường cao, trung tuyến, phân giác...)
và đoạn nối 2 điểm trên 2 cạnh (đường trung bình, đoạn song song, đoạn vuông góc...).

Lưu trong hình, shape["lines"]:
- từ đỉnh: {"v": đỉnh, "e": cạnh (nối đỉnh e với e+1), "t": vị trí chân trên cạnh (0..1),
  "snap": "height" | "median" | "bisector" | "diagonal" (tứ giác: tới đỉnh đối diện) | None}. Đã hít thì chân tính lại từ hình mỗi lần dùng.
- nối 2 cạnh: {"p": [cạnh, t], "q": [cạnh, t], "snap": "parallel" | "perp" | None, "k": cạnh làm hướng, "a": "p"|"q"}.
  Đã hít thì đầu "a" (neo) giữ t, đầu kia tính lại: giao của đường qua neo, song song / vuông góc với cạnh k,
  với cạnh của nó. Nên kéo, xoay, nhập số đo xong vẫn đúng là song song / vuông góc.
Vẽ lệch <= SNAP_DEG so với đường đặc biệt thì hít vào nó; kéo đầu đường tới gần (MAGNET px) cũng hít; đầu mút
gần trung điểm cạnh thì hít vào trung điểm.
"""
import math

from airgeo.geometry.measure import POLYGONS

VERTEX_R = 45       # đầu nét cách đỉnh <= bấy nhiêu px thì coi như bắt đầu từ đỉnh
EDGE_R = 40         # đầu kia cách đường thẳng chứa cạnh <= bấy nhiêu px
SNAP_DEG = 10.0     # lệch hướng <= bấy nhiêu độ so với đường đặc biệt thì hít vào
MAGNET = 15         # kéo đầu đường tới cách chỗ đặc biệt <= bấy nhiêu px thì hít vào
MID_R = 12          # đầu nét cách trung điểm cạnh <= bấy nhiêu px thì hít vào trung điểm
NAMES = {"height": "Đường cao", "median": "Trung tuyến", "bisector": "Phân giác", "diagonal": "Đường chéo",
         "midline": "Đường trung bình",
         "parallel": "Đoạn song song", "perp": "Đoạn vuông góc", None: "Đoạn thẳng"}
# tên chân đường (AH, AM, AK như SGK); đường chéo tới đỉnh nên lấy tên đỉnh (point_names), "E" chỉ là dự phòng
FEET = {"height": "H", "median": "M", "bisector": "K", "diagonal": "E", None: "E"}
SPARE = "DEFGNPQRSTUVXYZ"   # tên dự phòng khi tên ưu tiên đã dùng (không lấy H M K: dễ hiểu nhầm loại đường)


def _ends(shape, e):
    pts = shape["pts"]
    return pts[e], pts[(e + 1) % len(pts)]


def _at(shape, e, t):
    p, q = _ends(shape, e)
    return p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])


def special(shape, v, e):
    """{snap: t} – chân đường cao / trung tuyến / phân giác từ đỉnh v trên cạnh e (t theo đầu cạnh e)."""
    p, q = _ends(shape, e)
    a = shape["pts"][v]
    l2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1.0
    out = {"height": ((a[0] - p[0]) * (q[0] - p[0]) + (a[1] - p[1]) * (q[1] - p[1])) / l2}
    if shape["kind"] == "triangle":
        ap, aq = math.dist(a, p), math.dist(a, q)
        out["median"] = 0.5
        out["bisector"] = ap / (ap + aq)        # chân phân giác chia cạnh đối theo tỉ lệ 2 cạnh kề
    elif len(shape["pts"]) == 4:                # đường chéo: tới đỉnh đối diện (đầu / cuối cạnh không kề đỉnh v)
        opp = (v + 2) % 4
        out["diagonal"] = 1.0 if (e + 1) % 4 == opp else 0.0
    return out


def line_end(shape, line):
    """Chân đường từ đỉnh (điểm trên đường thẳng chứa cạnh e; đường cao tam giác tù thì ở phần kéo dài)."""
    t = special(shape, line["v"], line["e"])[line["snap"]] if line["snap"] else line["t"]
    return _at(shape, line["e"], t)


def _dir(shape, snap, k):
    """Hướng đoạn đã hít: song song cạnh k, hoặc vuông góc cạnh k."""
    p, q = _ends(shape, k)
    d = (q[0] - p[0], q[1] - p[1])
    return d if snap == "parallel" else (-d[1], d[0])


def _cross(shape, a, d, e):
    """Giao của đường qua a theo hướng d với đường thẳng chứa cạnh e."""
    p, q = _ends(shape, e)
    w = (q[0] - p[0], q[1] - p[1])
    den = w[0] * d[1] - w[1] * d[0] or 1e-9
    t = ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / den
    return p[0] + t * w[0], p[1] + t * w[1]


def ends(shape, line):
    """2 đầu mút của đường phụ (điểm ảnh)."""
    if "v" in line:
        return shape["pts"][line["v"]], line_end(shape, line)
    out = {w: _at(shape, *line[w]) for w in "pq"}
    if line.get("snap"):
        a = line["a"]
        o = "q" if a == "p" else "p"
        out[o] = _cross(shape, out[a], _dir(shape, line["snap"], line["k"]), line[o][0])
    return out["p"], out["q"]


def handles(shape, line):
    """[(đầu nào, điểm)] – chỗ cầm kéo: đường từ đỉnh chỉ kéo chân, đoạn nối 2 cạnh kéo được cả 2 đầu."""
    p, q = ends(shape, line)
    return [("q", q)] if "v" in line else [("p", p), ("q", q)]


def _par_edges(shape, e1, e2):
    """Cạnh mà đoạn nối cạnh e1, e2 có thể song song: tam giác – cạnh thứ 3; tứ giác – 2 cạnh còn lại nếu e1, e2
    đối nhau (2 cạnh kề nhau thì không)."""
    n = len(shape["pts"])
    if n == 3 or (e2 - e1) % n == 2:
        return [k for k in range(n) if k not in (e1, e2)]
    return []


def _mid(shape, e):
    return _at(shape, e, 0.5)


def kind(shape, line):
    """Loại đường: height / median / bisector (từ đỉnh), midline / parallel / perp (nối 2 cạnh), None = đoạn thường."""
    if "v" in line:
        return line["snap"]
    p, q = ends(shape, line)
    (e1, _), (e2, _) = line["p"], line["q"]
    # chữ nhật: nối trung điểm 2 cạnh kề cũng là đường trung bình (của tam giác cắt ra bởi đường chéo)
    if ((_par_edges(shape, e1, e2) or shape["kind"] == "rect") and math.dist(p, _mid(shape, e1)) < 0.5
            and math.dist(q, _mid(shape, e2)) < 0.5):
        return "midline"
    return line.get("snap")


def point_names(shape):
    """Tên 2 đầu mút từng đường phụ: [(tên đầu, tên cuối)]. Đường từ đỉnh: tên đỉnh + chân (H, M, K, E như SGK);
    đoạn nối 2 cạnh: M, N... Điểm trùng chỗ điểm đã đặt tên (chân trung tuyến M cũng là đầu đường trung bình) dùng
    lại tên đó; tên khác nhau thì không trùng nhau, không trùng tên đỉnh hay tâm O / I."""
    verts = "ABCD"[:len(shape["pts"])]
    used, named, out = set(verts) | {"O", "I"}, list(zip(shape["pts"], verts)), []   # đầu ở đỉnh (đường chéo): tên đỉnh

    def name(pt, pref):
        for p, n in named:
            if math.dist(p, pt) < 1:
                return n
        n = next(c for c in pref + SPARE if c not in used)
        used.add(n)
        named.append((pt, n))
        return n

    for line in shape.get("lines", []):
        p, q = ends(shape, line)
        if "v" in line:
            out.append((verts[line["v"]], name(q, FEET[line["snap"]])))
        else:
            out.append((name(p, "MNPQ"), name(q, "MNPQ")))
    return out


def foot_names(shape):
    """Tên chân / đầu cuối từng đường phụ."""
    return [n[-1] for n in point_names(shape)]


def describe(shape, i):
    """"Đường trung bình MN", "Đường cao CH"..."""
    return f'{NAMES[kind(shape, shape["lines"][i])]} {"".join(point_names(shape)[i])}'


def _project(shape, e, pos):
    """(t, khoảng cách) của pos lên đường thẳng chứa cạnh e."""
    p, q = _ends(shape, e)
    l2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1.0
    t = ((pos[0] - p[0]) * (q[0] - p[0]) + (pos[1] - p[1]) * (q[1] - p[1])) / l2
    foot = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
    return t, math.dist(pos, foot)


def _angle(a, b, c):
    """Góc (độ) giữa 2 hướng a->b và a->c."""
    d = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]) - math.atan2(c[1] - a[1], c[0] - a[0])) % 360
    return min(d, 360 - d)


def _line_deg(d1, d2):
    """Góc (độ, 0..90) giữa 2 đường thẳng theo hướng d1, d2."""
    d = math.degrees(math.atan2(d1[1], d1[0]) - math.atan2(d2[1], d2[0])) % 180
    return min(d, 180 - d)


def _snaps(shape, e1, e2):
    """Các kiểu hít của đoạn nối cạnh e1, e2: (snap, k)."""
    return [("parallel", k) for k in _par_edges(shape, e1, e2)] + [("perp", e1), ("perp", e2)]


def from_stroke(shape, raw):
    """Nét hở gần thẳng: 1 đầu ở đỉnh, đầu kia trên cạnh không đi qua đỉnh đó; hoặc 2 đầu trên 2 cạnh khác nhau
    -> đường phụ (dict) hoặc None."""
    if shape.get("kind") not in POLYGONS or len(raw) < 2:
        return None
    xy = [(p[0], p[1]) for p in raw]
    p0, p1 = xy[0], xy[-1]
    length = math.dist(p0, p1)
    if length < 40:
        return None
    ux, uy = (p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length
    if max(abs((x - p0[0]) * uy - (y - p0[1]) * ux) for x, y in xy) > max(12, 0.1 * length):
        return None                                   # nét cong: không phải đoạn thẳng
    return _from_vertex(shape, p0, p1) or _between_edges(shape, p0, p1)


def _from_vertex(shape, p0, p1):
    pts, n, best = shape["pts"], len(shape["pts"]), None
    for s, f in ((p0, p1), (p1, p0)):                 # vẽ từ đỉnh xuống hay từ cạnh lên đều được
        v = min(range(n), key=lambda i: math.dist(pts[i], s))
        if math.dist(pts[v], s) > VERTEX_R:
            continue
        if n == 4 and math.dist(pts[(v + 2) % 4], f) <= VERTEX_R:    # đỉnh -> đỉnh đối diện: đường chéo, tên theo
            return {"v": v, "e": (v + 1) % 4, "t": 1.0, "snap": "diagonal"}   # chiều vẽ (A -> C là AC)
        for e in range(n):
            if v in (e, (e + 1) % n):
                continue                              # cạnh đi qua chính đỉnh đó
            t, d = _project(shape, e, f)
            if d <= EDGE_R and -0.35 <= t <= 1.35 and (best is None or d < best[0]):
                best = (d, v, e, t)
    if best is None:
        return None
    _, v, e, t = best
    end = _at(shape, e, t)
    cands = special(shape, v, e)
    snap = min(cands, key=lambda k: _angle(pts[v], end, line_end(shape, {"v": v, "e": e, "snap": k})))
    if _angle(pts[v], end, line_end(shape, {"v": v, "e": e, "snap": snap})) > SNAP_DEG:
        snap = None
    return {"v": v, "e": e, "t": cands[snap] if snap else min(max(t, 0.0), 1.0), "snap": snap}


def _between_edges(shape, p0, p1):
    hits = []
    for f in (p0, p1):
        cands = [(d, e, t) for e in range(len(shape["pts"])) for t, d in [_project(shape, e, f)]
                 if d <= EDGE_R and 0.03 <= t <= 0.97]
        if not cands:
            return None
        _, e, t = min(cands)
        if abs(t - 0.5) * math.dist(*_ends(shape, e)) <= MID_R:
            t = 0.5                                   # hít vào trung điểm
        hits.append([e, t])
    (e1, t1), (e2, t2) = hits
    if e1 == e2:
        return None
    line = {"p": hits[0], "q": hits[1], "snap": None}
    a, b = _at(shape, e1, t1), _at(shape, e2, t2)
    d = (b[0] - a[0], b[1] - a[1])
    snap, k = min(_snaps(shape, e1, e2), key=lambda s: _line_deg(d, _dir(shape, *s)))
    if _line_deg(d, _dir(shape, snap, k)) <= SNAP_DEG:
        line.update(snap=snap, k=k, a="q" if t2 == 0.5 and t1 != 0.5 else "p")   # neo ở đầu đã hít trung điểm
    return line


def drag(shape, line, which, pos):
    """Kéo đầu which ("p" / "q") của đường phụ tới pos (chiếu lên cạnh của đầu đó). Gần chỗ đặc biệt <= MAGNET px
    thì hít vào (chân đường cao / trung tuyến / phân giác; trung điểm, chỗ song song / vuông góc – neo ở đầu kia),
    xa thì đường thường (đầu mút trong đoạn cạnh)."""
    if "v" in line:
        t, _ = _project(shape, line["e"], pos)
        size = math.dist(*_ends(shape, line["e"]))
        cands = special(shape, line["v"], line["e"])
        snap = min(cands, key=lambda k: abs(cands[k] - t))
        if abs(cands[snap] - t) * size > MAGNET:
            return dict(line, t=min(max(t, 0.0), 1.0), snap=None)
        return dict(line, t=cands[snap], snap=snap)
    other = "q" if which == "p" else "p"
    e, eo = line[which][0], line[other][0]
    anchor = ends(shape, line)[0 if other == "p" else 1]
    t, _ = _project(shape, e, pos)
    t = min(max(t, 0.02), 0.98)
    free = {which: [e, t], other: [eo, _project(shape, eo, anchor)[0]], "snap": None}
    here = _at(shape, e, t)
    spots = [(math.dist(here, _mid(shape, e)), None, None)]
    for snap, k in _snaps(shape, e, eo):
        spots.append((math.dist(here, _cross(shape, anchor, _dir(shape, snap, k), e)), snap, k))
    gap, snap, k = min(spots, key=lambda s: s[0])
    if gap > MAGNET:
        return free
    if snap is None:
        return dict(free, **{which: [e, 0.5]})
    return dict(free, snap=snap, k=k, a=other)


def slide(shape, line, grab, pos):
    """Cầm thân đường (lúc cầm là line, ở grab) kéo tới pos. Đoạn nối 2 cạnh: trượt giữ nguyên hướng, 2 đầu vẫn trên
    2 cạnh cũ nên dài / ngắn theo chỗ (gần đỉnh thì ngắn); 1 đầu tới gần trung điểm (MAGNET px) thì hít; đầu nào ra
    khỏi cạnh thì None (đứng yên). Đường từ đỉnh: quay quanh đỉnh, chân là giao của tia đỉnh -> pos với cạnh."""
    if "v" in line:
        v = shape["pts"][line["v"]]
        if math.dist(v, pos) < 10:
            return None
        return drag(shape, line, "q", _cross(shape, v, (pos[0] - v[0], pos[1] - v[1]), line["e"]))
    a, b = ends(shape, line)
    d = (b[0] - a[0], b[1] - a[1])
    (e1, _), (e2, _) = line["p"], line["q"]

    def at(s):                                        # 2 đầu của đường qua s theo hướng d
        return _cross(shape, s, d, e1), _cross(shape, s, d, e2)

    pa, pb = at((a[0] + pos[0] - grab[0], a[1] + pos[1] - grab[1]))
    for end, e in ((pa, e1), (pb, e2)):
        if math.dist(end, _mid(shape, e)) <= MAGNET:
            pa, pb = at(_mid(shape, e))
            break
    ta, tb = _project(shape, e1, pa)[0], _project(shape, e2, pb)[0]
    if not (0.02 <= ta <= 0.98 and 0.02 <= tb <= 0.98):
        return None
    return dict(line, p=[e1, ta], q=[e2, tb])
