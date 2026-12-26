"""v152 (the user's idea): a floor plan from Grog3D scans of the rooms. Each room is scanned on its own (Grog3D finds what its photos
share and puts it in space); on the set, each scan is put to real scale and straightened, and the scans are moved until the rooms meet;
then the scans, seen from above, give the plan: the floor of each space, its walls (the upright surfaces that reach the ceiling), the
doors (gaps in a wall down to the floor), the windows (gaps with wall below them) and the furniture (what stands on the floor away from
the walls). The result is a house as the plan readers give it (rooms, openings, items in metres over a plan picture), so the same house
review follows.

Everything here works on triangles in the set's world (metres, y up, the storey's floor at y = floor)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

CELL = 0.04  # metres per cell of the views from above


def stage_transform(triangles: np.ndarray, item: dict[str, Any]) -> np.ndarray:
    """A scan's triangles (as in its GLB) placed as the set's viewer places an asset that is not stretched (stage.js, buildAsset): turned
    by model_turn, its bounds' base centre to the origin, scaled to fit its box (size) keeping its proportions, then the object's scale,
    rotation (Euler XYZ, degrees) and position."""
    points = triangles.reshape(-1, 3).astype(np.float64)
    turn = math.radians(float(item.get("model_turn") or 0))
    if turn:
        c, s = math.cos(turn), math.sin(turn)
        points = points @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]).T
    low, high = points.min(axis=0), points.max(axis=0)
    base = np.array([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
    size = high - low
    box = item.get("size") or {}
    fit = min(float(box.get("w") or size[0]) / max(size[0], 1e-4), float(box.get("h") or size[1]) / max(size[1], 1e-4),
              float(box.get("d") or size[2]) / max(size[2], 1e-4))
    points = (points - base) * fit * np.array([float(value) for value in (item.get("scale") or [1, 1, 1])[:3]])
    rx, ry, rz = (math.radians(float(value)) for value in (item.get("rotation") or [0, 0, 0])[:3])
    turn_x = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    turn_y = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    turn_z = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    points = points @ (turn_x @ turn_y @ turn_z).T + np.array([float(value) for value in (item.get("position") or [0, 0, 0])[:3]])
    return points.reshape(-1, 3, 3)


def faces(triangles: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Centres, unit normals and areas of the triangles."""
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    length = np.linalg.norm(cross, axis=1)
    keep = length > 1e-12
    return triangles[keep].mean(axis=1), cross[keep] / length[keep, None], 0.5 * length[keep]


def surface_samples(triangles: np.ndarray, spacing: float = CELL / 2, most: int = 3_000_000) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points spread over the triangles, about one per spacing × spacing of surface (a large flat triangle, a table top or a floor,
    covers every cell it lies over, not only the one holding its centre), each with its triangle's normal and its share of the area."""
    centres, normals, areas = faces(triangles)
    keep = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) > 1e-12
    corners = triangles[keep]
    counts = np.clip(np.ceil(areas / (spacing * spacing)).astype(np.int64), 1, 400)
    if counts.sum() > most:
        counts = np.maximum(1, (counts * most / counts.sum()).astype(np.int64))
    which = np.repeat(np.arange(len(corners)), counts)
    rng = np.random.default_rng(3)
    u, v = rng.random(len(which)), rng.random(len(which))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    tri = corners[which]
    points = tri[:, 0] + u[:, None] * (tri[:, 1] - tri[:, 0]) + v[:, None] * (tri[:, 2] - tri[:, 0])
    return points, normals[which], (areas / counts)[which]


def floor_and_ceiling(centres: np.ndarray, normals: np.ndarray, areas: np.ndarray) -> tuple[float, float] | None:
    """The heights of the floor and of the ceiling: the lowest large level surface and the highest. A scan's surfaces are thin shells
    (seen from both sides), so the floor is where the most level area is in the lowest third, the ceiling in the highest."""
    level = np.abs(normals[:, 1]) > 0.85
    if level.sum() < 50:
        return None
    heights, weights = centres[level, 1], areas[level]
    low, high = float(np.percentile(heights, 1)), float(np.percentile(heights, 99))
    if high - low < 1e-3:
        return None
    bins = np.linspace(low - 0.01 * (high - low), high + 0.01 * (high - low), 201)
    histogram, edges = np.histogram(heights, bins=bins, weights=weights)
    middle = (edges[:-1] + edges[1:]) / 2
    third = (high - low) / 3
    bottom, top = middle < low + third, middle > high - third
    if not bottom.any() or not top.any():
        return None
    floor = float(middle[bottom][np.argmax(histogram[bottom])])
    ceiling = float(middle[top][np.argmax(histogram[top])])
    return (floor, ceiling) if ceiling > floor else None


def wall_angle(normals: np.ndarray, areas: np.ndarray) -> float:
    """How far (degrees, -45 to 45) the walls are turned from the x and z axes: the commonest direction of the upright surfaces."""
    upright = np.abs(normals[:, 1]) < 0.2
    if upright.sum() < 50:
        return 0.0
    angles = np.degrees(np.arctan2(normals[upright, 2], normals[upright, 0])) % 90.0
    histogram, edges = np.histogram(angles, bins=180, range=(0, 90), weights=areas[upright])
    histogram = histogram + np.roll(histogram, 1) + np.roll(histogram, -1)  # one bin either side, around the circle
    best = (edges[np.argmax(histogram)] + 0.25) % 90.0
    return best - 90.0 if best > 45.0 else best


def _grid(points: np.ndarray, origin: tuple[float, float], shape: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]:
    i = ((points[:, 0] - origin[0]) / CELL).astype(np.int64)
    j = ((points[:, 1] - origin[1]) / CELL).astype(np.int64)
    keep = (i >= 0) & (i < shape[1]) & (j >= 0) & (j < shape[0])
    return np.stack([j, i], axis=1), keep


def _raster(centres_xz, weights, mask, origin, shape) -> np.ndarray:
    image = np.zeros(shape, np.float32)
    cells, keep = _grid(centres_xz[mask], origin, shape)
    np.add.at(image, (cells[keep, 0], cells[keep, 1]), weights[mask][keep])
    return image


def _rectangles(inside: np.ndarray, least: int) -> list[tuple[int, int, int, int]]:
    """The space as rectangles (row0, col0, row1, col1, inclusive): the largest one left, again and again, while one of at least
    least × least cells is left."""
    left = inside.copy()
    found = []
    for _ in range(12):
        heights = np.zeros(left.shape[1], np.int64)
        best = (0, None)
        for row in range(left.shape[0]):
            heights = np.where(left[row], heights + 1, 0)
            stack: list[int] = []
            for col in range(len(heights) + 1):
                here = heights[col] if col < len(heights) else 0
                while stack and heights[stack[-1]] >= here:
                    top = stack.pop()
                    tall = heights[top]
                    start = stack[-1] + 1 if stack else 0
                    wide = col - start
                    if tall >= least and wide >= least and tall * wide > best[0]:
                        best = (tall * wide, (row - tall + 1, start, row, col - 1))
                stack.append(col)
        if best[1] is None:
            break
        r0, c0, r1, c1 = best[1]
        found.append(best[1])
        left[r0:r1 + 1, c0:c1 + 1] = False
        if left.sum() < 0.05 * inside.sum():
            break
    return found


def _overlaps(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


ITEM_WORDS = {"ca": {"wardrobe": "armari", "shelf": "prestatgeria", "cabinet": "moble", "counter": "taulell", "sofa": "sofà",
                     "chair": "cadira", "table": "taula", "bed": "llit", "pouf": "puf", "lamp": "llum", "rug": "catifa"},
              "es": {"wardrobe": "armario", "shelf": "estantería", "cabinet": "mueble", "counter": "encimera", "sofa": "sofá",
                     "chair": "silla", "table": "mesa", "bed": "cama", "pouf": "puf", "lamp": "lámpara", "rug": "alfombra"}}


def _shape_of(width: float, depth: float, height: float, by_wall: bool) -> str:
    """A first guess of what a lump of furniture is, from its size and height (the review names it)."""
    area, long_side, short_side = width * depth, max(width, depth), min(width, depth)
    if height >= 1.5:
        return "lamp" if area < 0.25 else ("wardrobe" if by_wall else "shelf")
    if height >= 1.05:
        return "cabinet"
    if height >= 0.8:
        if by_wall and short_side <= 0.8:
            return "counter"
        return "sofa" if long_side >= 1.4 else "chair"
    if height >= 0.6:
        return "table" if area >= 0.6 else "chair"
    if height >= 0.3:
        return "bed" if area >= 2.5 else ("table" if area >= 0.5 else "pouf")
    return "rug"


def plan_from_scans(triangles: np.ndarray, floor: float, ceiling: float, language: str = "ca") -> dict[str, Any]:
    """The house (as the plan readers give it, with "x" and "z" in metres from the picture's top-left corner) and the picture from
    above, from the scans' triangles in the set's world. floor, ceiling: the storey's floor and ceiling heights (y)."""
    import cv2
    centres, normals, areas = surface_samples(triangles)
    height = ceiling - floor
    y = centres[:, 1] - floor
    xz = centres[:, [0, 2]]
    low, high = xz.min(axis=0) - 0.3, xz.max(axis=0) + 0.3
    shape = (int((high[1] - low[1]) / CELL) + 1, int((high[0] - low[0]) / CELL) + 1)
    origin = (float(low[0]), float(low[1]))
    upright = np.abs(normals[:, 1]) < 0.35
    level_up = normals[:, 1] > 0.8

    def band(lo: float, hi: float) -> np.ndarray:
        image = _raster(xz, areas, upright & (y > lo) & (y < hi), origin, shape)
        return image > 0.25 * CELL * (hi - lo)  # a quarter of a wall standing in the cell

    top = band(max(2.15, height - 0.55), height - 0.12)  # above every door and window: the walls alone
    middle = band(1.0, 1.7)  # windows and doors are gaps here
    bottom = band(0.12, 0.6)  # only doors (and passages) are gaps here
    walls = cv2.morphologyEx(top.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    # the space: whatever the scan rebuilt up to 2 m (it rebuilds the inside of the room only), its holes filled, without the walls
    seen = _raster(xz, areas, (y > -0.1) & (y < 2.0), origin, shape) > 0.05 * CELL * CELL
    reach = int(0.3 / CELL) | 1
    seen = cv2.morphologyEx(seen.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((reach, reach), np.uint8))
    def enclosed(mask: np.ndarray) -> np.ndarray:
        flood = np.pad(mask.astype(np.uint8), 1).copy()
        cv2.floodFill(flood, np.zeros((shape[0] + 4, shape[1] + 4), np.uint8), (0, 0), 2)
        return flood[1:-1, 1:-1] != 2

    # what the walls close in (their gaps, doors included, sealed for this) and what the scan rebuilt: a floor the cameras did not see
    # (behind them) is still inside the walls
    seal = int(0.9 / CELL) | 1
    sealed = cv2.morphologyEx(walls.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((seal, seal), np.uint8))
    region = enclosed(seen) | enclosed(sealed)
    region = cv2.morphologyEx(region.astype(np.uint8), cv2.MORPH_OPEN, np.ones((reach, reach), np.uint8)) > 0
    inside = region & ~cv2.dilate(walls.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(inside.astype(np.uint8), connectivity=4)
    keep = np.zeros_like(inside)
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] * CELL * CELL >= 2.0:
            keep |= labels == label
    rooms, joins, openings, items = [], [], [], []
    words = ITEM_WORDS.get(language[:2], {})
    rects = [list(rect) for rect in _rectangles(keep, int(0.9 / CELL))]
    # each out to its wall: a strip beyond it that is still the space (cupboards standing to the ceiling along a wall look like a wall
    # from above, and were left out) joins it; a strip that is mostly wall is taken (to the wall's middle) and that side stops there
    stopped = [[False] * 4 for _ in rects]
    for _ in range(int(1.2 / CELL)):
        grown = False
        for index, rect in enumerate(rects):
            r0, c0, r1, c1 = rect
            strips = ((0, (r0 - 1, c0, r0 - 1, c1)), (2, (r1 + 1, c0, r1 + 1, c1)), (1, (r0, c0 - 1, r1, c0 - 1)), (3, (r0, c1 + 1, r1, c1 + 1)))
            for side, strip in strips:
                if stopped[index][side] or strip[0] < 0 or strip[1] < 0 or strip[2] >= shape[0] or strip[3] >= shape[1]:
                    continue
                cells_in = (slice(strip[0], strip[2] + 1), slice(strip[1], strip[3] + 1))
                if region[cells_in].mean() < 0.8 or any(_overlaps(strip, tuple(other)) for k, other in enumerate(rects) if k != index):
                    stopped[index][side] = True
                    continue
                rect[{0: 0, 2: 2, 1: 1, 3: 3}[side]] += -1 if side in (0, 1) else 1
                grown = True
                if walls[cells_in].mean() > 0.4:
                    stopped[index][side] = True
        if not grown:
            break
    rects = [tuple(rect) for rect in rects]
    for number, (r0, c0, r1, c1) in enumerate(rects, 1):
        # out to the middle of the wall the space stops at (one cell and a half beyond what is free)
        x0, z0 = c0 * CELL, r0 * CELL
        x1, z1 = (c1 + 1) * CELL, (r1 + 1) * CELL
        rooms.append({"room": f"Espai {number}" if language[:2] == "ca" else (f"Espacio {number}" if language[:2] == "es" else f"Space {number}"),
                      "x": round(x0, 3), "z": round(z0, 3), "width": round(x1 - x0, 3), "depth": round(z1 - z0, 3), "_cells": (r0, c0, r1, c1)})
    # spaces that touch along a side with no wall between are one open space
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            ra, rb = a["_cells"], b["_cells"]
            touch_rows = min(ra[2], rb[2]) - max(ra[0], rb[0])
            touch_cols = min(ra[3], rb[3]) - max(ra[1], rb[1])
            if (abs(ra[3] + 1 - rb[1]) <= 2 or abs(rb[3] + 1 - ra[1]) <= 2) and touch_rows > 0.6 / CELL \
                    or (abs(ra[2] + 1 - rb[0]) <= 2 or abs(rb[2] + 1 - ra[0]) <= 2) and touch_cols > 0.6 / CELL:
                joins.append({"a": a["room"], "b": b["room"], "open": True})
    # along each side of each space: wall to the top (or not: open), gaps in it (doors, windows)
    band_cells = int(0.2 / CELL)
    for room in rooms:
        r0, c0, r1, c1 = room["_cells"]
        sides = (("back", True, r0, c0, c1, -1), ("front", True, r1, c0, c1, 1), ("left", False, c0, r0, r1, -1), ("right", False, c1, r0, r1, 1))
        opened = []
        for side, along_x, line, first, last, out in sides:
            span = range(first, last + 1)

            def outside(grid, k, line=line, along_x=along_x):
                # the side's line, a little inside and out: where its wall stands
                if along_x:
                    return bool(grid[max(0, line - band_cells): line + band_cells + 1, k].any())
                return bool(grid[k, max(0, line - band_cells): line + band_cells + 1].any())

            has_top = np.array([outside(walls, k) for k in span])
            has_mid = np.array([outside(middle, k) for k in span])
            has_low = np.array([outside(bottom, k) for k in span])

            def runs(flags):
                found, start = [], None
                for index, flag in enumerate(list(flags) + [False]):
                    if flag and start is None:
                        start = index
                    elif not flag and start is not None:
                        found.append((start, index))
                        start = None
                return found

            neighbour = any(j["a"] == room["room"] or j["b"] == room["room"] for j in joins)
            for start, end in runs(~has_top):
                length = (end - start) * CELL
                if length >= 0.6:
                    opened.append({"side": side, "from": round(start * CELL, 3), "to": round(end * CELL, 3)})
            for start, end in runs(has_top & ~has_mid):
                length = (end - start) * CELL
                if length < 0.4:
                    continue
                door = not has_low[start:end].mean() > 0.5
                if door and not 0.6 <= length <= 2.6:
                    continue
                middle_at = (start + end) / 2 * CELL
                if along_x:
                    x = room["x"] + middle_at
                    z = room["z"] if side == "back" else room["z"] + room["depth"]
                else:
                    z = room["z"] + middle_at
                    x = room["x"] if side == "left" else room["x"] + room["width"]
                openings.append({"kind": "door" if door else "window", "x": round(x, 3), "z": round(z, 3), "width": round(length, 2),
                                 **({"style": "double"} if door and length > 1.1 else {})})
            del neighbour
        if opened:
            room["open"] = opened
    # the furniture: what stands on the floor of the space, away from the walls. Per cell: how high things rise up to 1.35 m (a
    # counter, a table, a sofa) and whether something tall stands there all the way up (a wardrobe; hanging cupboards and lamps leave a
    # gap below them, so they are not furniture on the floor); a piece is a lump that touches the floor somewhere (legs, a plinth)
    lifted = (y > 0.12) & (y < 1.35)
    rise = np.zeros(shape, np.float32)
    lowest = np.full(shape, 9.0, np.float32)
    cells, valid = _grid(xz[lifted], origin, shape)
    np.maximum.at(rise, (cells[valid, 0], cells[valid, 1]), y[lifted][valid])
    near_floor = (y > 0.02) & (y < 0.35) & upright
    cells_f, valid_f = _grid(xz[near_floor], origin, shape)
    np.minimum.at(lowest, (cells_f[valid_f, 0], cells_f[valid_f, 1]), y[near_floor][valid_f])
    mid_band = _raster(xz, areas, upright & (y > 1.0) & (y < 1.35), origin, shape) > 0
    tall_band = _raster(xz, areas, upright & (y > 1.45) & (y < 1.9), origin, shape) > 0
    space = keep | cv2.dilate(keep.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    wall_zone = cv2.dilate(walls.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    stuff = (rise > 0.25) & space & ~wall_zone
    stuff = cv2.morphologyEx(stuff.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(stuff, connectivity=4)
    near_wall = cv2.dilate(walls.astype(np.uint8), np.ones((int(0.3 / CELL) * 2 + 1,) * 2, np.uint8)).astype(bool)
    for label in range(1, count):
        piece = labels == label
        if piece.sum() * CELL * CELL < 0.06 or not (lowest[cv2.dilate(piece.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)] < 0.3).any():
            continue  # too small, or it does not reach the floor (a hanging lamp)
        rows, cols = np.nonzero(piece)
        box = (rows.min(), cols.min(), rows.max(), cols.max())
        filled = piece.sum() / ((box[2] - box[0] + 1) * (box[3] - box[1] + 1))
        # an L or a U (kitchen counters round the walls) as its straight runs; anything else whole
        parts = (_rectangles(piece, max(2, int(0.3 / CELL))) or []) if filled < 0.6 else [box]
        if not parts:
            continue
        for r0, c0, r1, c1 in parts:
            block = np.zeros_like(piece)
            block[r0:r1 + 1, c0:c1 + 1] = True
            block &= piece
            if block.sum() * CELL * CELL < 0.05:
                continue
            top_of = float(np.percentile(rise[block], 85))
            if (tall_band & block).sum() > 0.5 * block.sum() and (mid_band & block).sum() > 0.5 * block.sum():
                top_of = 2.0  # it stands all the way up
            width, depth = (c1 - c0 + 1) * CELL, (r1 - r0 + 1) * CELL
            kind = _shape_of(width, depth, top_of, bool((block & near_wall).any()))
            items.append({"what": words.get(kind, kind), "shape": kind, "x": round(c0 * CELL, 3), "z": round(r0 * CELL, 3),
                          "width": round(width, 3), "depth": round(depth, 3), "height": round(top_of, 2), "faces": "down"})
    for room in rooms:
        room.pop("_cells", None)
    # the picture: floor light, furniture by height in warm greys, walls black
    picture = np.full(shape + (3,), 255, np.uint8)
    picture[keep] = (236, 240, 242)
    shade = np.clip(1 - rise / 1.6, 0.35, 1)
    furniture = (stuff > 0)
    for channel, base in enumerate((150, 170, 190)):
        layer = picture[..., channel].astype(np.float32)
        layer[furniture] = base * shade[furniture]
        picture[..., channel] = layer.astype(np.uint8)
    picture[walls] = (30, 30, 30)
    scale_up = 4  # 1 cm a pixel
    picture = cv2.resize(picture, (shape[1] * scale_up, shape[0] * scale_up), interpolation=cv2.INTER_NEAREST)
    return {"house": {"height": round(height, 2), "rooms": rooms, "openings": openings, "items": items, "joins": joins,
                      "plan_image": {"width": int(picture.shape[1]), "height": int(picture.shape[0]), "metres_per_pixel": CELL / scale_up}},
            "picture": picture, "origin": origin}
