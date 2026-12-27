"""v281: a Grog3D scan split into the things in it.

A Grog3D scan comes in as one mesh: the house, the chairs, the table, the plants and the pool are one object of the set, so «Review
object by object» finds one thing. The scan's first photo knows where each thing is (Magic Mask marks every chair, table, plant...), and
its camera (moved with the scan when it was stood on the floor) says which faces of the mesh each mark falls on: the faces the photo sees
take the mark under them; the faces it does not see (a chair's back) take the mark of the faces they touch, within the thing's own
reach. Each thing becomes its own mesh with the same texture, standing where it was; what is left (the house, the ground) stays one.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from .photoproject import _fit, _image_bytes, _mesh_with_texture, _parts, _write


def _turn(rotation: list[float]) -> np.ndarray:
    """three.js Euler XYZ, in degrees, as a matrix."""
    rx, ry, rz = (np.radians(float(value)) for value in rotation[:3])
    turn_x = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    turn_y = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    turn_z = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    return turn_x @ turn_y @ turn_z


def place_cameras(cameras_path: Path, placement: dict[str, Any], target: Path) -> Path:
    """The scan's cameras moved as its mesh was when it was stood on the floor (bake_glb: scale, then turn, then shift)."""
    data = json.loads(Path(cameras_path).read_text(encoding="utf-8"))
    cameras = data.get("cameras") if isinstance(data, dict) else data
    rotation = _turn(placement["rotation"])
    scale = float(placement["scale"][0])
    shift = np.array([float(value) for value in placement["position"]][:3])
    moved = []
    for camera in cameras or []:
        if not isinstance(camera.get("camera_to_world"), list):
            continue
        pose = np.array(camera["camera_to_world"], dtype=np.float64)
        placed = np.eye(4)
        placed[:3, :3] = rotation @ pose[:3, :3]
        placed[:3, 3] = (pose[:3, 3] * scale) @ rotation.T + shift
        moved.append({**camera, "camera_to_world": placed.tolist()})
    Path(target).write_text(json.dumps({"cameras": moved}, indent=1), encoding="utf-8")
    return Path(target)


def face_marks(positions: np.ndarray, faces: np.ndarray, camera: dict[str, Any], marks: np.ndarray) -> np.ndarray:
    """For each face, the mark under it in the photo (marks: one integer per pixel of the photo as Grog3D cropped it, 0 = nothing), or
    -1 where the photo sees the face on nothing marked, or -2 where the photo does not see it."""
    import cv2
    height, width = marks.shape
    corners = positions[faces]
    centre = corners.mean(axis=1)
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    pose = np.array(camera["camera_to_world"], dtype=np.float64)
    to_camera = np.linalg.inv(pose)
    local = centre @ to_camera[:3, :3].T + to_camera[:3, 3]
    depth = -local[:, 2]
    k = np.array(camera["intrinsics"], dtype=np.float64)
    sx, sy = width / float(camera["width"]), height / float(camera["height"])
    safe = np.where(depth > 1e-6, depth, 1.0)
    px = k[0, 0] * sx * local[:, 0] / safe + k[0, 2] * sx
    py = k[1, 1] * sy * -local[:, 1] / safe + k[1, 2] * sy
    inside = (depth > 1e-6) & (px >= 0) & (py >= 0) & (px < width) & (py < height)
    # the nearest surface at each spot of the photo, from the faces themselves (a coarse buffer: faces are far fewer than texels)
    cell_size = max(2, int(round(max(width, height) / 400)))
    bw, bh = max(1, width // cell_size), max(1, height // cell_size)
    cell = np.clip((py / cell_size).astype(np.int64), 0, bh - 1) * bw + np.clip((px / cell_size).astype(np.int64), 0, bw - 1)
    buffer = np.full(bw * bh, np.inf, np.float32)
    chosen = np.flatnonzero(inside)
    order = chosen[np.argsort(-depth[chosen], kind="stable")]
    buffer[cell[order]] = depth[order]
    buffer = cv2.erode(buffer.reshape(bh, bw), np.ones((3, 3), np.uint8)).reshape(-1)
    eye = pose[:3, 3]
    ray = eye - centre
    ray /= np.maximum(np.linalg.norm(ray, axis=1, keepdims=True), 1e-12)
    facing = np.abs((ray * normal).sum(axis=1))
    nearest = np.minimum(buffer[cell].astype(np.float64), 1e30)  # nothing there: no limit (OpenCV may give the float's top value)
    seen = inside & (depth <= nearest * 1.02 + 1e-6) & (facing > 0.08)
    out = np.full(len(faces), -2, np.int64)
    mark = marks[np.clip(py.astype(np.int64), 0, height - 1), np.clip(px.astype(np.int64), 0, width - 1)]
    out[seen] = np.where(mark[seen] > 0, mark[seen], -1)
    # a mark's outline is never exact: the wall or the ground just beside a thing falls inside it. A thing lies at one distance from the
    # camera, give or take its own size (its width in the photo at that distance): a face much nearer or farther is not part of it
    focal = k[0, 0] * sx
    for value in np.unique(out[out > 0]):
        chosen = np.flatnonzero(out == value)
        middle = float(np.median(depth[chosen]))
        ys, xs = np.nonzero(marks == value)
        across = max(np.ptp(xs) if len(xs) else 0, np.ptp(ys) if len(ys) else 0) * middle / max(focal, 1e-6)
        reach = max(0.6 * across, 0.05 * middle)
        out[chosen[np.abs(depth[chosen] - middle) > reach]] = -1
    return out


def grow_marks(positions: np.ndarray, faces: np.ndarray, marks: np.ndarray, rounds: int = 40) -> np.ndarray:
    """The faces the photo does not see (-2) take the mark of the faces they touch, round after round, but only inside the box of the
    faces seen with that mark (a little larger): a chair's back joins its chair, the ground under it stays with the rest."""
    # the vertices welded by place (Grog3D's atlas splits them along its seams)
    key = np.round(positions / max(1e-6, float(np.ptp(positions, axis=0).max()) * 1e-5)).astype(np.int64)
    _, weld = np.unique(key, axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    corners = weld[faces]
    centre = positions[faces].mean(axis=1)
    out = marks.copy()
    boxes = {}
    for value in np.unique(out[out > 0]):
        points = centre[out == value]
        low, high = points.min(axis=0), points.max(axis=0)
        pad = np.maximum((high - low) * 0.15, 0.05 * float(np.max(high - low)))
        boxes[int(value)] = (low - pad, high + pad)
    if not boxes:
        return out
    count = int(weld.max()) + 1
    for _ in range(rounds):
        unseen = np.flatnonzero(out == -2)
        if not len(unseen):
            break
        at_vertex = np.zeros(count, np.int64)
        marked = np.flatnonzero(out > 0)
        for corner in range(3):
            np.maximum.at(at_vertex, corners[marked, corner], out[marked])
        offered = np.max(at_vertex[corners[unseen]], axis=1)
        changed = 0
        for value, (low, high) in boxes.items():
            pick = unseen[(offered == value) & np.all((centre[unseen] >= low) & (centre[unseen] <= high), axis=1)]
            out[pick] = value
            changed += len(pick)
        if not changed:
            break
    return out


def _write_part(target: Path, positions: np.ndarray, uvs: np.ndarray, faces: np.ndarray, image: bytes, mime: str) -> None:
    used, inverse = np.unique(faces.reshape(-1), return_inverse=True)
    points = positions[used].astype("<f4")
    coords = uvs[used].astype("<f4")
    triangles = inverse.reshape(-1, 3).astype("<u4")
    blobs = [points.tobytes(), coords.tobytes(), triangles.tobytes(), image]
    binary, views = b"", []
    for blob in blobs:
        binary += b"\0" * (-len(binary) % 4)
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(blob)})
        binary += blob
    document = {
        "asset": {"version": "2.0", "generator": "Previs 3D"}, "buffers": [{"byteLength": len(binary) + (-len(binary) % 4)}], "bufferViews": views,
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(points), "type": "VEC3",
                       "min": points.min(axis=0).tolist(), "max": points.max(axis=0).tolist()},
                      {"bufferView": 1, "componentType": 5126, "count": len(coords), "type": "VEC2"},
                      {"bufferView": 2, "componentType": 5125, "count": int(triangles.size), "type": "SCALAR"}],
        "images": [{"bufferView": 3, "mimeType": mime}], "samplers": [{"magFilter": 9729, "minFilter": 9987}],
        "textures": [{"source": 0, "sampler": 0}],
        "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.85},
                       "doubleSided": True}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2, "material": 0}]}],
        "nodes": [{"mesh": 0}], "scenes": [{"nodes": [0]}], "scene": 0}
    _write(target, document, binary)


def split_scan(glb: Path, camera: dict[str, Any], photo: np.ndarray, marks_of: Any, folder: Path, stem: str,
               least_faces: int = 150) -> list[dict[str, Any]]:
    """The scan's mesh in pieces: [{"name", "file", "faces", "low", "high"}], the rest (what no mark took) first. `marks_of(rgb)` gives
    (an integer mark per pixel, {mark: name}) for the photo as Grog3D cropped it to its first view's shape."""
    document, binary = _parts(glb)
    found = _mesh_with_texture(document, binary)
    if found is None:
        raise ValueError("The scan has no textured mesh to split.")
    positions, uvs, faces, image_index = found
    image = _image_bytes(document, binary, image_index)
    mime = document["images"][image_index].get("mimeType") or "image/png"
    cropped = _fit(photo, float(camera["width"]) / float(camera["height"]))
    marks, names = marks_of(cropped)
    labels = grow_marks(positions, faces, face_marks(positions, faces, camera, marks))
    pieces = []
    taken = np.zeros(len(faces), bool)
    for value, name in names.items():
        chosen = np.flatnonzero(labels == value)
        if len(chosen) < least_faces:
            continue
        taken[chosen] = True
        pieces.append((name, chosen, value))
    rest = np.flatnonzero(~taken)
    out = []
    for number, (name, chosen, value) in enumerate([(None, rest, 0)] + pieces):
        if not len(chosen):
            continue
        target = Path(folder) / f"{stem}_{'rest' if name is None else f'part{number:02d}'}.glb"
        _write_part(target, positions, uvs, faces[chosen], image, mime)
        points = positions[np.unique(faces[chosen])]
        out.append({"name": name, "file": target, "faces": int(len(chosen)), "low": points.min(axis=0).tolist(), "high": points.max(axis=0).tolist(),
                    "mark": int(value)})
    return out


def placed_parts(item: dict[str, Any], whole_low: list[float], whole_high: list[float], parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Where each piece stands in the set, with the scan's own place, turn and size as the user left them: {"position", "rotation", "size"}."""
    low, high = np.array(whole_low), np.array(whole_high)
    extent = np.maximum(high - low, 1e-6)
    size = item.get("size") or {}
    wanted = np.array([float(size.get("w") or extent[0]), float(size.get("h") or extent[1]), float(size.get("d") or extent[2])])
    scale = float(np.min(wanted / extent))  # the set fits the model in its box with one uniform scale
    base = np.array([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
    rotation = [float(value) for value in (item.get("rotation") or [0, 0, 0])[:3]]
    turn = _turn(rotation)
    origin = np.array([float(value) for value in (item.get("position") or [0, 0, 0])[:3]])
    out = []
    for part in parts:
        plow, phigh = np.array(part["low"]), np.array(part["high"])
        foot = np.array([(plow[0] + phigh[0]) / 2, plow[1], (plow[2] + phigh[2]) / 2])
        position = origin + turn @ ((foot - base) * scale)
        extent_part = (phigh - plow) * scale
        out.append({"position": [round(float(value), 4) for value in position], "rotation": rotation,
                    "size": {"w": round(float(extent_part[0]), 4), "h": round(float(extent_part[1]), 4), "d": round(float(extent_part[2]), 4)}})
    return out


def camera_from_pose(camera: dict[str, Any], frame_aspect: float, distance: float = 5.0) -> dict[str, Any]:
    """v287: a set camera standing exactly where a photo's camera was (Grog3D's, moved with the mesh): its position, the point it looks
    at, its roll (three.js: lookAt with the world's up, then turned about its own axis) and its lens (36 mm film across the longer side,
    as the set's cameras), for the photo shown whole in the frame (contain): its height fills the frame when it is narrower, its width
    when it is wider."""
    pose = np.array(camera["camera_to_world"], dtype=np.float64)
    right, up, back = pose[:3, 0], pose[:3, 1], pose[:3, 2]
    forward = -back / np.linalg.norm(back)
    position = pose[:3, 3]
    plain_right = np.cross(forward, [0.0, 1.0, 0.0])
    plain_right /= max(np.linalg.norm(plain_right), 1e-9)
    plain_up = np.cross(plain_right, forward)
    roll = float(np.degrees(np.arctan2(-np.dot(up, plain_right), np.dot(up, plain_up))))
    k = np.array(camera["intrinsics"], dtype=np.float64)
    width, height = float(camera["width"]), float(camera["height"])
    photo_aspect = width / height
    if photo_aspect <= frame_aspect:
        tan_half = (height / 2) / k[1, 1]
    else:
        tan_half = (width / 2) / k[0, 0] / frame_aspect
    film_height = 36.0 / max(frame_aspect, 1.0)
    lens = (film_height / 2) / tan_half
    return {"position": [round(float(value), 4) for value in position],
            "target": [round(float(value), 4) for value in position + forward * distance],
            "roll": round(roll, 3), "lens": round(float(lens), 3)}
