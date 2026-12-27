"""v181 (the user's idea): the walls of a storey drawn by hand on a layer of their own over its plan (Photoshop, «Murs»), built as they
are drawn. Each wall outlined (or painted solid, or drawn as a thick line) is filled; its outline is squared up (the hand's slants and
wobbles straightened, the walls that line up made to line up); it is cut into boxes. The gaps between the ends of two walls in line are
the openings: in an outside wall a window, inside a door; the user puts right which is which, and leaves out a gap that is no opening.
The size comes from the doors (an inside door is about 0.85 m wide), or from the width the user gives."""
from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np

DOOR_WIDTH = 0.85
DOOR_TOP = 2.1
WINDOW_SILL = 0.9
WINDOW_TOP = 2.1
LEAST_WALL = 0.1  # a wall drawn as a thin line is built at least this thick


def drawn_mask(rgba: np.ndarray) -> np.ndarray:
    """The drawn pixels of a layer: what is not transparent; on a picture without transparency, what is not white or near it."""
    alpha = rgba[..., 3]
    if (alpha < 250).mean() > 0.05:
        mask = alpha > 60
    else:
        rgb = rgba[..., :3].astype(np.int16)
        lum = rgb.mean(axis=2)
        spread = rgb.max(axis=2) - rgb.min(axis=2)
        mask = (lum < 120) | (spread > 90)
    return mask.astype(np.uint8) * 255


def light_paper(rgb: np.ndarray) -> np.ndarray:
    """v205 (the user's office plan, light lines on dark blue): a plan on dark paper made a plan on white, its lines dark. Turning the
    colours round is not enough: the paper is lighter in the middle than at its edges, and that patch, turned round, read as wall. So the
    paper is taken away first (each point less the paper round it), then what stands out is the line, drawn black on white."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    if float(np.median(gray)) >= 100:  # light paper: as it is
        return rgb
    size = max(31, (max(gray.shape) // 30) | 1)  # wider than a wall, narrower than a room
    small = max(1, max(gray.shape) // 800)  # the paper found at a smaller size: the same, and quicker
    paper = cv2.medianBlur(cv2.resize(gray, (gray.shape[1] // small, gray.shape[0] // small), interpolation=cv2.INTER_AREA), (size // small) | 1)
    paper = cv2.resize(paper, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_LINEAR)
    lines = cv2.subtract(gray, paper)
    top = max(1.0, float(np.percentile(lines, 99)))  # the brightest lines full black: the hatched walls dark enough to read as wall
    lines = np.clip(lines.astype(np.float32) * (255.0 / top), 0, 255).astype(np.uint8)
    return cv2.cvtColor(255 - lines, cv2.COLOR_GRAY2RGB)


def proposed_walls(rgb: np.ndarray, density: float = 0.55) -> np.ndarray:
    """v182: the walls of a plan found by the plugin, as a first proposal for the user to put right in Photoshop. A plan's walls are
    painted solid, dark or hatched in grey: where most of the pixels round a point are grey or dark, it is wall. The floor (white,
    wood), the furniture's thin lines, the window frames (thin lines with white between) and the words (small pieces on their own)
    are not. Tried on the user's plan against the walls they outlined: the 4 doors, 4 of 5 windows and the same scale."""
    rgb = light_paper(rgb)  # v205: a plan drawn light on dark (a blueprint) made dark lines on white first
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lum = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    wall_like = ((hsv[..., 1] < 25) & (lum < 215)) | (lum < 110)
    dense = cv2.blur(wall_like.astype(np.float32), (9, 9)) >= density
    mask = cv2.morphologyEx(dense.astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count <= 1:
        return mask
    biggest = stats[1:, 4].max()
    keep = np.zeros_like(mask)
    for index in range(1, count):
        if stats[index, 4] >= 0.08 * biggest:  # the walls are big joined pieces; a word or a handrail is a small one on its own
            keep[labels == index] = 255
    return keep


def mend(line: np.ndarray) -> np.ndarray:
    """v258 (the user: «the walls must be respected 100%»): a wall painted in broken strokes (a dry brush, a pen run fast, a layer
    read back with soft edges) was many crumbs, and the small ones were dropped: the bathroom lost its wall. The breaks along a wall,
    a few pixels long (far less than a door), are closed along it; then specks with no wall near are taken away."""
    span = max(5, int(round(max(line.shape) / 90)))
    mended = line.copy()
    for kernel in (np.ones((1, span), np.uint8), np.ones((span, 1), np.uint8)):
        mended = cv2.bitwise_or(mended, cv2.morphologyEx(line, cv2.MORPH_CLOSE, kernel))
    # each wall a little fuller where its stroke is thin, thin crumbs joined to it
    mended = cv2.morphologyEx(mended, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats((mended > 0).astype(np.uint8), connectivity=8)
    least = max(6, span * span // 2)
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] < least and max(stats[index, cv2.CC_STAT_WIDTH], stats[index, cv2.CC_STAT_HEIGHT]) < span * 2:
            mended[labels == index] = 0
    return mended


def solid_walls(line: np.ndarray) -> np.ndarray:
    """Outlined walls filled. Everything the outside cannot reach is filled, then the rooms closed all round (no door drawn in them)
    are taken out again: a wall is thin, a room is not."""
    line = cv2.morphologyEx(line, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    pad = cv2.copyMakeBorder(line, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=0)
    flood = pad.copy()
    cv2.floodFill(flood, np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8), (0, 0), 128)
    solid = (flood != 128).astype(np.uint8)[2:-2, 2:-2] * 255
    inside = cv2.subtract(solid, line)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(inside, connectivity=4)
    if count > 1:
        reach = cv2.distanceTransform(inside, cv2.DIST_L2, 3)
        widest = np.zeros(count)
        np.maximum.at(widest, labels.ravel(), reach.ravel())
        # the inside of an outlined wall is a few pixels across; a room (closed all round by walls drawn as lines, or with no door
        # drawn) is many times that: wider than about a fortieth of the drawing
        room = max(8.0, 0.025 * max(line.shape))
        for index in range(1, count):
            if widest[index] > room:  # a room closed all round, not the inside of a wall
                solid[labels == index] = 0
    return solid


def _clusters(values: list[float], reach: float) -> dict[float, float]:
    """Values within reach of each other made one (their mean): walls that line up on the drawing line up exactly."""
    out: dict[float, float] = {}
    ordered = sorted(set(values))
    group: list[float] = []
    for value in ordered + [math.inf]:
        if group and value - group[-1] > reach:
            mean = round(sum(group) / len(group) * 2) / 2
            for member in group:
                out[member] = mean
            group = []
        group.append(value)
    return out


def _square(points: np.ndarray) -> list[tuple[float, float]] | None:
    """A drawn outline as a polygon with only straight-across and up-and-down sides."""
    pts = [tuple(map(float, p)) for p in points]
    if len(pts) < 4:
        return None
    for _ in range(3):  # sides of one direction in a row are one side; sides of nothing go
        n = len(pts)
        flat = [abs(pts[(i + 1) % n][0] - pts[i][0]) >= abs(pts[(i + 1) % n][1] - pts[i][1]) for i in range(n)]
        keep = [i for i in range(n) if flat[i - 1] != flat[i]]
        if len(keep) < 4:
            return None
        pts = [pts[i] for i in keep]
    n = len(pts)
    flat = [abs(pts[(i + 1) % n][0] - pts[i][0]) >= abs(pts[(i + 1) % n][1] - pts[i][1]) for i in range(n)]
    if n % 2 or any(flat[i] == flat[i - 1] for i in range(n)):
        return None
    xs, zs = [0.0] * n, [0.0] * n
    for i in range(n):
        j = (i + 1) % n
        if flat[i]:
            z = (pts[i][1] + pts[j][1]) / 2
            zs[i] = zs[j] = z
        else:
            x = (pts[i][0] + pts[j][0]) / 2
            xs[i] = xs[j] = x
    return list(zip(xs, zs))


def rectangles_of(points: list[tuple[float, float]]) -> list[tuple[float, float, float, float]]:
    """A polygon of straight-across and up-and-down sides cut into boxes (x0, z0, x1, z1), each as long as it can go across."""
    xs = sorted({p[0] for p in points})
    zs = sorted({p[1] for p in points})

    def inside(x: float, z: float) -> bool:
        hit = False
        for i in range(len(points)):
            (xi, zi), (xj, zj) = points[i], points[i - 1]
            if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
                hit = not hit
        return hit

    cell = [[inside((xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2) for i in range(len(xs) - 1)] for j in range(len(zs) - 1)]
    used = [[False] * (len(xs) - 1) for _ in range(len(zs) - 1)]
    out = []
    for j in range(len(zs) - 1):
        for i in range(len(xs) - 1):
            if not cell[j][i] or used[j][i]:
                continue
            i1 = i
            while i1 + 1 < len(xs) - 1 and cell[j][i1 + 1] and not used[j][i1 + 1]:
                i1 += 1
            j1 = j
            while j1 + 1 < len(zs) - 1 and all(cell[j1 + 1][a] and not used[j1 + 1][a] for a in range(i, i1 + 1)):
                j1 += 1
            for b in range(j, j1 + 1):
                for a in range(i, i1 + 1):
                    used[b][a] = True
            out.append((xs[i], zs[j], xs[i1 + 1], zs[j1 + 1]))
    return out


def wall_boxes(solid: np.ndarray) -> list[tuple[float, float, float, float]]:
    """The filled walls as boxes in pixels, squared up and lined up."""
    contours, hierarchy = cv2.findContours(solid, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    hierarchy = hierarchy[0] if hierarchy is not None else []

    def squared_of(contour):
        approx = cv2.approxPolyDP(contour, 1.6, True).reshape(-1, 2)
        squared = _square(approx)
        if squared is None:  # not squarable: its own bounding box pieces, row by row, rather than nothing
            x, y, w, h = cv2.boundingRect(contour)
            squared = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        return squared
    shapes, holes_of = [], []
    for index, contour in enumerate(contours):
        if hierarchy[index][3] != -1 or cv2.contourArea(contour) < 12:  # a hole is taken with the wall round it
            continue
        shapes.append(squared_of(contour))
        # v205: walls closed all round a room with no door (a ring) were one solid block: the room inside them is a hole in them
        holes, child = [], hierarchy[index][2]
        while child != -1:
            if cv2.contourArea(contours[child]) >= 12:
                holes.append(squared_of(contours[child]))
            child = hierarchy[child][0]
        holes_of.append(holes)
    every = [p for shape in shapes for p in shape] + [p for holes in holes_of for hole in holes for p in hole]
    xmap = _clusters([p[0] for p in every], 3.0)
    zmap = _clusters([p[1] for p in every], 3.0)
    boxes = []
    for shape, holes in zip(shapes, holes_of):
        points = [(xmap[x], zmap[z]) for x, z in shape]
        points = [p for i, p in enumerate(points) if p != points[i - 1]]
        if len(points) < 4:
            continue
        if not holes:
            boxes += [box for box in rectangles_of(points) if box[2] - box[0] >= 1 and box[3] - box[1] >= 1]
            continue
        rings = [[(xmap[x], zmap[z]) for x, z in hole] for hole in holes]
        boxes += _ring_boxes(points, rings)
    return boxes


def _ring_boxes(outer: list[tuple[float, float]], holes: list[list[tuple[float, float]]]) -> list[tuple[float, float, float, float]]:
    """v205: a squared shape with rooms closed inside it, as boxes: cut on a grid of its corners' lines, the cells that are wall joined
    into strips along x, and strips of the same span one above the other into one box."""
    xs = sorted({p[0] for p in outer} | {p[0] for hole in holes for p in hole})
    zs = sorted({p[1] for p in outer} | {p[1] for hole in holes for p in hole})

    def inside(polygon, x, z):
        hit = False
        for (x0, z0), (x1, z1) in zip(polygon, polygon[1:] + polygon[:1]):
            if (z0 > z) != (z1 > z) and x < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
                hit = not hit
        return hit
    strips: list[list[float]] = []
    for j in range(len(zs) - 1):
        zc = (zs[j] + zs[j + 1]) / 2
        run = None
        for i in range(len(xs) - 1):
            xc = (xs[i] + xs[i + 1]) / 2
            wall = inside(outer, xc, zc) and not any(inside(hole, xc, zc) for hole in holes)
            if wall and run is None:
                run = xs[i]
            if not wall and run is not None:
                strips.append([run, zs[j], xs[i], zs[j + 1]])
                run = None
        if run is not None:
            strips.append([run, zs[j], xs[-1], zs[j + 1]])
    merged: list[list[float]] = []
    for strip in strips:
        below = next((box for box in merged if box[0] == strip[0] and box[2] == strip[2] and box[3] == strip[1]), None)
        if below:
            below[3] = strip[3]
        else:
            merged.append(list(strip))
    return [tuple(box) for box in merged if box[2] - box[0] >= 1 and box[3] - box[1] >= 1]


def openings(solid: np.ndarray, reach: int) -> list[dict[str, Any]]:
    """The gaps between the ends of two walls in line, up to reach pixels: each with its box in pixels, which way it runs, and whether
    it is in an outside wall (a window) or inside (a door)."""
    margin = reach + 4  # closed with room round it: at the picture's edge the closing would otherwise fill everything
    pad = cv2.copyMakeBorder(solid, margin, margin, margin, margin, cv2.BORDER_CONSTANT, value=0)
    footprint = cv2.morphologyEx(pad, cv2.MORPH_CLOSE, np.ones((reach, reach), np.uint8))
    flood = footprint.copy()
    cv2.floodFill(flood, np.zeros((flood.shape[0] + 2, flood.shape[1] + 2), np.uint8), (0, 0), 128)
    outside = (flood == 128)[margin:-margin, margin:-margin]
    # how thick a wall is: twice the distance from its middle to its face, over all the walls drawn
    reach_in = cv2.distanceTransform(solid, cv2.DIST_L2, 3)
    ridge = reach_in[(reach_in > 0) & (reach_in >= cv2.dilate(reach_in, np.ones((3, 3), np.uint8)) - 0.01)]
    typical = float(np.median(ridge)) * 2 if ridge.size else 8.0
    found = []
    height, width = solid.shape
    for along in ("x", "z"):
        grid = solid > 0 if along == "x" else (solid > 0).T  # rows run along the gap
        bands: list[list[int]] = []  # [start, end, first row, last row, this row's start, this row's end]
        for row in range(grid.shape[0]):
            line = grid[row]
            edges = np.flatnonzero(np.diff(line.astype(np.int8)))
            for k in range(len(edges) - 1):
                a, b = int(edges[k]) + 1, int(edges[k + 1]) + 1  # line[a:b] is a run
                if line[a] or b - a > reach or a == 0:
                    continue
                for band in bands:  # the same gap as on the row before (its ends within 2 pixels of that row's)
                    if band[3] == row - 1 and abs(band[4] - a) <= 2 and abs(band[5] - b) <= 2:
                        band[0], band[1], band[3], band[4], band[5] = min(band[0], a), max(band[1], b), row, a, b
                        break
                else:
                    bands.append([a, b, row, row, a, b])
        for a, b, r0, r1, _, _ in bands:
            length, thick = b - a, r1 - r0 + 1
            if length < 6 or thick < max(3, 0.3 * typical) or thick > 2.2 * typical + 2:
                continue  # not a wall's thickness: a strip beside a wall, or a room's width
            middle = (r0 + r1) // 2

            def across(at: int) -> int:  # how thick the wall is that the gap ends against, measured through the gap's middle
                if not (0 <= at < grid.shape[1]) or not grid[middle, at]:
                    return 0
                column = grid[:, at]
                top = middle
                while top > 0 and column[top - 1]:
                    top -= 1
                bottom = middle
                while bottom + 1 < len(column) and column[bottom + 1]:
                    bottom += 1
                return bottom - top + 1
            ends = [across(a - 2), across(b + 1)]
            if min(ends) == 0:
                continue
            # each end a wall in line, about as thick as the gap ("clean"), or one of them the side of a crossing wall (a door by a corner)
            in_line = [end <= 1.6 * thick + 3 for end in ends]
            if not any(in_line):
                continue
            clean = all(in_line)
            if (grid[r0:r1 + 1, a - 1] == 0).mean() > 0.2 or (grid[r0:r1 + 1, min(b, grid.shape[1] - 1)] == 0).mean() > 0.2:
                continue  # both ends against a wall across all of its thickness
            # free on both sides: a gap runs through a wall from one space to the other, not along beside another wall
            if r0 - 2 >= 0 and grid[r0 - 2, a:b].mean() > 0.3:
                continue
            if r1 + 2 < grid.shape[0] and grid[r1 + 2, a:b].mean() > 0.3:
                continue
            x0, y0, x1, y1 = (a, r0, b, r1 + 1) if along == "x" else (r0, a, r1 + 1, b)
            ring = np.zeros_like(outside)
            ring[max(0, y0 - 3):y1 + 3, max(0, x0 - 3):x1 + 3] = True
            found.append({"box": [x0, y0, x1, y1], "along": along, "length": length, "thick": thick, "clean": clean,
                          "kind": "window" if (ring & outside).any() else "door"})
    # a door against the side of a crossing wall is as wide as the doors between two walls in line: longer, it is a way across a
    # room from the end of one wall to the side of another, not a door
    doors = sorted(gap["length"] for gap in found if gap["kind"] == "door" and gap["clean"])
    if doors:
        usual = doors[len(doors) // 2]
        found = [gap for gap in found if gap["kind"] != "door" or gap["clean"] or gap["length"] <= 1.2 * usual]
    return found


def lines_across(gap: dict[str, Any], plan: np.ndarray) -> int:
    """v183: how many drawn lines cross a gap on the plan, along its middle. A door's gap is bare floor (its leaf at one end at most);
    across the foot of the stairs the treads cross it one after another."""
    x0, z0, x1, z1 = (int(v) for v in gap["box"])
    grey = plan if plan.ndim == 2 else cv2.cvtColor(plan[..., :3], cv2.COLOR_RGB2GRAY)
    if gap["along"] == "x":
        middle = (z0 + z1) // 2
        line = grey[max(0, middle - 1):middle + 2, max(0, x0 + 2):max(0, x1 - 2)].min(axis=0)
    else:
        middle = (x0 + x1) // 2
        line = grey[max(0, z0 + 2):max(0, z1 - 2), max(0, middle - 1):middle + 2].min(axis=1)
    if line.size < 4:
        return 0
    dark = line < min(150, float(np.median(line)) - 40)
    return int(np.count_nonzero(np.diff(dark.astype(np.int8)) == 1) + (1 if dark[0] else 0))


def treads_beside(gap: dict[str, Any], plan: np.ndarray) -> int:
    """v185: on how many of the lines along a gap, from a little before it to a little past it, four lines or more cross it: the
    stairs' treads run on past the gap's faces; a door has at most its leaf and its swing (three on the user's plans)."""
    x0, z0, x1, z1 = (int(v) for v in gap["box"])
    grey = plan if plan.ndim == 2 else cv2.cvtColor(plan[..., :3], cv2.COLOR_RGB2GRAY)
    height, width = grey.shape
    many = 0
    rows = range(z0 - 4, z1 + 5) if gap["along"] == "x" else range(x0 - 4, x1 + 5)
    for row in rows:
        if gap["along"] == "x":
            if not 0 <= row < height:
                continue
            line = grey[row, max(0, x0 + 2):max(0, x1 - 2)]
        else:
            if not 0 <= row < width:
                continue
            line = grey[max(0, z0 + 2):max(0, z1 - 2), row]
        if line.size < 4:
            continue
        dark = line < min(150, float(np.median(line)) - 40)
        if np.count_nonzero(np.diff(dark.astype(np.int8)) == 1) + (1 if dark[0] else 0) >= 4:
            many += 1
    return many


def swing_of(gap: dict[str, Any], plan: np.ndarray) -> float:
    """v184 (the user: «this drawing always means a door: an arc and a little rectangle»): how surely a door's swing is drawn at a gap
    on the plan: a quarter circle from near one end of the gap (the hinge, on the wall's inner face, which may be a few pixels inside
    the gap the walls leave), about as wide as the gap, on one side of it, and the leaf, a straight line from the hinge. Only thin
    lines count (the walls' hatching is dense). 0 to 1."""
    grey = plan if plan.ndim == 2 else cv2.cvtColor(plan[..., :3], cv2.COLOR_RGB2GRAY)
    raw = (grey < 150).astype(np.float32)
    thin = (raw > 0) & (cv2.blur(raw, (7, 7)) < 0.42)
    thin = cv2.dilate(thin.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    height, width = thin.shape
    x0, z0, x1, z1 = (int(v) for v in gap["box"])
    across = gap["along"] == "x"
    length = (x1 - x0) if across else (z1 - z0)
    a0, a1, f0, f1 = (x0, x1, z0, z1) if across else (z0, z1, x0, x1)
    angles = np.radians(np.linspace(10, 80, 24))

    def hits(along: np.ndarray, out: np.ndarray) -> float:
        xs, zs = (along, out) if across else (out, along)
        xi, zi = np.round(xs).astype(int), np.round(zs).astype(int)
        inside = (xi >= 0) & (xi < width) & (zi >= 0) & (zi < height)
        if inside.mean() < 0.8:
            return 0.0
        return float(thin[zi[inside], xi[inside]].mean()) * float(inside.mean())

    best = 0.0
    step = max(1, length // 25)
    for hinge_end in (0, 1):
        toward = 1 if hinge_end == 0 else -1
        end = a0 if hinge_end == 0 else a1
        for shift in range(-2, int(0.2 * length) + 1, step):  # the hinge: at the gap's end or a little inside it
            hinge = end + toward * shift
            for side in (-1, 1):
                for face in range(f0 - 2, f1 + 3, 2):  # anywhere across the wall's thickness
                    for radius in np.arange(max(6.0, 0.55 * length), 1.1 * length + 1, step):
                        arc = hits(hinge + toward * radius * np.cos(angles), face + side * radius * np.sin(angles))
                        if arc < 0.5:
                            continue
                        leaf = hits(np.full(12, float(hinge)), face + side * radius * np.linspace(0.2, 0.9, 12))
                        best = max(best, 0.75 * arc + 0.25 * leaf)
    return round(best, 3)


def check_on_plan(gaps: list[dict[str, Any]], plan: np.ndarray) -> list[dict[str, Any]]:
    """v183: the doors that are no doors, found on the plan under the walls: a gap crossed by three lines or more (the stairs' treads)
    is left empty."""
    for gap in gaps:
        swing = swing_of(gap, plan)
        gap["swing"] = swing
        if swing >= 0.85:  # its door drawn opening: a door, in an outside wall too (the front door)
            if gap["kind"] != "door":
                gap["kind"], gap["why"] = "door", "swing"
            continue
        if gap["kind"] == "door":
            crossing = lines_across(gap, plan)
            gap["lines"] = crossing
            if crossing >= 3 or treads_beside(gap, plan) >= 3:
                gap["kind"], gap["why"] = "none", "stairs"
    return gaps


def marked_on_layers(gaps: list[dict[str, Any]], doors: np.ndarray | None, windows: np.ndarray | None) -> list[dict[str, Any]]:
    """v184: the user's own say, on layers «Portes» and «Finestres» (anything drawn on them, on or by a gap): it overrules the rest.
    v185 (the user: «I took it out but it puts the orange back»): with those layers in the file, a gap marked on neither is no opening
    and stays empty: rubbing a door out of «Portes» takes it away, the plugin does not guess it back."""
    for gap in gaps:
        x0, z0, x1, z1 = (int(v) for v in gap["box"])
        marked = None
        for layer, kind in ((windows, "window"), (doors, "door")):
            if layer is None:
                continue
            patch = layer[max(0, z0 - 4):z1 + 4, max(0, x0 - 4):x1 + 4]
            if patch.size and (patch[..., 3] > 60).mean() > 0.15:
                marked = kind
        if marked:
            gap["kind"], gap["why"] = marked, "layer"
        else:
            gap["kind"], gap["why"] = "none", "not on the layers"
    return gaps


def estimate_scale(gaps: list[dict[str, Any]], size: tuple[int, int]) -> float:
    """Metres per pixel: the inside doors are about 0.85 m wide (their median); without doors, the drawing about 10 m across."""
    doors = sorted(gap["length"] for gap in gaps if gap["kind"] == "door")
    longer = max(size)
    if doors:
        scale = DOOR_WIDTH / doors[len(doors) // 2]
        if 5.0 <= scale * longer <= 40.0:
            return round(scale, 5)
    return round(10.0 / longer, 5)


def read_drawing(rgba: np.ndarray, plan: np.ndarray | None = None) -> dict[str, Any]:
    """Everything the user checks before the walls are built: the boxes, the gaps and a first scale, in the drawing's pixels. With the
    plan under the walls, a gap across the stairs is not taken for a door."""
    line = mend(drawn_mask(rgba))
    if not line.any():
        raise ValueError("Nothing is drawn on the walls' layer.")
    solid = solid_walls(line)
    ys, xs = np.nonzero(solid)
    height, width = solid.shape
    boxes = wall_boxes(solid)
    reach = max(12, int(round(0.22 * max(width, height))))
    gaps = openings(solid, reach)
    if plan is not None and plan.shape[:2] == solid.shape:
        gaps = check_on_plan(gaps, plan)
    scale = estimate_scale(gaps, (int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)))
    return {"size": [width, height], "walls": [[round(v, 1) for v in box] for box in boxes], "gaps": gaps,
            "metres_per_pixel": scale, "extent": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]}


def wall_objects(walls: list[list[float]], gaps: list[dict[str, Any]], scale: float, height: float, centre: tuple[float, float]) -> list[dict[str, Any]]:
    """The scene's objects (bottom-centred boxes, metres, the drawing's centre at 0): the walls, over each door its lintel and a door,
    over and under each window its wall and a window, and an opening left as it is."""
    cx, cz = centre
    out: list[dict[str, Any]] = []

    def box(x0, z0, x1, z1, y0, y1, **extra):
        w, d = (x1 - x0) * scale, (z1 - z0) * scale
        if w < 0.01 or d < 0.01 or y1 - y0 < 0.01:
            return
        if extra.get("type") == "wall" and min(w, d) < LEAST_WALL:  # a wall drawn as a thin line: built a little thicker
            w, d = (max(w, LEAST_WALL), d) if w < d else (w, max(d, LEAST_WALL))
        out.append({"rotation": [0, 0, 0], **extra, "position": [round(((x0 + x1) / 2 - cx) * scale, 3), round(y0, 3), round(((z0 + z1) / 2 - cz) * scale, 3)],
                    "size": {"w": round(w, 3), "h": round(y1 - y0, 3), "d": round(d, 3)}})

    for x0, z0, x1, z1 in walls:
        box(x0, z0, x1, z1, 0.0, height, type="wall", name="Paret")
    for gap in gaps:
        kind = gap.get("kind")
        if kind not in ("door", "window", "opening", "wall"):
            continue
        x0, z0, x1, z1 = gap["box"]
        if kind == "wall":  # v183: a gap that is no opening, closed with wall
            box(x0, z0, x1, z1, 0.0, height, type="wall", name="Paret")
            continue
        if kind == "opening":  # a wide way through: only the wall over it, at door height
            box(x0, z0, x1, z1, DOOR_TOP + 0.2, height, type="wall", name="Paret (sobre el pas)")
            continue
        bottom, top = (0.0, min(DOOR_TOP, height - 0.1)) if kind == "door" else (WINDOW_SILL, min(WINDOW_TOP, height - 0.2))
        if kind == "window":
            box(x0, z0, x1, z1, 0.0, bottom, type="wall", name="Paret (sota la finestra)")
        box(x0, z0, x1, z1, top, height, type="wall", name="Paret (sobre la " + ("porta)" if kind == "door" else "finestra)"))
        span, thick = ((x1 - x0), (z1 - z0)) if gap["along"] == "x" else ((z1 - z0), (x1 - x0))
        out.append({"type": "box", "shape": kind, "name": "Porta" if kind == "door" else "Finestra",
                    "position": [round(((x0 + x1) / 2 - cx) * scale, 3), round(bottom, 3), round(((z0 + z1) / 2 - cz) * scale, 3)],
                    "rotation": [0, 0 if gap["along"] == "x" else 90, 0],
                    "size": {"w": round(span * scale, 3), "h": round(top - bottom, 3), "d": round(max(thick * scale, LEAST_WALL), 3)}})
    return out


def floor_objects(walls: list[list[float]], gaps: list[dict[str, Any]], scale: float, centre: tuple[float, float], size: tuple[int, int]) -> list[dict[str, Any]]:
    """The storey's floor: what the walls and their openings close in, cut into boxes."""
    width, height = size
    mask = np.zeros((height, width), np.uint8)
    for x0, z0, x1, z1 in walls + [gap["box"] for gap in gaps if gap.get("kind") in ("door", "window", "opening", "wall")]:
        cv2.rectangle(mask, (int(math.floor(x0)), int(math.floor(z0))), (int(math.ceil(x1)) - 1, int(math.ceil(z1)) - 1), 255, -1)
    pad = cv2.copyMakeBorder(mask, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=0)
    flood = pad.copy()
    cv2.floodFill(flood, np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8), (0, 0), 128)
    inside = (flood != 128).astype(np.uint8)[2:-2, 2:-2] * 255
    cx, cz = centre
    floors = []
    for x0, z0, x1, z1 in wall_boxes(inside):
        floors.append({"type": "plane", "name": "Terra", "rotation": [0, 0, 0],
                       "position": [round(((x0 + x1) / 2 - cx) * scale, 3), 0.0, round(((z0 + z1) / 2 - cz) * scale, 3)],
                       "size": {"w": round((x1 - x0) * scale, 3), "h": 0.02, "d": round((z1 - z0) * scale, 3)}})
    return floors


# v192 (the user: «then the wooden terrace and the pool have to be made: how?»): on the plan's Photoshop file, layers «Terrassa» and
# «Piscina» (painted or outlined); or found on the plan by their colour (the water's blue, the deck's wood) when the plugin proposes.

TERRACE_WORDS = ("terrass", "terraz", "terrace", "deck", "tarima")
POOL_WORDS = ("piscin", "pool", "alberca")
DECK_HEIGHT = 0.12
POOL_DEPTH = 1.4


def _biggest(mask: np.ndarray, close: int) -> np.ndarray:
    mask = cv2.morphologyEx(mask.astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((close, close), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return np.zeros(mask.shape, bool)
    index = 1 + int(np.argmax(stats[1:, 4]))
    return labels == index if stats[index, 4] > 0.01 * mask.size else np.zeros(mask.shape, bool)


def _solid(raw: np.ndarray, found: np.ndarray, least: float = 0.75) -> np.ndarray:
    """v204: a pool or a deck is a patch painted full, not lines and letters of that colour drawn close together (a blueprint's
    lines, closed up, made one big «pool» of the whole office). What was found stays only if its colour fills most of it."""
    if not found.any() or raw[found].mean() < least:
        return np.zeros(found.shape, bool)
    return found


def proposed_outdoor(rgb: np.ndarray, walls: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The deck and the pool found on a plan by colour: the water light blue, the deck the colour of wood (outside the walls)."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.int16)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    blue_paper = ((hue >= 85) & (hue <= 115) & (sat >= 25)).mean() > 0.4  # v204: a blueprint (a plan on blue): no pool by its colour
    wood_paper = ((hue >= 8) & (hue <= 28) & (sat >= 30)).mean() > 0.4  # v204: a plan on brown or sepia paper: no deck by its colour
    raw_pool = (hue >= 85) & (hue <= 115) & (sat >= 25) & (val >= 120)
    pool = _solid(raw_pool, _biggest(raw_pool, 9)) if not blue_paper else np.zeros(raw_pool.shape, bool)
    wood = (hue >= 8) & (hue <= 28) & (sat >= 30) & (sat <= 170) & (val >= 120)
    if wood_paper:
        wood = np.zeros(wood.shape, bool)
    if walls is not None and walls.any():  # wood inside the house is its floor, not the deck
        pad = cv2.copyMakeBorder(walls.astype(np.uint8) * 255, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=0)
        closed = cv2.morphologyEx(pad, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
        flood = closed.copy()
        cv2.floodFill(flood, np.zeros((flood.shape[0] + 2, flood.shape[1] + 2), np.uint8), (0, 0), 128)
        wood &= (flood == 128)[2:-2, 2:-2]
    deck = _solid(wood, _biggest(wood, 15), 0.6)  # the boards may be drawn on it
    if deck.any():  # its holes (the pool and its edge) are deck too, until the pool is taken out
        contours, _ = cv2.findContours(deck.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        filled = np.zeros(deck.shape, np.uint8)
        cv2.drawContours(filled, contours, -1, 1, cv2.FILLED)
        deck = filled > 0
    return deck, pool


def outdoor_boxes(deck: np.ndarray | None, pool: np.ndarray | None) -> dict[str, list[list[float]]]:
    """The deck (less the pool) and the pool as boxes in pixels, squared up like the walls."""
    out: dict[str, list[list[float]]] = {"terrace": [], "pool": []}
    pool_mask = (pool > 0).astype(np.uint8) * 255 if pool is not None else None
    if pool_mask is not None and pool_mask.any():
        out["pool"] = [[round(v, 1) for v in box] for box in wall_boxes(pool_mask)]
    if deck is not None and deck.any():
        deck_mask = (deck > 0).astype(np.uint8) * 255
        if pool_mask is not None:
            hole = np.zeros_like(deck_mask)
            for x0, z0, x1, z1 in out["pool"]:
                cv2.rectangle(hole, (int(round(x0)), int(round(z0))), (int(round(x1)) - 1, int(round(z1)) - 1), 255, -1)
            deck_mask = cv2.subtract(deck_mask, hole)
        out["terrace"] = [[round(v, 1) for v in box] for box in wall_boxes(deck_mask) if (box[2] - box[0]) * (box[3] - box[1]) > 20]
    return out


def outdoor_objects(outdoor: dict[str, list[list[float]]], scale: float, centre: tuple[float, float]) -> list[dict[str, Any]]:
    """The deck as wooden boards a little above the ground, the pool as its water a little below the deck."""
    cx, cz = centre
    made = []
    for x0, z0, x1, z1 in outdoor.get("terrace") or []:
        made.append({"type": "box", "name": "Terrassa", "color": "#b98a55", "rotation": [0, 0, 0], "drawn_outdoor": True,
                     "position": [round(((x0 + x1) / 2 - cx) * scale, 3), 0.0, round(((z0 + z1) / 2 - cz) * scale, 3)],
                     "size": {"w": round((x1 - x0) * scale, 3), "h": DECK_HEIGHT, "d": round((z1 - z0) * scale, 3)}})
    for x0, z0, x1, z1 in outdoor.get("pool") or []:
        made.append({"type": "box", "name": "Piscina", "color": "#4aa8d8", "rotation": [0, 0, 0], "drawn_outdoor": True,
                     "position": [round(((x0 + x1) / 2 - cx) * scale, 3), round(DECK_HEIGHT - 0.07 - POOL_DEPTH, 3), round(((z0 + z1) / 2 - cz) * scale, 3)],
                     "size": {"w": round((x1 - x0) * scale, 3), "h": POOL_DEPTH, "d": round((z1 - z0) * scale, 3)}})
    return made
