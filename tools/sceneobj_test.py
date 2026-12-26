import sys, json, math, struct, numpy as np
sys.path.insert(0, "/home/claude/v143/wan2gp-previs3d")
import sceneobjects as SO
def box(w, h, d, x, z, yaw):
    v = np.array([[sx * w / 2, sy * h, sz * d / 2] for sx in (-1, 1) for sy in (0, 1) for sz in (-1, 1)], float)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    v = v @ R.T + [x, 0, z]
    # dense samples so quantiles behave
    pts = np.random.rand(400, 3) * [w, h, d] - [w / 2, 0, d / 2]
    pts = pts @ R.T + [x, 0, z]
    t = [[0, 1, 2], [1, 3, 2], [4, 6, 5], [5, 6, 7], [0, 4, 1], [1, 4, 5], [2, 3, 6], [3, 7, 6], [0, 2, 4], [2, 6, 4], [1, 5, 3], [3, 5, 7]]
    return np.vstack([v, pts]), np.array(t)
world = [("sofa", box(2.0, 0.85, 0.9, -1.2, -3.5, 30)), ("dining table", box(1.6, 0.75, 0.9, 0.6, -3.2, 0)),
         ("chair", box(0.45, 0.88, 0.5, 0.6, -2.5, 180)), ("chair", box(0.45, 0.88, 0.5, 1.7, -3.2, 90))]
pitch = math.radians(-15); cam_h = 1.5; units = 0.37
c, s = math.cos(pitch), math.sin(pitch)
Rx = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])  # camera pitched down: world->camera = Rx(-pitch)
def to_cam(p): return ((p - [0, cam_h, 0]) @ Rx) * units
# write multi-node glb
blobs, views, accessors, meshes, nodes = [], [], [], [], []
def add(arr, kind, comp, tgt, bounds=False):
    off = sum(len(b) for b in blobs); d = arr.tobytes(); blobs.append(d + b"\0" * (-len(d) % 4))
    views.append({"buffer": 0, "byteOffset": off, "byteLength": len(d), "target": tgt})
    a = {"bufferView": len(views) - 1, "componentType": comp, "count": int(len(arr) if arr.ndim > 1 else arr.size), "type": kind}
    if bounds: a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
    accessors.append(a); return len(accessors) - 1
for i, (kw, (v, t)) in enumerate(world):
    p = add(to_cam(v).astype(np.float32), "VEC3", 5126, 34962, True); idx = add(t.astype(np.uint32).reshape(-1), "SCALAR", 5125, 34963)
    meshes.append({"primitives": [{"attributes": {"POSITION": p}, "indices": idx}]}); nodes.append({"mesh": i, "name": f"Object {i+1}"})
doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": sum(len(b) for b in blobs)}]}
txt = json.dumps(doc).encode(); txt += b" " * (-len(txt) % 4); binary = b"".join(blobs)
open("/tmp/so_test.glb", "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(txt) + len(binary)) + struct.pack("<II", len(txt), 0x4E4F534A) + txt + struct.pack("<II", len(binary), 0x004E4942) + binary)
parts = SO.read_parts("/tmp/so_test.glb")
pieces = [{"keyword": kw, "name": kw, "typical": dict((k, h) for k, _, h in SO.KEYWORDS)[kw]} for kw, _ in world]
out = SO.to_set(parts, pieces)
print("level", out["level"], "scale", round(out["scale"] * units, 3), "camera", np.round(out["camera"]["position"], 2), np.round(out["camera"]["forward"], 2))
for o in out["objects"]:
    print(f'{o["name"]:13s} pos {np.round(o["position"], 2)} yaw {o["yaw"]:6.1f} size {np.round(o["size"], 2)}')
SO.write_glb("/tmp/so_one.glb", out["objects"][0]["local"], out["objects"][0]["triangles"], out["objects"][0]["colors"])
print(len(SO.read_parts("/tmp/so_one.glb")[0]["positions"]))
