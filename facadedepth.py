"""v268 (the user: «is there no model that can understand in 3D what the photo shows, to add it to the house we have?»): the façade
read in 3D. MoGe-2 (WanGP, one photo, metric) gives the points of all that is seen, in metres; here they are tied back to the photo's
pixels, the wall the photo faces is found as a plane, and from it: where the façade really is in the photo (its corners), how wide and
high it is in metres, and how far each window or door sits back from it."""
from __future__ import annotations

from pathlib import Path

import numpy as np


def read_ply(path: Path, limit: int = 400000) -> tuple[np.ndarray, np.ndarray | None]:
    """The points of a PLY (x, y, z) and their colours (0-255) when it has them; at most `limit`, evenly picked."""
    data = Path(path).read_bytes()
    end = data.find(b"end_header")
    if end < 0:
        raise ValueError("Not a PLY file.")
    header = data[:end].decode("ascii", "replace").splitlines()
    body = data[data.index(b"\n", end) + 1:]
    fmt, count, properties, in_vertex = "", 0, [], False
    for line in header:
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "format":
            fmt = parts[1]
        elif parts[0] == "element":
            in_vertex = parts[1] == "vertex"
            if in_vertex:
                count = int(parts[2])
        elif parts[0] == "property" and in_vertex:
            properties.append((parts[-1], parts[1]))
    names = [name for name, _ in properties]
    if not all(axis in names for axis in "xyz") or not count:
        raise ValueError("The PLY file has no points.")
    step = max(1, count // limit)
    colour_names = next((trio for trio in (("red", "green", "blue"), ("r", "g", "b"), ("diffuse_red", "diffuse_green", "diffuse_blue"))
                         if all(name in names for name in trio)), None)
    if fmt == "ascii":
        rows = [row.split() for row in body.decode("ascii", "replace").split("\n")[:count][::step] if row.strip()]
        values = np.array([[float(value) for value in row[:len(names)]] for row in rows], dtype=np.float64)
        points = values[:, [names.index("x"), names.index("y"), names.index("z")]]
        colours = values[:, [names.index(name) for name in colour_names]] if colour_names else None
    else:
        types = {"float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8", "uchar": "u1", "uint8": "u1", "char": "i1",
                 "int8": "i1", "ushort": "<u2", "short": "<i2", "uint": "<u4", "int": "<i4", "int32": "<i4", "uint32": "<u4"}
        if fmt != "binary_little_endian":
            raise ValueError(f"PLY format {fmt} is not supported.")
        records = np.frombuffer(body, dtype=np.dtype([(name, types[kind]) for name, kind in properties]), count=count)[::step]
        points = np.stack([records["x"], records["y"], records["z"]], axis=1).astype(np.float64)
        colours = np.stack([records[name] for name in colour_names], axis=1).astype(np.float64) if colour_names else None
    if colours is not None and colours.max() <= 1.0:
        colours = colours * 255.0
    good = np.isfinite(points).all(axis=1)
    return points[good], (colours[good] if colours is not None else None)


def _project(points: np.ndarray, focal: float, width: int, height: int, flip: tuple[int, int, int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pixel columns and rows of points seen by a pinhole camera at the origin (OpenCV: x right, y down, z ahead; `flip` turns another
    convention into it), and which of them land in the picture in front of the camera."""
    x, y, z = points[:, 0] * flip[0], points[:, 1] * flip[1], points[:, 2] * flip[2]
    ahead = z > 1e-3
    safe = np.where(ahead, z, 1.0)
    u = focal * x / safe + width / 2
    v = focal * y / safe + height / 2
    inside = ahead & (u >= 0) & (u < width) & (v >= 0) & (v < height)
    return u, v, inside


def fit_camera(points: np.ndarray, colours: np.ndarray | None, image: np.ndarray) -> dict:
    """The camera that saw the points: its axes' convention and its focal length, found by putting the points back on the photo and
    keeping the guess whose points land on pixels of their own colour (or, with no colours, that fills the photo best)."""
    height, width = image.shape[:2]
    pick = np.linspace(0, len(points) - 1, min(len(points), 20000)).astype(int)
    sample, shades = points[pick], (colours[pick] if colours is not None else None)
    best, best_score = None, -np.inf
    for flip in ((1, 1, 1), (1, -1, -1), (1, -1, 1), (-1, 1, 1)):
        if (sample[:, 2] * flip[2] > 0).mean() < 0.5:
            continue
        for fov in np.linspace(25, 100, 31):
            focal = width / 2 / np.tan(np.radians(fov) / 2)
            u, v, inside = _project(sample, focal, width, height, flip)
            if inside.sum() < 0.3 * len(sample):
                continue
            if shades is not None:
                seen = image[v[inside].astype(int), u[inside].astype(int)].astype(np.float64)
                score = -np.abs(seen - shades[inside]).mean() + 20 * inside.mean()
            else:  # no colours: the guess that spreads the points over the whole photo
                score = inside.mean() + np.ptp(u[inside]) / width * np.ptp(v[inside]) / height
            if score > best_score:
                best, best_score = {"flip": flip, "focal": float(focal), "fov": float(fov)}, score
    if best is None:
        raise ValueError("The points could not be put back on the photo.")
    return best


def point_grid(points: np.ndarray, camera: dict, width: int, height: int, cells: int = 256) -> np.ndarray:
    """The points as a picture: for each cell of a grid over the photo (`cells` across), the nearest point seen there (OpenCV axes, in
    metres), or NaN."""
    rows = max(8, round(cells * height / width))
    flip = camera["flip"]
    u, v, inside = _project(points, camera["focal"], width, height, flip)
    oriented = points * np.array(flip, dtype=np.float64)
    grid = np.full((rows, cells, 3), np.nan)
    depth = np.full((rows, cells), np.inf)
    cu = (u[inside] * cells / width).astype(int)
    cv = (v[inside] * rows / height).astype(int)
    for (col, row, point) in zip(cu, cv, oriented[inside]):
        if point[2] < depth[row, col]:
            depth[row, col] = point[2]
            grid[row, col] = point
    return grid


def front_plane(grid: np.ndarray, tries: int = 400, tolerance: float = 0.08, seed: int = 0) -> tuple[np.ndarray, float, np.ndarray]:
    """The wall the photo faces: the upright plane (its normal level) that holds the most points, among those turned towards the camera.
    Its unit normal (towards the camera), its offset (normal · point = offset) and which cells lie on it."""
    rng = np.random.default_rng(seed)
    cells = grid.reshape(-1, 3)
    good = np.isfinite(cells).all(axis=1)
    points = cells[good]
    if len(points) < 50:
        raise ValueError("Too few points to find the wall.")
    up = np.array([0.0, -1.0, 0.0])  # OpenCV: y down
    best, best_count = None, 0
    for _ in range(tries):
        a, b, c = points[rng.choice(len(points), 3, replace=False)]
        normal = np.cross(b - a, c - a)
        length = np.linalg.norm(normal)
        if length < 1e-6:
            continue
        normal /= length
        if abs(normal @ up) > 0.2:  # a floor or a slanted roof: not the wall
            continue
        if normal @ (-a) < 0:
            normal = -normal  # towards the camera
        if normal[2] > -0.3:  # a wall seen edge-on
            continue
        offset = float(normal @ a)
        count = int((np.abs(points @ normal - offset) < tolerance).sum())
        if count > best_count:
            best, best_count = (normal, offset), count
    if best is None:
        raise ValueError("No wall facing the camera was found.")
    normal, offset = best
    on = np.abs(points @ normal - offset) < tolerance
    # refined: the plane through its own points (least squares), kept upright
    inliers = points[on]
    centre = inliers.mean(axis=0)
    _, _, vectors = np.linalg.svd(inliers - centre, full_matrices=False)
    refined = vectors[-1]
    refined[1] = 0.0
    refined /= max(1e-9, np.linalg.norm(refined))
    if refined @ normal < 0:
        refined = -refined
    offset = float(refined @ centre)
    mask = np.zeros(grid.shape[:2], bool)
    flat = mask.reshape(-1)
    flat[np.flatnonzero(good)] = np.abs(points @ refined - offset) < tolerance
    return refined, offset, mask


def plane_axes(normal: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Across the wall (left to right as seen) and up it."""
    up = np.array([0.0, -1.0, 0.0])
    across = np.cross(up, normal)
    across /= max(1e-9, np.linalg.norm(across))
    if across[0] < 0:
        across = -across
    return across, up


def facade_extent(grid: np.ndarray, normal: np.ndarray, offset: float, on: np.ndarray, reach: float = 1.5) -> dict:
    """The face of the house on the wall's plane: what lies on it or sits back from it up to `reach` metres (a porch, a window's glass)
    within the wall's own span; its cells, its four corners in the photo (shares of its width and height) and its size in metres."""
    import cv2
    across, up = plane_axes(normal)
    good = np.isfinite(grid).all(axis=2)
    behind = np.where(good, offset - grid @ normal, np.nan)  # how far each point sits back from the wall (metres)
    a = np.where(good, grid @ across, np.nan)
    h = np.where(good, grid @ up, np.nan)
    wall_a, wall_h = a[on], h[on]
    lo_a, hi_a = np.percentile(wall_a, [1, 99])
    lo_h, hi_h = np.percentile(wall_h, [1, 99])
    face = good & (behind > -0.15) & (behind < reach) & (a >= lo_a) & (a <= hi_a) & (h >= lo_h) & (h <= hi_h)
    face = cv2.morphologyEx(face.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(face)
    if count > 1:
        face = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    contours, _ = cv2.findContours(face, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
    quad = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True).reshape(-1, 2)
    if len(quad) != 4:
        quad = cv2.boxPoints(cv2.minAreaRect(hull)).reshape(-1, 2)
    rows, cols = grid.shape[:2]
    corners = [[float(x) / cols, float(y) / rows] for x, y in quad]
    return {"mask": face.astype(bool), "corners": corners, "width_m": float(hi_a - lo_a), "height_m": float(hi_h - lo_h),
            "behind": behind}


def sits_back(behind: np.ndarray, box: tuple[float, float, float, float]) -> float | None:
    """How far, in metres, the middle of a box (shares of the photo) sits back from the wall: its glass or door behind the face."""
    rows, cols = behind.shape
    x0, y0, x1, y1 = box
    mx, my = (x1 - x0) * 0.2, (y1 - y0) * 0.2
    piece = behind[int((y0 + my) * rows):max(int((y0 + my) * rows) + 1, int((y1 - my) * rows)),
                   int((x0 + mx) * cols):max(int((x0 + mx) * cols) + 1, int((x1 - mx) * cols))]
    piece = piece[np.isfinite(piece)]
    return float(np.median(piece)) if piece.size >= 3 else None
