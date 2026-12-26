"""v225: a room's furniture from one photo, piece by piece (SAM 3D Objects, WanGP 24).

Magic Mask (SAM 3) finds each piece of furniture by its name, one colour per piece (the colours of WanGP's object picker); SAM 3D Objects
makes each one's mesh where it stands, all in the photo's camera space (relative units, +X right, +Y up, the camera looking -Z). Here the
pieces are stood on a level floor (the plane through their feet), brought to metres (by what such things usually measure), and each is cut
out as its own GLB, centred on its footprint and squared to it, so that in the set it is one object that can be moved and turned. The
photo's camera comes with them, the photo over its view."""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from typing import Any, Callable

import numpy as np

# (what Magic Mask is asked for, the name in the set, how tall such a thing usually is in metres or None when it varies too much)
KEYWORDS = [
    ("sofa", "Sofà", 0.85), ("armchair", "Butaca", 0.9), ("bed", "Llit", 0.6), ("wardrobe", "Armari", 2.0), ("bookcase", "Llibreria", 1.9),
    ("dining table", "Taula", 0.75), ("coffee table", "Tauleta", 0.45), ("desk", "Escriptori", 0.75), ("table", "Taula", 0.75),
    ("office chair", "Cadira d'oficina", 1.0), ("chair", "Cadira", 0.88), ("stool", "Tamboret", 0.7), ("bench", "Banc", 0.45),
    ("cabinet", "Moble", None), ("chest of drawers", "Calaixera", 0.85), ("nightstand", "Tauleta de nit", 0.55), ("shelf", "Prestatge", None),
    ("television", "Televisor", None), ("floor lamp", "Llum de peu", 1.6), ("lamp", "Llum", None), ("potted plant", "Planta", None),
    ("refrigerator", "Nevera", 1.8), ("piano", "Piano", 1.2), ("computer monitor", "Pantalla", None), ("rug", "Catifa", None),
]
COLORS = [(0, 0, 255), (255, 0, 0), (0, 255, 0), (255, 0, 255), (0, 255, 255), (255, 255, 0)] + [(255, 1, n) for n in range(94)]


def label_masks(rgb: np.ndarray, segment: Callable[[str], np.ndarray], extra: list[str] | None = None,
                progress: Callable[[str, float], None] | None = None) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """One colour per piece found (the object picker's colours, in order): `segment(keyword)` gives an integer label per instance.
    A piece already found under a more precise name (an armchair before a chair) is not taken twice."""
    words = [(word.strip(), word.strip().capitalize(), None) for word in extra or [] if word.strip()] + KEYWORDS
    height, width = rgb.shape[:2]
    taken = np.zeros((height, width), dtype=bool)
    found: list[tuple[np.ndarray, dict[str, Any]]] = []
    least = height * width * 0.0015  # smaller than this is a speck, or something far away
    for index, (word, name, typical) in enumerate(words):
        if progress:
            progress(word, index / len(words))
        labels = segment(word)
        for value in [v for v in np.unique(labels) if v]:
            mask = labels == value
            area = int(mask.sum())
            if area < least or len(found) >= len(COLORS):
                continue
            overlap = int((mask & taken).sum())
            if overlap > 0.5 * area:
                continue
            found.append((mask, {"keyword": word, "name": name, "typical": typical, "area": area}))
            taken |= mask
    image = np.zeros((height, width, 3), dtype=np.uint8)
    pieces = []
    for number, (mask, info) in enumerate(found):
        colour = COLORS[number]
        image[mask & ~(image.any(-1))] = colour  # the first one keeps where two touch
        ys, xs = np.nonzero(mask)
        pieces.append({**info, "color": list(colour), "box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]})
    return image, pieces


# GLB in and out (only what SAM 3D Objects writes and the set reads: positions, normals, vertex colours, triangles) ----------------------

COMPONENTS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _read(path: Path) -> tuple[dict[str, Any], bytes]:
    data = Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError("Not a GLB file.")
    at, document, binary = 12, None, b""
    while at < len(data):
        length, kind = struct.unpack("<II", data[at:at + 8])
        chunk = data[at + 8:at + 8 + length]
        if kind == 0x4E4F534A:
            document = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
        at += 8 + length
    return document or {}, binary


def _accessor(document: dict[str, Any], binary: bytes, index: int) -> np.ndarray:
    accessor = document["accessors"][index]
    view = document["bufferViews"][accessor["bufferView"]]
    dtype, width = COMPONENTS[accessor["componentType"]], WIDTH[accessor["type"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", 0)
    count = accessor["count"]
    item = np.dtype(dtype).itemsize * width
    if stride and stride != item:
        raw = np.frombuffer(binary, dtype=np.uint8, count=stride * (count - 1) + item, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, shape=(count, item), strides=(stride, 1))
        values = np.frombuffer(rows.copy().tobytes(), dtype=dtype).reshape(count, width)
    else:
        values = np.frombuffer(binary, dtype=dtype, count=count * width, offset=start).reshape(count, width)
    if accessor.get("normalized") and dtype != np.float32:
        values = values.astype(np.float32) / np.iinfo(dtype).max
    return values.astype(np.float32) if width > 1 or dtype == np.float32 else values.reshape(-1)


def _node_matrix(node: dict[str, Any]) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], dtype=float).reshape(4, 4).T
    m = np.eye(4)
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(node.get("scale", [1, 1, 1]))
    m[:3, 3] = node.get("translation", [0, 0, 0])
    return m


def read_parts(path: Path) -> list[dict[str, Any]]:
    """Each mesh node of the GLB, its transform applied: {name, extras, positions, normals, colors, triangles}."""
    document, binary = _read(path)
    parts = []

    def visit(index: int, parent: np.ndarray):
        node = document["nodes"][index]
        matrix = parent @ _node_matrix(node)
        if "mesh" in node:
            positions, normals, colors, triangles = [], [], [], []
            base = 0
            for primitive in document["meshes"][node["mesh"]]["primitives"]:
                attributes = primitive["attributes"]
                p = _accessor(document, binary, attributes["POSITION"])
                n = _accessor(document, binary, attributes["NORMAL"]) if "NORMAL" in attributes else None
                c = _accessor(document, binary, attributes["COLOR_0"])[:, :3] if "COLOR_0" in attributes else np.full((len(p), 3), 0.78, np.float32)
                t = _accessor(document, binary, primitive["indices"]).reshape(-1, 3) if "indices" in primitive else np.arange(len(p)).reshape(-1, 3)
                positions.append(p @ matrix[:3, :3].T + matrix[:3, 3])
                normals.append(None if n is None else n @ matrix[:3, :3].T)
                colors.append(c)
                triangles.append(t.astype(np.int64) + base)
                base += len(p)
            normal = None if any(n is None for n in normals) else np.concatenate(normals)
            parts.append({"name": node.get("name", f"Object {len(parts) + 1}"), "extras": node.get("extras") or {},
                          "positions": np.concatenate(positions), "normals": normal, "colors": np.concatenate(colors),
                          "triangles": np.concatenate(triangles)})
        for child in node.get("children", []):
            visit(child, matrix)

    scene = document.get("scenes", [{}])[document.get("scene", 0)] if document.get("scenes") else {"nodes": list(range(len(document.get("nodes", []))))}
    for index in scene.get("nodes", []):
        visit(index, np.eye(4))
    return parts


def write_glb(path: Path, positions: np.ndarray, triangles: np.ndarray, colors: np.ndarray | None = None, normals: np.ndarray | None = None) -> None:
    positions = np.ascontiguousarray(positions, dtype=np.float32)
    triangles = np.ascontiguousarray(triangles, dtype=np.uint32).reshape(-1)
    blobs, views, accessors, attributes = [], [], [], {}

    def add(array: np.ndarray, kind: str, component: int, target: int, bounds: bool = False) -> int:
        offset = sum(len(blob) for blob in blobs)
        data = array.tobytes()
        blobs.append(data + b"\0" * (-len(data) % 4))
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        accessor = {"bufferView": len(views) - 1, "componentType": component, "count": int(len(array) if array.ndim > 1 else array.size), "type": kind}
        if bounds:
            accessor.update({"min": array.min(0).tolist(), "max": array.max(0).tolist()})
        accessors.append(accessor)
        return len(accessors) - 1

    attributes["POSITION"] = add(positions, "VEC3", 5126, 34962, True)
    if normals is not None:
        attributes["NORMAL"] = add(np.ascontiguousarray(normals, dtype=np.float32), "VEC3", 5126, 34962)
    if colors is not None:
        attributes["COLOR_0"] = add(np.ascontiguousarray(np.clip(colors, 0, 1), dtype=np.float32), "VEC3", 5126, 34962)
    indices = add(triangles, "SCALAR", 5125, 34963)
    document = {"asset": {"version": "2.0", "generator": "Previs 3D"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
                "meshes": [{"primitives": [{"attributes": attributes, "indices": indices, "material": 0}]}],
                "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 0.8}, "doubleSided": True}],
                "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": sum(len(blob) for blob in blobs)}]}
    text = json.dumps(document, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    binary = b"".join(blobs)
    with open(path, "wb") as handle:
        handle.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(text) + 8 + len(binary)))
        handle.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        handle.write(struct.pack("<II", len(binary), 0x004E4942) + binary)


# From the photo's camera space to a set --------------------------------------------------------------------------------------------------

def _rotation_between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * (1 / (1 + c))


def _feet(points: np.ndarray) -> np.ndarray:
    """Where a piece stands: the middle of its lowest points."""
    y = points[:, 1]
    low = points[y <= np.quantile(y, 0.04)]
    return low.mean(0)


def level(parts: list[np.ndarray]) -> tuple[np.ndarray, str]:
    """The turn that stands the floor level: the plane through the pieces' feet (three or more pieces not in a line, the plane not
    steeper than 35 degrees from the camera's own level). Without it, the camera is taken as level."""
    feet = np.array([_feet(points) for points in parts if len(points) > 20])
    if len(feet) < 3:
        return np.eye(3), "camera"
    for _ in range(3):
        centre = feet.mean(0)
        _, spread, axes = np.linalg.svd(feet - centre)
        normal = axes[2] * (1 if axes[2][1] > 0 else -1)
        distance = np.abs((feet - centre) @ normal)
        keep = distance <= max(np.median(distance) * 3, 0.02 * max(float(spread[0]), 1e-9))
        if keep.all() or keep.sum() < 3:
            break
        feet = feet[keep]  # a piece hung on a wall or standing on another one
    flat = spread[1] < 0.05 * max(float(spread[0]), 1e-9)  # all in a line: the plane could lean any way about it
    if not flat and normal[1] > math.cos(math.radians(35)):
        return _rotation_between(normal, np.array([0.0, 1.0, 0.0])), "floor"
    return np.eye(3), "camera"


def to_set(parts: list[dict[str, Any]], pieces: list[dict[str, Any]], *, camera_height: float = 1.5) -> dict[str, Any]:
    """The pieces (read_parts, matched to label_masks's pieces by order) as objects of a set: level, in metres, the floor at y=0, each
    centred on its footprint; the camera where it took the photo. Returns {"objects": [...], "camera": {...}, "scale", "level"}."""
    import cv2

    turn, how = level([part["positions"] for part in parts])
    levelled = [part["positions"] @ turn.T for part in parts]
    floor = float(np.median([_feet(points)[1] for points in levelled])) if levelled else 0.0
    # metres: what such things usually measure (the median over the pieces that say), or else the camera at eye height
    ratios = []
    for points, piece in zip(levelled, pieces):
        typical = piece.get("typical")
        height = float(points[:, 1].max() - points[:, 1].min())
        if typical and height > 1e-6:
            ratios.append(typical / height)
    camera_up = -floor  # the camera is at the origin
    scale = float(np.median(ratios)) if ratios else (camera_height / camera_up if camera_up > 1e-6 else 1.0)
    objects = []
    for points, part, piece in zip(levelled, parts, pieces):
        world = (points - np.array([0.0, floor, 0.0])) * scale
        footprint = world[:, [0, 2]].astype(np.float32)
        (cx, cz), (a, b), _angle = cv2.minAreaRect(footprint)
        corners = cv2.boxPoints(((cx, cz), (a, b), _angle))
        edges = [corners[1] - corners[0], corners[2] - corners[1]]
        edge = max(edges, key=lambda e: float(np.hypot(*e)))  # its width along the longer side
        yaw = math.atan2(-float(edge[1]), float(edge[0]))
        if yaw > math.pi / 2:
            yaw -= math.pi
        if yaw < -math.pi / 2:
            yaw += math.pi
        c, s = math.cos(yaw), math.sin(yaw)
        unturn = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])  # Ry(-yaw)
        local = (world - np.array([cx, 0.0, cz])) @ unturn.T
        bottom = float(local[:, 1].min())
        local[:, 1] -= bottom
        normals = None if part.get("normals") is None else part["normals"] @ turn.T @ unturn.T
        lo, hi = local.min(0), local.max(0)
        mid = np.array([(lo[0] + hi[0]) / 2, 0.0, (lo[2] + hi[2]) / 2])
        local -= mid
        centre = np.array([cx, 0.0, cz]) + unturn.T @ mid
        size = hi - lo
        objects.append({"name": piece.get("name") or part["name"], "keyword": piece.get("keyword", ""),
                        "position": [float(centre[0]), bottom, float(centre[2])],
                        "yaw": math.degrees(yaw), "size": [float(v) for v in size], "local": local, "normals": normals,
                        "colors": part["colors"], "triangles": part["triangles"]})
    forward = turn @ np.array([0.0, 0.0, -1.0])
    eye = (np.zeros(3) - np.array([0.0, floor, 0.0])) * scale
    return {"objects": objects, "camera": {"position": eye.tolist(), "forward": forward.tolist()}, "scale": scale, "level": how}


def animation_length(path: Path) -> float:
    """v227: how long the longest animation of a GLB lasts, in seconds (0 without one)."""
    try:
        document, _ = _read(path)
    except (OSError, ValueError):
        return 0.0
    longest = 0.0
    for animation in document.get("animations") or []:
        for sampler in animation.get("samplers") or []:
            accessor = document["accessors"][sampler["input"]]
            longest = max(longest, float((accessor.get("max") or [0])[0]))
    return round(longest, 3)
