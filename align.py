"""Stand a scan on the set's floor.

A reconstruction comes out in the frame of its first camera: the origin is where the phone was, its axes are the phone's (tilted if the
phone was), and for most models the scale is relative. On the set that puts the real floor about 1.5 m under the clay floor, often at
an angle. This finds the real floor and returns the scan's placement (position, rotation in degrees for three.js' XYZ order, uniform
scale) that puts that floor at y = 0, level, centred under the set's origin.

1. The vertical: people hold cameras roughly upright, so the cameras' mean "up" is close to the real vertical.
2. The floor: a plane fitted (RANSAC) to the lowest points along that vertical, below the cameras; its normal refines the vertical.
3. The scale, for a relative-scale scan: the cameras' median height above that floor is taken as eye level (1.55 m).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

EYE_HEIGHT = 1.55  # metres: where a phone is held while walking through a place


def read_ply_points(path: Path, limit: int = 300000) -> np.ndarray:
    """The x, y, z of a point-cloud PLY (binary little-endian or ASCII), at most `limit` of them, evenly picked."""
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
    if fmt == "ascii":
        rows = body.decode("ascii", "replace").split("\n")[:count]
        values = np.array([[float(value) for value in row.split()[:len(names)]] for row in rows[::max(1, count // limit)] if row.strip()])
        return values[:, [names.index("x"), names.index("y"), names.index("z")]].astype(np.float64)
    if fmt != "binary_little_endian":
        raise ValueError(f"PLY format {fmt} is not supported.")
    types = {"float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8", "uchar": "u1", "uint8": "u1", "char": "i1", "int8": "i1",
             "ushort": "<u2", "short": "<i2", "uint": "<u4", "int": "<i4", "int32": "<i4", "uint32": "<u4"}
    dtype = np.dtype([(name, types[kind]) for name, kind in properties])
    records = np.frombuffer(body, dtype=dtype, count=count)[::max(1, count // limit)]
    return np.stack([records["x"], records["y"], records["z"]], axis=1).astype(np.float64)


def read_cameras(path: Path | None) -> list[dict[str, Any]]:
    if not path or not Path(path).is_file():
        return []
    cameras = json.loads(Path(path).read_text(encoding="utf-8")).get("cameras") or []
    return [camera for camera in cameras if isinstance(camera.get("camera_to_world"), list)]


def _unit(vector: np.ndarray) -> np.ndarray:
    return vector / max(np.linalg.norm(vector), 1e-12)


def fit_floor(points: np.ndarray, up: np.ndarray, below: float | None, rng: np.random.Generator) -> tuple[np.ndarray, float]:
    """The floor plane: (normal pointing up, height along it). Fitted to the lowest points (under the cameras when known)."""
    heights = points @ up
    extent = float(np.percentile(heights, 98) - np.percentile(heights, 2)) or 1.0
    floor_guess = float(np.percentile(heights, 2))
    band = points[(heights < floor_guess + 0.25 * extent) & ((heights < below) if below is not None else True)]
    if len(band) < 50:
        return up, floor_guess
    threshold = 0.012 * extent
    best, best_count = (up, floor_guess), 0
    for _ in range(300):
        a, b, c = band[rng.choice(len(band), 3, replace=False)]
        normal = np.cross(b - a, c - a)
        if np.linalg.norm(normal) < 1e-9:
            continue
        normal = _unit(normal)
        if normal @ up < 0:
            normal = -normal
        if normal @ up < math.cos(math.radians(25)):  # a wall or a slope, not the floor
            continue
        offset = float(normal @ a)
        count = int(np.count_nonzero(np.abs(band @ normal - offset) < threshold))
        # Prefer the lowest large plane: a bed or a table top is a plane too, above the floor.
        if count > best_count * 1.15 or (count > best_count * 0.85 and offset < best[1]):
            best, best_count = (normal, offset), max(count, best_count)
    normal, _ = best
    inliers = band[np.abs(band @ normal - best[1]) < threshold]
    if len(inliers) >= 3:  # least-squares refinement on the inliers
        centre = inliers.mean(axis=0)
        normal = _unit(np.linalg.svd(inliers - centre, full_matrices=False)[2][-1])
        if normal @ up < 0:
            normal = -normal
        return normal, float(normal @ centre)
    return best


def euler_xyz(rotation: np.ndarray) -> list[float]:
    """three.js Euler angles (order XYZ, degrees) of a rotation matrix."""
    m11, m12, m13 = rotation[0]
    _, m22, m23 = rotation[1]
    _, m32, m33 = rotation[2]
    y = math.asin(max(-1.0, min(1.0, m13)))
    if abs(m13) < 0.9999999:
        x, z = math.atan2(-m23, m33), math.atan2(-m12, m11)
    else:
        x, z = math.atan2(m32, m22), 0.0
    return [round(math.degrees(value), 3) for value in (x, y, z)]


def align_scan(points_path: Path, cameras_path: Path | None, metric: bool, seed: int = 7) -> dict[str, Any]:
    """The placement that stands the scan on the floor, and where its first camera ends up (to put the set's camera there)."""
    rng = np.random.default_rng(seed)
    points = read_ply_points(points_path)
    points = points[np.isfinite(points).all(axis=1)]
    if len(points) < 100:
        raise ValueError("The scan has too few points to find its floor.")
    cameras = read_cameras(cameras_path)
    poses = [np.array(camera["camera_to_world"], dtype=np.float64) for camera in cameras]
    if poses:
        up = _unit(np.mean([pose[:3, 1] for pose in poses], axis=0))  # each camera's +Y, in glTF camera axes
        positions = np.array([pose[:3, 3] for pose in poses])
    else:
        up, positions = np.array([0.0, 1.0, 0.0]), np.empty((0, 3))
    camera_level = float(np.median(positions @ up)) if len(positions) else None
    normal, floor = fit_floor(points, up, camera_level, rng)
    if camera_level is not None and floor >= camera_level:  # the fit found something above the cameras: keep the plain guess
        normal, floor = up, float(np.percentile(points @ up, 2))
    # Level the scan: the floor's normal becomes +Y. The first camera's view, laid flat, looks towards -Z, as the set's cameras do.
    forward = -poses[0][:3, 2] if poses else np.array([0.0, 0.0, -1.0])
    forward = forward - (forward @ normal) * normal
    if np.linalg.norm(forward) < 1e-6:
        forward = np.array([0.0, 0.0, -1.0]) - normal[2] * normal
    back = -_unit(forward)                       # the new +Z
    right = _unit(np.cross(normal, back))        # the new +X
    back = np.cross(right, normal)
    rotation = np.stack([right, normal, back])   # rows: old coordinates -> new
    height = (float(np.median(positions @ normal)) - floor) if len(positions) else None
    scale = 1.0
    estimated = False
    if not metric and height and height > 1e-6:
        scale = min(1000.0, max(0.001, EYE_HEIGHT / height))
        estimated = True
    levelled = (points @ rotation.T) * scale
    centre = np.median(levelled, axis=0)
    translation = np.array([-centre[0], -floor * scale, -centre[2]])
    result = {"position": [round(float(value), 4) for value in translation], "rotation": euler_xyz(rotation),
              "scale": [round(scale, 6)] * 3, "scale_estimated": estimated,
              "camera_height": round(height * scale, 3) if height else None}
    if poses:
        eye = rotation @ poses[0][:3, 3] * scale + translation
        look = rotation @ -poses[0][:3, 2]
        result["first_view"] = {"position": [round(float(value), 3) for value in eye],
                                "target": [round(float(value), 3) for value in eye + look * 2.5],
                                "fov_y": float(cameras[0].get("fov_y_degrees") or 0), "source": cameras[0].get("source") or ""}
    return result



# v115: Grog3D gives a whole closed mesh (GLB) of a room, in its first photo's camera frame and at no particular scale. Its vertices stand
# in for a scan's points to find the floor and the scale; then the levelling is baked into the file, so that the set shows it as a plain
# model standing on the floor, at the size of its own bounds.

def _glb_parts(path: Path) -> tuple[dict[str, Any], bytearray]:
    import struct
    data = Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError("Not a GLB file.")
    offset, document, binary = 12, None, bytearray()
    while offset + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        chunk = data[offset + 8: offset + 8 + length]
        if kind == 0x4E4F534A:
            document = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = bytearray(chunk)
        offset += 8 + length
    if document is None:
        raise ValueError("The GLB file has no JSON chunk.")
    return document, binary


def _vec3_views(document: dict[str, Any], binary: bytearray, attribute: str) -> list[tuple[int, np.ndarray]]:
    """(accessor index, a writable float32 view of its x, y, z) for every primitive's attribute, each accessor once."""
    seen, out = set(), []
    for mesh in document.get("meshes") or []:
        for primitive in mesh.get("primitives") or []:
            index = (primitive.get("attributes") or {}).get(attribute)
            if index is None or index in seen:
                continue
            seen.add(index)
            accessor = document["accessors"][index]
            if accessor.get("componentType") != 5126 or accessor.get("type") != "VEC3" or "bufferView" not in accessor:
                continue
            view = document["bufferViews"][accessor["bufferView"]]
            start = int(view.get("byteOffset", 0)) + int(accessor.get("byteOffset", 0))
            stride = int(view.get("byteStride") or 12)
            count = int(accessor["count"])
            array = np.ndarray((count, 3), dtype="<f4", buffer=binary, offset=start, strides=(stride, 4))
            out.append((index, array))
    return out


def glb_triangles(path: Path) -> np.ndarray:
    """v152: every triangle of the GLB's meshes, (n, 3, 3), as its vertices are stored (a baked scan has its placement in them)."""
    document, binary = _glb_parts(path)
    types = {5121: "<u1", 5123: "<u2", 5125: "<u4"}
    found = []
    for mesh in document.get("meshes") or []:
        for primitive in mesh.get("primitives") or []:
            position, index = (primitive.get("attributes") or {}).get("POSITION"), primitive.get("indices")
            if position is None or primitive.get("mode", 4) != 4:
                continue
            vertices = next((np.array(array, dtype=np.float64) for key, array in _vec3_views(document, binary, "POSITION") if key == position), None)
            if vertices is None:
                continue
            if index is None:
                found.append(vertices[: len(vertices) // 3 * 3].reshape(-1, 3, 3))
                continue
            accessor = document["accessors"][index]
            view = document["bufferViews"][accessor["bufferView"]]
            start = int(view.get("byteOffset", 0)) + int(accessor.get("byteOffset", 0))
            faces = np.frombuffer(binary, dtype=types[accessor["componentType"]], count=int(accessor["count"]), offset=start).astype(np.int64).reshape(-1, 3)
            found.append(vertices[faces])
    return np.concatenate(found) if found else np.zeros((0, 3, 3))


def glb_points(path: Path, limit: int = 300000, seed: int = 7) -> np.ndarray:
    """Points spread over the GLB's surfaces (by area, as a scan's points are spread over what it saw), or its vertices."""
    document, binary = _glb_parts(path)
    rng = np.random.default_rng(seed)
    corners, areas = [], []
    types = {5121: "<u1", 5123: "<u2", 5125: "<u4"}
    for mesh in document.get("meshes") or []:
        for primitive in mesh.get("primitives") or []:
            position, index = (primitive.get("attributes") or {}).get("POSITION"), primitive.get("indices")
            if position is None or index is None or primitive.get("mode", 4) != 4:
                continue
            vertices = next((np.array(array, dtype=np.float64) for key, array in _vec3_views(document, binary, "POSITION") if key == position), None)
            accessor = document["accessors"][index]
            view = document["bufferViews"][accessor["bufferView"]]
            start = int(view.get("byteOffset", 0)) + int(accessor.get("byteOffset", 0))
            faces = np.frombuffer(binary, dtype=types[accessor["componentType"]], count=int(accessor["count"]), offset=start).astype(np.int64).reshape(-1, 3)
            triangles = vertices[faces]
            corners.append(triangles)
            areas.append(0.5 * np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1))
    if corners:
        triangles, area = np.concatenate(corners), np.concatenate(areas)
        if area.sum() > 0:
            pick = rng.choice(len(triangles), size=limit, p=area / area.sum())
            u, v = rng.random(limit), rng.random(limit)
            flip = u + v > 1
            u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
            chosen = triangles[pick]
            return chosen[:, 0] + u[:, None] * (chosen[:, 1] - chosen[:, 0]) + v[:, None] * (chosen[:, 2] - chosen[:, 0])
    parts = [np.array(array, dtype=np.float64) for _, array in _vec3_views(document, binary, "POSITION")]
    if not parts:
        raise ValueError("The GLB file has no vertices.")
    points = np.concatenate(parts)
    return points[::max(1, len(points) // limit)]


def write_ply_points(points: np.ndarray, path: Path) -> Path:
    header = f"ply\nformat binary_little_endian 1.0\nelement vertex {len(points)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
    Path(path).write_bytes(header.encode("ascii") + np.asarray(points, dtype="<f4").tobytes())
    return Path(path)


def bake_glb(path: Path, target: Path, placement: dict[str, Any]) -> tuple[list[float], list[float]]:
    """The GLB with the placement (scale, then the levelling turn, then the shift) applied to its vertices and normals, written to target;
    returns the new bounds (min, max)."""
    import struct
    document, binary = _glb_parts(path)
    rx, ry, rz = (np.radians(float(value)) for value in placement["rotation"])
    turn_x = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    turn_y = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    turn_z = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    rotation = turn_x @ turn_y @ turn_z  # three.js Euler order XYZ
    scale = np.array([float(value) for value in placement["scale"]][:3])
    shift = np.array([float(value) for value in placement["position"]][:3])
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for index, array in _vec3_views(document, binary, "POSITION"):
        moved = (np.asarray(array, dtype=np.float64) * scale) @ rotation.T + shift
        array[:] = moved.astype("<f4")
        document["accessors"][index]["min"] = [float(value) for value in moved.min(axis=0)]
        document["accessors"][index]["max"] = [float(value) for value in moved.max(axis=0)]
        low, high = np.minimum(low, moved.min(axis=0)), np.maximum(high, moved.max(axis=0))
    for index, array in _vec3_views(document, binary, "NORMAL"):
        turned = np.asarray(array, dtype=np.float64) @ rotation.T
        turned /= np.maximum(np.linalg.norm(turned, axis=1, keepdims=True), 1e-9)
        array[:] = turned.astype("<f4")
    text = json.dumps(document, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    blob = bytes(binary) + b"\0" * (-len(binary) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + (struct.pack("<II", len(blob), 0x004E4942) + blob if blob else b"")
    Path(target).write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)
    return [float(value) for value in low], [float(value) for value in high]
