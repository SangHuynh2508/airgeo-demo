"""Tìm đỉnh theo Sezgin, Stahovich & Davis (PUI 2001), mục 3.1.1: tốc độ + độ cong, lọc theo trung bình,
ghép lai (hybrid fit) chọn theo sai số bình phương nhỏ nhất."""
import math

import numpy as np
import pytest

from airgeo.geometry.recognize import recognize
from airgeo.geometry.sezgin import corners, features

rng = np.random.default_rng(1)


def hand(corners_, step=15, noise=1.5, slow=0.35, start=0.0):
    """Nét kín vẽ tay qua các đỉnh, ~step px 1 điểm: chậm lại ở góc (tay người chậm khi đổi hướng – ý chính của bài
    báo), rung nhẹ; start: bắt đầu ở giữa cạnh đầu (tỉ lệ dọc cạnh)."""
    c = np.asarray(corners_, float)
    pts, t = [], 0.0
    sides = list(zip(c, np.roll(c, -1, axis=0)))
    seq = [(i, k / m) for i, (a, b) in enumerate(sides) for m in [max(3, int(np.linalg.norm(b - a) / step))]
           for k in range(m)]
    k0 = next(j for j, (i, _) in enumerate(seq) if i == 0 and _ >= start)
    seq = seq[k0:] + seq[:k0] + [seq[k0]]
    for i, u in seq:
        a, b = sides[i]
        p = a + (b - a) * u + rng.normal(0, noise, 2)
        edge = min(u, 1 - u)                                   # gần góc -> bước thời gian dài (tay chậm)
        t += 1 / 30 * (1 + (1 / slow - 1) * math.exp(-edge * 12))
        pts.append((p[0], p[1], t))
    return pts


def _near(found, want, tol=14):
    return len(found) == len(want) and all(min(math.dist(f, w) for f in found) < tol for w in want)


def test_triangle_started_in_the_middle_of_a_side_has_three_corners():
    tri = [(100, 400), (500, 400), (260, 100)]
    assert _near(corners(hand(tri, start=0.5)), tri)


def test_rectangle_has_four_corners():
    rect = [(100, 100), (500, 100), (500, 350), (100, 350)]
    assert _near(corners(hand(rect)), rect)


def test_thin_rectangle_keeps_its_short_sides():
    # Hình 8 trong bài báo: hình chữ nhật mảnh (8:1); approxPolyDP (epsilon theo chu vi) hay cắt mất cạnh ngắn
    thin = [(100, 300), (600, 300), (600, 360), (100, 360)]
    assert _near(corners(hand(thin)), thin, 20)
    assert recognize(hand(thin))["kind"] == "rect"


def test_speed_and_curvature_candidates_come_from_average_based_filtering():
    rect = [(100, 100), (500, 100), (500, 350), (100, 350)]
    f = features(hand(rect))
    assert f["speed_thr"] == pytest.approx(0.9 * np.mean(f["speed"]))
    assert f["curv_thr"] == pytest.approx(np.mean(f["curv"]))
    assert all(f["speed"][i] < f["speed_thr"] for i in f["Fs"]) and all(f["curv"][i] > f["curv_thr"] for i in f["Fd"])


def test_trapezoid_choice_takes_the_best_four_corner_fit():
    trap = [(100, 400), (500, 400), (420, 300), (180, 300)]
    assert _near(corners(hand(trap), n=4), trap)


def test_dense_noisy_trap_without_timestamps_is_still_a_trap():
    """Điểm dày 6 px, rung 2–5 px, t = 0 (không có tốc độ): chỉ còn độ cong; đỉnh rác phải bị tỉa."""
    rnd = np.random.default_rng(7)
    trap = [(300, 500), (700, 500), (606, 300), (393, 300)]
    for noise in (2, 5):
        for _ in range(10):
            pts = []
            for a, b in zip(trap, trap[1:] + trap[:1]):
                n = int(math.dist(a, b) / 6)
                pts += [(a[0] + (b[0] - a[0]) * i / n + rnd.normal(0, noise),
                         a[1] + (b[1] - a[1]) * i / n + rnd.normal(0, noise), 0) for i in range(n)]
            assert recognize(pts + pts[:1])["kind"] == "trap"
