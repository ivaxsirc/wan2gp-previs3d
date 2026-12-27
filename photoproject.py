"""v278: the photos' own pixels put on a Grog3D mesh.

Grog3D gives a closed, textured mesh of a scene, but its texture is made at the model's working size and loses the photo's fine detail
(window frames, wood slats, edges). It also writes each view's camera in the mesh's own frame (`_cameras.json`: camera_to_world in glTF
axes, intrinsics at width x height, every view centre-cropped to the first photo's shape). So every texel of the mesh's atlas that a photo
sees can take that photo's pixel instead: the texel's place on the surface (from its triangle in the atlas), projected into the photo at
the photo's full size, kept where nothing nearer hides it, and weighted by how squarely the photo looks at it (the best view wins, so
nothing is smeared). What no photo sees keeps Grog3D's texture; the edge between the two is blended.

The camera manual work done in Blender (fSpy, then projection painting) done here, with Grog3D's cameras.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import numpy as np

COMPONENTS = {5120: "<i1", 5121: "<u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _parts(path: Path) -> tuple[dict[str, Any], bytearray]:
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


def _write(path: Path, document: dict[str, Any], binary: bytes) -> None:
    text = json.dumps(document, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    blob = bytes(binary) + b"\0" * (-len(binary) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + (struct.pack("<II", len(blob), 0x004E4942) + blob if blob else b"")
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


def _accessor(document: dict[str, Any], binary: bytearray, index: int) -> np.ndarray:
    accessor = document["accessors"][index]
    view = document["bufferViews"][accessor["bufferView"]]
    dtype = np.dtype(COMPONENTS[accessor["componentType"]])
    width = WIDTHS[accessor["type"]]
    start = int(view.get("byteOffset", 0)) + int(accessor.get("byteOffset", 0))
    stride = int(view.get("byteStride") or dtype.itemsize * width)
    count = int(accessor["count"])
    array = np.ndarray((count, width), dtype=dtype, buffer=binary, offset=start, strides=(stride, dtype.itemsize))
    out = np.array(array, dtype=np.float64)
    if accessor.get("normalized") and dtype.kind in "iu":
        out /= float(np.iinfo(dtype).max)
    return out


def _image_bytes(document: dict[str, Any], binary: bytearray, image_index: int) -> bytes:
    image = document["images"][image_index]
    view = document["bufferViews"][image["bufferView"]]
    start = int(view.get("byteOffset", 0))
    return bytes(binary[start: start + int(view["byteLength"])])


def _mesh_with_texture(document: dict[str, Any], binary: bytearray):
    """The triangles (positions, uvs) of every primitive whose material's base colour is the same texture image, and that image's index."""
    image_index = None
    positions, uvs, faces, offset = [], [], [], 0
    for mesh in document.get("meshes") or []:
        for primitive in mesh.get("primitives") or []:
            attributes = primitive.get("attributes") or {}
            if primitive.get("mode", 4) != 4 or "POSITION" not in attributes or "TEXCOORD_0" not in attributes or "material" not in primitive:
                continue
            material = document["materials"][primitive["material"]]
            texture = (material.get("pbrMetallicRoughness") or {}).get("baseColorTexture")
            if texture is None or int(texture.get("texCoord", 0)) != 0:
                continue
            source = document["textures"][texture["index"]].get("source")
            if source is None or (image_index is not None and source != image_index):
                continue
            image_index = source
            vertices = _accessor(document, binary, attributes["POSITION"])
            coords = _accessor(document, binary, attributes["TEXCOORD_0"])
            if "indices" in primitive:
                triangles = _accessor(document, binary, primitive["indices"]).astype(np.int64).reshape(-1, 3)
            else:
                triangles = np.arange(len(vertices) // 3 * 3).reshape(-1, 3)
            positions.append(vertices)
            uvs.append(coords)
            faces.append(triangles + offset)
            offset += len(vertices)
    if image_index is None:
        return None
    return np.concatenate(positions), np.concatenate(uvs), np.concatenate(faces), image_index


def _texel_surface(uvs: np.ndarray, faces: np.ndarray, positions: np.ndarray, size: tuple[int, int]):
    """For every atlas texel inside a triangle: its row and column, its place on the surface and its triangle's normal."""
    import cv2
    width, height = size
    ids = np.zeros((height, width, 3), np.uint8)
    corners = uvs[faces] * np.array([width, height])  # glTF: v = 0 at the image's top row
    shifted = np.round((corners - 0.5) * 16).astype(np.int32)  # texel centres at .5; 4 bits of sub-texel precision
    for number, triangle in enumerate(shifted, start=1):
        cv2.fillConvexPoly(ids, triangle, (number & 255, (number >> 8) & 255, (number >> 16) & 255), lineType=cv2.LINE_8, shift=4)
    index = ids[..., 0].astype(np.int64) | (ids[..., 1].astype(np.int64) << 8) | (ids[..., 2].astype(np.int64) << 16)
    rows, cols = np.nonzero(index)
    rows, cols = rows.astype(np.int32), cols.astype(np.int32)
    surface = np.empty((len(rows), 3), np.float32)
    normal = np.empty((len(rows), 3), np.float32)
    for start in range(0, len(rows), 1 << 21):  # in pieces: a 4096 atlas holds some ten million texels
        part = slice(start, start + (1 << 21))
        triangle = index[rows[part], cols[part]] - 1
        a, b, c = (corners[triangle, k] for k in range(3))
        p = np.stack([cols[part] + 0.5, rows[part] + 0.5], axis=1)
        v0, v1, v2 = b - a, c - a, p - a
        det = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        w1 = np.clip((v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / det, 0, 1)
        w2 = np.clip((v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / det, 0, 1)
        sum12 = np.maximum(w1 + w2, 1e-12)
        over = sum12 > 1
        w1, w2 = np.where(over, w1 / sum12, w1), np.where(over, w2 / sum12, w2)
        corners3 = positions[faces[triangle]]
        surface[part] = corners3[:, 0] * (1 - w1 - w2)[:, None] + corners3[:, 1] * w1[:, None] + corners3[:, 2] * w2[:, None]
        n = np.cross(corners3[:, 1] - corners3[:, 0], corners3[:, 2] - corners3[:, 0])
        normal[part] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return rows, cols, surface, normal


def _fit(image: np.ndarray, aspect: float) -> np.ndarray:
    """The picture centre-cropped to the reference view's shape (width / height), as Grog3D crops every view, at its own full size."""
    height, width = image.shape[:2]
    if abs(width / height - aspect) < 1e-3:
        return image
    if width / height > aspect:
        keep = int(round(height * aspect))
        left = (width - keep) // 2
        return image[:, left: left + keep]
    keep = int(round(width / aspect))
    top = (height - keep) // 2
    return image[top: top + keep]


def _sample(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Bilinear colours of the image at (x, y), any number of points (in rows of 4096: OpenCV's remap wants a picture-sized map)."""
    import cv2
    count = len(x)
    side = 4096
    rows = (count + side - 1) // side
    pad = rows * side - count
    mx = np.concatenate([x, np.full(pad, -1, np.float32)]).reshape(rows, side).astype(np.float32)
    my = np.concatenate([y, np.full(pad, -1, np.float32)]).reshape(rows, side).astype(np.float32)
    out = np.empty((rows, side, 3), np.uint8)
    for start in range(0, rows, 1024):  # OpenCV maps stay under its 32767-row limit
        out[start: start + 1024] = cv2.remap(image, mx[start: start + 1024], my[start: start + 1024], cv2.INTER_LINEAR,
                                             borderMode=cv2.BORDER_REPLICATE)
    return out.reshape(-1, 3)[:count]


def project_photos(glb: Path, cameras: list[dict[str, Any]], pictures: dict[str, np.ndarray], target: Path | None = None,
                   log=print) -> dict[str, Any]:
    """The GLB's base colour texture with the pictures' pixels where they see the surface (pictures: camera source -> RGB uint8 array,
    e.g. "photo 1", "frame 30"), written to target (or over the GLB). Returns how much of the surface took a photo's pixels."""
    import cv2
    document, binary = _parts(glb)
    found = _mesh_with_texture(document, binary)
    if found is None:
        raise ValueError("The mesh has no base colour texture to put the photos on.")
    positions, uvs, faces, image_index = found
    texture = cv2.imdecode(np.frombuffer(_image_bytes(document, binary, image_index), np.uint8), cv2.IMREAD_COLOR)
    if texture is None:
        raise ValueError("The mesh's texture could not be read.")
    texture = cv2.cvtColor(texture, cv2.COLOR_BGR2RGB)
    height, width = texture.shape[:2]
    rows, cols, surface, normal = _texel_surface(uvs, faces, positions, (width, height))
    if not len(rows):
        raise ValueError("The mesh's atlas holds no triangle.")
    total = np.zeros((len(rows), 3), np.float32)
    weights = np.zeros(len(rows), np.float32)
    best = np.zeros(len(rows), np.float32)
    views = [camera for camera in cameras if camera.get("source") in pictures]
    reference = next((camera for camera in cameras if camera.get("view") == 0), cameras[0] if cameras else None)
    aspect = float(reference["width"]) / float(reference["height"]) if reference else 1.0
    used = 0
    for camera in views:
        picture = _fit(pictures[camera["source"]], aspect)
        ph, pw = picture.shape[:2]
        k = np.array(camera["intrinsics"], dtype=np.float64)
        scale_x, scale_y = pw / float(camera["width"]), ph / float(camera["height"])
        fx, fy, cx, cy = k[0, 0] * scale_x, k[1, 1] * scale_y, k[0, 2] * scale_x, k[1, 2] * scale_y
        to_camera = np.linalg.inv(np.array(camera["camera_to_world"], dtype=np.float64))
        turn, shift = to_camera[:3, :3].T.astype(np.float32), to_camera[:3, 3].astype(np.float32)
        eye = np.array(camera["camera_to_world"], dtype=np.float64)[:3, 3].astype(np.float32)
        count = len(rows)
        px, py, depth = (np.empty(count, np.float32) for _ in range(3))
        step = 1 << 21  # in pieces: a 4096 atlas holds some ten million texels
        for start in range(0, count, step):
            part = slice(start, start + step)
            local = surface[part] @ turn + shift
            depth[part] = -local[:, 2]  # glTF camera: looks down -Z, +Y up
            safe = np.where(depth[part] > 1e-6, depth[part], np.float32(1.0))
            px[part] = np.float32(fx) * local[:, 0] / safe + np.float32(cx)
            py[part] = np.float32(fy) * -local[:, 1] / safe + np.float32(cy)
        inside = (depth > 1e-6) & (px >= 1) & (py >= 1) & (px <= pw - 2) & (py <= ph - 2)
        # what this photo sees: the nearest surface at each pixel (the texels splatted into a depth buffer at half size, holes closed)
        half = 2
        bw, bh = max(1, pw // half), max(1, ph // half)
        cell = (np.clip((py / half).astype(np.int64), 0, bh - 1) * bw + np.clip((px / half).astype(np.int64), 0, bw - 1))
        buffer = np.full(bw * bh, np.inf, np.float32)
        chosen = np.flatnonzero(inside)
        order = chosen[np.argsort(-depth[chosen], kind="stable")]  # far first: the nearest is written last
        buffer[cell[order]] = depth[order]
        del order, chosen
        buffer = cv2.erode(buffer.reshape(bh, bw), np.ones((3, 3), np.uint8)).reshape(-1)
        seen_any = 0
        for start in range(0, count, step):
            part = slice(start, start + step)
            seen = inside[part] & (depth[part] <= buffer[cell[part]] * np.float32(1.015) + np.float32(1e-6))
            ray = eye - surface[part]
            ray /= np.maximum(np.linalg.norm(ray, axis=1, keepdims=True), np.float32(1e-9))
            facing = np.abs((ray * normal[part]).sum(axis=1))
            # the edge of the photo fades out (no seam where a view stops), and a slanted look counts for little
            x, y = px[part], py[part]
            border = np.clip(np.minimum(np.minimum(x, y), np.minimum(pw - 1 - x, ph - 1 - y)) / np.float32(0.04 * max(pw, ph)), 0, 1)
            weight = np.where(seen, (facing ** 4) * border, np.float32(0)).astype(np.float32)
            if camera.get("source") == "photo 1":
                weight *= np.float32(1.5)  # the user's own photo is the sharpest view
            where = np.flatnonzero(weight > 1e-4)
            if not len(where):
                continue
            seen_any += len(where)
            colours = _sample(picture, x[where], y[where]).astype(np.float32)
            w = weight[where] ** 2  # the best view clearly wins over the others: no smear from small misalignments
            index = where + start
            total[index] += colours * w[:, None]
            weights[index] += w
            best[index] = np.maximum(best[index], facing[where] * border[where])
        del px, py, depth, cell, inside, buffer
        if not seen_any:
            continue
        used += 1
        log(f"[Previs 3D] Photo on the mesh: {camera['source']} sees {seen_any / count:.0%} of the surface")
    del surface, normal
    share = 0.0
    for start in range(0, len(rows), 1 << 21):
        part = slice(start, start + (1 << 21))
        projected = total[part] / np.maximum(weights[part], np.float32(1e-12))[:, None]
        blend = np.clip((best[part] - 0.15) / 0.3, 0, 1)[:, None]
        share += float((blend > 0.5).sum())
        original = texture[rows[part], cols[part]].astype(np.float32)
        texture[rows[part], cols[part]] = np.clip(original * (1 - blend) + projected * blend, 0, 255).astype(np.uint8)
    share /= max(1, len(rows))
    ok, encoded = cv2.imencode(".jpg", cv2.cvtColor(texture, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise ValueError("The new texture could not be written.")
    data = encoded.tobytes()
    pad = b"\0" * (-len(binary) % 4)
    start = len(binary) + len(pad)
    binary = bytearray(binary) + pad + data
    document["bufferViews"].append({"buffer": 0, "byteOffset": start, "byteLength": len(data)})
    image = document["images"][image_index]
    image["bufferView"] = len(document["bufferViews"]) - 1
    image["mimeType"] = "image/jpeg"
    image.pop("uri", None)
    document["buffers"][0]["byteLength"] = len(binary) + (-len(binary) % 4)
    _write(target or glb, document, binary)
    return {"views": used, "share": round(share, 3), "texture": [width, height]}
