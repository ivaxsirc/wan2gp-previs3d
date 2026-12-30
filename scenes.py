"""Previs 3D scenes: one folder per scene holding its document (scene.json), its generated or imported models, its scans and its frames.

A scene is a clay set in metres (Y up, the floor at y=0). Objects stand on their position (the bottom centre of their box), rotations are in
degrees, and a figure with no rotation faces +Z. The document is written by the editor and by Deepy, so everything that comes in goes
through normalize_scene: unknown fields are dropped, numbers are clamped and missing ids are made, so a sloppy layout still loads.
"""
from __future__ import annotations

import json
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Any

PRIMITIVES = ("box", "cylinder", "sphere", "cone", "plane", "stairs", "wall", "gable", "slope")  # v124: gable, the triangle of wall under a sloped roof
KINDS = (*PRIMITIVES, "figure", "asset", "scan")
# The clay furniture shapes of web/js/furniture.js.
SHAPES = ("chair", "armchair", "sofa", "stool", "bench", "table", "desk", "bed", "nightstand", "wardrobe", "cabinet", "shelf", "counter",
          "fridge", "toilet", "sink", "bathtub", "shower", "tv", "car", "lamp", "plant", "lounger", "rug", "pouf", "picture", "door", "window",
          "hob", "kitchen_sink", "glass_wall", "monitor", "beam", "pendant")  # v201; v206
POSES = ("stand", "walk", "run", "guard", "punch", "kick", "sit", "crouch", "kneel", "jump", "lying", "swim", "point", "wave", "arms_crossed", "hands_up", "fall")
JOINTS = ("root", "hips", "spine", "chest", "neck", "head", "l_shoulder", "l_elbow", "l_wrist", "r_shoulder", "r_elbow", "r_wrist",
          "l_hip", "l_knee", "l_ankle", "r_hip", "r_knee", "r_ankle")
ASPECTS = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")
FIGURE_HEIGHT = 1.75
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


OUTFIT_TOPS = ("none", "tshirt", "longsleeve", "tank", "jacket", "bikini", "swimsuit")
OUTFIT_BOTTOMS = ("none", "trousers", "shorts", "skirt", "longskirt", "briefs")
OUTFIT_HAIR = ("none", "short", "long", "bun", "ponytail")

def _number(value: Any, default: float, low: float | None = None, high: float | None = None) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:  # NaN
        return default
    if low is not None:
        number = max(low, number)
    if high is not None:
        number = min(high, number)
    return round(number, 4)


def _vector(value: Any, default: tuple[float, float, float], limit: float = 10000.0) -> list[float]:
    if isinstance(value, dict):
        value = [value.get("x"), value.get("y"), value.get("z")]
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return list(default)
    return [_number(item, fallback, -limit, limit) for item, fallback in zip(value, default)]


def _slug(text: str, fallback: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(text or "").casefold()).strip("_")[:40]
    return slug or fallback


def _text(value: Any, limit: int = 2000) -> str:
    return str(value or "").strip()[:limit]


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def default_size(kind: str) -> dict[str, float]:
    return {"box": {"w": 1.0, "h": 1.0, "d": 1.0}, "cylinder": {"w": 0.6, "h": 1.0, "d": 0.6}, "sphere": {"w": 1.0, "h": 1.0, "d": 1.0},
            "cone": {"w": 1.0, "h": 1.2, "d": 1.0}, "plane": {"w": 4.0, "h": 0.02, "d": 4.0}, "stairs": {"w": 1.2, "h": 1.5, "d": 2.5}, "gable": {"w": 4.0, "h": 1.5, "d": 0.12}, "slope": {"w": 4.0, "h": 1.5, "d": 0.12},
            "wall": {"w": 4.0, "h": 2.7, "d": 0.15}, "asset": {"w": 1.0, "h": 1.0, "d": 1.0}}.get(kind, {"w": 1.0, "h": 1.0, "d": 1.0})


def normalize_object(raw: Any, taken: set[str]) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    kind = str(raw.get("type") or raw.get("kind") or "").strip().casefold()
    kind = {"person": "figure", "actor": "figure", "character": "figure", "mannequin": "figure", "cube": "box", "model": "asset", "pointcloud": "scan"}.get(kind, kind)
    if kind not in KINDS:
        return None
    raw_id = str(raw.get("id") or "").strip()
    name = _text(raw.get("name"), 80) or (raw_id.replace("_", " ").replace("-", " ").strip().capitalize() if raw_id else kind.capitalize())
    object_id = str(raw.get("id") or "").strip().casefold()
    if not ID_RE.match(object_id) or object_id in taken:
        object_id = _slug(name, kind)
        base, count = object_id, 2
        while object_id in taken:
            object_id, count = f"{base}_{count}", count + 1
    taken.add(object_id)
    item: dict[str, Any] = {"id": object_id, "type": kind, "name": name,
                            "position": _vector(raw.get("position"), (0.0, 0.0, 0.0)),
                            "rotation": _vector(raw.get("rotation"), (0.0, 0.0, 0.0), 360.0),
                            "scale": [_number(value, 1.0, 0.001, 1000.0) for value in _vector(raw.get("scale"), (1.0, 1.0, 1.0))]}
    if isinstance(raw.get("yaw"), (int, float)):  # a common shorthand for a rotation around the vertical axis
        item["rotation"][1] = _number(raw["yaw"], 0.0, -360.0, 360.0)
    home = raw.get("home")
    if isinstance(home, dict) and isinstance(home.get("position"), (list, tuple)):
        # v98: where it stood before it was first moved or turned by hand: «Back where it was» puts it there again
        item["home"] = {"position": _vector(home.get("position"), (0.0, 0.0, 0.0)), "rotation": _vector(home.get("rotation"), (0.0, 0.0, 0.0), 360.0)}
    if kind == "figure":
        body = str(raw.get("body") or "").strip().casefold()
        body = {"male": "man", "boy": "child", "girl": "child", "kid": "child", "female": "woman", "lady": "woman"}.get(body, body)
        item["body"] = body if body in ("man", "woman", "child") else "man"  # the mannequin's proportions
        item["height"] = _number(raw.get("height"), {"man": FIGURE_HEIGHT, "woman": 1.66, "child": 1.25}[item["body"]], 0.5, 2.5)
        pose = str(raw.get("pose") or "stand").strip().casefold().replace(" ", "_").replace("-", "_")
        item["pose"] = pose if pose in POSES else "stand"
        joints = raw.get("joints") if isinstance(raw.get("joints"), dict) else {}
        item["joints"] = {joint: _vector(value, (0.0, 0.0, 0.0), 360.0) for joint, value in joints.items() if joint in JOINTS}
        item["lift"] = _number(raw.get("lift"), 0.0, -5.0, 20.0)
        item["cast"] = _text(raw.get("cast"), 120)  # a Showrunner cast member id
        item["description"] = _text(raw.get("description"), 400)
        # v299 (the user: «the face the right one, and the clothes the ones you want or the reference image's»): clothes in words and
        # a photo of the clothes, worn instead of the clothes of the person's photo
        item["clothes"] = _text(raw.get("clothes"), 300)
        item["clothes_photo"] = _text(raw.get("clothes_photo"), 300)
        # v301 (the user, after PortraitOrbit's expressions): the face's expression and where the eyes look, for the realistic picture
        item["expression"] = _text(raw.get("expression"), 160)
        item["eyes"] = "camera" if raw.get("eyes") == "camera" else ""
        item["pose_photo"] = _text(raw.get("pose_photo"), 300)  # v224: the photo its pose was taken from
        if raw.get("photo_before"):  # v320: the photo before one of its faces was chosen
            item["photo_before"] = _text(raw.get("photo_before"), 300)
        if raw.get("face_photo"):  # v327: her face alone, large: who she is, for the characters, the drawings and the photo that acts
            item["face_photo"] = _text(raw.get("face_photo"), 300)
        item["photo"] = _text(raw.get("photo"), 300)  # v214: a real photo of the person (a file in the scene), for the realistic picture
        item["model"] = _text(raw.get("model"), 300)  # v216: the character's mesh, made from its photos (character.js puts it on the skeleton)
        item["animation"] = _text(raw.get("animation"), 300)  # v227: its motion from a video (ActionMesh V2): an animated GLB
        item["animation_length"] = _number(raw.get("animation_length"), 0.0, 0.0, 3600.0)
        # v314: it moves like the person of a video, with its own body: the motion's file (motionclip.py), and how it is used
        moves = _text(raw.get("moves"), 300)
        item["moves"] = moves if moves.startswith("motions/") and moves.endswith(".json") and ".." not in moves else ""
        if item["moves"]:
            length = item["moves_length"] = _number(raw.get("moves_length"), 0.0, 0.0, 600.0)
            item["moves_name"] = _text(raw.get("moves_name"), 80)
            seen = _text(raw.get("moves_video"), 300)  # v321: the video it came from, to look at
            if seen.startswith("motions/") and ".." not in seen:
                item["moves_video"] = seen
            item["moves_from"] = _number(raw.get("moves_from"), 0.0, 0.0, length)
            item["moves_to"] = _number(raw.get("moves_to"), length, 0.0, length)
            item["moves_at"] = _number(raw.get("moves_at"), 0.0, 0.0, length)  # the moment the figure shows in the set
            item["moves_speed"] = _number(raw.get("moves_speed"), 1.0, 0.1, 4.0)
            item["moves_loop"] = bool(raw.get("moves_loop"))
            item["moves_travel"] = raw.get("moves_travel") is not False
        # v315: its face moves like the one of a video (web/js/face.js reads it), and the face shown in the set (GNM's expressions)
        face = _text(raw.get("face_moves"), 300)
        item["face_moves"] = face if face.startswith("motions/") and face.endswith(".json") and ".." not in face else ""
        if item["face_moves"]:
            length = item["face_moves_length"] = _number(raw.get("face_moves_length"), 0.0, 0.0, 600.0)
            item["face_moves_name"] = _text(raw.get("face_moves_name"), 80)
            item["face_moves_from"] = _number(raw.get("face_moves_from"), 0.0, 0.0, length)
            item["face_moves_at"] = _number(raw.get("face_moves_at"), 0.0, 0.0, length)
            item["face_moves_strength"] = _number(raw.get("face_moves_strength"), 1.0, 0.0, 2.0)
            item["face_moves_head"] = raw.get("face_moves_head") is not False
            acting = _text(raw.get("face_acting"), 300)  # v320: the photo doing it, as a video
            if acting.startswith("motions/") and acting.endswith(".mp4") and ".." not in acting:
                item["face_acting"] = acting
            item["face_moves_body"] = bool(raw.get("face_moves_body"))  # read from the same video as the body: they go together
        made = raw.get("invented")  # v326: an invented person's pictures: portrait, body, and the turn videos of each
        if isinstance(made, dict):
            kept = {key: _text(made.get(key), 300) for key in ("portrait", "body", "face_turn", "body_turn") if str(made.get(key) or "").startswith("plates/") and ".." not in str(made.get(key))}
            if kept:
                item["invented"] = kept
        sheets = raw.get("sheets")  # v322: the person as a drawn character, one sheet for each style
        if isinstance(sheets, dict):
            kept = {str(style)[:24]: _text(path, 300) for style, path in list(sheets.items())[:12] if str(path).startswith("plates/") and ".." not in str(path)}
            if kept:
                item["sheets"] = kept
        shape = raw.get("face_shape")
        if isinstance(shape, dict):
            item["face_shape"] = {str(key)[:40]: round(_number(value, 0.0, 0.0, 2.0), 3) for key, value in list(shape.items())[:80] if _number(value, 0.0, 0.0, 2.0) >= 0.01}
        item["moment"] = _number(raw.get("moment"), 0.0, 0.0, 3600.0)  # the second of that motion the figure shows
        age = raw.get("age")  # v228: its age in years (the realistic body's proportions follow it), and whether a child is a girl
        if isinstance(age, (int, float)) and not isinstance(age, bool):
            item["age"] = int(_number(age, 25, 1, 90))
        item["girl"] = bool(raw.get("girl"))
        item["plain"] = bool(raw.get("plain"))
        item["gnm"] = bool(raw.get("gnm"))  # v304: GNM's body (a face with expressions, eyes, teeth) instead of MakeHuman's
        painted = raw.get("skin") if isinstance(raw.get("skin"), dict) else {}  # v242: the body painted from a photo
        if painted.get("photo") and isinstance(painted.get("points"), dict):
            def three(value):
                return [float(v) for v in value[:3]] if isinstance(value, (list, tuple)) and len(value) >= 3 and all(isinstance(v, (int, float)) for v in value[:3]) else None
            points = {name: three(value) for name, value in painted["points"].items() if name in JOINTS and three(value)}
            size = painted.get("size") if isinstance(painted.get("size"), (list, tuple)) else [1, 1]
            pose = painted.get("pose") if isinstance(painted.get("pose"), dict) else {}
            fill = str(painted.get("fill") or "")
            item["skin"] = {"photo": _text(painted.get("photo"), 300), "back": _text(painted.get("back"), 300), "points": points,
                            "focal": _number(painted.get("focal"), 1000.0, 1.0, 100000.0), "size": [int(_number(size[0], 1, 1, 20000)), int(_number(size[1] if len(size) > 1 else 1, 1, 1, 20000))],
                            "pose": {joint: _vector(value, (0.0, 0.0, 0.0), 360.0) for joint, value in pose.items() if joint in JOINTS},
                            "fill": fill if re.fullmatch(r"#[0-9a-fA-F]{6}", fill) else "#6b6560"}  # v232: a shop mannequin: the same body, white and without a face
        item["human"] = bool(raw.get("human"))  # v222: a real human body (MakeHuman, CC0) instead of the mannequin
        physique = raw.get("physique") if isinstance(raw.get("physique"), dict) else {}  # v222: its build, -1 to 1
        item["physique"] = {key: round(_number(physique.get(key), 0.0, -1.0, 1.0), 2) for key in ("weight", "muscle") if key in physique}
        outfit = raw.get("outfit") if isinstance(raw.get("outfit"), dict) else {}  # v223: clothes, shoes and hair on the realistic body
        kinds = {"top": OUTFIT_TOPS, "bottom": OUTFIT_BOTTOMS, "hair": OUTFIT_HAIR}
        item["outfit"] = {key: str(outfit[key]) for key in kinds if str(outfit.get(key, "")) in kinds[key]}
        if outfit.get("shoes"):
            item["outfit"]["shoes"] = True
        for key in ("top", "bottom", "shoes", "hair"):
            colour = str(outfit.get(f"{key}_color", ""))
            if re.fullmatch(r"#[0-9a-fA-F]{6}", colour):
                item["outfit"][f"{key}_color"] = colour.lower()
        item["model_turn"] = 180.0 if _number(raw.get("model_turn"), 0.0, -360.0, 360.0) % 360 == 180 else 0.0
        item["model_photo"] = _text(raw.get("model_photo"), 300)
        bound = raw.get("model_pose") if isinstance(raw.get("model_pose"), dict) else {}  # v237: the pose its 3D character is in (its photo's)
        item["model_pose"] = {joint: _vector(value, (0.0, 0.0, 0.0), 360.0) for joint, value in bound.items() if joint in JOINTS}
        item["model_rig"] = "guess" if raw.get("model_rig") == "guess" else "human"  # v243: moved by the realistic body's skeleton
    else:
        size = raw.get("size") if isinstance(raw.get("size"), dict) else {}
        defaults = default_size(kind)
        item["size"] = {axis: _number(size.get(axis), defaults[axis], 0.01, 2000.0) for axis in ("w", "h", "d")}
        if raw.get("description"):  # v72: how a thing really is, in words (the review and the inspector keep it)
            item["description"] = _text(raw.get("description"), 400)
        if str(raw.get("plan_feature") or "") in ("tree", "shrub", "hedge", "pool", "fence"):  # v159: a garden's pool or tree stays one
            item["plan_feature"] = str(raw["plan_feature"])
    if kind == "asset":
        item["prompt"] = _text(raw.get("prompt"), 600) or name
        item["src"] = _text(raw.get("src"), 300)
        item["image"] = _text(raw.get("image"), 300)  # the picture its model was made from
        if raw.get("scan_mesh") or str(raw.get("src") or "").startswith("scans/"):  # v152: a Grog3D scan (a mesh of a room)
            item["scan_mesh"] = True
            if isinstance(raw.get("scan_ceiling"), (int, float)):
                item["scan_ceiling"] = _number(raw.get("scan_ceiling"), 2.6, 1.0, 10.0)
            # v281: what is needed to split it into the things in it: its cameras as the mesh stands, its photos and video
            for key in ("cameras_file", "mesh_cameras", "video", "scan_whole"):
                if raw.get(key):
                    item[key] = _text(raw.get(key), 300)
            sources = raw.get("sources") if isinstance(raw.get("sources"), list) else []
            if sources:
                item["sources"] = [{"name": _text(entry.get("name"), 40), "path": _text(entry.get("path"), 300)} for entry in sources[:64]
                                   if isinstance(entry, dict)]
            if isinstance(raw.get("scan_bounds"), list) and len(raw["scan_bounds"]) == 2:
                item["scan_bounds"] = [[_number(value, 0.0, -1e5, 1e5) for value in corner[:3]] for corner in raw["scan_bounds"]
                                       if isinstance(corner, list)]
    if kind == "scan":
        item["src"] = _text(raw.get("src"), 300)
        item["metric"] = bool(raw.get("metric"))
        item["point_size"] = _number(raw.get("point_size"), 0.02, 0.001, 1.0)
        item["cameras_file"] = _text(raw.get("cameras_file"), 300)
        clip = raw.get("clip_top")  # metres: points above it are hidden while editing (the ceiling), never in captured frames
        item["clip_top"] = _number(clip, 2.2, -50.0, 500.0) if isinstance(clip, (int, float)) else None
        # The photos and the video the scan was made from: "photo N" and "frame N" in its cameras file name them.
        sources = raw.get("sources") if isinstance(raw.get("sources"), list) else []
        item["sources"] = [{"name": _text(entry.get("name"), 40), "path": _text(entry.get("path"), 300)} for entry in sources[:400]
                           if isinstance(entry, dict) and entry.get("path")]
        item["video"] = _text(raw.get("video"), 300)
        # Gaussian splats of the same place (WorldMirror 2.0): shown and captured instead of the points, which stay for the depth map,
        # the cuts and picking. Off, the points are shown as before.
        item["splats"] = _text(raw.get("splats"), 300)
        item["show_splats"] = bool(raw.get("show_splats", True))
        # 0 to 1: how faint a splat may be and still be drawn. A reconstruction can put the same wall twice, a little apart (each photo
        # placed it at its own depth); the extra layer is mostly faint splats, and raising this drops them.
        item["splat_cleanup"] = _number(raw.get("splat_cleanup"), 0.0, 0.0, 1.0)
    if kind in ("box", "cylinder", "sphere", "cone", "stairs", "wall", "plane", "asset", "gable", "slope"):
        item["hidden_in_frames"] = bool(raw.get("hidden_in_frames"))
        # Its colour from the room's photos ("#rrggbb", shown when the set shows the photos' colours) and, for a flat thing (a painting, a
        # screen, a door), its picture cut from a photo, under textures/.
        colour = str(raw.get("color") or "").strip().casefold()
        item["color"] = colour if re.fullmatch(r"#[0-9a-f]{6}", colour) else ""
        texture = _text(raw.get("texture"), 300)
        item["texture"] = texture if texture.startswith("textures/") and ".." not in texture else ""
        # The object drawn alone (or the user's picture of it), from the review: painted on its clay from the front with the photos' colours
        look_image = _text(raw.get("look_image"), 300)
        item["look_image"] = look_image if look_image.startswith("looks/") and ".." not in look_image else ""
        # v73: the material's texture from a photo, repeated all over the clay (the leather of a pouf, the wood of a wall), and the size
        # in metres one repeat covers
        surface = _text(raw.get("surface_texture"), 300)
        item["surface_texture"] = surface if surface.startswith("looks/") and ".." not in surface else ""
        item["surface_tile"] = _number(raw.get("surface_tile"), 0.6, 0.05, 10.0)
    if kind in ("box", "asset"):
        # The clay furniture a box is drawn as ("chair", "bed", "car"...); empty: guessed from the name; "box": a plain block.
        shape = str(raw.get("shape") or "").strip().casefold()
        item["shape"] = shape if shape in SHAPES or shape == "box" else ""
        # How the shape looks beyond its size (web/js/furniture.js STYLES: a bed's headboard, a wardrobe's doors): short keys and values,
        # cleaned against the shape when it is drawn.
        style = raw.get("style") if isinstance(raw.get("style"), dict) else {}
        item["style"] = {_text(key, 20): _text(value, 20) for key, value in list(style.items())[:8] if _text(key, 20) and value not in (None, "")}
        # The photos of the room it came from (a room from photos): what "Clay from the photo" looks at.
        photos = raw.get("photos") if isinstance(raw.get("photos"), list) else []
        item["photos"] = [_text(path, 300) for path in photos[:5] if _text(path, 300)]
        # A model made from a photo fills its box exactly ("stretch"); a described one keeps its proportions. model_turn: quarter turns
        # for a model that came out facing the wrong way.
        item["fit"] = "stretch" if raw.get("fit") == "stretch" else ""
        turn = _number(raw.get("model_turn"), 0.0, -360.0, 360.0)
        item["model_turn"] = int(round(turn / 90.0)) * 90 % 360
        # A room made from a description: the row of its table this object came from (a piece, or a door or window), so the room can
        # be made again at another size with each thing where the user left it. -1: none.
        for key in ("spec_item", "spec_opening"):
            value = raw.get(key)
            item[key] = int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 500 else -1
    item["locked"] = bool(raw.get("locked"))
    if raw.get("house_part"):  # v162: a wall, a floor, a slab of the house: never taken for a piece of furniture
        item["house_part"] = True
    if raw.get("facade"):  # v164: the skin of the façade, put on again as a whole
        item["facade"] = True
    if raw.get("gap_fill"):  # v166: a wall closing a narrow strip between two rooms
        item["gap_fill"] = True
    furniture = raw.get("drawn_furniture")  # v195: a piece of furniture marked on a storey's plan: marked again, it is replaced
    if isinstance(furniture, (int, float)) and not isinstance(furniture, bool):
        item["drawn_furniture"] = int(furniture)
    if raw.get("drawn_outdoor"):  # v192: the deck or the pool of a storey of drawn walls
        item["drawn_outdoor"] = True
    if raw.get("drawn_slab"):  # v188: a slab made between storeys of drawn walls: made again with them
        item["drawn_slab"] = True
    drawn = raw.get("drawn_walls")  # v181: built from walls drawn by hand on the plan, on that storey: built again, they are replaced
    if isinstance(drawn, (int, float)) and not isinstance(drawn, bool):
        item["drawn_walls"] = int(drawn)
    # a house: which floor the object belongs to (0 the ground floor, 1 the first...) and which room, to find, hide and move it with them
    level = raw.get("level", raw.get("floor"))
    item["level"] = int(_number(level, 0, -5, 20)) if isinstance(level, (int, float)) else 0
    item["room"] = _text(raw.get("room"), 60)
    return item


def _plane(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    normal = _vector(raw.get("normal"), (0.0, 0.0, 0.0), 1.0)
    length = sum(value * value for value in normal) ** 0.5
    if length < 1e-6:
        return None
    plane = {"normal": [round(value / length, 6) for value in normal], "constant": _number(raw.get("constant"), 0.0, -10000.0, 10000.0)}
    if raw.get("center") is not None:  # where the wall was found, to draw its sheet there
        plane["center"] = _vector(raw.get("center"), (0.0, 0.0, 0.0))
        plane["width"] = _number(raw.get("width"), 4.0, 0.5, 50.0)
    return plane


def normalize_camera(raw: Any, taken: set[str], index: int) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    name = _text(raw.get("name"), 80) or f"Camera {index + 1}"
    camera_id = str(raw.get("id") or "").strip().casefold()
    if not ID_RE.match(camera_id) or camera_id in taken:
        camera_id = new_id("cam")
    taken.add(camera_id)
    position = _vector(raw.get("position"), (0.0, 1.6, 6.0))
    target = _vector(raw.get("target"), (0.0, 1.2, 0.0))
    if position == target:
        position[2] += 1.0
    return {"id": camera_id, "name": name, "position": position, "target": target, "roll": _number(raw.get("roll"), 0.0, -180.0, 180.0),
            "lens": _number(raw.get("lens"), 35.0, 8.0, 300.0), "shot": _text(raw.get("shot"), 120), "notes": _text(raw.get("notes"), 400),
            # metres: nothing nearer to the camera is drawn, like the removable wall of a film set
            "cut": _number(raw.get("cut"), 0.0, 0.0, 100.0),
            # cuts fixed in the set (the walls themselves): everything on the camera's side of any of these planes is not drawn, wherever the
            # camera goes. A camera in a corner has two walls in front of it, an odd-shaped room more: up to eight planes.
            "cut_planes": [plane for plane in (_plane(entry) for entry in (raw.get("cut_planes") if isinstance(raw.get("cut_planes"), list)
                                                                         else [raw.get("cut_plane")] if raw.get("cut_plane") else [])[:8]) if plane],
            # objects this camera leaves out of its view and of its frames (a wardrobe or a wall in the way), shown everywhere else
            # a reference picture shown over this camera's view, to trace the set on (camera matching); never in captured frames
            "plate": _text(raw.get("plate"), 300), "plate_opacity": _number(raw.get("plate_opacity"), 0.5, 0.0, 1.0),
            # its size (1: as large as fits the frame) and its shift, as shares of the frame
            "plate_scale": _number(raw.get("plate_scale"), 1.0, 0.2, 5.0), "plate_x": _number(raw.get("plate_x"), 0.0, -1.0, 1.0),
            # v287: the picture as the frames' own background (a photo's camera matched exactly): the 3D figures and things over it, the
            # scan only hiding what stands behind it; looked at closer (zoom) about a point of the picture (shares, from the top left)
            "plate_background": bool(raw.get("plate_background")), "plate_zoom": _number(raw.get("plate_zoom"), 1.0, 1.0, 8.0),
            "plate_cx": _number(raw.get("plate_cx"), 0.5, 0.0, 1.0), "plate_cy": _number(raw.get("plate_cy"), 0.5, 0.0, 1.0),
            "plate_y": _number(raw.get("plate_y"), 0.0, -1.0, 1.0),
            # the picture thrown from this camera onto the clay (camera projection): the set takes its real colours, in frames too
            "project": bool(raw.get("project")),
            "hide_objects": list(dict.fromkeys(str(value).strip().casefold() for value in (raw.get("hide_objects") if isinstance(raw.get("hide_objects"), list) else [])
                                               if ID_RE.match(str(value).strip().casefold())))[:50]}


def _levels(raw: Any, objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The floors of a house: [{"id", "name", "elevation"}], sorted by id. Every floor an object is on exists (a floor nobody named gets
    3 m per floor), and there is always the ground floor."""
    levels: dict[int, dict[str, Any]] = {}
    for entry in raw if isinstance(raw, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("id"), (int, float)):
            level_id = int(_number(entry["id"], 0, -5, 20))
            levels[level_id] = {"id": level_id, "name": _text(entry.get("name"), 40), "elevation": _number(entry.get("elevation"), 3.0 * level_id, -50.0, 200.0)}
    for level_id in {0, *(item.get("level", 0) for item in objects)}:
        levels.setdefault(level_id, {"id": level_id, "name": "", "elevation": 3.0 * level_id})
    return [levels[key] for key in sorted(levels)]


def normalize_scene(raw: Any, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """A clean scene document from anything shaped roughly like one. Fields the writer left out keep their previous values."""
    previous = previous or {}
    raw = raw if isinstance(raw, dict) else {}
    taken: set[str] = set()
    objects = [item for item in (normalize_object(entry, taken) for entry in (raw.get("objects", previous.get("objects")) or [])) if item]
    camera_ids: set[str] = set()
    cameras = [item for item in (normalize_camera(entry, camera_ids, index) for index, entry in enumerate(raw.get("cameras", previous.get("cameras")) or [])) if item]
    lighting = raw.get("lighting") if isinstance(raw.get("lighting"), dict) else previous.get("lighting") or {}
    aspect = str(raw.get("aspect") or previous.get("aspect") or "16:9")
    active = str(raw.get("active_camera") or previous.get("active_camera") or "")
    link = raw.get("link") if isinstance(raw.get("link"), dict) else previous.get("link") or {}
    levels = _levels(raw.get("levels", previous.get("levels")), objects)
    sheets = []  # v112: each storey's plan, on its floor at its scale (a house from its plans), to show while working
    for entry in raw.get("plan_sheets", previous.get("plan_sheets")) or []:
        if isinstance(entry, dict) and str(entry.get("plan") or "").startswith("plates/") and ".." not in str(entry.get("plan")):
            sheets.append({"level": int(_number(entry.get("level"), 0, -5, 20)), "plan": _text(entry.get("plan"), 300),
                           "x": _number(entry.get("x"), 0.0, -1000.0, 1000.0), "z": _number(entry.get("z"), 0.0, -1000.0, 1000.0),
                           "width": _number(entry.get("width"), 10.0, 0.5, 500.0), "depth": _number(entry.get("depth"), 10.0, 0.5, 500.0),
                           "elevation": _number(entry.get("elevation"), 0.0, -50.0, 200.0)})
    # v254: the set's own cast (as Showrunner's): each person with a name, a photo and how they are, for Deepy to put in the set
    cast = []
    for entry in (raw.get("cast", previous.get("cast")) or [])[:20]:
        if isinstance(entry, dict) and _text(entry.get("name"), 60):
            member_id = str(entry.get("id") or "").strip().casefold()
            cast.append({"id": member_id if ID_RE.match(member_id) else new_id("person"), "name": _text(entry.get("name"), 60),
                         "photo": _text(entry.get("photo"), 300), "description": _text(entry.get("description"), 400),
                         "body": entry.get("body") if entry.get("body") in ("man", "woman", "child") else ""})
    return {
        "version": 1,
        "title": _text(raw.get("title") or previous.get("title"), 120) or "Untitled set",
        "cast": cast,
        "prompt": _text(raw.get("prompt", previous.get("prompt")), 4000),
        "aspect": aspect if aspect in ASPECTS else "16:9",
        "objects": objects,
        "levels": levels,
        "plan_sheets": sheets[:12],
        "cameras": cameras,
        "active_camera": active if any(camera["id"] == active for camera in cameras) else (cameras[0]["id"] if cameras else ""),
        "lighting": {"sun_azimuth": _number(lighting.get("sun_azimuth"), 35.0, -360.0, 360.0), "sun_elevation": _number(lighting.get("sun_elevation"), 50.0, 1.0, 90.0),
                     "ground": bool(lighting.get("ground", True)),
                     # the clay in the colours of the room's photos (each thing's "color" and "texture"), or all grey
                     "photo_colors": bool(lighting.get("photo_colors", True))},
        "link": {"production": _text(link.get("production"), 120), "shot": _text(link.get("shot"), 120),
                 "card": _text(link.get("card"), 120)},
        "revision": int(previous.get("revision") or 0),
        "updated": previous.get("updated") or time.time(),
    }


def _legend(value: Any) -> list[dict[str, Any]]:
    """The object-id map's legend from the browser: [{"id", "color": [r, g, b]}], anything else left out."""
    legend = []
    for entry in value if isinstance(value, list) else []:
        try:
            colour = [int(channel) for channel in entry["color"]][:3]
        except (TypeError, KeyError, ValueError):
            continue
        if isinstance(entry.get("id"), str) and len(colour) == 3 and all(0 <= channel <= 255 for channel in colour):
            legend.append({"id": entry["id"][:80], "color": colour})
    return legend[:255]


def _flatten(path: Path) -> Path:
    """An RGBA PNG from the browser, saved again as RGB in place (black where it was transparent)."""
    try:
        from PIL import Image
    except ImportError:  # the server converts at generation time anyway
        return path
    with Image.open(path) as picture:
        if picture.mode == "RGB":
            return path
        converted = picture.convert("RGBA")
        background = Image.new("RGB", converted.size, (0, 0, 0))
        background.paste(converted, mask=converted.getchannel("A"))
    background.save(path, format="PNG")
    return path


class SceneStore:
    """Scenes on disk, under root/scenes/<id>/. One lock for every write: the editor's autosave and Deepy can write the same scene."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.scenes = self.root / "scenes"
        self.scenes.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()

    def folder(self, scene_id: str) -> Path:
        if not ID_RE.match(str(scene_id or "")):
            raise KeyError(f"No scene {scene_id!r}.")
        folder = self.scenes / scene_id
        if not (folder / "scene.json").is_file():
            raise KeyError(f"No scene {scene_id!r}.")
        return folder

    def ids(self) -> list[str]:
        return sorted((path.parent.name for path in self.scenes.glob("*/scene.json")), key=lambda name: -(self.scenes / name / "scene.json").stat().st_mtime)

    def catalog(self) -> list[dict[str, Any]]:
        items = []
        for scene_id in self.ids():
            try:
                scene = self.get(scene_id)
            except (OSError, ValueError, KeyError):
                continue
            frames = self.frames(scene_id)
            poster = ((frames[-1].get("realistic") or [None])[-1] or frames[-1]["clay"]) if frames else None
            items.append({"id": scene_id, "title": scene["title"], "updated": scene["updated"], "objects": len(scene["objects"]),
                          "cameras": len(scene["cameras"]), "frames": len(frames), "poster": poster, "link": scene["link"]})
        return items

    def create(self, title: str = "", prompt: str = "", link: dict | None = None) -> dict[str, Any]:
        with self.lock:
            scene_id = f"{_slug(title, 'set')[:24]}_{uuid.uuid4().hex[:6]}"
            folder = self.scenes / scene_id
            for sub in ("assets", "frames", "scans", "uploads"):
                (folder / sub).mkdir(parents=True, exist_ok=True)
            scene = normalize_scene({"title": title or "Untitled set", "prompt": prompt, "link": link or {},
                                     "cameras": [{"id": "cam_main", "name": "Camera 1", "position": [0, 1.6, 7], "target": [0, 1.2, 0], "lens": 35}]})
            scene["id"] = scene_id
            self._write(folder, scene)
            return scene

    def get(self, scene_id: str) -> dict[str, Any]:
        folder = self.folder(scene_id)
        scene = json.loads((folder / "scene.json").read_text(encoding="utf-8"))
        scene["id"] = scene_id
        return scene

    def save(self, scene_id: str, raw: dict[str, Any], *, base_revision: int | None = None, author: str = "editor") -> dict[str, Any]:
        """Write a scene. base_revision: the revision the writer started from; a newer one on disk (Deepy wrote meanwhile) refuses the write."""
        with self.lock:
            folder = self.folder(scene_id)
            current = self.get(scene_id)
            if base_revision is not None and int(base_revision) != int(current.get("revision") or 0):
                raise RevisionConflict(current)
            scene = normalize_scene(raw, current)
            scene["revision"] = int(current.get("revision") or 0) + 1
            scene["updated"] = time.time()
            scene["author"] = author
            scene["id"] = scene_id
            self._write(folder, scene)
            return scene

    def patch_objects(self, scene_id: str, changes: list[dict[str, Any]], remove: list[str] | None = None, author: str = "deepy") -> dict[str, Any]:
        """Change objects by id (only the fields given), add the ones with a new id, remove the listed ids."""
        with self.lock:
            scene = self.get(scene_id)
            objects = {item["id"]: item for item in scene["objects"]}
            order = [item["id"] for item in scene["objects"]]
            for change in changes or []:
                if not isinstance(change, dict):
                    continue
                key = str(change.get("id") or "")
                if key in objects:
                    merged = {**objects[key], **change}
                    if isinstance(change.get("size"), dict):
                        merged["size"] = {**objects[key].get("size", {}), **change["size"]}
                    objects[key] = merged
                else:
                    key = key or new_id("obj")
                    objects[key] = {**change, "id": key}
                    order.append(key)
            removed = set(remove or [])
            scene["objects"] = [objects[key] for key in order if key not in removed]
            return self.save(scene_id, scene, author=author)

    def delete(self, scene_id: str) -> None:
        with self.lock:
            folder = self.folder(scene_id)
            trash = self.root / ".trash"
            trash.mkdir(parents=True, exist_ok=True)
            shutil.move(str(folder), str(trash / f"{scene_id}_{int(time.time())}"))

    # Files of a scene -----------------------------------------------------------------------------------------------------------------------

    def resolve(self, scene_id: str, relative: str) -> Path:
        """The real path of a file of a scene, refusing anything outside its folder."""
        folder = self.folder(scene_id).resolve()
        path = (folder / str(relative or "")).resolve()
        if folder not in path.parents:
            raise PermissionError("That file is not part of this scene.")
        return path

    def keep_file(self, scene_id: str, source: Path, sub: str, name: str | None = None) -> str:
        """Copy a file into the scene (assets, scans, frames or uploads) and return its path relative to the scene folder."""
        folder = self.folder(scene_id)
        stem = _slug(Path(name or source.name).stem, "file")[:40]
        target = folder / sub / f"{stem}_{uuid.uuid4().hex[:6]}{source.suffix.lower()}"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        return target.relative_to(folder).as_posix()

    # Frames: clay stills captured from a camera, and the realistic pictures made from them ------------------------------------------------

    def frames(self, scene_id: str) -> list[dict[str, Any]]:
        path = self.folder(scene_id) / "frames" / "frames.json"
        frames = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
        for frame in frames:  # v329: frames captured before: somebody whose head is in the picture is in it, even with the hips out
            for figure in frame.get("figures") or []:
                head = figure.get("head")
                if not figure.get("visible", True) and isinstance(head, list) and len(head) == 3 and 0 <= head[0] <= 1 and 0 <= head[1] <= 1:
                    figure["visible"], figure["x"] = True, round(head[0], 3)
        return frames

    def _write_frames(self, scene_id: str, frames: list[dict[str, Any]]) -> None:
        path = self.folder(scene_id) / "frames" / "frames.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(frames, indent=1), encoding="utf-8")
        _replace(temporary, path)

    def add_frame(self, scene_id: str, clay: Path, depth: Path | None, meta: dict[str, Any], mask: Path | None = None, ids: Path | None = None, place: Path | None = None, solos: list[Path] | None = None, statues: list[Path] | None = None) -> dict[str, Any]:
        with self.lock:
            scene = self.get(scene_id)
            frame_id = new_id("frame")
            clay, depth = _flatten(clay), _flatten(depth) if depth else None  # new frames are kept as RGB from the start
            frame = {"id": frame_id, "camera": _text(meta.get("camera"), 80), "camera_name": _text(meta.get("camera_name"), 80),
                     "label": _text(meta.get("label"), 80), "aspect": scene["aspect"], "created": time.time(),
                     "clay": self.keep_file(scene_id, clay, "frames", f"{frame_id}_clay.png"),
                     "depth": self.keep_file(scene_id, depth, "frames", f"{frame_id}_depth.png") if depth else None,
                     # where the figures are, white on black: the pass that gives people their faces repaints only there
                     "mask": self.keep_file(scene_id, _flatten(mask), "frames", f"{frame_id}_mask.png") if mask else None,
                     # v330: the same view with nobody in it (Style makes the place from it, and then each person alone)
                     "place": self.keep_file(scene_id, _flatten(place), "frames", f"{frame_id}_place.png") if place else None,
                     # each person alone and whole, with transparency: {figure's id: path}
                     "solos": {str(key): self.keep_file(scene_id, path, "frames", f"{frame_id}_solo{index}.png")
                               for index, (key, path) in enumerate(zip(meta.get("solos") if isinstance(meta.get("solos"), list) else [], solos or []))},
                     # v334: the same as white sculptures (the clothes' shape, no colours, no hair), for the film style
                     "statues": {str(key): self.keep_file(scene_id, path, "frames", f"{frame_id}_statue{index}.png")
                                 for index, (key, path) in enumerate(zip(meta.get("statues") if isinstance(meta.get("statues"), list) else [], statues or []))},
                     # which object each pixel shows, one flat colour each ("ids_legend": [{"id", "color": [r, g, b]}]): the realistic pass
                     # checks and repaints each object alone
                     "ids": self.keep_file(scene_id, _flatten(ids), "frames", f"{frame_id}_ids.png") if ids else None,
                     "ids_legend": _legend(meta.get("ids_legend")) if ids else [],
                     "figures": meta.get("figures") if isinstance(meta.get("figures"), list) else [],
                     # v66: the camera exactly as it was for this capture (Texture + realism takes the textures again through it)
                     "camera_data": meta.get("camera_data") if isinstance(meta.get("camera_data"), dict) and len(json.dumps(meta.get("camera_data"))) < 20000 else None,
                     "snapshot": {"objects": scene["objects"], "cameras": scene["cameras"], "lighting": scene.get("lighting") or {}}, "realistic": [], "prompts": []}
            frames = self.frames(scene_id)
            frames.append(frame)
            self._write_frames(scene_id, frames)
            return frame

    def update_frame(self, scene_id: str, frame_id: str, **fields: Any) -> dict[str, Any]:
        with self.lock:
            frames = self.frames(scene_id)
            frame = next((item for item in frames if item["id"] == frame_id), None)
            if frame is None:
                raise KeyError(f"No frame {frame_id!r}.")
            frame.update(fields)
            self._write_frames(scene_id, frames)
            return frame

    def add_realistic(self, scene_id: str, frame_id: str, picture: Path, prompt: str, steps_from: int | None = None) -> dict[str, Any]:
        """A new realistic version. steps_from: how many first phases the frame had when this version started; the ones added since are
        this version's steps (the room alone, the room with its mannequins...), kept next to it in "steps"."""
        with self.lock:
            frame = next((item for item in self.frames(scene_id) if item["id"] == frame_id), None)
            if frame is None:
                raise KeyError(f"No frame {frame_id!r}.")
            kept = self.keep_file(scene_id, picture, "frames", f"{frame_id}_real{picture.suffix}")
            realistic = frame.get("realistic", [])
            steps = list(frame.get("steps") or [])
            steps += [[] for _ in range(len(realistic) - len(steps))]  # versions made before steps were kept
            steps.append(list(frame.get("structures", [])[steps_from:]) if steps_from is not None else [])
            return self.update_frame(scene_id, frame_id, realistic=[*realistic, kept], prompts=[*frame.get("prompts", []), prompt], steps=steps)

    def remove_last_realistic(self, scene_id: str, frame_id: str, index: int) -> dict[str, Any]:
        """Take away a frame's newest realistic version (v70: a "more real" try the user does not keep). Only the newest one, so that
        the numbers of the others never change."""
        with self.lock:
            frame = next((item for item in self.frames(scene_id) if item["id"] == frame_id), None)
            if frame is None:
                raise KeyError(f"No frame {frame_id!r}.")
            realistic = list(frame.get("realistic") or [])
            if not realistic or index != len(realistic) - 1 or index == 0:
                raise ValueError("Only the newest version can be taken away, and never the first one.")
            prompts = list(frame.get("prompts") or [])[:index]
            steps = list(frame.get("steps") or [])[:index]
            return self.update_frame(scene_id, frame_id, realistic=realistic[:index], prompts=prompts, steps=steps)

    def remove_frame(self, scene_id: str, frame_id: str) -> None:
        with self.lock:
            self._write_frames(scene_id, [item for item in self.frames(scene_id) if item["id"] != frame_id])

    @staticmethod
    def _write(folder: Path, scene: dict[str, Any]) -> None:
        temporary = folder / "scene.tmp"
        temporary.write_text(json.dumps(scene, indent=1), encoding="utf-8")
        _replace(temporary, folder / "scene.json")


def _replace(temporary: Path, target: Path) -> None:
    """v207 (the user's log: «[WinError 5] Acceso denegado» putting scene.tmp in place of scene.json): on Windows a file cannot be
    replaced while something has it open for a moment (the page reading the scene, the antivirus, the search indexer). Tried again
    for up to about three seconds before giving up."""
    for attempt in range(16):
        try:
            temporary.replace(target)
            return
        except PermissionError:
            if attempt == 15:
                raise
            time.sleep(0.05 * (attempt + 1) if attempt < 6 else 0.3)


class RevisionConflict(Exception):
    def __init__(self, current: dict[str, Any]):
        super().__init__("The scene changed meanwhile.")
        self.current = current
