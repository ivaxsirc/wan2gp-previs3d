"""v181: the layers of a Photoshop file (.psd), read without Photoshop or any other package: each layer's name, its place, and its
pixels as RGBA. Only what a plan drawn over in layers needs: 8-bit RGB or greyscale, raw, RLE (PackBits) or zip channels.
The user draws the walls on a layer of their own over the plan («Murs»): that layer alone is the house's walls."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np


class PsdError(ValueError):
    pass


def _packbits(data: bytes, size: int) -> bytes:
    out = bytearray()
    i, n = 0, len(data)
    while i < n and len(out) < size:
        h = data[i]
        i += 1
        if h < 128:
            out += data[i:i + h + 1]
            i += h + 1
        elif h > 128:
            if i < n:
                out += bytes([data[i]]) * (257 - h)
            i += 1
    return bytes(out[:size]).ljust(size, b"\0")


def _channel(raw: bytes, pos: int, length: int, width: int, height: int, depth: int, big: bool) -> np.ndarray:
    """One channel's pixels; raw[pos:pos+length] starts with its compression."""
    if width <= 0 or height <= 0:
        return np.zeros((0, 0), np.uint8)
    (kind,) = struct.unpack(">H", raw[pos:pos + 2])
    body = raw[pos + 2:pos + length]
    row = width * depth // 8
    if kind == 0:
        data = body[:row * height]
    elif kind == 1:
        size_bytes = 4 if big else 2
        counts = struct.unpack(f">{height}{'I' if big else 'H'}", body[:height * size_bytes])
        at = height * size_bytes
        rows = []
        for count in counts:
            rows.append(_packbits(body[at:at + count], row))
            at += count
        data = b"".join(rows)
    elif kind in (2, 3):
        data = zlib.decompress(body)
        if kind == 3:  # zip with prediction: each row is the sum of differences
            array = np.frombuffer(data, np.uint8).reshape(height, row).astype(np.uint8)
            data = np.cumsum(array, axis=1, dtype=np.uint8).tobytes()
    else:
        raise PsdError(f"unknown compression {kind}")
    data = data.ljust(row * height, b"\0")
    array = np.frombuffer(data[:row * height], np.uint8 if depth == 8 else ">u2").reshape(height, width)
    return array if depth == 8 else (array >> 8).astype(np.uint8)


def read_layers(path: str | Path) -> tuple[tuple[int, int], list[dict]]:
    """((width, height), [{"name", "visible", "box": (left, top, right, bottom), "rgba": HxWx4 uint8 over the whole canvas}]), the
    bottom layer first, as Photoshop lists them from below."""
    raw = Path(path).read_bytes()
    if raw[:4] != b"8BPS":
        raise PsdError("not a Photoshop file")
    version, = struct.unpack(">H", raw[4:6])
    big = version == 2
    channels, height, width, depth, mode = struct.unpack(">HIIHH", raw[12:26])
    if depth not in (8, 16):
        raise PsdError(f"{depth}-bit files are not read; save it as 8 bits per channel")
    if mode not in (1, 3):  # greyscale, RGB
        raise PsdError("only RGB or greyscale files are read; convert it to RGB")
    pos = 26
    (n,) = struct.unpack(">I", raw[pos:pos + 4]); pos += 4 + n  # colour mode data
    (n,) = struct.unpack(">I", raw[pos:pos + 4]); pos += 4 + n  # image resources
    size_fmt, size_len = (">Q", 8) if big else (">I", 4)
    (section,) = struct.unpack(size_fmt, raw[pos:pos + size_len]); pos += size_len
    end_section = pos + section
    layers: list[dict] = []
    if section:
        (info,) = struct.unpack(size_fmt, raw[pos:pos + size_len]); pos += size_len
        if info:
            (count,) = struct.unpack(">h", raw[pos:pos + 2]); pos += 2
            count = abs(count)
            records = []
            for _ in range(count):
                top, left, bottom, right, nch = struct.unpack(">iiiiH", raw[pos:pos + 18]); pos += 18
                chans = []
                for _ in range(nch):
                    cid, = struct.unpack(">h", raw[pos:pos + 2])
                    clen, = struct.unpack(size_fmt, raw[pos + 2:pos + 2 + size_len])
                    pos += 2 + size_len
                    chans.append((cid, clen))
                pos += 4 + 4  # blend signature, blend key
                opacity, clipping, flags, _filler = struct.unpack(">BBBB", raw[pos:pos + 4]); pos += 4
                (extra,) = struct.unpack(">I", raw[pos:pos + 4]); pos += 4
                extra_end = pos + extra
                (mask_len,) = struct.unpack(">I", raw[pos:pos + 4]); pos += 4 + mask_len
                (blend_len,) = struct.unpack(">I", raw[pos:pos + 4]); pos += 4 + blend_len
                name_len = raw[pos]
                name = raw[pos + 1:pos + 1 + name_len].decode("latin-1", "replace")
                pos += (1 + name_len + 3) // 4 * 4
                while pos + 12 <= extra_end:  # tagged blocks: the Unicode name ('luni'), a group's start or end ('lsct')
                    sig, key = raw[pos:pos + 4], raw[pos + 4:pos + 8]
                    long_keys = {b"LMsk", b"Lr16", b"Lr32", b"Layr", b"Mt16", b"Mt32", b"Mtrn", b"Alph", b"FMsk", b"lnk2", b"FEid", b"FXid", b"PxSD"}
                    if big and key in long_keys:
                        (blen,) = struct.unpack(">Q", raw[pos + 8:pos + 16]); head = 16
                    else:
                        (blen,) = struct.unpack(">I", raw[pos + 8:pos + 12]); head = 12
                    if sig not in (b"8BIM", b"8B64"):
                        break
                    data = raw[pos + head:pos + head + blen]
                    if key == b"luni" and len(data) >= 4:
                        (chars,) = struct.unpack(">I", data[:4])
                        name = data[4:4 + 2 * chars].decode("utf-16-be", "replace").rstrip("\0")
                    elif key in (b"lsct", b"lsdk") and len(data) >= 4:
                        (divider,) = struct.unpack(">I", data[:4])
                        if divider in (1, 2, 3):
                            name = f"\0group:{divider}:{name}"
                    pos += head + blen + (blen % 2 if key == b"luni" else 0)
                pos = extra_end
                records.append({"name": name, "box": (left, top, right, bottom), "channels": chans, "opacity": opacity,
                                "visible": not (flags & 2)})
            for record in records:  # the channels' pixels follow the records, in the same order
                left, top, right, bottom = record["box"]
                w, h = right - left, bottom - top
                planes = {}
                for cid, clen in record["channels"]:
                    if cid == -2:  # a user mask: its own size, not read
                        pos += clen
                        continue
                    if w > 0 and h > 0:
                        planes[cid] = _channel(raw, pos, clen, w, h, depth, big)
                    pos += clen
                if record["name"].startswith("\0group:"):
                    continue
                canvas = np.zeros((height, width, 4), np.uint8)
                if w > 0 and h > 0:
                    grey = planes.get(0, np.zeros((h, w), np.uint8))
                    rgb = np.dstack([planes.get(0, grey), planes.get(1, grey), planes.get(2, grey)]) if mode == 3 else np.dstack([grey] * 3)
                    alpha = planes.get(-1, np.full((h, w), 255, np.uint8))
                    layer = np.dstack([rgb, alpha])
                    x0, y0, x1, y1 = max(0, left), max(0, top), min(width, right), min(height, bottom)
                    if x1 > x0 and y1 > y0:
                        canvas[y0:y1, x0:x1] = layer[y0 - top:y1 - top, x0 - left:x1 - left]
                layers.append({"name": record["name"], "visible": record["visible"], "box": record["box"], "rgba": canvas})
    if not layers:  # a file with one flat picture: the merged image only
        pos = end_section
        raise PsdError("the file has no layers: draw the walls on a layer of their own")
    return (width, height), layers


WALL_LAYER_WORDS = ("mur", "paret", "wall", "pared", "muro", "estructura", "structure")


def named_layer(layers: list[dict], words: tuple[str, ...]) -> dict | None:
    """v184: the layer named with one of these words («Portes», «Finestres»), the top one if several."""
    for layer in reversed(layers):
        if any(word in layer["name"].casefold() for word in words):
            return layer
    return None


DOOR_LAYER_WORDS = ("port", "puert", "door")
WINDOW_LAYER_WORDS = ("finestr", "ventan", "window")


def walls_layer(layers: list[dict]) -> dict:
    """The layer the walls are drawn on: the one named for them (Murs, Parets, Walls...), else the topmost layer that is not the plan
    under it (the bottom layer)."""
    for layer in reversed(layers):
        if any(word in layer["name"].casefold() for word in WALL_LAYER_WORDS):
            return layer
    marking = DOOR_LAYER_WORDS + WINDOW_LAYER_WORDS + ("terrass", "terraz", "terrace", "deck", "tarima", "piscin", "pool", "alberca")  # v192
    others = [layer for layer in layers[1:] if not any(word in layer["name"].casefold() for word in marking)]
    if not others:
        raise PsdError("only one layer: draw the walls on a layer of their own over the plan")
    return others[-1]


def write_psd(path: str | Path, layers: list[tuple]) -> None:
    """A Photoshop file with these layers (name, H×W×4 RGBA, the bottom one first), uncompressed, 8-bit RGB: the plan at the bottom
    and the walls proposed over it, for the user to put right with the eraser and the brush."""
    height, width = layers[0][1].shape[:2]

    def pascal(name: str) -> bytes:
        raw = name.encode("latin-1", "replace")[:255]
        data = bytes([len(raw)]) + raw
        return data + b"\0" * ((-len(data)) % 4)

    records, pixels = b"", b""
    for entry in layers:
        name, rgba = entry[0], entry[1]
        opacity = int(entry[2]) if len(entry) > 2 else 255  # a layer seen through (the walls over the plan)
        rgba = np.ascontiguousarray(rgba[..., :4], np.uint8)
        planes = [(-1, rgba[..., 3]), (0, rgba[..., 0]), (1, rgba[..., 1]), (2, rgba[..., 2])]
        record = struct.pack(">iiiiH", 0, 0, height, width, len(planes))
        for channel, plane in planes:
            record += struct.pack(">hI", channel, 2 + plane.size)
            pixels += struct.pack(">H", 0) + plane.tobytes()
        unicode_name = name.encode("utf-16-be")
        luni = struct.pack(">I", len(name)) + unicode_name
        luni += b"\0" * (len(luni) % 2)
        extra = struct.pack(">I", 0) + struct.pack(">I", 0) + pascal(name) + b"8BIMluni" + struct.pack(">I", len(luni)) + luni
        record += b"8BIMnorm" + struct.pack(">BBBB", opacity, 0, 8, 0) + struct.pack(">I", len(extra)) + extra
        records += record
    info = struct.pack(">h", len(layers)) + records + pixels
    info += b"\0" * (len(info) % 2)
    layer_section = struct.pack(">I", len(info)) + info + struct.pack(">I", 0)  # and no global layer mask
    # the merged picture: each layer over the one under it
    merged = np.zeros((height, width, 3), np.float32)
    for entry in layers:
        rgba = entry[1]
        alpha = rgba[..., 3:4].astype(np.float32) / 255 * ((int(entry[2]) if len(entry) > 2 else 255) / 255)
        merged = merged * (1 - alpha) + rgba[..., :3].astype(np.float32) * alpha
    merged = merged.round().astype(np.uint8)
    out = b"8BPS" + struct.pack(">H", 1) + b"\0" * 6 + struct.pack(">HIIHH", 3, height, width, 8, 3)
    out += struct.pack(">I", 0) + struct.pack(">I", 0)  # colour mode data, image resources
    out += struct.pack(">I", len(layer_section)) + layer_section
    out += struct.pack(">H", 0) + b"".join(merged[..., c].tobytes() for c in range(3))
    Path(path).write_bytes(out)
