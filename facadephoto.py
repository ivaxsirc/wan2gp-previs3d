"""v187 (the user: «now the real picture of the façade should go on the house, and it should join the two windows below and make
them bigger, as like as it can … would a PSD of the real picture, marking the windows and how far the walls go, help?»).

The user marks a photo of one side of the house in Photoshop: on a layer «Façana» the whole face of the house (from the bottom
corner on one side to the top corner on the other: in a photo taken from an angle, a slanting four-sided shape), on «Finestres» each
pane of glass, on «Portes» each door. The face is straightened (the four corners to a rectangle) and each opening is measured on it as
a share of the face's width and height. Those shares, laid on the side of the house built from the plans, give the openings in metres;
that side is built again with them: its walls round the openings, a window or a door in each."""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np

FACADE_WORDS = ("faça", "faca", "facha", "facade", "front")


def corners_of(mask: np.ndarray) -> np.ndarray | None:
    """The four corners of the painted face, in order: top left, top right, bottom right, bottom left (as the picture shows them)."""
    contours, _ = cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    shape = max(contours, key=cv2.contourArea)
    if cv2.contourArea(shape) < 100:
        return None
    hull = cv2.convexHull(shape)
    quad = None
    for share in (0.01, 0.02, 0.03, 0.05, 0.08, 0.12):
        approx = cv2.approxPolyDP(hull, share * cv2.arcLength(hull, True), True).reshape(-1, 2)
        if len(approx) == 4:
            quad = approx.astype(np.float32)
            break
    if quad is None:  # not four corners: the smallest four-sided shape round it
        quad = cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float32)
    sums, diffs = quad.sum(axis=1), quad[:, 0] - quad[:, 1]
    return np.array([quad[np.argmin(sums)], quad[np.argmax(diffs)], quad[np.argmax(sums)], quad[np.argmin(diffs)]], np.float32)


def openings_on(face: np.ndarray, layer: np.ndarray | None, kind: str) -> list[dict[str, Any]]:
    """Each painted piece of a layer as an opening on the straightened face: its left, right, top and bottom as shares (0 to 1) of
    the face's width (from its left) and height (from its top)."""
    if layer is None:
        return []
    mask = (layer[..., 3] > 60).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    unit = cv2.getPerspectiveTransform(face, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32))
    found = []
    for index in range(1, count):
        if stats[index, 4] < 40:
            continue
        ys, xs = np.nonzero(labels == index)
        points = np.stack([xs, ys], axis=1).astype(np.float32)[:: max(1, len(xs) // 4000)]
        flat = cv2.perspectiveTransform(points.reshape(-1, 1, 2), unit).reshape(-1, 2)
        u0, v0 = np.percentile(flat, 2, axis=0)
        u1, v1 = np.percentile(flat, 98, axis=0)
        u0, u1, v0, v1 = (float(np.clip(v, 0, 1)) for v in (u0, u1, v0, v1))
        if u1 - u0 < 0.01 or v1 - v0 < 0.01:
            continue
        found.append({"kind": kind, "u": [round(u0, 4), round(u1, 4)], "v": [round(v0, 4), round(v1, 4)]})
    found.sort(key=lambda item: (item["v"][0] > 0.5, item["u"][0]))
    return found


# which way each side of the plan faces, and which end of it is on the left for someone standing outside looking at it
SIDES = {
    "bottom": {"axis": "x", "face": "z", "outward": 1, "left_is_low": True},
    "top": {"axis": "x", "face": "z", "outward": -1, "left_is_low": False},
    "left": {"axis": "z", "face": "x", "outward": -1, "left_is_low": True},
    "right": {"axis": "z", "face": "x", "outward": 1, "left_is_low": False},
}


def wall_minus(a0: float, a1: float, y0: float, y1: float, holes: list[tuple[float, float, float, float]]) -> list[tuple[float, float, float, float]]:
    """A wall's face (along a0..a1, up y0..y1) less its openings, cut into boxes (a0, a1, y0, y1): each as long across as it can go."""
    xs = sorted({a0, a1, *[v for hole in holes for v in hole[:2]]})
    ys = sorted({y0, y1, *[v for hole in holes for v in hole[2:]]})
    xs = [x for x in xs if a0 <= x <= a1]
    ys = [y for y in ys if y0 <= y <= y1]

    def solid(i: int, j: int) -> bool:
        cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        return not any(h[0] < cx < h[1] and h[2] < cy < h[3] for h in holes)

    used = [[False] * (len(xs) - 1) for _ in range(len(ys) - 1)]
    out = []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            if used[j][i] or not solid(i, j):
                continue
            i1 = i
            while i1 + 1 < len(xs) - 1 and not used[j][i1 + 1] and solid(i1 + 1, j):
                i1 += 1
            j1 = j
            while j1 + 1 < len(ys) - 1 and all(not used[j1 + 1][a] and solid(a, j1 + 1) for a in range(i, i1 + 1)):
                j1 += 1
            for b in range(j, j1 + 1):
                for a in range(i, i1 + 1):
                    used[b][a] = True
            if xs[i1 + 1] - xs[i] > 0.01 and ys[j1 + 1] - ys[j] > 0.01:
                out.append((xs[i], xs[i1 + 1], ys[j], ys[j1 + 1]))
    return out


# v188 (the user's photo marked with outlines: «murs» red, «finestres» blue, «fustes» green; «think it has volume»): a face outlined
# all round with, inside, the outlines of its recesses (the render frame stands out; the glass and the wood sit back in it).

WALL_WORDS = ("mur", "paret", "wall", "pared", "faça", "faca", "facha", "facade", "front")
WOOD_WORDS = ("fust", "wood", "madera", "made", "timber")


def regions(layer: np.ndarray | None) -> list[np.ndarray]:
    """Each closed outline drawn on a layer filled (or each painted area), as a mask; the biggest first. An outline drawn inside
    another is a region of its own, not part of the one round it."""
    if layer is None:
        return []
    line = (layer[..., 3] > 60).astype(np.uint8)
    line = cv2.morphologyEx(line, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(line)
    found = []
    for index in range(1, count):
        if stats[index, 4] < 30:
            continue
        piece = (labels == index).astype(np.uint8)
        contours, _ = cv2.findContours(piece, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        filled = np.zeros_like(piece)
        cv2.drawContours(filled, contours, -1, 1, thickness=cv2.FILLED)
        if filled.sum() < 200:
            continue
        found.append(filled)
    found.sort(key=lambda mask: -int(mask.sum()))
    return found


def _line(p: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return p.astype(np.float64), (q - p).astype(np.float64)


def _meet(a: tuple[np.ndarray, np.ndarray], b: tuple[np.ndarray, np.ndarray]) -> np.ndarray | None:
    (p, r), (q, s) = a, b
    cross = r[0] * s[1] - r[1] * s[0]
    if abs(cross) < 1e-9:
        return None
    t = ((q - p)[0] * s[1] - (q - p)[1] * s[0]) / cross
    return p + t * r


def front_of(silhouette: np.ndarray) -> np.ndarray | None:  # noqa: C901
    """The front face's four corners in a photo where the house's side shows too: the left edge, the bottom and the top edge of its
    outline as lines; the right edge through the bottom's far end, parallel to the left one (the photo's verticals stay nearly upright).
    Top left, top right, bottom right, bottom left."""
    front_of.top_edge = None
    contours, _ = cv2.findContours(silhouette.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    shape = max(contours, key=cv2.contourArea)
    points = cv2.approxPolyDP(shape, 0.006 * cv2.arcLength(shape, True), True).reshape(-1, 2).astype(np.float64)
    if len(points) < 4:
        return None
    centre = points.mean(axis=0)
    edges = [(points[i], points[(i + 1) % len(points)]) for i in range(len(points))]

    def best(test) -> tuple[np.ndarray, np.ndarray] | None:
        chosen = [edge for edge in edges if test(edge)]
        return max(chosen, key=lambda e: float(np.hypot(*(e[1] - e[0]))), default=None)

    upright = lambda e: abs(e[1][0] - e[0][0]) < 0.35 * abs(e[1][1] - e[0][1])
    level = lambda e: abs(e[1][1] - e[0][1]) < 0.35 * abs(e[1][0] - e[0][0])
    left = best(lambda e: upright(e) and (e[0][0] + e[1][0]) / 2 < centre[0])
    bottom = best(lambda e: level(e) and (e[0][1] + e[1][1]) / 2 > centre[1])
    top = best(lambda e: level(e) and (e[0][1] + e[1][1]) / 2 < centre[1])
    if left is None or bottom is None or top is None:
        return None
    left_line, bottom_line, top_line = _line(*left), _line(*bottom), _line(*top)
    far = bottom[0] if bottom[0][0] > bottom[1][0] else bottom[1]
    right_line = (far, left_line[1])
    corners = [_meet(top_line, left_line), _meet(top_line, right_line), _meet(bottom_line, right_line), _meet(bottom_line, left_line)]
    if any(corner is None for corner in corners):
        return None
    front_of.top_edge = np.array(sorted(top, key=lambda point: point[0]), np.float32)  # v189: where the top storey's face ends
    return np.array(corners, np.float32)


def top_span(face: np.ndarray, edge: np.ndarray | None) -> list[float] | None:
    """v189 (the user: «the first floor does not cover the same ground as the ground floor: in the photo the top part is smaller»):
    the top edge of the outline, from its left end to its right end, as shares of the face's width: how far the top storey goes."""
    if edge is None:
        return None
    unit = cv2.getPerspectiveTransform(face, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32))
    ends = cv2.perspectiveTransform(edge.reshape(-1, 1, 2).astype(np.float32), unit).reshape(-1, 2)
    left, right = float(np.clip(ends[0][0], 0, 1)), float(np.clip(ends[1][0], 0, 1))
    return [round(left, 4), round(right, 4)] if right - left > 0.2 else None


def snapped(boxes: list[tuple[float, float, float, float]], edges: list[float], reach: float = 0.15,
            levels: list[float] | None = None) -> list[tuple[float, float, float, float]]:
    """v189 (a thin grey column showed between the wood and the glass): ends of boxes drawn by hand a little short of an edge (the
    recess's, the glass's) taken to it; and their tops and bottoms to the recess's top and bottom (levels)."""
    def near(value: float, targets: list[float]) -> float:
        best = min(targets, key=lambda target: abs(target - value), default=value)
        return best if abs(best - value) <= reach else value
    def near_level(value: float) -> float:  # tops and bottoms reach further: on a side seen from an angle they are drawn slanting
        best = min(levels or [], key=lambda target: abs(target - value), default=value)
        return best if abs(best - value) <= max(reach, 0.35) else value
    out = []
    for a0, a1, b, t in boxes:
        out.append((near(a0, edges), near(a1, edges), near_level(b), near_level(t)))
    return [box for box in out if box[1] - box[0] > 0.05 and box[3] - box[2] > 0.05]


def shares_of(face: np.ndarray, masks: list[np.ndarray], kind: str) -> list[dict[str, Any]]:
    """Regions as shares of the straightened face (u from its left, v from its top), as openings_on does for painted layers."""
    unit = cv2.getPerspectiveTransform(face, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32))
    found = []
    for mask in masks:
        ys, xs = np.nonzero(mask)
        points = np.stack([xs, ys], axis=1).astype(np.float32)[:: max(1, len(xs) // 4000)]
        flat = cv2.perspectiveTransform(points.reshape(-1, 1, 2), unit).reshape(-1, 2)
        u0, v0 = np.percentile(flat, 1, axis=0)
        u1, v1 = np.percentile(flat, 99, axis=0)
        u0, u1, v0, v1 = (float(np.clip(v, 0, 1)) for v in (u0, u1, v0, v1))
        if u1 - u0 < 0.01 or v1 - v0 < 0.01:
            continue
        found.append({"kind": kind, "u": [round(u0, 4), round(u1, 4)], "v": [round(v0, 4), round(v1, 4)]})
    return found


def cells(layer: np.ndarray) -> tuple[np.ndarray, list[np.ndarray], list[np.ndarray]]:
    """The spaces the lines of a layer close in: (the whole shape outlined, the spaces next to the outside, the spaces inside others).
    On the walls' layer: the face (with the house's side, if it shows), the frame round the recesses, and the recesses."""
    line = (layer[..., 3] > 60).astype(np.uint8) * 255
    line = cv2.morphologyEx(line, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    free = cv2.bitwise_not(line)
    pad = cv2.copyMakeBorder(free, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255)
    cv2.floodFill(pad, np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8), (0, 0), 128)
    outside = (pad == 128)[1:-1, 1:-1]
    shape = ~outside
    count, labels, stats, _ = cv2.connectedComponentsWithStats(((free > 0) & ~outside).astype(np.uint8), connectivity=4)
    reach = cv2.dilate(outside.astype(np.uint8), np.ones((11, 11), np.uint8)) > 0
    edge, inner = [], []
    for index in range(1, count):
        if stats[index, 4] < 150:
            continue
        cell = labels == index
        (edge if (cell & reach).any() else inner).append(cell)
    return shape, edge, inner


def side_of(shape: np.ndarray, face: np.ndarray, top: list[float] | None) -> np.ndarray | None:
    """v191 (the user: «the top floor's right side is wood too, don't you see it?»): the top storey's side that shows to the right of its
    face in a photo from an angle, as a mask: right of where the top storey's face ends, above the roof of the storey below (which, in the
    face's plane, is a level line in the straightened face)."""
    if not top or top[1] > 0.97:
        return None
    ys, xs = np.nonzero(shape)
    unit = cv2.getPerspectiveTransform(face, np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32))
    flat = cv2.perspectiveTransform(np.stack([xs, ys], axis=1).astype(np.float32).reshape(-1, 1, 2), unit).reshape(-1, 2)
    right = flat[:, 0] > top[1] + 0.005
    if right.sum() < 200:
        return None
    bins = np.clip(((flat[right, 0] - top[1]) / max(1e-6, 1 - top[1]) * 60).astype(int), 0, 59)
    highest = np.full(60, np.inf)
    np.minimum.at(highest, bins, flat[right, 1])
    known = highest[np.isfinite(highest)]
    if known.size < 4:
        return None
    below_roof = known[known > 0.25]
    if below_roof.size == 0:
        return None
    roof = float(np.median(below_roof))  # the lower storey's roof line, where the top storey does not stand on it
    columns = np.flatnonzero(highest < roof - 0.05)
    if columns.size == 0:
        return None
    keep = right.copy()
    keep[right] = np.isin(bins, columns) & (flat[right, 1] < roof - 0.01)
    mask = np.zeros(shape.shape, np.uint8)
    mask[ys[keep], xs[keep]] = 1
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return mask if mask.sum() > 300 else None


# the side that shows to the right of a face in the photo, for each face of the plan (what is on the right of someone looking at it)
RIGHT_OF = {"bottom": "right", "top": "left", "left": "bottom", "right": "top"}


def side_corners(mask: np.ndarray) -> np.ndarray | None:
    """v191: a side seen from an angle has a steep top edge: its four corners ordered by side, not by sums: the two on the left (the
    corner by the face, top then bottom) and the two on the right (the far end)."""
    contours, _ = cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
    quad = None
    for share in (0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.18):
        approx = cv2.approxPolyDP(hull, share * cv2.arcLength(hull, True), True).reshape(-1, 2)
        if len(approx) == 4:
            quad = approx.astype(np.float32)
            break
    if quad is None:
        return None
    by_x = quad[np.argsort(quad[:, 0])]
    near = by_x[:2][np.argsort(by_x[:2, 1])]
    far = by_x[2:][np.argsort(by_x[2:, 1])]
    return np.array([near[0], far[0], far[1], near[1]], np.float32)
