import json, struct, math, numpy as np
def box(w, h, d, y0):
    v = np.array([[sx * w / 2, y0 + (sy + 1) / 2 * h, sz * d / 2] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], np.float32)
    t = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]], np.uint32)
    return v, t
blobs, views, acc = [], [], []
def add(a, kind, comp, mn=False):
    off = sum(len(b) for b in blobs); d = a.tobytes(); blobs.append(d + b"\0" * (-len(d) % 4))
    views.append({"buffer": 0, "byteOffset": off, "byteLength": len(d)})
    x = {"bufferView": len(views) - 1, "componentType": comp, "count": int(a.shape[0]), "type": kind}
    if mn: x.update(min=a.min(0).reshape(-1).tolist(), max=a.max(0).reshape(-1).tolist())
    acc.append(x); return len(acc) - 1
meshes = []
for (w, h, d, y0) in [(0.4, 1.0, 0.25, 0.0), (0.1, 0.6, 0.1, -0.6)]:
    v, t = box(w, h, d, y0)
    meshes.append({"primitives": [{"attributes": {"POSITION": add(v, "VEC3", 5126, True)}, "indices": add(t.reshape(-1), "SCALAR", 5125), "material": 0}]})
times = np.linspace(0, 2, 21, dtype=np.float32).reshape(-1, 1)
quats = np.array([[math.sin(-a / 2), 0, 0, math.cos(a / 2)] for a in np.linspace(0, math.pi, 21)], np.float32)
ti = add(times, "SCALAR", 5126, True); qi = add(quats, "VEC4", 5126)
doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
       "nodes": [{"mesh": 0, "children": [1]}, {"mesh": 1, "translation": [0.25, 0.95, 0]}], "meshes": meshes,
       "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.3, 0.2, 1], "metallicFactor": 1}}],
       "animations": [{"channels": [{"sampler": 0, "target": {"node": 1, "path": "rotation"}}], "samplers": [{"input": ti, "output": qi}]}],
       "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": sum(len(b) for b in blobs)}]}
txt = json.dumps(doc).encode(); txt += b" " * (-len(txt) % 4); binary = b"".join(blobs)
open("/tmp/anim.glb", "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(txt) + len(binary)) + struct.pack("<II", len(txt), 0x4E4F534A) + txt + struct.pack("<II", len(binary), 0x004E4942) + binary)
