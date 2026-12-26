"""Builds web/assets/human.json for Previs 3D from MPFB2's CC0 MakeHuman data (base mesh hm08, default rig weights, macro targets).
No Blender: the mesh, the joint cubes, the targets and the weights are plain files."""
import os
import base64, gzip, json, sys
from pathlib import Path
import numpy as np

DATA = Path(sys.argv[2] if len(sys.argv) > 2 else "mpfb2/src/mpfb/data")  # MPFB2 (CC0) checkout: python build_human.py <out.json> <mpfb2 data folder>
OUT = Path(sys.argv[1])

# --- base.obj --------------------------------------------------------------------------------------------------------------------------
verts, uvs, groups, group = [], [], {}, None
for line in open(DATA / "3dobjs/base.obj", encoding="utf-8"):
    if line.startswith("v "):
        verts.append([float(x) for x in line.split()[1:4]])
    elif line.startswith("vt "):
        uvs.append([float(x) for x in line.split()[1:3]])
    elif line.startswith("g "):
        group = line.split()[1]
    elif line.startswith("f "):
        corners = [tuple(int(i) - 1 if i else -1 for i in (c.split("/") + [""])[:2]) for c in line.split()[1:]]
        groups.setdefault(group, []).append(corners)
base = np.array(verts, np.float64)
uvs = np.array(uvs, np.float64)
print("vertices", len(base), "uv", len(uvs), "body faces", len(groups["body"]))

def target(name):
    delta = np.zeros_like(base)
    with gzip.open(DATA / "targets" / name, "rt") as handle:
        for line in handle:
            if line.strip() and not line.startswith("#"):
                parts = line.split()
                delta[int(parts[0])] = [float(x) for x in parts[1:4]]
    return delta

def body_of(gender):
    races = [target(f"macrodetails/{race}-{gender}-young.target.gz") for race in ("african", "asian", "caucasian")]
    shape = base + target(f"macrodetails/universal-{gender}-young-averagemuscle-averageweight.target.gz") + sum(races) / 3.0
    sliders = {}
    for key, low, high in (("weight", "averagemuscle-minweight", "averagemuscle-maxweight"), ("muscle", "minmuscle-averageweight", "maxmuscle-averageweight")):
        mid = target(f"macrodetails/universal-{gender}-young-averagemuscle-averageweight.target.gz")
        sliders[key] = (target(f"macrodetails/universal-{gender}-young-{low}.target.gz") - mid,
                        target(f"macrodetails/universal-{gender}-young-{high}.target.gz") - mid)
    return shape, sliders

# --- joints from the joint cubes ---------------------------------------------------------------------------------------------------
def centre(points, name):
    index = sorted({v for face in groups[name] for v, _ in face})
    return points[index].mean(axis=0)
JOINT_CUBES = {"hips": "joint-pelvis", "spine": "joint-spine-3", "chest": "joint-spine-1", "neck": "joint-neck", "head": "joint-head",
               "l_shoulder": "joint-l-shoulder", "l_elbow": "joint-l-elbow", "l_wrist": "joint-l-hand",
               "r_shoulder": "joint-r-shoulder", "r_elbow": "joint-r-elbow", "r_wrist": "joint-r-hand",
               "l_hip": "joint-l-upper-leg", "l_knee": "joint-l-knee", "l_ankle": "joint-l-ankle",
               "r_hip": "joint-r-upper-leg", "r_knee": "joint-r-knee", "r_ankle": "joint-r-ankle"}
ORDER = list(JOINT_CUBES)

# --- the rig's bones on our joints -------------------------------------------------------------------------------------------------
rig = json.load(open(DATA / "rigs/standard/rig.default.json"))
weights = json.load(open(DATA / "rigs/standard/weights.default.json"))["weights"]
def ours(bone):
    side = "l" if bone.endswith(".L") else "r" if bone.endswith(".R") else ""
    name = bone[:-2] if side else bone
    rules = [(("upperarm",), "shoulder"), (("lowerarm",), "elbow"), (("wrist", "finger", "metacarpal", "thumb"), "wrist"),
             (("upperleg",), "hip"), (("lowerleg",), "knee"), (("foot", "toe"), "ankle")]
    for prefixes, joint in rules:
        if side and name.startswith(prefixes):
            return f"{side}_{joint}"
    if name in ("root", "spine05") or name.startswith("pelvis"):
        return "hips"
    if name in ("spine04", "spine03"):
        return "spine"
    if name in ("spine02", "spine01") or name.startswith(("clavicle", "shoulder01", "breast")):
        return "chest"
    if name.startswith("neck"):
        return "neck"
    if name == "head":
        return "head"
    parent = rig.get(bone, {}).get("parent")
    return ours(parent) if parent else "head"
per_vertex = {}
unmapped = set()
for bone, entries in weights.items():
    joint = ours(bone)
    for vertex, weight in entries:
        slot = per_vertex.setdefault(vertex, {})
        slot[joint] = slot.get(joint, 0.0) + weight

# --- v231: relaxed hands. The fingers are tied to the wrist (the mannequin has no fingers), so they are curled once here, as a hand at
# rest curls them, with MakeHuman's own finger bones: each turned about its own X axis (Blender's bone frame, from head, tail and roll).
CURL = float(os.environ.get("PREVIS_CURL", "1.0"))
FINGER_ANGLES = {1: (8, 14, 12), 2: (16, 26, 18), 3: (20, 30, 20), 4: (24, 34, 22), 5: (28, 38, 24)}  # thumb, index ... little finger

def _blender(v):  # OBJ (y up, facing +z) -> Blender (z up, facing -y)
    return np.array([v[0], -v[2], v[1]])

def _obj(v):
    return np.array([v[0], v[2], -v[1]])

def _axis_angle(axis, angle):
    x, y, z = axis / np.linalg.norm(axis)
    c, s_, t = np.cos(angle), np.sin(angle), 1 - np.cos(angle)
    return np.array([[t*x*x + c, t*x*y - s_*z, t*x*z + s_*y], [t*x*y + s_*z, t*y*y + c, t*y*z - s_*x], [t*x*z - s_*y, t*y*z + s_*x, t*z*z + c]])

def _bone_x(head, tail, roll):
    nor = _blender(tail - head)
    nor = nor / np.linalg.norm(nor)
    x, y, z = nor
    theta = 1 + y
    if theta > 1e-6:
        axis_x = np.array([1 - x * x / theta, -x, -x * z / theta])
    else:
        axis_x = np.array([-1.0, 0, 0])
    axis_x = _axis_angle(nor, roll) @ axis_x
    return _obj(axis_x)

def relax_hands(shape):
    out = shape.copy()
    for side in ("L", "R"):
        moved = np.zeros_like(shape)
        weight_sum = np.zeros(len(shape))
        transforms = {}  # bone -> (R, t): v -> R v + t
        for finger in range(1, 6):
            parent = (np.eye(3), np.zeros(3))
            for part in range(1, 4):
                bone = f"finger{finger}-{part}.{side}"
                spec = rig[bone]
                head, tail = centre(shape, spec["head"]["cube_name"]), centre(shape, spec["tail"]["cube_name"])
                angle = np.radians(FINGER_ANGLES[finger][part - 1] * CURL)
                rotation = _axis_angle(_bone_x(head, tail, spec.get("roll", 0.0)), angle)
                local = (rotation, head - rotation @ head)
                parent = (parent[0] @ local[0], parent[0] @ local[1] + parent[1])
                transforms[bone] = parent
        for bone, (rotation, offset) in transforms.items():
            for vertex, weight in weights.get(bone, []):
                moved[vertex] += weight * (rotation @ shape[vertex] + offset)
                weight_sum[vertex] += weight
        touched = weight_sum > 0
        out[touched] = moved[touched] + (1 - weight_sum[touched])[:, None] * shape[touched]
    return out

# --- the body: its corners (a vertex for each position and texture point), triangles ---------------------------------------------------
corners, triangles = {}, []
for face in groups["body"]:
    ids = []
    for v, t in face:
        key = (v, t)
        if key not in corners:
            corners[key] = len(corners)
        ids.append(corners[key])
    for i in range(1, len(ids) - 1):
        triangles.append([ids[0], ids[i], ids[i + 1]])
# v233: the eyeballs (MakeHuman's eye helpers, in the sockets, shaped by the same targets), tied to the head, after the body's triangles
eyes_start = len(triangles) * 3
eye_vertices = {}
for side in ("l", "r"):
    for face in groups[f"helper-{side}-eye"]:
        ids = []
        for v, t in face:
            key = (v, -2 - (0 if side == "l" else 1))  # its own corner, apart from the skin's
            if key not in corners:
                corners[key] = len(corners)
            ids.append(corners[key])
            eye_vertices.setdefault(side, set()).add(v)
        for i in range(1, len(ids) - 1):
            triangles.append([ids[0], ids[i], ids[i + 1]])
keys = list(corners)
source = np.array([v for v, _ in keys])
# its tone: 1 white, 2 iris, 3 pupil (0: skin), by the angle from the eye's centre to the front
tones = np.zeros(len(keys), np.uint8)
for side, members in eye_vertices.items():
    centre_eye = base[sorted(members)].mean(axis=0)
    for i, (v, t) in enumerate(keys):
        if t == -2 - (0 if side == "l" else 1):
            d = base[v] - centre_eye
            angle = np.degrees(np.arccos(np.clip(d[2] / (np.linalg.norm(d) + 1e-9), -1, 1)))
            tones[i] = 3 if angle < 13 else 2 if angle < 32 else 1
uv = np.array([uvs[t] if t >= 0 else [0, 0] for _, t in keys], np.float32)
head_only = {i for i, (_, t) in enumerate(keys) if t <= -2}
bones = np.zeros((len(keys), 4), np.uint8)
amount = np.zeros((len(keys), 4), np.float32)
for i, v in enumerate(source):
    slot = [("head", 1.0)] if i in head_only else sorted((per_vertex.get(int(v)) or {"hips": 1.0}).items(), key=lambda item: -item[1])[:4]
    total = sum(w for _, w in slot) or 1.0
    for k, (joint, w) in enumerate(slot):
        bones[i, k] = ORDER.index(joint)
        amount[i, k] = w / total
b64 = lambda array: base64.b64encode(np.ascontiguousarray(array).tobytes()).decode("ascii")
SCALE = 0.1  # MakeHuman's decimetres in metres
out = {"license": "Base mesh, rig weights and targets: MakeHuman / MPFB2, CC0 1.0", "joints": ORDER, "count": len(keys),
       "triangles": b64(np.array(triangles, np.uint16)), "uv": b64(uv), "eyes_start": eyes_start, "tones": b64(tones), "bones": b64(bones), "weights": b64(amount), "bodies": {}}
for gender in ("female", "male"):
    shape, sliders = body_of(gender)
    shape = relax_hands(shape)
    floor = shape[source][:, 1].min()
    positions = (shape[source] - [0, floor, 0]) * SCALE
    joints = {name: ((centre(shape, cube) - [0, floor, 0]) * SCALE).round(4).tolist() for name, cube in JOINT_CUBES.items()}
    out["bodies"][gender] = {"positions": b64(positions.astype(np.float32)), "joints": joints,
                             "height": round(float(positions[:, 1].max()), 3),
                             "sliders": {key: [b64((low[source] * SCALE).astype(np.float16)), b64((high[source] * SCALE).astype(np.float16))]
                                         for key, (low, high) in sliders.items()}}
    print(gender, "height", out["bodies"][gender]["height"], "l_shoulder", joints["l_shoulder"], "head", joints["head"])
    # v228: the other ages (MakeHuman's baby 1 year, child 11, old 90; young is 25), as float16 differences from the young body
    for age in ("baby", "child", "old"):
        races = [target(f"macrodetails/{race}-{gender}-{age}.target.gz") for race in ("african", "asian", "caucasian")]
        aged = base + target(f"macrodetails/universal-{gender}-{age}-averagemuscle-averageweight.target.gz") + sum(races) / 3.0
        aged = relax_hands(aged)
        low = aged[source][:, 1].min()
        aged_positions = (aged[source] - [0, low, 0]) * SCALE
        aged_joints = {name: ((centre(aged, cube) - [0, low, 0]) * SCALE).round(4).tolist() for name, cube in JOINT_CUBES.items()}
        out["bodies"][gender].setdefault("ages", {})[age] = {"delta": b64((aged_positions - positions).astype(np.float16)), "joints": aged_joints,
                                                            "height": round(float(aged_positions[:, 1].max()), 3)}
        print(" ", gender, age, "height", out["bodies"][gender]["ages"][age]["height"])
OUT.write_text(json.dumps(out), encoding="utf-8")
print("written", OUT, round(OUT.stat().st_size / 1e6, 2), "MB", "corners", len(keys), "triangles", len(triangles))
