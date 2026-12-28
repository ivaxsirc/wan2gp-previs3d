"""What Previs 3D asks of WanGP: Deepy lays out a scene from a request, H3-Image and a shape model turn a described object into a clay mesh,
a reconstruction model turns photos or a video into a point cloud, and H3-Image turns a clay frame into a realistic picture.

Every request runs as a job in its own thread, so the web page only starts it and follows it. Generations go to WanGP's queue through the
plugin's web session, in a workspace of their own, so they never disturb the gallery the user is looking at.
"""
from __future__ import annotations

import inspect
import json
import os
import math
import random
import re
import shutil
import subprocess
import threading
import time
import traceback
import uuid

import numpy as np
from pathlib import Path
from typing import Any, Callable

from . import bodypose
from . import sceneobjects
from . import difix as difix_module
from . import weights as weights_module
from .scenes import POSES, SHAPES, RevisionConflict, SceneStore, new_id

DEFAULT_CONFIG = {
    "image_model": "minimax_h3_image_pruned",      # the picture an object's mesh is made from
    "image_resolution": "2048x2048",
    "shape_model": "trellis2_shape",               # picture -> untextured mesh (trellis2_shape, hunyuan3d_21_shape, triposg; v208: flito,
                                                   # flito_mf4, flito_fm: FLiTo, WanGP 22, one image -> mesh in 1 or 4 steps)
    "shape_mode": 1,                               # TRELLIS.2: 0 = 512 fast, 1 = 1024, 2 = 1024 cascade, 3 = 1536 cascade
    # The Texturer WanGP runs on the new mesh in the same generation (its Post Processing slot): "supratex" (SUPRA-Tex PBR, the most
    # faithful: it keeps the picture's colours and print; non-commercial), "hunyuan3d_paint" (Hunyuan3D 2.1 Paint, all around, blurred
    # print), "trellis2_texture" (TRELLIS.2 Texture, fastest, approximate colours) or "none" (clay only)
    "shape_texture": "supratex",
    # v208: Direct3D-V3 (WanGP 22) adds the picture's fine detail to the new mesh before it is textured ("none" or "direct3d_v3"), at
    # 512, 1024 or 1536
    "shape_refine": "none",
    "shape_refine_level": 1024,
    # what repaints one thing alone in the review (v50): Qwen Image 2.1 Turbo (8 steps) or the full one (40 steps); both take a mask
    "repaint_model": "qwen_image_21_turbo_7B",
    "recon_model": "worldmirror_2",                # photos or video -> splats / point cloud (worldmirror_2, mapanything, lingbot_map2, moge2, da3_points)
    "realistic_model": "minimax_h3_image_pruned",  # clay frame -> realistic picture
    "structure_model": "z_image_control2_1",       # depth map -> a photo that keeps every position (Z-Image Turbo ControlNet Union)
    "anyangle_model": "qwen_image_21_7B",
    # v240: how the people with a photo are drawn at the end of a realistic picture: "anyangle" (the AnyAngle LoRA: the photo turned to the
    # figure's camera angle, keeping the photo's pose), "posestudio" (the PoseStudio LoRA: the figure's pose), "h3" (P-H3-Image), "auto"
    "people_method": "auto",
    # v255: the relief of the textures from photos: "simple" (from the picture's light and dark, in the browser) or "deepbump" (DeepBump's
    # network, GPL-3, downloaded apart by the user with its button; ONNX Runtime on the CPU)
    "relief": "simple",
    # v262: the video model that turns a person round on the spot (OpenPersonGS's turnaround: MiniMax H3 Ref2VA, fixed camera), for the
    # four views of a 3D character; "auto": the first of TURNAROUND_MODELS this WanGP knows
    "turnaround_model": "auto",
    "turnaround_resolution": "720p",  # v263: "720p" or "1080p" (portrait)
    # Qwen Image 2.1 Turbo (8 steps) first everywhere (v51, the user's choice: the full one takes too long); the full one stays a choice.
    # AnyAngle keeps the full model: its LoRA was trained on it.
    "photo_model": "qwen_image_21_turbo_7B",        # a piece of a photo -> the object alone and whole ("Clay from the photo", "Draw it alone")
    "edit_model": "qwen_image_21_turbo_7B",         # Realistic: the editor of Restore and of the second pass of Keep positions (remembered)
    "turbo_first": True,
    # v84: a realism LoRA for Qwen Image Edit Plus 2511 (Anything2Real, Reality Transform…): the file name in WanGP's LoRA folder for that
    # model, or a URL WanGP downloads; empty for none. Its strength.
    "realism_lora": "",
    "realism_lora_strength": 0.85,
    # v85: LoRAs for Qwen Image 2.1 in Texture + realism and "make it more real" (Anything2Real for Qwen 2.1, the Consistency LoRA…):
    # "file" or "file:strength", separated by commas; files in WanGP's LoRA folder for Qwen Image 2.1, or URLs
    "qwen21_loras": "",
    "polish_loras": "",  # v87: the LoRAs of the finish ("make it more real"), a phase of their own (a film texture LoRA, for example)
}
# The AnyAngle LoRA (lilylilith/QI_2.1_AnyAngle), pinned to one revision and checked by its hash, as in AnyAngle Studio's manifest. It is
# downloaded only when the user asks, into Qwen Image 2.1's LoRA folder.
ANYANGLE_LORA = {"file": "QI2.1_AnyAngle.safetensors", "sha256": "e4d7a0d44a45ed62daabd0f2484a1a59046618a4c47e76b1eab5e386a7a35d8a",
                 "url": "https://huggingface.co/lilylilith/QI_2.1_AnyAngle/resolve/e42ac7827e2cad7ce22dc099109ae29681239eba/QI2.1_AnyAngle.safetensors"}
# v280: Anything2Real 2601 for Qwen Image Edit 2511 (lrzjason, Apache-2.0), downloaded with a button into WanGP's LoRA folder for Qwen Image Edit
REALISM_LORA = {"file": "anything2real_2601.safetensors",
                "urls": ["https://huggingface.co/lrzjason/Anything2Real/resolve/main/anything2real_2601.safetensors",
                         "https://huggingface.co/jdmontegue/Anything2RealLCL/resolve/main/anything2real_2601.safetensors"]}
# v235: VNCCS PoseStudio for Qwen Image 2.1 (MIUProject, by AHEKOT): trained on MakeHuman's mannequin (the same body as the realistic
# figures here) as <image1> and a person's photo as <image2>, it draws that person (face, hair, clothes) in the mannequin's pose
POSE_LORA = {"prefix": "VNCCS_QI2_PoseStudio", "files": ["VNCCS_QI2_PoseStudioV3.safetensors", "VNCCS_QI2_PoseStudioV2.safetensors",
                                                         "VNCCS_QI2_PoseStudioV1.1.safetensors"],
             "url": "https://huggingface.co/MIUProject/VNCCS_PoseStudio_QI2.1/resolve/main/{file}",
             "page": "https://huggingface.co/MIUProject/VNCCS_PoseStudio_QI2.1"}
POSE_PROMPT = "Draw character from image2"
POSE_BACKGROUND = (232, 232, 232)
# v236: without that LoRA, the prompt of the user's own AnyAngle Studio plugin for H3-Image (the one that worked for them), for P-H3-Image
POSE_H3_PROMPT = ("The rough 3D render in <Picture 1> is <Subject 1>; it only defines the camera angle, subject pose and framing. "
                  "The person shown in <Picture 2> is <Subject 2>. "
                  "The target image shows <Subject 2> seen from exactly the camera angle, pose and framing of <Subject 1>, as a photorealistic photograph "
                  "on a plain, empty light grey background. "
                  "<Subject 1> is not reproduced: its rough shading, blurry or missing areas and flat colors are replaced by the real appearance. "
                  "<Subject 2> is partially preserved; its identity, face, hair, clothing, materials and colors stay the same, "
                  "while its viewpoint, pose and framing change to match <Subject 1>.")
# v245: a figure dressed as its 3D character (made from its photos) is already the person, in the pose: it is only made real, from its own
# render alone (with the photo beside it, the models drew the photo's pose again)
# v270: the straightened façade redrawn as a flat elevation, each kind of thing in its own pure colour, to be read by its colours
ELEVATION_PROMPT = ("Redraw this photo of a house's façade as a flat architectural elevation drawing, exactly the same layout, the same size "
                    "and place for everything. Fill every glass surface (windows, glass doors, sliding glass walls, their frames included) "
                    "with solid pure blue #0000FF; fill every solid door with solid pure orange #FF8000; paint the walls plain white, wooden "
                    "slats and cladding plain light grey, the roof edge dark grey. Nothing seen through the glass, no furniture, no plants, "
                    "no people, no shadows, no texture, no perspective: flat colours with thin black outlines.")
RENDER_PROMPT = ("Turn this 3D render into a real photograph of the same person. Keep exactly the same pose: the arms, the hands, the legs, "
                 "where the head turns, the same camera angle and framing. Keep the same face, hair, sunglasses and clothes. Real skin, real "
                 "fabric, real light. Plain light grey background.")
ANYANGLE_PROMPT = "Change the camera angle from <image2> to <image1>."  # the sentence the LoRA was trained on: <image1> the guide, <image2> the photo
TEXTURERS = {  # WanGP's presets for each Texturer (profiles/trellis2_shape_presets)
    "supratex": {"texture_size": 2048, "texture_max_faces": 0},
    "hunyuan3d_paint": {"texture_views": "8_768", "texture_size": 2048, "texture_max_faces": 40000, "texture_guidance": 3.0},
    "trellis2_texture": {"texture_resolution": 1024, "texture_size": 2048, "texture_max_faces": 0, "texture_guidance": 1.0},
}
# v208: FLiTo in WanGP 22 (models/flito): one picture -> a mesh; "config" picks its checkpoint (empty: the model's default)
FLITO_MODELS = {"flito": {"model_type": "flito", "config": ""}, "flito_mf4": {"model_type": "flito", "config": "checkpoint=mf4"},
                "flito_fm": {"model_type": "flito_fm", "config": ""}}
QWEN_SIZES = {"16:9": "1920x1088", "9:16": "1088x1920", "1:1": "1440x1440", "4:3": "1664x1248", "3:4": "1248x1664", "21:9": "2176x928"}
RECON_MODELS = {
    "worldmirror_2": {"label": "WorldMirror 2.0 (Gaussian splats: views that look like photos; 2+ photos or a video)", "metric": False, "minimum": 2,
                      "splats": True},
    "mapanything": {"label": "MapAnything (metric, several photos or a video)", "metric": True, "minimum": 1},
    "lingbot_map2": {"label": "LingBot-Map 2 (relative scale, 8+ views or a video, 2 GB VRAM)", "metric": False, "minimum": 8},
    "moge2": {"label": "MoGe-2 (metric, one photo, visible side only)", "metric": True, "minimum": 1, "single": True},
    "da3_points": {"label": "Depth Anything 3 (relative scale, fast)", "metric": False, "minimum": 1},
    # v115 (WanGP v21.21, 12/12/2026): a whole closed mesh of the room, textured, inventing what the photos do not show
    "grog3d": {"label": "Grog3D (a complete textured mesh of the room; invents what is not seen; 1-16 photos or a video)", "metric": False,
               "minimum": 1, "mesh": True},
}
# How much of a video LingBot-Map 2 reads and how many points it keeps, by the size of the place. WanGP's own default (32 frames,
# 1 million points) suits one room; a walk through a whole home needs hundreds of frames, or each room is seen in a handful of them.
# A minimum confidence of 2 (WanGP's default is 1.5) drops most of the streaks and floating shards that the doubtful points make: they
# become clutter in realistic frames.
SCAN_SIZES = {"room": {"max_frames": 32, "max_points": 1000000, "confidence": 2.0}, "home": {"max_frames": 256, "max_points": 3000000, "confidence": 2.0},
              "large": {"max_frames": 1024, "max_points": 4000000, "confidence": 2.0}}

# Z-Image works on a 16-pixel grid near 2 megapixels.
Z_IMAGE_SIZES = {"16:9": "1920x1088", "9:16": "1088x1920", "1:1": "1440x1440", "4:3": "1664x1248", "3:4": "1248x1664", "21:9": "2176x928"}

# H3-Image works best near 16 megapixels: one size per frame shape.
H3_IMAGE_SIZES = {"16:9": "5472x3072", "9:16": "3072x5472", "1:1": "4096x4096", "4:3": "4736x3552", "3:4": "3552x4736", "21:9": "6272x2688"}
# v88: P-H3-Image (MiniMax H3, strongest at photorealism), about 8 megapixels, up to 8 pictures, 8 steps
P_H3_SIZES = {"16:9": "3840x2160", "9:16": "2160x3840", "1:1": "2912x2912", "4:3": "3328x2496", "3:4": "2496x3328", "21:9": "4480x1920"}
P_H3_MODEL = "minimax_p_h3_image"
# v88: H3's way (its README: a detailed English description of the whole picture; pictures called <Picture N>; a render turned into a
# photo and an empty room composed with its furniture are among its examples)
H3_TEXTURE_PROMPT = ("The image is a real photograph of exactly the scene of <Picture 1>, which is a 3D render of this room: the same camera, "
                     "framing and perspective, every wall, window, door, piece of furniture and picture in the same place, at the same size and "
                     "with the same colours, now with real materials, natural daylight, soft realistic shadows and contact shadows, and fine "
                     "photographic detail. Nothing is added and nothing is taken away.")

BUILD_INSTRUCTIONS = (
    "You are laying out a clay previs set for Previs 3D. Read wangp://skills/wan2gp-previs3d/scene-layout before writing, then write the whole "
    "scene with one call: wangp_plugins(plugin=\"previs3d\", action=\"save_scene\", arguments={\"scene_id\": ..., \"scene\": {...}}). "
    "Do not generate any media. Answer in one short sentence once the scene is saved."
)
FALLBACK_SCHEMA = (
    "If you cannot call that tool, reply with the scene as one JSON object and nothing else: {\"title\", \"aspect\", \"objects\": [{\"id\", \"type\" "
    "(box, cylinder, sphere, cone, plane, stairs, wall, figure or asset), \"name\", \"position\" [x, y, z] in metres (bottom centre, floor y=0), "
    "\"rotation\" [x, y, z] in degrees, \"size\" {\"w\", \"h\", \"d\"} in metres (not for figures), figures: \"pose\" and \"height\", boxes: optional \"shape\" for furniture (chair, armchair, sofa, stool, bench, table, desk, bed, nightstand, wardrobe, cabinet, shelf, "
    "counter, fridge, toilet, sink, bathtub, shower, tv, car, lamp, plant, lounger, rug; it faces +Z, its back at -Z), assets: "
    "\"prompt\" describing the object, optional \"room\" and \"level\" (floor number, 0 the ground floor)}], \"levels\": [{\"id\", \"name\", \"elevation\"}] for a house with "
    "several floors, \"cameras\": [{\"id\", \"name\", \"position\", \"target\", \"lens\" in mm}]}. Figures face +Z unrotated. "
    f"Poses: {', '.join(POSES)}."
)



def deepy_status(text: str, prompt: str, started: float) -> str:
    """Deepy's status line, without the echo of our own prompt it shows while it is still thinking."""
    text = " ".join(str(text or "").split())
    flat = " ".join(prompt.split())
    if not text or len(text) > 160 or text[:60] in flat:
        return "Deepy is thinking"
    return f"Deepy: {text}"

class Job:
    def __init__(self, kind: str, scene_id: str, label: str):
        self.id = uuid.uuid4().hex[:10]
        self.kind, self.scene_id, self.label = kind, scene_id, label
        self.status, self.progress, self.text, self.error = "queued", 0.0, "Waiting to start", ""
        self.result: Any = None
        self.started, self.finished = time.time(), None
        self.handle = None  # what cancel() stops: a Deepy job or a WanGP task
        self.cancelled = False

    def update(self, text: str | None = None, progress: float | None = None) -> None:
        if text:
            self.text = text
        if progress is not None:
            self.progress = max(0.0, min(1.0, float(progress)))

    def cancel(self) -> None:
        self.cancelled = True
        handle = self.handle
        if handle is not None:
            try:
                handle.cancel()
            except Exception:  # the task may have ended between the check and the call
                pass

    def describe(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "scene": self.scene_id, "label": self.label, "status": self.status, "progress": self.progress,
                "text": self.text, "error": self.error, "result": self.result, "started": self.started, "finished": self.finished}


class _TaskProgress:
    """WanGP's generation callbacks, reported on a job."""

    def __init__(self, job: Job, low: float, high: float):
        self.job, self.low, self.high = job, low, high

    def on_status(self, status):
        status = str(status or "").strip()
        if status:
            self.job.update(text=status)

    def on_progress(self, update):
        ratio = max(0.0, min(1.0, float(getattr(update, "progress", 0) or 0) / 100.0))
        self.job.update(text=str(getattr(update, "status", "") or "") or None, progress=self.low + (self.high - self.low) * ratio)


def extract_json(text: str) -> dict[str, Any] | None:
    """The largest JSON object in a reply: a model asked for JSON alone often wraps it in a fence or a sentence."""
    text = re.sub(r"```(?:json)?", "", str(text or ""))
    start = text.find("{")
    while start != -1:
        depth, in_string, escaped = 0, False, False
        for index in range(start, len(text)):
            char = text[index]
            if in_string:
                escaped = char == "\\" and not escaped
                if char == '"' and not escaped:
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        value = json.loads(text[start:index + 1])
                    except json.JSONDecodeError:
                        break
                    if isinstance(value, dict) and ("objects" in value or "scene" in value):
                        return value.get("scene") if isinstance(value.get("scene"), dict) else value
                    break
        start = text.find("{", start + 1)
    return None


def loose_json(text: str) -> str:
    """A model's JSON made strict: no comments, no trailing commas, decimal commas inside numbers ("1,6") left alone."""
    text = re.sub(r"```(?:json)?", "", str(text or ""))
    text = re.sub(r"//[^\n\"]*$", "", text, flags=re.M)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r",\s*([}\]])", r"\1", text)


def close_cut_json(text: str) -> dict[str, Any] | None:
    """v151: a JSON object cut off mid-way (Deepy's answers stop at 8,192 tokens): what is whole of it, the open lists and objects
    closed after the last element that ended. None if not even that parses."""
    text = loose_json(text)
    start = text.find("{")
    if start < 0:
        return None
    stack: list[str] = []
    in_string = escaped = False
    last = None  # (index just after an element that ended, the brackets still open then)
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "{[":
            stack.append("}" if char == "{" else "]")
        elif char in "}]":
            if not stack:
                break
            stack.pop()
            if not stack:
                try:
                    value = json.loads(text[start:index + 1])
                    return value if isinstance(value, dict) else None
                except ValueError:
                    return None
            last = (index + 1, list(stack))
    if last is None:
        return None
    cut, still = last
    candidate = re.sub(r",\s*$", "", text[start:cut]) + "".join(reversed(still))
    try:
        value = json.loads(re.sub(r",\s*([}\]])", r"\1", candidate))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def any_json(text: str) -> dict[str, Any] | None:
    """The room or set JSON object in a reply (the outermost one with "room" or "objects"), with comments and trailing commas forgiven."""
    found: list[tuple[int, dict[str, Any]]] = []
    for candidate in (loose_json(text), re.sub(r"```(?:json)?", "", str(text or ""))):
        for match in list(re.finditer(r"\{", candidate))[:400]:
            start, depth, in_string, escaped = match.start(), 0, False, False
            for index in range(start, len(candidate)):
                char = candidate[index]
                if in_string:
                    escaped = char == "\\" and not escaped
                    if char == '"' and not escaped:
                        in_string = False
                    continue
                if char == '"':
                    in_string = True
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            value = json.loads(candidate[start:index + 1])
                        except json.JSONDecodeError:
                            value = None
                        if isinstance(value, dict):
                            if "room" in value or "objects" in value:
                                return value
                            found.append((index + 1 - start, value))
                        break
    return max(found, key=lambda entry: entry[0])[1] if found else None


def cut_json(text: str) -> dict[str, Any] | None:
    """A room JSON cut short (the reply stopped in the middle of the list of items): kept up to its last whole element and closed, so
    at least the room and its walls can be built. None when there is no room in it."""
    text = loose_json(text)
    mended = re.sub(r"\}\s*,\s*(\"camera\"\s*:)", r"}], \1", text, count=1)  # the list of items left open before "camera"
    if mended != text:
        try:
            value = json.loads(re.sub(r",\s*([}\]])", r"\1", mended))
            if isinstance(value, dict) and isinstance(value.get("room"), dict):
                return value
        except json.JSONDecodeError:
            pass
    start = text.find("{")
    while start >= 0:
        stack, in_string, escaped, ends = [], False, False, []
        for index in range(start, len(text)):
            char = text[index]
            if in_string:
                escaped = char == "\\" and not escaped
                if char == '"' and not escaped:
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char in "{[":
                stack.append("}" if char == "{" else "]")
            elif char in "}]":
                if not stack:
                    break
                stack.pop()
                ends.append((index, "".join(reversed(stack))))
                if not stack:
                    break
        for index, closing in reversed(ends):
            try:
                value = json.loads(re.sub(r",\s*([}\]])", r"\1", text[start:index + 1] + closing))
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and isinstance(value.get("room"), dict):
                return value
            break
        start = text.find("{", start + 1)
    return None


# How a clay shape can look beyond its size (the same table as STYLES in web/js/furniture.js): Deepy picks these from the photos.
STYLES = {
    "bed": {"headboard": ["tall", "low", "none"], "padded": ["no", "yes"], "base": ["legs", "plinth"]},
    "wardrobe": {"doors": ["1", "2", "3", "4", "5", "6"], "drawers": ["0", "1", "2"], "fluted": ["no", "yes"], "built_in": ["no", "yes"]},
    "cabinet": {"fronts": ["drawers", "doors"], "count": ["1", "2", "3", "4"], "base": ["plinth", "legs"]},
    "nightstand": {"body": ["drawer", "open"], "base": ["legs", "plinth"]},
    "table": {"tiers": ["1", "2"], "legs": ["four", "pedestal"], "top": ["square", "round"]},
    "sofa": {"arms": ["yes", "no"]},
    "armchair": {"arms": ["yes", "no"]},
    "pouf": {"form": ["round", "square"]},
    "tv": {"mount": ["wall", "stand"]},
    "window": {"ledge": ["thin", "deep"], "blind": ["no", "yes"], "panes": ["auto", "grid", "large"]},
    "glass_wall": {"rail": ["yes", "no"], "blind": ["no", "yes"]},  # v206
    "pendant": {"form": ["linear", "dome"]},  # v206
}


# A built-in wardrobe or cupboard: set into its wall, its doors flush with the wall around it, often up to the ceiling.
BUILT_IN = re.compile(r"encast|empotr|built[- ]?in|fitted|integrat|integrad|de paret|a ras", re.IGNORECASE)


def is_built_in(raw: dict[str, Any]) -> bool:
    shape = str(raw.get("shape") or "").strip().casefold()
    style = raw.get("style") if isinstance(raw.get("style"), dict) else {}
    named = str(raw.get("what") or raw.get("name") or "")
    if str(style.get("built_in", "")).strip().casefold() in ("yes", "true", "1"):
        return shape in ("wardrobe", "cabinet", "shelf", "box", "")
    return shape in ("wardrobe", "cabinet", "shelf") and bool(BUILT_IN.search(named))


def clean_style(shape: str, raw: Any) -> dict[str, str]:
    known = STYLES.get(shape) or {}
    if not isinstance(raw, dict):
        return {}
    return {key: str(raw[key]).strip().casefold() for key in known if str(raw.get(key, "")).strip().casefold() in known[key]}


# The version of the code this server has loaded, read once when WanGP starts: the page compares it with its own, and says to restart
# WanGP when a new version's files were copied in but the old Python code still runs (its new routes then answer "Not found").
try:
    SERVER_VERSION = str(json.loads((Path(__file__).parent / "plugin_info.json").read_text(encoding="utf-8")).get("version") or "")
except (OSError, ValueError):
    SERVER_VERSION = ""
MAX_ROOM_PHOTOS = 6  # photos for a room from photos (each is looked at on its own, so each adds a turn of Deepy)
VIEW_WALLS = ("back", "left", "right", "front")


def checked_views(text: str, pictures: list[str]) -> list[dict[str, Any]]:
    """What Deepy saw in each photo, as the user put it right in the review (the wall it faces, where it was taken from, and each thing
    with its wall and its box in the photo, 0 to 1000). Only photos of this room; anything malformed is left out."""
    try:
        views = json.loads(text) if str(text or "").strip() else []
    except ValueError:
        return []
    found = []
    for view in views if isinstance(views, list) else []:
        if not isinstance(view, dict) or view.get("picture") not in pictures:
            continue
        seen = []
        for entry in view.get("seen") or []:
            try:
                left, top, right, bottom = (min(1000.0, max(0.0, float(value))) for value in entry["box"])
            except (KeyError, TypeError, ValueError):
                continue
            label = str(entry.get("label") or "").strip()[:60]
            wall = str(entry.get("wall") or "").strip().casefold()
            if label:
                seen.append({"label": label, "wall": wall if wall in VIEW_WALLS + ("floor",) else "",
                             "box": [round(min(left, right)), round(min(top, bottom)), round(max(left, right)), round(max(top, bottom))],
                             **({"manual": True} if entry.get("manual") is True else {})})
        faces = str(view.get("faces") or "").strip().casefold()
        bands: dict[str, Any] = {}
        try:
            walls = [str(wall).strip().casefold() for wall in view.get("walls") or []]
            splits = [{"top": round(min(1000.0, max(0.0, float(split["top"])))), "bottom": round(min(1000.0, max(0.0, float(split["bottom"]))))}
                      for split in view.get("splits") or []]
            if walls and all(wall in VIEW_WALLS for wall in walls) and len(walls) == len(splits) + 1:
                bands = {"walls": walls[:6], "splits": splits[:5]}
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        found.append({"picture": view["picture"], "faces": faces if faces in VIEW_WALLS else "", "from": str(view.get("from") or "")[:120],
                      "seen": seen[:60], **bands})
    found.sort(key=lambda view: pictures.index(view["picture"]))
    return found


def wall_bands(raw: Any) -> dict[str, Any]:
    """The walls a photo shows, left to right, as Deepy gave them ([{wall, from, to}], 0 to 1000 across), as the review keeps them: the
    walls in order and the corner lines between them ({top, bottom}: where the line crosses the photo's top and bottom edges)."""
    bands = []
    for entry in raw if isinstance(raw, list) else []:
        try:
            wall = str(entry.get("wall") or "").strip().casefold()
            start, end = sorted((min(1000.0, max(0.0, float(entry["from"]))), min(1000.0, max(0.0, float(entry["to"])))))
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        if wall in VIEW_WALLS and end - start >= 20:
            bands.append((start, end, wall))
    bands.sort()
    walls, splits = [], []
    for index, (start, end, wall) in enumerate(bands):
        if walls and walls[-1] == wall:
            continue
        if walls:
            line = round((bands[index - 1][1] + start) / 2)
            splits.append({"top": line, "bottom": line})
        walls.append(wall)
    return {"walls": walls, "splits": splits} if walls else {}


def band_of(view: dict[str, Any], x: float, y: float = 500.0) -> str:
    """The wall a point of a photo (0 to 1000 across and down) lies on, from the photo's corner lines."""
    walls, splits = view.get("walls") or [], view.get("splits") or []
    for index, split in enumerate(splits):
        line = split["top"] + (split["bottom"] - split["top"]) * y / 1000
        if x < line:
            return walls[index]
    return walls[-1] if walls else ""


def checked_text(views: list[dict[str, Any]], first: int = 1) -> str:
    """The checked photos in words, for Deepy: each photo's wall and, from left to right, what is in it, on which wall and where across
    the photo. The order and the spread across a photo of one wall are what say where each thing stands along that wall."""
    lines = ["The user checked what is in each photo and put right what was misread. This is TRUE and overrules the inventory where "
             "they disagree: the walls each photo shows and faces, the walls things are on, what each thing is, and their order from left "
             "to right. The walls are named as on the plan seen from above (BACK at its top, FRONT at its bottom, LEFT and RIGHT at its "
             "sides): if the inventory names them otherwise, use these names. "
             "A thing the user removed is not in the room unless another photo shows it; a thing the user added is."]
    for number, view in enumerate(views):
        head = f"Photo {number + 1} (picture {first + number})"
        head += f" faces the {view['faces'].upper()} wall" if view.get("faces") else ""
        head += f", taken from {view['from']}" if view.get("from") else ""
        if view.get("walls"):
            parts, start = [], 0
            for index, wall in enumerate(view["walls"]):
                end = (view["splits"][index]["top"] + view["splits"][index]["bottom"]) / 2 if index < len(view["splits"]) else 1000
                parts.append(f"the {wall.upper()} wall from {start / 10:.0f}% to {end / 10:.0f}% across")
                start = end
            head += ". The walls it shows, left to right: " + ", then ".join(parts)
        lines.append(head + ". In it, from left to right:")
        for entry in sorted(view.get("seen") or [], key=lambda entry: (entry["box"][0] + entry["box"][2]) / 2):
            left, top, right, bottom = (value / 10 for value in entry["box"])
            where = (f"on the {entry['wall'].upper()} wall" if entry.get("wall") in VIEW_WALLS else "on the floor" if entry.get("wall") == "floor"
                     else "wall not said")
            lines.append(f"- {entry['label']}, {where}, from {left:.0f}% to {right:.0f}% across the photo and {top:.0f}% to {bottom:.0f}% down it")
        if not view.get("seen"):
            lines.append("- (nothing marked)")
    return "\n".join(lines)


# Deepy sees pictures through a tool (its visual inspector): taking its tools away leaves it blind (v19 did, and it answered NO_VISION).
# Left to itself it crops and zooms into the photos over and over (twenty minutes for one room): once per picture, whole, is enough.
LOOK_ONCE = ("Look at each picture with your visual inspector once, on the whole picture: do not crop, zoom or inspect parts of it, and do "
             "not call any other tool. Do not generate or edit any media.")

# v217 (deepbeepmeep, Deepy's author, tested our furniture step with Qwen4-35B: «the vision model places the boxes well, but it never sees
# your prompt: Deepy writes its own question for the inspector; sometimes it only asks for a description, gets no coordinates back, and
# makes the boxes up»). His fix, 18 times out of 18: the plugin dictates the question, between <question> tags, without thinking, and
# Deepy passes it to the inspector word for word, with all the pictures, and hands back its answer unchanged.
DICTATED = ("The request holds a question between <question> and </question>, meant for the visual inspector, not for you. Call inspect_media "
            "once, with all the attached pictures in their order (media_ids), and that text as its question, word for word: do not shorten, "
            "reword, translate or add to it. Then reply with the inspector's answer, unchanged and complete, and nothing else. Do not call any "
            "other tool.")


# v219 (the user's Deepy chat: the house plan's question, dictated, sat there with no tool call and no reply, and the turn ended): Deepy
# has to write the dictated question again, word for word, as the inspector's question; a long one (the house's is about 11 000 letters)
# it does not get through. Up to this length it is dictated (the furniture's tiles, a room photo, a facade); longer, asked the usual way.
DICTATE_MOST = 4000


def deepy_ask(client: Any, prompt: str, media: Any = None, *, dictate: bool | None = None, **options: Any) -> Any:
    """client.run, with the question dictated to the visual inspector (v217) when it is a look at pictures: those asked with LOOK_ONCE,
    or dictate=True. What the instructions added after LOOK_ONCE (the JSON alone, plain text) goes at the end of the question."""
    instructions = str(options.get("instructions") or "")
    if dictate is None:
        dictate = bool(media) and instructions.startswith(LOOK_ONCE)
    if dictate and len(prompt) > DICTATE_MOST:  # v219: too long to be copied word for word (the house plan's question, 11 000 letters)
        dictate = False
    if not dictate or not media:
        return client.run(prompt, media=media, **options) if media is not None else client.run(prompt, **options)
    extra = instructions[len(LOOK_ONCE):].replace("Do not generate or edit any media.", "").strip() if instructions.startswith(LOOK_ONCE) else \
        instructions.replace("Do not generate or edit any media.", "").strip()
    question = prompt.strip() + (f"\n\n{extra}" if extra else "")
    asked = {**options, "instructions": DICTATED}
    try:
        started = client.run(f"<question>\n{question}\n</question>", media=media, thinking=False, **asked)
    except TypeError:  # a WanGP before the thinking option: the same question, thinking as it will
        started = client.run(f"<question>\n{question}\n</question>", media=media, **asked)
    return DictatedJob(started, lambda: client.run(prompt, media=media, **options), options.get("title"))


class DictatedJob:
    """v218 (the user's log: «stopped» three times, no error, Deepy's own turns ending «interrupted»): a dictated question that Deepy ends
    by itself, cancelled though nobody cancelled it, is asked again the way it was before v217 (Deepy writing the inspector's question).
    The rest is the Deepy job as it is: its events, its result, cancel and close."""

    def __init__(self, job: Any, again: Callable[[], Any], title: Any) -> None:
        self.job, self.again, self.title, self.stopped = job, again, title, False

    def __enter__(self) -> "DictatedJob":
        self.job.__enter__()
        return self

    def __exit__(self, *details: Any) -> Any:
        return self.job.__exit__(*details)

    def events(self) -> Any:
        return self.job.events()

    def cancel(self) -> None:
        self.stopped = True
        self.job.cancel()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.job, name)

    def result(self) -> Any:
        result = self.job.result()
        if getattr(result, "status", "") != "cancelled" or self.stopped:
            return result
        print(f"[Previs 3D] Deepy ended the dictated question by itself ({self.title}): asked again the usual way. Its reply was: "
              f"{str(getattr(result, 'reply', '') or getattr(result, 'text', ''))[:300]!r}")
        with self.again() as job:
            self.job = job
            for _event in job.events():
                if self.stopped:
                    job.cancel()
            return job.result()


# v247 (the user: «I should be able to write the text in Catalan»): the image models read English best; what the user writes in Catalan or
# Spanish (the look of a figure, the conditions, the corrections) is put into English before a prompt goes to them. A sentence is theirs if
# it has enough of these words (and is not English).
FOREIGN_WORDS = set("""el la els les amb que un una uns unes del dels per com més sense són és està estan molt molta molts poc dins sobre sota
darrere davant al als seu seva seus seves aquest aquesta aquests aquestes hi ha cap tot tota tots totes també però perquè quan on
dona home nen nena cabell cabells roba ulleres samarreta jersei pantalons faldilla sabates abric jaqueta vestit barba blanc blanca
negre negra vermell vermella blau blava verd verda groc groga gris marró llarg llarga curt curta jove vell vella alt alta baix baixa
carrer carrers edifici edificis cotxe cotxes arbre arbres casa cases cel sol núvol núvols pluja nit dia tarda matí llum llums
y con los las muy pero calle edificios coche árboles noche luz pelo gafas camisa zapatos""".split())
ENGLISH_WORDS = set("the and with of a an in on is are to from her his their this that it by at as no not".split())


def foreign_parts(text: str) -> list[str]:
    """The sentences of a prompt written in Catalan or Spanish (the user's own words inside an English prompt)."""
    found = []
    for sentence in re.split(r"(?<=[.!?;:\n])\s+|\n+", str(text or "")):
        words = re.findall(r"[a-zà-ÿ·']+", sentence.lower())
        if len(words) < 2:
            continue
        foreign = sum(word in FOREIGN_WORDS or bool(re.search(r"[àèéíïòóúüç·]", word)) for word in words)
        english = sum(word in ENGLISH_WORDS for word in words)
        if foreign >= 2 and foreign > english * 1.5 and foreign >= len(words) * 0.2:
            found.append(sentence.strip())
    return found


WALL_THICKNESS = 0.12
DOOR_SIZE = (0.82, 2.1)
WALL_NAMES = {"back": "Paret del fons", "front": "Paret de davant", "left": "Paret esquerra", "right": "Paret dreta"}


HOSTS = ("nightstand", "cabinet", "table", "desk", "shelf", "bench", "stool", "wardrobe", "bed", "pouf", "armchair", "sofa")


# v156: the names of the spaces outside the house (a terrace, a pool, a garden), in the languages the plans come in
# v205: the Catalan word for a shape the house was built with, to name its layer in the furniture's Photoshop file (a name the plugin
# reads back as that same shape)
FURNITURE_WORD = {"bed": "llit", "sofa": "sofà", "armchair": "butaca", "chair": "cadira", "stool": "tamboret", "bench": "banc", "table": "taula",
                  "desk": "escriptori", "nightstand": "tauleta de nit", "wardrobe": "armari", "cabinet": "calaixera", "shelf": "prestatgeria",
                  "counter": "taulell", "fridge": "nevera", "toilet": "vàter", "sink": "lavabo", "bathtub": "banyera", "shower": "dutxa", "tv": "tele",
                  "lamp": "làmpada", "plant": "planta", "rug": "catifa", "pouf": "puf", "lounger": "gandula", "picture": "quadre", "car": "cotxe",
                  "hob": "fogons", "kitchen_sink": "pica de cuina", "glass_wall": "mampara", "monitor": "pantalla", "beam": "biga",
                  "pendant": "llum penjant"}  # v206


def storey_file_word(level: int) -> str:
    """v205: a storey in a file's name: «baixa», «primera»... (the walls' window guesses the storey from it)."""
    return {-1: "soterrani", 0: "baixa", 1: "primera", 2: "segona", 3: "tercera"}.get(int(level), f"planta{int(level)}")


OUTDOOR_NAME = re.compile(r"piscin|pool|terra(ss|z|c)|terrace|patio|pati\b|jard|garden|porch|porxo|porche|deck|balc|solarium|barbacoa|bbq|garatge exterior", re.I)


SLAB = 0.3  # v162: the floor between two storeys, in metres
HOUSE_PART_NAME = re.compile(r"^(paret|pilar|repl|terra$|forjat|llinda|wall|floor|slab|column|landing)", re.I)


def house_part(item: dict[str, Any]) -> bool:
    """v162: a wall, a floor, a slab, a column of the house (marked since v162; before, known by its name)."""
    return bool(item.get("house_part") or item.get("spec_wall") or item.get("house_floor") or item.get("type") in ("plane", "stairs", "wall")
                or HOUSE_PART_NAME.search(str(item.get("name") or "")))


POOL_NAME = re.compile(r"piscin|pool|bassa|estany|pond", re.I)


def outdoor_record(record: dict[str, Any]) -> bool:
    """v161: a space outside the house (a terrace, its pool, a garden), from its room's record."""
    spec = record.get("spec") or {}
    return bool(spec.get("outdoor") or spec.get("ground") in ("water", "deck", "paving", "grass") or OUTDOOR_NAME.search(str(record.get("room") or "")))


def pool_record(record: dict[str, Any]) -> bool:
    return bool(POOL_NAME.search(str(record.get("room") or "")) or (record.get("spec") or {}).get("ground") == "water")


def outdoor_group(folder: Path, room: str) -> list[dict[str, Any]]:
    """v161: the outside of a storey is one place: the photos of «the pool» show the terrace's chairs round it. The records of every
    outdoor space on the same storey as this one (itself first), or only its own when it is inside."""
    try:
        own = json.loads((folder / "rooms" / f"{room_prefix(room)}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not outdoor_record(own):
        return [own]
    group = [own]
    for path in sorted((folder / "rooms").glob("*.json")):
        if path.name == f"{room_prefix(room)}.json":
            continue
        try:
            other = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(other, dict) and int(other.get("level") or 0) == int(own.get("level") or 0) and outdoor_record(other):
            group.append(other)
    return group


ROOM_FILLERS = {"de", "del", "la", "el", "les", "els", "l", "d", "i", "y", "the", "of", "and", "floor", "planta", "des", "from", "a", "amb", "con", "with"}


def room_words(text: str) -> set[str]:
    """v170: the words of a room's name or a caption, without accents, case or the little words («Terrassa de fusta» → terrassa, fusta)."""
    import unicodedata
    plain = "".join(ch for ch in unicodedata.normalize("NFD", str(text).casefold()) if unicodedata.category(ch) != "Mn")
    return {word for word in re.findall(r"[a-z0-9]+", plain) if word not in ROOM_FILLERS and (len(word) > 1 or word.isdigit())}


def match_rooms(caption: str, rooms: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """v170: every room a photo's caption names («menjador-cuina» → the dining room and the kitchen; «Terrassa fusta-piscina» → the
    terrace and the pool; «Cuina-menjador» if the plan has it as one), by the words of its name in any order; a name whose words are
    all inside another one found is that one («Dormitori» in «Dormitori principal»)."""
    said = room_words(caption)
    found = []
    for room in rooms.values():
        words = room_words(re.sub(r"\s*\((?:floor|planta)[^)]*\)", "", room["room"]))
        if words and words <= said:
            found.append((words, room))
    if not found:  # a plan's «Cuina-menjador» for a caption that says «la cuina»: one room only that shares a real word with it
        sharing = [room for room in rooms.values()
                   if {word for word in room_words(re.sub(r"\s*\((?:floor|planta)[^)]*\)", "", room["room"])) if len(word) >= 4} & said]
        return sharing if len(sharing) == 1 else []
    return [room for words, room in found if not any(words < other for other, _ in found)]


def match_room(caption: str, rooms: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    found = match_rooms(caption, rooms)
    return found[0] if found else None


def first_json_with(text: str, key: str) -> dict[str, Any] | None:
    """v167: the first JSON object in a reply that has this key."""
    body = loose_json(str(text or ""))
    decoder = json.JSONDecoder()
    start = body.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(body[start:])
            if isinstance(value, dict) and key in value:
                return value
        except json.JSONDecodeError:
            pass
        start = body.find("{", start + 1)
    return None


def parse_edit(raw: Any, rooms: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """v167: one change of a door, window or opening as Deepy wrote it, checked against the rooms (by name, any case)."""
    if not isinstance(raw, dict):
        return None
    entry = rooms.get(str(raw.get("room") or "").strip().casefold())
    action = str(raw.get("action") or "").strip().casefold()
    if entry is None or action not in ("add", "change", "remove"):
        return None
    edit = {"room": entry["room"], "action": action, "keep": True}
    if action in ("change", "remove"):
        try:
            edit["index"] = int(raw.get("index"))
        except (TypeError, ValueError):
            return None
        if not 0 <= edit["index"] < len(entry["openings"]):
            return None
        edit["was"] = entry["openings"][edit["index"]]
    if action in ("add", "change"):
        opening = clean_opening(raw.get("opening"), entry, partial=action == "change")
        if not opening:
            return None
        edit["opening"] = opening
    return edit


def clean_opening(raw: Any, room: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    """v163: an opening as Deepy wrote it, checked against its room: a known wall and kind, sizes within the wall. partial: only the
    fields given (a change)."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, Any] = {}
    wall = str(raw.get("wall") or "").strip().casefold()
    if wall in ("back", "front", "left", "right"):
        out["wall"] = wall
    elif not partial:
        return {}
    kind = str(raw.get("kind") or "").strip().casefold()
    if kind:
        out["kind"] = "window" if kind.startswith(("win", "glass")) else "passage" if kind.startswith(("pass", "open", "arch")) else "door"
    elif not partial:
        out["kind"] = "door"
    length = room["lengths"].get(out.get("wall") or wall, max(room["lengths"].values()))
    height = float(room.get("height") or 2.6)
    for key, low, high in (("start", 0.0, length), ("width", 0.3, length), ("sill", 0.0, height - 0.3), ("top", 0.3, height)):
        try:
            if raw.get(key) is not None:
                out[key] = round(min(high, max(low, float(str(raw[key]).replace(",", ".")))), 3)
        except (TypeError, ValueError):
            pass
    style = str(raw.get("style") or "").strip().casefold() if not isinstance(raw.get("style"), dict) else ""
    if style in ("sliding", "folding", "double", "garage"):
        out["style"] = style
        if style == "double":
            out["double"] = True
    if "start" in out and "width" in out and out["start"] + out["width"] > length:
        out["start"] = round(max(0.0, length - out["width"]), 3)
    return out


def mirror_opening(opening: dict[str, Any], room: dict[str, Any], other: dict[str, Any]) -> dict[str, Any]:
    """v163: an opening of a room's wall, as the neighbour behind that wall has it on its own wall (the opposite one): the same place
    on the ground, measured from that wall's left end seen from inside the neighbour."""
    wall = opening.get("wall")
    try:
        start, width = float(opening.get("start") or 0.0), float(opening.get("width") or 0.9)
    except (TypeError, ValueError):
        return {}
    cx, cz, w, d = room["centre"][0], room["centre"][1], room["width"], room["depth"]
    if wall == "back":
        a, b = cx - w / 2 + start, cx - w / 2 + start + width
    elif wall == "front":
        a, b = cx + w / 2 - start - width, cx + w / 2 - start
    elif wall == "left":
        a, b = cz + d / 2 - start - width, cz + d / 2 - start
    elif wall == "right":
        a, b = cz - d / 2 + start, cz - d / 2 + start + width
    else:
        return {}
    ox, oz, ow, od = other["centre"][0], other["centre"][1], other["width"], other["depth"]
    opposite = {"back": "front", "front": "back", "left": "right", "right": "left"}[wall]
    low, high = (ox - ow / 2, ox + ow / 2) if opposite in ("back", "front") else (oz - od / 2, oz + od / 2)
    a, b = max(a, low), min(b, high)
    if b - a < 0.3:
        return {}
    start_there = {"back": a - (ox - ow / 2), "front": (ox + ow / 2) - b, "left": (oz + od / 2) - b, "right": a - (oz - od / 2)}[opposite]
    twin = {key: value for key, value in opening.items() if key in ("kind", "sill", "top", "style", "double")}
    twin.update({"wall": opposite, "start": round(max(0.0, start_there), 3), "width": round(b - a, 3), "twin": True})
    return twin


def free_spot(width: float, depth: float, w: float, d: float, taken: list[tuple[float, float, float, float, float]]) -> tuple[float, float, float]:
    """v157: where a new piece of w × d fits in a room of width × depth (its middle at 0, 0) without covering what is there (x, z, w, d,
    turn): against a wall, facing in, if there is a free stretch; else the freest spot. Returns (x, z, turn in degrees)."""
    boxes = []
    for x, z, bw, bd, turn in taken:
        if round(abs(turn)) % 180 == 90:
            bw, bd = bd, bw
        boxes.append((x - bw / 2, z - bd / 2, x + bw / 2, z + bd / 2))

    def clash(x0, z0, x1, z1):
        return sum(max(0.0, min(x1, b[2]) - max(x0, b[0])) * max(0.0, min(z1, b[3]) - max(z0, b[1])) for b in boxes)

    margin, step, best = 0.05, 0.1, None
    for turn in (0.0, 180.0, 90.0, 270.0):
        pw, pd = (d, w) if turn in (90.0, 270.0) else (w, d)
        if pw > width - 2 * margin or pd > depth - 2 * margin:
            continue
        xs = [-width / 2 + margin + pw / 2 + i * step for i in range(int((width - 2 * margin - pw) / step) + 1)]
        zs = [-depth / 2 + margin + pd / 2 + i * step for i in range(int((depth - 2 * margin - pd) / step) + 1)]
        for x in xs:
            for z in zs:
                # turn 0 faces +z: its back on the far wall (-z); 180 back on +z; 90 back on -x; 270 back on +x
                wall_gap = {0.0: z - pd / 2 + depth / 2, 180.0: depth / 2 - z - pd / 2, 90.0: x - pw / 2 + width / 2, 270.0: width / 2 - x - pw / 2}[turn]
                score = clash(x - pw / 2, z - pd / 2, x + pw / 2, z + pd / 2) * 100 + wall_gap + 0.01 * math.hypot(x, z)
                if best is None or score < best[0]:
                    best = (score, x, z, turn)
    if best is None:
        return 0.0, 0.0, 0.0
    return round(best[1], 3), round(best[2], 3), best[3]


def stack_small(placed: list[dict[str, Any]], walls: dict[str, Any], openings: dict[str, list[dict[str, float]]], height: float) -> None:
    """Small things Deepy left on the floor that stand on something: a lamp over a bedside table goes on its top, a pot beside a window
    goes on the sill. Only things lower than 60 cm that are lamps, plants or plain boxes, and only when their bottom is still at 0."""
    for item in placed:
        if item.get("shape") not in ("lamp", "plant", "monitor", None, "") or item["size"]["h"] >= 0.6 or item["position"][1] > 0.001:
            continue
        x, _, z = item["position"]
        host = None
        for other in placed:
            if other is item or other.get("shape") not in HOSTS:
                continue
            quarter = round(other["rotation"][1] / 90) % 2 == 1
            half_w, half_d = (other["size"]["d"], other["size"]["w"]) if quarter else (other["size"]["w"], other["size"]["d"])
            top = other["position"][1] + other["size"]["h"]
            if abs(x - other["position"][0]) <= half_w / 2 + 0.05 and abs(z - other["position"][2]) <= half_d / 2 + 0.05 and top + item["size"]["h"] <= height:
                if host is None or top > host:
                    host = top
        if host is not None:
            item["position"][1] = round(host, 3)
            continue
        for name, wall in walls.items():  # beside a window: on its sill
            x0, z0 = wall["point"](0.0)
            x1, z1 = wall["point"](wall["length"])
            along = ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / max(wall["length"], 1e-6)
            inward = (x - x0) * wall["inward"][0] + (z - z0) * wall["inward"][1]
            sill = next((gap["sill"] for gap in openings.get(name, []) if gap["kind"] == "window" and gap["sill"] > 0.3
                         and gap["start"] - 0.05 <= along <= gap["end"] + 0.05), None)
            if sill is not None and -0.05 <= inward <= 0.5 and sill + item["size"]["h"] <= height:
                item["position"][1] = round(sill, 3)
                break


# v107: a whole house from a floor plan -------------------------------------------------------------------------------------------------------
# Deepy reads the plan (and its measurements) into a list of rooms, each the inner rectangle of a room in metres, and the doors and windows as
# points on the walls; the plugin builds every room with room_objects, joined where the plan joins them, each door cut in both rooms' walls.
HOUSE_PROMPT = (
    "Picture 1 is a floor plan of a home seen from above. Read it and write the home as JSON alone, like this:\n"
    '{"height": 2.6, "rooms": [{"room": "Living room", "box": [120, 80, 560, 410], "size": [4.88, 3.05]}, {"room": "Corridor", "box": [560, 300, 640, 700]}, ...], '
    '"openings": [{"kind": "door", "at": [560, 210], "width": 0.8}, {"kind": "window", "at": [300, 80], "width": 1.5}, ...]}\n'
    "For each room: \"box\" is where its inside (wall to wall, without the walls) is in the picture, as [left, top, right, bottom] in "
    "thousandths of the picture's width and height (0 to 1000); \"size\" is the size written on the plan for it, in METRES, the width "
    "across the picture first and then the depth down the picture (a plan's label may give them the other way round: match the longer "
    "number to the room's longer side in the picture). Measurements in feet and inches are turned into metres: 1 foot = 0.3048 m, 1 inch "
    "= 0.0254 m, so 12'-0\" = 3.66 and 7'-6\" = 2.29. Leave \"size\" out for a room with no size written; a room with its area written "
    "(\"S = 12,50 m2\", \"Sup. útil 25,4 m²\") gets \"area\": 12.5. If the plan has dimension lines (a line with ticks or arrows at its ends "
    "and a measurement on it) write the longest few as \"dimensions\": [{\"from\": [x, y], \"to\": [x, y], \"metres\": 4.25}, ...] in "
    "thousandths (centimetres written as 425 are 4.25 m; millimetres 4250 are 4.25 m), and a scale bar as \"scale_bar\": {\"from\": "
    "[x, y], \"to\": [x, y], \"metres\": 5}. Read the levels written in a room (\"+0.45\", \"-0.60\", \"N.P.T. +0,30\", \"±0.00\", or a "
    "few steps up or down into it) as \"floor_level\": its floor's height in metres above the storey's main floor (0 when level). Every room, corridor, landing, "
    "stairs, bathroom, closet and laundry gets its box. A room that is not a rectangle is written as two or three rectangles named "
    "\"<name> 1\", \"<name> 2\", touching each other, with an opening of kind \"passage\" where they meet. An open-plan space (a kitchen, a dining "
    "area and a living area with no wall between them) is one rectangle per area, touching each other exactly where the areas meet and "
    "following the walls drawn around it: the sides with no wall drawn are left open. Openings: every door (kind "
    "\"door\"), every opening without a door (kind \"passage\") and every window (kind \"window\"), each as \"at\", the point in its "
    "middle on the wall line, in thousandths like the boxes, and its width in metres; a door that is not a single leaf also gets "
    "\"style\": \"double\", \"sliding\" (a pocket door too), \"folding\" or \"garage\". A window is thin lines across the wall (no gap, no "
    "arc); a door is a gap with a leaf and its swing arc; a glass door to a terrace (window lines with an arc) is a door. "
    "An office or a shop has glass too: a glass partition between two rooms (a thin double line, often with small ticks along it, "
    "or labelled glass, vidre, vidrio, mampara, glazing) is not a wall: write it as an opening of kind \"glass\" at its middle, as wide as "
    "it runs; big windows of many small panes (industrial, factory or loft windows, or a façade labelled with large windows) are "
    "kind \"window\" with \"panes\": \"grid\", and with \"sill\": 0 when they reach the floor. A box with an X or crossed lines along "
    "a wall is storage: a shelf (a filing cabinet, arxivador, archivador: a cabinet named so; a server rack: a cabinet named so). "
    "Name the rooms in {language}, as the plan names "
    "them. Furniture: every piece of furniture and fixture drawn on the plan, in \"items\": [{\"what\": \"double bed\", \"shape\": \"bed\", "
    "\"box\": [left, top, right, bottom], \"faces\": \"down\"}, ...], where shape is one of: chair, armchair, sofa, stool, bench, table, desk, bed, "
    "nightstand, wardrobe, cabinet, shelf, counter, fridge, toilet, sink, bathtub, shower, tv, lamp, plant, rug, pouf, car, stairs, stairs_down, column, "
    "tree, shrub, hedge, pool, fence, monitor (a computer screen on a desk), pendant (a light hanging from the ceiling) (a kitchen island or "
    "worktop is a counter, a low built-in a cabinet, a pantry, a wall oven or any tall unit a wardrobe, a closet's rail a wardrobe, a banquette a bench, a fireplace a cabinet); box "
    "is the piece's outline in thousandths like the rooms; faces is the side of the picture its front looks to (\"up\", \"down\", \"left\" "
    "or \"right\": a bed's front is its foot, a sofa's and a chair's the side you sit facing, a cabinet's its doors, a toilet's the bowl). "
    "Stairs are drawn as a row of parallel treads, often with an arrow and UP or DN: each straight flight is an item of its own, its box "
    "the treads' outline; a flight going up from this floor (UP, SUBE, PUJA, or the arrow starting on it) is shape \"stairs\" with "
    "\"faces\" the side of the picture the arrow points to (the way you walk up) and \"steps\" the number of treads you count; when a "
    "staircase turns (an L or a U, flights with a landing between), each flight also gets \"flight\": 1 for the one where the arrow and UP "
    "start, 2 for the next one up, and so on; a flight "
    "marked DN, DOWN, BAJA or BAIXA, or drawn dashed past a cut line, is the stairs from the storey below seen from above: shape "
    "\"stairs_down\". A stair's landing is part of the stairs' room, not an item. Dashed lines are things overhead (upper cabinets, a beam, "
    "the floor above): never walls. A small filled square or circle standing alone or on a grid line is a column (shape \"column\"). "
    "Tags are labels, not things: a number in a circle (a door's), in a hexagon (a window type), in a small box (a room's number), in a "
    "triangle (a wall type); so are view and section marks (a diamond or circle with a code, a dash-dot cut line with arrows at its "
    "ends): write none of them as items. A wall can be drawn filled with any pattern (hatching, brick lines, crosses, dots) between its "
    "two lines: it is a wall all the same. "
    "Read every word written on the plan and keep it: each label of a thing (TV, FIREPLACE, REF, FRZ, DW, PANTRY, LOCKERS, BANQUETTE, "
    "SHELVES, LINEN, BUILT-IN, WINE FRIDGE, COFFEE, W, D, C, CNTP…) is an item with that name in \"what\" and the shape it is (REF and FRZ "
    "a fridge, DW a cabinet, W a washing machine and D a dryer: cabinets, C a cabinet, CNTP a counter, a range or cooker a counter, TV a tv, "
    "FIREPLACE a cabinet; MW, a microwave, and a hood over the cooker are not items), and every fixture drawn as a symbol is an item too: toilet, washbasin (sink), bathtub, "
    "shower, kitchen sink. Use the outline drawn for it, not a guess. "
    "Also say which storey the plan is, as \"storey\": \"basement\", \"ground\" (the one with the entrance), \"upper\" or "
    "\"second\" or \"attic\" (read its title and its stairs: a basement's stairs only go up). A space open to the sky (a patio, "
    "a terrace, a balcony, a deck, a porch, a courtyard, a garden) is a room too, with \"outdoor\": true; a garage, a shed, a storeroom "
    "or a boiler room is an ordinary room, and a garage's wide door is a door with \"style\": \"garage\". An outdoor room also gets "
    "\"ground\": \"grass\", \"paving\", \"deck\", \"gravel\", \"sand\" or \"water\", from how its floor is drawn (a lawn's short strokes, a "
    "tiles' grid, a deck's planks, gravel's dots). A space drawn crossed and marked OPEN TO BELOW, VOID, DOUBLE HEIGHT or a light well "
    "(PATIO DE LUCES, CEL OBERT) seen from an upper storey is a room with \"void\": true (no floor). Draw the garden too when the plan "
    "shows it: each tree (a big scalloped or spoked circle; its box the crown), shrub, hedge, pool (its box the water), fence or plot wall "
    "(\"fence\") and car is an item; a gate is a door. In a flat, the building's landing, lift and common stairs around it are rooms when "
    "drawn; a small crossed box (a shaft, a duct, a flue) is a column; the plot line (dash-dot, PL) is not a wall. A room under a sloped roof (an "
    "attic: the plan shows the ridge as a dash-dot line, dashed headroom lines such as \"h = 1.50\", or the title says attic, loft, "
    "bajo cubierta, sotateulada, golfes) gets \"roof\": \"gable\" (two slopes meeting at the ridge) with \"ridge\": \"x\" when the ridge "
    "runs across the picture (left to right) or \"z\" when it runs up and down, or \"roof\": \"shed\" (one slope) with \"low\": the side "
    "of the picture where it comes down (\"up\", \"down\", \"left\" or \"right\"); add \"knee\", the height of its low walls in metres, and "
    "\"pitch\" in degrees, when written (35% is 19 degrees). Reply with the JSON object alone, no words before or after it.")


PLUGIN_DIR = Path(__file__).resolve().parent
LEGEND_PICTURE = PLUGIN_DIR / "legend" / "plan_legend.png"
LEGEND_TEXT = PLUGIN_DIR / "legend" / "plan_legend.txt"
LEGEND_OUTSIDE = PLUGIN_DIR / "legend" / "plan_legend_outside.png"  # v123: gardens, patios, voids, flats


CUBICASA_WEIGHTS = PLUGIN_DIR / "cubicasa" / "model_best_val_loss_var.pkl"  # v140; v153: moved out of the plugin (use_models_folder)


def use_models_folder(folder: Path) -> Path:
    """v153: the trained models the plan reading downloads (CubiCasa5K, the RT-DETR, the furniture YOLO) live in the settings'
    models folder, beside Difix, not in the plugin's folder: copying a new version of the plugin over the old one (or deleting the
    old one first) lost them, and the user had to download them again each time. Any still in the plugin's folder (an older version
    put them there) is moved over."""
    import shutil
    global CUBICASA_WEIGHTS, FURNITURE_WEIGHTS, STRUCTURE_WEIGHTS
    folder = Path(folder)
    for key, entry in weights_module.PLAN_MODELS.items():
        old, new = PLUGIN_DIR / entry["path"], folder / entry["path"]
        try:
            if old.is_file() and old.stat().st_size >= weights_module.SMALLEST and not new.is_file():
                new.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(old), str(new))
                print(f"[Previs 3D] {entry['label']} moved out of the plugin's folder, to {new}")
        except OSError as error:
            print(f"[Previs 3D] {entry['label']} could not be moved to {new}: {error}")
    CUBICASA_WEIGHTS = folder / weights_module.PLAN_MODELS["cubicasa"]["path"]
    FURNITURE_WEIGHTS = folder / weights_module.PLAN_MODELS["furniture"]["path"]
    STRUCTURE_WEIGHTS = folder / weights_module.PLAN_MODELS["structure"]["path"]
    return folder
CUBICASA_ROOMS = ["background", "outdoor", "wall", "kitchen", "living room", "bedroom", "bath", "entry", "railing", "storage", "garage", "undefined"]
CUBICASA_ICONS = ["none", "window", "door", "closet", "appliance", "toilet", "sink", "sauna bench", "fireplace", "bathtub", "chimney"]
_cubicasa_lock = threading.Lock()
_cubicasa_model: list[Any] = []


def cubicasa_available() -> bool:
    return CUBICASA_WEIGHTS.is_file()


def cubicasa_read(path: Path, long_side: int = 1024) -> dict[str, Any] | None:
    """v140: CubiCasa5K's reading of a plan (a network trained on 5000 annotated plans): per pixel, what it is (wall, kitchen,
    living room, bedroom, bath, entry, outdoor...) and which symbol (window, door, closet, appliance, toilet, sink, bathtub,
    fireplace), at about 1024 pixels (the size it was trained at; larger reads worse), averaged over the plan turned four ways.
    None without its weights or on any failure (the plugin then reads as before)."""
    if not cubicasa_available():
        return None
    path = readable_plan(path)  # v211
    try:
        import cv2
        import numpy as np
        import torch
        import torch.nn.functional as F
        from .cubicasa.net import hg_furukawa_original
        with _cubicasa_lock:
            if not _cubicasa_model:
                model = hg_furukawa_original(n_classes=51)
                model.conv4_ = torch.nn.Conv2d(256, 44, bias=True, kernel_size=1)
                model.upsample = torch.nn.ConvTranspose2d(44, 44, kernel_size=4, stride=4)
                checkpoint = torch.load(str(CUBICASA_WEIGHTS), map_location="cpu", weights_only=False)
                model.load_state_dict(checkpoint["model_state"] if isinstance(checkpoint, dict) and "model_state" in checkpoint else checkpoint)
                model.eval()
                _cubicasa_model.append(model)
            model = _cubicasa_model[0]
            picture = read_picture(path, colour=True)
            if picture is None:
                return None
            picture = cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
            h, w = picture.shape[:2]
            scale = long_side / max(h, w)
            size = (max(4, int(w * scale) // 4 * 4), max(4, int(h * scale) // 4 * 4))
            small = cv2.resize(picture, size, interpolation=cv2.INTER_AREA)
            device = "cuda" if torch.cuda.is_available() else "cpu"
            model.to(device)
            x = torch.tensor(np.moveaxis(2 * (small / 255.0) - 1, -1, 0)[None].astype(np.float32), device=device)
            rooms = torch.zeros((12, size[1], size[0]), device=device)
            icons = torch.zeros((11, size[1], size[0]), device=device)
            with torch.no_grad():
                for turns in range(4):
                    pred = model(torch.rot90(x, turns, dims=(2, 3)))
                    pred = torch.rot90(pred, -turns, dims=(2, 3))
                    pred = F.interpolate(pred, size=(size[1], size[0]), mode="bilinear", align_corners=True)[0]
                    rooms += F.softmax(pred[21:33], 0)
                    icons += F.softmax(pred[33:44], 0)
            out = {"rooms": rooms.argmax(0).byte().cpu().numpy(), "icons": icons.argmax(0).byte().cpu().numpy(), "scale": size[0] / w}
            if device == "cuda":
                model.to("cpu")
                torch.cuda.empty_cache()
        return out
    except Exception:
        traceback.print_exc()
        return None


def cubicasa_walls(cc: dict[str, Any], shape: tuple[int, int]) -> Any:
    """v140: CubiCasa's walls (with its windows and railings, which a room grows up to as to a wall) at the size of the plugin's own
    wall layer."""
    import cv2
    import numpy as np
    walls = ((cc["rooms"] == 2) | (cc["rooms"] == 8) | (cc["icons"] == 1)).astype(np.uint8)
    return cv2.resize(walls, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST)


def cubicasa_openings(cc: dict[str, Any], metres_per_pixel: float) -> list[dict[str, Any]]:
    """v140: the doors and windows CubiCasa found, each where it is drawn: its middle and its length along the wall, in the plan's
    metres."""
    import cv2
    import numpy as np
    k = metres_per_pixel / cc["scale"]  # metres per pixel of CubiCasa's map
    out = []
    for code, kind in ((2, "door"), (1, "window")):
        mask = (cc["icons"] == code).astype(np.uint8)
        count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, connectivity=8)
        for index in range(1, count):
            x, y, w, h, area = stats[index]
            length = max(w, h) * k
            if area < 6 or length < (0.45 if kind == "door" else 0.35) or length > 6.0:
                continue
            out.append({"kind": kind, "x": round(float(centres[index][0]) * k, 3), "z": round(float(centres[index][1]) * k, 3), "width": round(length, 3),
                        "cubicasa": True})
    return out


def cubicasa_items(cc: dict[str, Any], metres_per_pixel: float) -> list[dict[str, Any]]:
    """v140: the fixtures CubiCasa found (closets, appliances, toilets, sinks, bathtubs, fireplaces) as pieces of the house."""
    import cv2
    import numpy as np
    k = metres_per_pixel / cc["scale"]
    shapes = {3: ("closet", "wardrobe"), 4: ("appliance", "cabinet"), 5: ("toilet", "toilet"), 6: ("sink", "sink"), 8: ("fireplace", "cabinet"),
              9: ("bathtub", "bathtub")}
    out = []
    for code, (what, shape) in shapes.items():
        mask = cv2.morphologyEx((cc["icons"] == code).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        for index in range(1, count):
            x, y, w, h, area = stats[index]
            if w * k < 0.25 or h * k < 0.25 or area < 0.3 * w * h:
                continue
            if shape == "wardrobe" and min(w, h) * k < 0.45:
                shape_here = "cabinet"
            else:
                shape_here = shape
            out.append({"what": what, "shape": shape_here, "x": round(x * k, 3), "z": round(y * k, 3), "width": round(w * k, 3), "depth": round(h * k, 3),
                        "faces": "down", "spin": 0.0, "cubicasa": True})
    return out


FURNITURE_WEIGHTS = PLUGIN_DIR / "furniture" / "yolov8_best.pt"  # v141: put there by the user (see furniture/README.txt)
# what the detector names -> (the plugin's shape, its name, the least confidence taken: its "table" often is a cabinet or a label)
FURNITURE_CLASSES = {"table": ("table", "table", 0.5), "chair": ("chair", "chair", 0.35), "bed": ("bed", "bed", 0.35), "sofa": ("sofa", "sofa", 0.35),
                     "toilet": ("toilet", "toilet", 0.3), "sink": ("sink", "sink", 0.3), "bathtub": ("bathtub", "bathtub", 0.3),
                     "stove": ("counter", "cooker", 0.35), "refrigerator": ("fridge", "fridge", 0.35), "wardrobe": ("wardrobe", "wardrobe", 0.4),
                     "tv": ("tv", "TV", 0.4), "desk": ("desk", "desk", 0.4), "washingmachine": ("cabinet", "washing machine", 0.35),
                     "cupboard": ("cabinet", "cupboard", 0.4)}
_furniture_model: list[Any] = []


def _has_ultralytics() -> bool:
    """v143: whether Ultralytics (which the two detectors need) is installed, without importing it (that takes seconds)."""
    import importlib.util
    try:
        return importlib.util.find_spec("ultralytics") is not None
    except (ImportError, ValueError):
        return False


def furniture_available() -> bool:
    if not FURNITURE_WEIGHTS.is_file():
        return False
    try:
        import ultralytics  # noqa: F401  (WanGP installs it)
        return True
    except Exception:
        return False


def furniture_detect(path: Path) -> list[dict[str, Any]] | None:
    """v141: the furniture a detector trained on floor plans sees (a YOLOv8 of the FYP-Floorplan project), as boxes in the plan's
    pixels: [{"label", "conf", "box": [x0, y0, x1, y1]}]. At 640 pixels, as it was trained. None without it or on any failure."""
    if not furniture_available():
        return None
    path = readable_plan(path)  # v211
    try:
        from ultralytics import YOLO
        with _cubicasa_lock:
            if not _furniture_model:
                _furniture_model.append(YOLO(str(FURNITURE_WEIGHTS)))
            model = _furniture_model[0]
            picture = read_picture(path, colour=True)  # v154: any picture the user gives (BGR, as Ultralytics takes an array)
            result = model.predict(picture if picture is not None else str(path), imgsz=640, conf=0.25, verbose=False)[0]
        names = result.names
        return [{"label": names[int(c)], "conf": float(p), "box": [float(v) for v in b]}
                for b, c, p in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist())]
    except Exception:
        traceback.print_exc()
        return None


SAME_KIND = {"sofa": ("sofa", "armchair", "bench", "pouf"), "chair": ("chair", "stool", "armchair"), "table": ("table", "desk"),
             "desk": ("desk", "table"), "bed": ("bed",), "toilet": ("toilet",), "sink": ("sink",), "bathtub": ("bathtub", "shower"),
             "counter": ("counter",), "fridge": ("fridge",), "wardrobe": ("wardrobe", "cabinet", "shelf"), "tv": ("tv", "cabinet"),
             "cabinet": ("cabinet", "wardrobe", "shelf", "counter", "fridge")}


def merge_furniture(house: dict[str, Any], detections: list[dict[str, Any]] | None) -> dict[str, Any]:
    """v141: Deepy's furniture where the detector sees it (a piece of the same kind within half a metre takes the detector's box,
    keeping Deepy's name and facing), and what Deepy did not see added. A "table" over another piece (a cabinet, a label) is left."""
    image = house.get("plan_image") or {}
    if not detections or not image.get("metres_per_pixel"):
        return house
    mpp = float(image["metres_per_pixel"])
    items = [dict(item) for item in house.get("items") or []]
    moved = added = 0
    taken: set[int] = set()
    for found in sorted(detections, key=lambda entry: -entry["conf"]):
        kind = FURNITURE_CLASSES.get(found["label"])
        if not kind or found["conf"] < kind[2]:
            continue
        shape, what, _ = kind
        x0, y0, x1, y1 = (value * mpp for value in found["box"])
        box = {"x": round(x0, 3), "z": round(y0, 3), "width": round(x1 - x0, 3), "depth": round(y1 - y0, 3)}
        if box["width"] < 0.2 or box["depth"] < 0.2 or box["width"] > 6 or box["depth"] > 6:
            continue
        if shape == "sofa" and max(box["width"], box["depth"]) < 1.2:
            shape, what = "armchair", "armchair"
        cx, cz = x0 + box["width"] / 2, y0 + box["depth"] / 2
        def near(item):
            ix, iz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
            return max(abs(ix - cx) - (item["width"] + box["width"]) / 2, abs(iz - cz) - (item["depth"] + box["depth"]) / 2)
        same = [(near(item), index) for index, item in enumerate(items)
                if index not in taken and (item.get("shape") or "") in SAME_KIND.get(shape, (shape,)) and near(item) <= 0.5]
        if same:
            index = min(same)[1]
            items[index].update(box)
            taken.add(index)
            moved += 1
            continue
        if shape == "table" and any(box_overlap({**box}, item) > 0.3 for item in items):
            continue  # a cabinet, a counter, a label read as a table
        if any(box_overlap({**box}, item) > 0.5 for item in items):
            continue
        items.append({"what": what, "shape": shape, **box, "faces": "down", "spin": 0.0, "detected": True})
        taken.add(len(items) - 1)
        added += 1
    print(f"[Previs 3D] Furniture detector: {moved} of Deepy's pieces set where it sees them, {added} added")
    return {**house, "items": items}


STRUCTURE_WEIGHTS = PLUGIN_DIR / "structure" / "rtdetr_l_autoresearch_60ep.pt"  # v142: put there by the user (see structure/README.txt)
STRUCTURE_LEAST = {"wall": 0.3, "door": 0.35, "window": 0.35}  # railings and linkage points are not used (railings: many false ones)
_structure_model: list[Any] = []


def structure_available() -> bool:
    if not STRUCTURE_WEIGHTS.is_file():
        return False
    try:
        import ultralytics  # noqa: F401  (WanGP installs it)
        return True
    except Exception:
        return False


def structure_detect(path: Path) -> list[dict[str, Any]] | None:
    """v142: the walls, doors and windows of a floor plan as boxes in its pixels, by the RT-DETR-L of the Architect-Ant paper (trained on
    CubiCasa5K, at 1024 pixels): [{"label", "conf", "box": [x0, y0, x1, y1]}]. None without it or on any failure."""
    if not structure_available():
        return None
    path = readable_plan(path)  # v211
    try:
        from ultralytics import RTDETR
        with _cubicasa_lock:
            if not _structure_model:
                _structure_model.append(RTDETR(str(STRUCTURE_WEIGHTS)))
            model = _structure_model[0]
            picture = read_picture(path, colour=True)  # v154: any picture the user gives (BGR, as Ultralytics takes an array)
            result = model.predict(picture if picture is not None else str(path), imgsz=1024, conf=0.25, iou=0.5, verbose=False)[0]
        names = result.names
        found = [{"label": names[int(c)], "conf": float(p), "box": [float(v) for v in b]}
                 for b, c, p in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist())]
        return [entry for entry in found if entry["conf"] >= STRUCTURE_LEAST.get(entry["label"], 2.0)]
    except Exception:
        traceback.print_exc()
        return None


def structure_walls(found: list[dict[str, Any]], shape: tuple[int, int], size: tuple[int, int], other: Any = None) -> Any:
    """v142: the detector's walls and windows (a room grows up to a window as to a wall) as a layer at the size of the plugin's own wall
    layer, with CubiCasa's walls added when there are both."""
    import numpy as np
    walls = np.zeros(shape, np.uint8)
    kx, ky = shape[1] / size[0], shape[0] / size[1]
    for entry in found:
        if entry["label"] in ("wall", "window"):
            x0, y0, x1, y1 = entry["box"]
            walls[max(0, int(y0 * ky)):int(math.ceil(y1 * ky)), max(0, int(x0 * kx)):int(math.ceil(x1 * kx))] = 1
    return walls | other if other is not None else walls


def models_on_drawing(model: Any, drawn: Any, picture: Path | None = None) -> Any:
    """v147: the walls CubiCasa and the RT-DETR find, kept only where the plan draws a wall too (within a few pixels). The models alone
    put walls where there are none: the RT-DETR boxes a wall as a rectangle, and two stubs in line (a corner each side of an open kitchen)
    became one wall across the room; CubiCasa learnt from flats where a kitchen and a living room are walled apart. A wall the models
    find and the drawing has is surely one; what only the drawing has (a thick piece of furniture) is still left out, as before.
    picture: where to save what each gave (black: kept; red: only the models, left out; grey: only the drawing), to see why."""
    import cv2
    import numpy as np
    reach = max(2, int(round(max(model.shape) / 250)))
    near = cv2.dilate((drawn > 0).astype(np.uint8), np.ones((2 * reach + 1, 2 * reach + 1), np.uint8))
    kept = ((model > 0) & (near > 0)).astype(np.uint8)
    dropped = int(((model > 0) & (near == 0)).sum())
    if dropped:
        print(f"[Previs 3D] Plan walls: {dropped} pixels of the models' walls left out, the plan draws no wall there "
              f"({100 * dropped / max(1, int((model > 0).sum())):.0f} % of theirs)")
    if picture is not None:
        try:
            picture.parent.mkdir(parents=True, exist_ok=True)
            view = np.full(model.shape + (3,), 255, np.uint8)
            view[(drawn > 0) & (kept == 0)] = (200, 200, 200)
            view[(model > 0) & (kept == 0)] = (40, 40, 230)  # BGR: red
            view[kept > 0] = (0, 0, 0)
            cv2.imwrite(str(picture), view)
        except Exception:
            traceback.print_exc()
    return kept


def structure_openings(found: list[dict[str, Any]], metres_per_pixel: float) -> list[dict[str, Any]]:
    """v142: the detector's doors and windows, each where it is drawn: its middle and its length along the wall, in metres."""
    boxes = [[entry["label"], entry["conf"], [value * metres_per_pixel for value in entry["box"]]] for entry in found
             if entry["label"] in ("door", "window")]
    # the detector often cuts a long window (or one boxed twice) into pieces along its wall: pieces of one kind that line up across
    # the wall and touch or overlap along it are one opening (a door only with a door boxed twice over it)
    merged = True
    while merged:
        merged = False
        for one in boxes:
            for two in boxes:
                if one is two or one[0] != two[0]:
                    continue
                a, b = one[2], two[2]
                along_x = (a[2] - a[0]) >= (a[3] - a[1]) and (b[2] - b[0]) >= (b[3] - b[1])
                along_z = (a[2] - a[0]) <= (a[3] - a[1]) and (b[2] - b[0]) <= (b[3] - b[1])
                gap = 0.15 if one[0] == "window" else -0.2
                if along_x:
                    joined = abs((a[1] + a[3]) - (b[1] + b[3])) / 2 < 0.2 and max(a[0], b[0]) - min(a[2], b[2]) < gap
                elif along_z:
                    joined = abs((a[0] + a[2]) - (b[0] + b[2])) / 2 < 0.2 and max(a[1], b[1]) - min(a[3], b[3]) < gap
                else:
                    joined = False
                if joined:
                    one[2] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    one[1] = max(one[1], two[1])
                    boxes.remove(two)
                    merged = True
                    break
            if merged:
                break
    out = []
    for label, conf, (x0, y0, x1, y1) in boxes:
        entry = {"label": label, "conf": conf}
        length = max(x1 - x0, y1 - y0)
        if length < (0.45 if entry["label"] == "door" else 0.35) or length > 6.0:
            continue
        out.append({"kind": entry["label"], "x": round((x0 + x1) / 2, 3), "z": round((y0 + y1) / 2, 3), "width": round(length, 3),
                    "structure": True, "conf": round(entry["conf"], 2)})
    return out


def merge_cubicasa(house: dict[str, Any], cc: dict[str, Any] | None, found: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """v140: CubiCasa's doors and windows instead of Deepy's (where they are drawn; Deepy's openings without a door it does not
    draw are kept), and its fixtures that Deepy left out. v142: with the structure detector, its doors and windows first, and
    CubiCasa's only where it saw none."""
    image = house.get("plan_image") or {}
    if (not cc and not found) or not image.get("metres_per_pixel"):
        return house
    mpp = float(image["metres_per_pixel"])
    openings = structure_openings(found, mpp) if found else []
    if cc:
        openings += [other for other in cubicasa_openings(cc, mpp)
                     if not any(math.hypot(other["x"] - mine["x"], other["z"] - mine["z"]) < 0.6 for mine in openings)]
    if len(openings) >= 3:
        kept = [opening for opening in house.get("openings") or [] if opening["kind"] == "passage"
                and not any(math.hypot(opening["x"] - other["x"], opening["z"] - other["z"]) < 0.8 for other in openings)]
        house = {**house, "openings": openings + kept}
    extra = [item for item in (cubicasa_items(cc, mpp) if cc else []) if not any(box_overlap(item, other) > 0.3 for other in house.get("items") or [])]
    if extra:
        house = {**house, "items": (house.get("items") or []) + extra}
    print(f"[Previs 3D] {'Structure detector' if found else 'CubiCasa'}: {len(openings)} doors and windows, {len(extra)} fixtures Deepy had not")
    return house


def plan_legend(with_picture: bool) -> tuple[str, list[str]]:
    """v118: the key to the symbols of floor plans, given to Deepy with each plan: a sheet of the usual symbols (Picture 2) and a text the
    user can edit (legend/plan_legend.txt), for the symbols of their plans. The plan's own legend, if it has one, wins."""
    words, media = "", []
    if with_picture and LEGEND_PICTURE.is_file():
        media.append(str(LEGEND_PICTURE))
        if LEGEND_OUTSIDE.is_file():
            media.append(str(LEGEND_OUTSIDE))
        which = "Pictures 2 and 3 are" if len(media) == 2 else "Picture 2 is"
        words += (f"\n\n{which} NOT part of the home: legends of the usual floor-plan symbols (indoors; then outside, gardens and flats), "
                  "each with what it is and how to write it in the JSON. Use them to recognise everything drawn on Picture 1 (walls, doors, "
                  "windows, stairs, fixtures, trees, pools, voids...), and read nothing else from them (no rooms, sizes or items). If "
                  "Picture 1 has a legend of its own, that one wins.")
    try:
        text = LEGEND_TEXT.read_text(encoding="utf-8").strip() if LEGEND_TEXT.is_file() else ""
    except OSError:
        text = ""
    lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if lines:
        words += "\n\nHow the symbols of these plans are drawn (written by the user; it wins over the rest):\n" + "\n".join(lines)[:4000]
    return words, media


ZOOM_PROMPT = (
    "Picture 1 is one part of a floor plan of a home, enlarged so that its small drawings can be seen (the plan goes on past its edges). "
    "List every piece of furniture, fixture and fitting drawn in it, as JSON alone, like this:\n"
    '{"items": [{"what": "dining chair", "shape": "chair", "box": [120, 400, 180, 470], "faces": "up"}, ...]}\n'
    "shape is one of: chair, armchair, sofa, stool, bench, table, desk, bed, nightstand, wardrobe, cabinet, shelf, counter, fridge, "
    "toilet, sink, bathtub, shower, tv, lamp, plant, rug, pouf, car, stairs, stairs_down, column, tree, shrub, hedge, pool, fence. box is "
    "the piece's outline: [left, top, right, bottom] in thousandths of Picture 1's width and height (0 to 1000), the part of it inside "
    "Picture 1 when the edge cuts it. faces is the side of the picture its front looks to (up, down, left or right: a chair's the side "
    "you sit facing, a bed's its foot, a cabinet's its doors, a toilet's the bowl). Every one, small ones too: each chair round a table, "
    "each stool at a counter, each nightstand, each fixture of a bathroom and a kitchen (toilet, basin, bath, shower, sink, cooker, "
    "fridge, dishwasher), each label of a thing (REF, DW, W, D, TV...). Not walls, doors, windows, text of room names or sizes, "
    "dimension lines, tags or marks.{legend} Reply with the JSON object alone.")


def plan_tiles(width: int, height: int, edge: int = 900, overlap: float = 0.12, most: int = 3) -> list[tuple[int, int, int, int]]:
    """v127: a plan cut into overlapping parts of about edge pixels: Deepy sees each picture at about 900 pixels (1024 visual tokens), so
    a whole plan of 2000+ pixels loses its chairs and fixtures; each part is seen at its full size."""
    # v138: parts of about 900 pixels, up to 3 x 3 (v137 tried 800 and 4 x 4: no better, twice as long)
    cols, rows = max(1, min(most, round(width / edge))), max(1, min(most, round(height / edge)))
    if cols * rows == 1:
        return []
    tw, th = width / cols, height / rows
    out = []
    for row in range(rows):
        for col in range(cols):
            x0, y0 = max(0, int(col * tw - overlap * tw)), max(0, int(row * th - overlap * th))
            x1, y1 = min(width, int((col + 1) * tw + overlap * tw)), min(height, int((row + 1) * th + overlap * th))
            out.append((x0, y0, x1, y1))
    return out


def merge_zoomed_items(items: list[dict[str, Any]], found: list[tuple[dict[str, Any], tuple[int, int, int, int]]],
                       size: tuple[int, int]) -> list[dict[str, Any]]:
    """v127: the pieces read on the enlarged parts (their boxes turned back to thousandths of the whole plan) put together with those
    read on the whole: a piece seen twice (two parts overlap, or the whole plan and a part) is kept once, from the part where it lies
    furthest from the edge (a piece cut by an edge is seen whole in the next part); the whole plan's reading keeps what no part saw."""
    width, height = size

    def overlap(a, b):
        ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
        return inter / smaller if smaller > 0 else 0.0

    candidates = []
    for entry, (x0, y0, x1, y1) in found:
        try:
            l, t, r, b = (float(value) for value in entry["box"][:4])
        except (KeyError, TypeError, ValueError):
            continue
        l, r = sorted((l, r))
        t, b = sorted((t, b))
        box = [(x0 + l / 1000 * (x1 - x0)) / width * 1000, (y0 + t / 1000 * (y1 - y0)) / height * 1000,
               (x0 + r / 1000 * (x1 - x0)) / width * 1000, (y0 + b / 1000 * (y1 - y0)) / height * 1000]
        if box[2] - box[0] < 1 or box[3] - box[1] < 1:
            continue
        margin = min(l, t, 1000 - r, 1000 - b)  # how far from its part's edge: an edge that is not the plan's own cuts it
        cut = any(edge < 15 and inner for edge, inner in ((l, x0 > 0), (t, y0 > 0), (1000 - r, x1 < width), (1000 - b, y1 < height)))
        candidates.append({**{key: entry[key] for key in ("what", "shape", "faces", "steps", "flight") if key in entry}, "box": box,
                           "_score": margin - (1000 if cut else 0)})
    candidates.sort(key=lambda entry: -entry["_score"])
    kept: list[dict[str, Any]] = []
    for entry in candidates:
        if any(overlap(entry["box"], other["box"]) > 0.5 for other in kept):
            continue
        kept.append(entry)
    for entry in kept:
        entry.pop("_score", None)
    # what the whole plan's reading has and no part saw. v144: a piece the parts saw counts as seen when one of its kind is near (the
    # whole plan's boxes are rough: overlapping was not enough, and the fridge, the freezer and the built-ins came twice)
    reach = 0.08 * max(width, height)
    matched: set[int] = set()
    for item in items:
        box = item.get("box") if isinstance(item, dict) else None
        if not isinstance(box, (list, tuple)) or len(box) < 4:
            continue
        try:
            box = [float(value) for value in box[:4]]
        except (TypeError, ValueError):
            continue
        if any(overlap(box, other["box"]) > 0.3 for other in kept):
            continue
        cx, cy = (box[0] + box[2]) / 2 * width / 1000, (box[1] + box[3]) / 2 * height / 1000
        near = []
        for index, other in enumerate(kept):
            if index in matched or not same_family(item.get("shape"), other.get("shape")):
                continue
            ox, oy = (other["box"][0] + other["box"][2]) / 2 * width / 1000, (other["box"][1] + other["box"][3]) / 2 * height / 1000
            distance = math.hypot(cx - ox, cy - oy)
            if distance <= reach:
                near.append((distance, index))
        if near:
            matched.add(min(near)[1])
            continue
        kept.append(item)
    return kept


FAMILIES = (("chair", "stool"), ("armchair", "sofa", "pouf"), ("table", "desk"), ("bed",), ("nightstand",),
            ("wardrobe", "cabinet", "shelf", "counter", "fridge", "tv"), ("toilet",), ("sink",), ("bathtub", "shower"), ("bench",),
            ("stairs", "stairs_down"), ("column",), ("lamp",), ("plant",), ("rug",), ("car",))


def same_family(a: Any, b: Any) -> bool:
    """v144: two shapes that are the same kind of thing as read off a plan (a cabinet one time is a wardrobe or a fridge the next)."""
    a, b = str(a or "").strip().lower(), str(b or "").strip().lower()
    if a == b:
        return bool(a)
    return any(a in family and b in family for family in FAMILIES)


CHECK_PROMPT = (
    "Picture 1 is a floor plan of a home. Picture 2 is the same plan with what was read from it drawn over it: each room as an orange "
    "outline with its number and name (R1, R2...), each door as a green bar along its wall (D1...), each window as a blue bar (W1...), "
    "each opening without a door as a yellow bar (P1...), and each piece of furniture or fixture as a purple outline with its number "
    "(I1...) and a dot on the side its front looks to.{legend} The reading, as JSON (boxes and points in thousandths of the picture's "
    "width and height, sizes in metres):\n{reading}\n"
    "Check it against Picture 1 the way an architect checks a drawing, one thing after another: does each room's outline run along the "
    "inside faces of its walls; is any room, corridor, closet or stair missing, or one there that is not on the plan; is every door, "
    "window and opening there, of the right kind (a window is thin lines across the wall, a door a gap with a leaf and its arc), and "
    "none extra; are the stairs, the fixtures (toilet, basin, bath, shower, kitchen sink, cooker, fridge) and the furniture all there, "
    "each with its outline and facing; do the written sizes match the plan's labels. Then write the whole reading again, corrected, in "
    "the same JSON form, with every room, opening and item (also those that were right, unchanged), the rooms named in {language}. "
    "Reply with the JSON object alone.")


def house_in_thousandths(house: dict[str, Any], raw: dict[str, Any] | None) -> dict[str, Any]:
    """v121: the house as read (in metres, fitted to the plan) written back the way Deepy writes it: boxes and points in thousandths of the
    plan's picture, with the sizes Deepy read from the labels."""
    image = house["plan_image"]
    mpp, width, height = float(image["metres_per_pixel"]), float(image["width"]), float(image["height"])
    tx = lambda metres: round(metres / mpp / width * 1000)  # noqa: E731
    tz = lambda metres: round(metres / mpp / height * 1000)  # noqa: E731
    sizes = {str(room.get("room") or "").strip().casefold(): room.get("size") for room in (raw or {}).get("rooms") or [] if isinstance(room, dict)}
    rooms = []
    for room in house["rooms"]:
        entry = {"room": room["room"], "box": [tx(room["x"]), tz(room["z"]), tx(room["x"] + room["width"]), tz(room["z"] + room["depth"])]}
        if sizes.get(room["room"].casefold()):
            entry["size"] = sizes[room["room"].casefold()]
        rooms.append(entry)
    openings = [{"kind": opening["kind"], "at": [tx(opening["x"]), tz(opening["z"])], "width": opening["width"],
                 **({"style": opening["style"]} if opening.get("style") else {})} for opening in house["openings"]]
    items = [{"what": item["what"], "shape": item["shape"] or "", "box": [tx(item["x"]), tz(item["z"]), tx(item["x"] + item["width"]), tz(item["z"] + item["depth"])],
              "faces": item["faces"], **({"steps": item["steps"]} if item.get("steps") else {}),
              **({"flight": item["flight"]} if item.get("flight") else {})} for item in house["items"]]
    return {"height": house["height"], "storey": house.get("storey") or (raw or {}).get("storey") or "", "rooms": rooms, "openings": openings, "items": items}


def draw_house_over_plan(plan: Path, house: dict[str, Any], out: Path) -> None:
    """v121: what was read from a plan drawn over it, numbered, for Deepy to check against the plan."""
    from PIL import Image, ImageDraw, ImageFont
    image = house["plan_image"]
    mpp = float(image["metres_per_pixel"])
    with Image.open(plan) as picture:
        canvas = picture.convert("RGB")
    scale = min(1.0, 2000 / max(canvas.size))
    if scale < 1:
        canvas = canvas.resize((int(canvas.width * scale), int(canvas.height * scale)), Image.LANCZOS)
    canvas = Image.blend(canvas, Image.new("RGB", canvas.size, "white"), 0.35)  # the plan paler, the reading on top
    draw = ImageDraw.Draw(canvas)
    k = scale / mpp
    line = max(2, int(max(canvas.size) / 450))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", max(12, int(max(canvas.size) / 75)))
    except OSError:
        font = ImageFont.load_default()
    for number, room in enumerate(house["rooms"], 1):
        box = [room["x"] * k, room["z"] * k, (room["x"] + room["width"]) * k, (room["z"] + room["depth"]) * k]
        draw.rectangle(box, outline=(240, 120, 0), width=line)
        draw.text((box[0] + 2 * line, box[1] + 2 * line), f"R{number} {room['room']}", fill=(200, 90, 0), font=font)
    colours = {"door": ((0, 170, 60), "D"), "window": ((30, 90, 230), "W"), "passage": ((220, 180, 0), "P")}
    counts = {"door": 0, "window": 0, "passage": 0}
    for opening in house["openings"]:
        colour, letter = colours.get(opening["kind"], colours["door"])
        counts[opening["kind"]] = counts.get(opening["kind"], 0) + 1
        x, z, half = opening["x"] * k, opening["z"] * k, opening["width"] * k / 2
        # along the wall it is on: the room side nearest to it
        upright = min(((abs(opening["x"] - side), True) for room in house["rooms"] for side in (room["x"], room["x"] + room["width"])
                       if room["z"] - 0.3 <= opening["z"] <= room["z"] + room["depth"] + 0.3), default=(9e9, False))
        across = min(((abs(opening["z"] - side), False) for room in house["rooms"] for side in (room["z"], room["z"] + room["depth"])
                      if room["x"] - 0.3 <= opening["x"] <= room["x"] + room["width"] + 0.3), default=(9e9, False))
        vertical = upright[0] < across[0]
        ends = [x, z - half, x, z + half] if vertical else [x - half, z, x + half, z]
        draw.line(ends, fill=colour, width=line * 3)
        draw.text((x + 3 * line, z + 3 * line), f"{letter}{counts[opening['kind']]}", fill=colour, font=font)
    for number, item in enumerate(house["items"], 1):
        box = [item["x"] * k, item["z"] * k, (item["x"] + item["width"]) * k, (item["z"] + item["depth"]) * k]
        draw.rectangle(box, outline=(150, 40, 200), width=max(1, line - 1))
        fx, fz = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}.get(item["faces"], (0, 1))
        cx, cz = (box[0] + box[2]) / 2 + fx * (box[2] - box[0]) * 0.4, (box[1] + box[3]) / 2 + fz * (box[3] - box[1]) * 0.4
        draw.ellipse([cx - 2 * line, cz - 2 * line, cx + 2 * line, cz + 2 * line], fill=(150, 40, 200))
        draw.text((box[0] + line, box[3] - line), f"I{number}", fill=(150, 40, 200), font=font, anchor="ld")
    canvas.save(out)


def readable_plan(path: Path) -> Path:
    """v211 (the user's office: a plan drawn light on dark blue, read differently each time): the models that find walls (CubiCasa,
    the structure detector, the furniture detector) and the plugin's own reading of the drawing learnt dark lines on white paper. A
    plan on dark paper is given to them turned into one (the paper taken away, its lines black on white: drawnwalls.light_paper);
    Deepy still sees the plan as it is. The cleaned copy is kept in the system's temporary folder, made again when the plan changes."""
    import hashlib
    import tempfile
    import cv2
    path = Path(path)
    try:
        stat = path.stat()
    except OSError:
        return path
    key = hashlib.sha1(f"{path.resolve()}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8")).hexdigest()[:16]
    cache = Path(tempfile.gettempdir()) / "previs3d_plans"
    clean, light = cache / f"{key}.png", cache / f"{key}.light"
    if clean.is_file():
        return clean
    if light.is_file():
        return path
    picture = read_picture(path, colour=True)
    if picture is None:
        return path
    from . import drawnwalls
    rgb = cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
    turned = drawnwalls.light_paper(rgb)
    cache.mkdir(parents=True, exist_ok=True)
    if turned is rgb:  # light paper: as it is (remembered, so it is not looked at again)
        light.write_text("", encoding="utf-8")
        return path
    cv2.imwrite(str(clean), cv2.cvtColor(turned, cv2.COLOR_RGB2BGR))
    print(f"[Previs 3D] {path.name}: a plan on dark paper, read by the models as black lines on white")
    return clean


def read_picture(path: Path, colour: bool = False) -> Any:
    """v154: a picture the user gave (a plan, a photo), as an array: grey (h, w) or, with colour, BGR (h, w, 3) as OpenCV keeps it.
    Read with Pillow, which turns any mode into these (CMYK and 16-bit from Photoshop, palettes; transparent areas over white, not
    black, so they do not look like walls; turned as the camera's EXIF says), and reads paths with any letters; OpenCV only if Pillow
    cannot. The user's WanGP gave a plan as three channels when asked for grey, and every plan reading broke on it. None if unreadable."""
    import numpy as np
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as opened:
            opened.seek(0)
            image = ImageOps.exif_transpose(opened)
            if image.mode in ("RGBA", "LA", "PA") or (image.mode == "P" and "transparency" in image.info):
                image = image.convert("RGBA")
                white = Image.new("RGBA", image.size, (255, 255, 255, 255))
                image = Image.alpha_composite(white, image)
            if image.mode in ("I;16", "I;16B", "I;16L", "I"):
                image = Image.fromarray((np.asarray(image, dtype=np.float64) / max(1.0, float(np.asarray(image).max())) * 255).astype(np.uint8))
            array = np.asarray(image.convert("RGB" if colour else "L"), dtype=np.uint8)
            return np.ascontiguousarray(array[:, :, ::-1]) if colour else np.ascontiguousarray(array)
    except Exception:
        pass
    import cv2
    array = cv2.imread(str(path), cv2.IMREAD_COLOR if colour else cv2.IMREAD_GRAYSCALE)
    if array is None:
        return None
    if not colour and array.ndim == 3:
        array = cv2.cvtColor(array[:, :, :3], cv2.COLOR_BGR2GRAY)
    if colour and array.ndim == 2:
        array = cv2.cvtColor(array, cv2.COLOR_GRAY2BGR)
    return array


def plan_layers(path: Path) -> tuple[Any, Any, float] | None:
    """v121: a floor plan at about 1600 pixels on its long side, as two layers: "ink", everything drawn darker than the paper (walls of
    any tone or fill, thin lines, text), and the walls, the ink that is thick (thin lines, door arcs, furniture and most text taken
    away, and small leftover blobs too). Walls filled mid-grey or hatched count (v113 kept only the darkest, and lost grey outer walls
    and every stretch with windows). Also the scale from the picture to the layers."""
    import cv2
    import numpy as np
    gray = read_picture(readable_plan(path))  # v211: a plan on dark paper, as black lines on white
    if gray is None:
        return None
    h, w = gray.shape
    scale = min(1.0, 1600 / max(h, w))
    small = cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA) if scale < 1 else gray
    ink = (small < 200).astype(np.uint8)
    if ink.mean() > 0.3:  # paper that is not white (a scan, a photo of a plan): only the darker strokes
        ink = (small < 150).astype(np.uint8)
    k = max(3, int(round(max(small.shape) / 260)))
    closed = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))  # a hatched wall becomes solid
    walls = cv2.morphologyEx(closed, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    # v154: an illustrated plan in colour (wood floors, coloured rooms): its walls are bands of neutral grey, lighter than the darker
    # strokes kept above on paper that is not white. Grey with no colour, darker than the pale floors, and thick, are walls too
    colour = read_picture(readable_plan(path), colour=True)
    if colour is not None and colour.shape[:2] == gray.shape:
        tinted = cv2.resize(colour, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA) if scale < 1 else colour
        hsv = cv2.cvtColor(tinted, cv2.COLOR_BGR2HSV)
        coloured = hsv[..., 1][small < 245]
        if coloured.size and float((coloured > 40).mean()) > 0.15:  # a fair part of the drawing has colour
            neutral = ((hsv[..., 1] < 22) & (small < 214) & (small > 40)).astype(np.uint8)
            band = max(3, int(round(max(small.shape) / 160)))
            walls = walls | cv2.morphologyEx(neutral, cv2.MORPH_OPEN, np.ones((band, band), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(walls, connectivity=8)
    small_blobs = [index for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] < 12 * k * k]
    if small_blobs:
        walls[np.isin(labels, small_blobs)] = 0
    return walls, ink, scale


def plan_walls(path: Path) -> tuple[Any, float] | None:
    """v113: the walls of a floor plan as a mask, and the scale from the picture to the mask (v121: from plan_layers)."""
    layers = plan_layers(path)
    return (layers[0], layers[2]) if layers is not None else None


def _runs(flags: Any) -> list[tuple[int, int]]:
    """The stretches (first, last) where a row of flags is true."""
    out, index = [], 0
    while index < len(flags):
        if flags[index]:
            end = index
            while end + 1 < len(flags) and flags[end + 1]:
                end += 1
            out.append((index, end))
            index = end + 1
        else:
            index += 1
    return out


def _merge_runs(runs: list[tuple[int, int]], gap: int) -> list[tuple[int, int]]:
    """Stretches closer than gap merged into one."""
    out: list[tuple[int, int]] = []
    for run in runs:
        if out and run[0] - out[-1][1] <= gap:
            out[-1] = (out[-1][0], run[1])
        else:
            out.append(run)
    return out


def snap_openings(house: dict[str, Any], layers: tuple[Any, Any, float] | None) -> dict[str, Any]:
    """v121: each door, window and opening put where the plan draws it, with the width it has on the plan. Deepy's point is near; the
    wall through it is found (the thick ink within half a metre), and along it: a door or an opening is the gap in the wall, a window
    the stretch of the wall that is not solid (its glass is paper between two thin lines). Openings it cannot find stay as read."""
    import numpy as np
    image = house.get("plan_image") or {}
    if layers is None or not image.get("metres_per_pixel"):
        return house
    walls, ink, factor = layers
    k = factor / float(image["metres_per_pixel"])  # layer pixels per metre
    height, width = walls.shape
    moved = 0
    for opening in house.get("openings") or []:
        px, pz = opening["x"] * k, opening["z"] * k
        best = None
        for upright in (False, True):  # False: a wall along x (the picture's rows)
            along_p, across_p = (pz, px) if upright else (px, pz)
            limit_along = height if upright else width
            lo, hi = int(max(0, along_p - 4.5 * k)), int(min(limit_along, along_p + 4.5 * k))
            if hi - lo < k:
                continue
            # the wall's band: the lines across, within half a metre, that are wall over much of the 5 m around the point
            a0, a1 = int(max(0, across_p - 0.5 * k)), int(min(width if upright else height, across_p + 0.5 * k))
            strip = walls[lo:hi, a0:a1] if upright else walls[a0:a1, lo:hi]
            cover = strip.mean(axis=0 if upright else 1)
            if cover.size == 0 or cover.max() < 0.25:
                continue
            band = _merge_runs(_runs(cover >= 0.2 * cover.max()), 2)  # its full thickness: where the solid parts of the wall reach
            first, last = min(band, key=lambda run: abs(a0 + (run[0] + run[1]) / 2 - across_p))
            b0, b1 = a0 + first, a0 + last + 1
            if (b1 - b0) > 0.6 * k:
                continue  # not a wall's thickness
            wall_line = (walls[lo:hi, b0:b1].mean(axis=1) if upright else walls[b0:b1, lo:hi].mean(axis=0))
            ink_line = (ink[lo:hi, b0:b1].mean(axis=1) if upright else ink[b0:b1, lo:hi].mean(axis=0))
            gap = (wall_line < 0.25) & (ink_line < 0.35)  # paper across the wall: a door's gap (its leaf is a thin line, mostly away)
            glass = _merge_runs(_runs((ink_line < 0.85) & ~gap), int(0.25 * k))  # thin lines with paper between: glass; mullions merged
            if opening["kind"] == "window":
                found = [(run, 0.4, 8.0) for run in glass]
            else:  # a gap in the wall; a sliding or glass door is drawn like a window
                found = [(run, 0.5, 3.6) for run in _merge_runs(_runs(gap), int(0.05 * k))] + [(run, 0.6, 5.0) for run in glass]
            here = along_p - lo
            for (g0, g1), low, high in found:
                span = (g1 - g0 + 1) / k
                if not (low <= span <= high) or g0 == 0 or g1 == len(wall_line) - 1:
                    continue  # too small or too big for this kind, or running out of the stretch looked at
                distance = max(g0 - here, 0, here - g1) / k
                if distance > 0.6:
                    continue
                score = distance + abs((b0 + b1) / 2 - across_p) / k * 0.5
                if best is None or score < best[0]:
                    best = (score, upright, lo + (g0 + g1 + 1) / 2, (b0 + b1) / 2, span)
        if best is None:
            continue
        _, upright, along, across, span = best
        x, z = (across, along) if upright else (along, across)
        opening.update({"x": round(x / k, 3), "z": round(z / k, 3), "width": round(span, 3)})
        moved += 1
    if house.get("openings"):
        print(f"[Previs 3D] Plan read: {moved} of {len(house['openings'])} doors and windows set on the plan's drawing")
    return house


DESIGN_PROMPT = (
    "You are an architect. Design the home the user asks for, as a floor plan for each storey, as JSON alone:\n"
    '{"floors": [{"storey": "ground", "height": 2.7, "rooms": [{"room": "Living room", "x": 0, "z": 0, "width": 6.0, "depth": 4.5}, ...], '
    '"open": [["Living room", "Kitchen"]], "openings": [{"kind": "door", "x": 6.0, "z": 2.0, "width": 0.9}, ...], '
    '"items": [{"what": "sofa", "shape": "sofa", "x": 0.4, "z": 1.0, "width": 0.9, "depth": 2.2, "faces": "right"}, ...]}]}\n'
    "Units are metres. x runs to the right and z down the page (north up); a room is a rectangle: x, z its top-left corner, width along "
    "x, depth along z; an L-shaped or open space is several rectangles side by side, listed in \"open\" as pairs with no wall between. "
    "Rooms never overlap; rooms next to each other share their wall exactly (one's x + width equals the other's x), and the house's "
    "rooms fit together without holes. Every room is reached by a door or an opening from a corridor, a hall or the living area; the "
    "entrance door is on an outside wall. An opening is on a wall line: \"x\", \"z\" its middle point on the shared side (or the outside "
    "side), \"kind\" door, window or passage, \"width\" in metres, \"style\" double, sliding, folding or garage when it is one. Windows go "
    "on outside walls, large ones for a modern home, at least one in every bedroom and the living area; a bathroom may have a small one "
    "or none. Usual sizes: a hall 2 to 3 m wide, a corridor 1.0 to 1.2 m, a bedroom 3 x 3 m or more (the main one 3.5 x 4 m with its "
    "wardrobe), a bathroom 2 x 2.5 m or more, a kitchen with dining and living area together 30 to 45 m2, a garage 3 x 5.5 m for a car "
    "(with a garage door 2.5 to 3 m wide on its outside wall and a door into the house), a terrace outside a living area (\"outdoor\": "
    "true, \"ground\": \"deck\" or \"paving\"), a garden \"ground\": \"grass\". A room outside (terrace, garden, porch) has "
    "\"outdoor\": true. For several storeys give one floor each (\"basement\", \"ground\", \"upper\") laid over the same footprint, the "
    "stairs on each: an item of shape \"stairs\" going up (\"faces\": the side it climbs to, \"steps\" about 16) on the lower storey and "
    "one of shape \"stairs_down\" in the same place on the storey above. "
    "Furnish every room as a designer would, each piece an item: x, z its top-left corner in the storey's metres, width along x and "
    "depth along z as it stands, \"faces\" the side of the page its front looks to (up, down, left or right), shape one of: chair, "
    "armchair, sofa, stool, bench, table, desk, bed, nightstand, wardrobe, cabinet, shelf, counter, fridge, toilet, sink, bathtub, "
    "shower, tv, lamp, plant, rug, pouf, car, tree, shrub, pool. Real sizes: a double bed 1.6 x 2.0, a single 0.9 x 2.0, a nightstand 0.5 "
    "x 0.45, a wardrobe 0.6 deep, a sofa 2.2 x 0.9, an armchair 0.8 x 0.8, a dining table 1.8 x 0.9 for six with its chairs 0.45 x 0.45 "
    "round it, a kitchen counter 0.6 deep along the walls (with the sink and the cooker in it) and the fridge 0.7 x 0.7, a toilet 0.4 x "
    "0.7, a basin 0.6 x 0.45, a shower 0.9 x 0.9 or a bath 1.7 x 0.75, a TV on the wall the sofa faces, a car 1.9 x 4.5 in the garage. "
    "Beds with their head against a wall, nightstands at both sides, wardrobes and counters against walls, seats facing their table or "
    "the TV; leave 0.8 m free in front of furniture and keep doors and passages clear. Name the rooms in {language}. Reply with the JSON "
    "object alone.")


# v150: a home's plan from photos of it (a real home, 20 or more photos): Deepy says what each photo shows, one photo at a time, then
# draws one plan that agrees with all of them, in the design's JSON (so the same drawing and review follow)
PHOTO_PLAN_SHAPES = ("chair, armchair, sofa, stool, bench, table, desk, bed, nightstand, wardrobe, cabinet, shelf, counter, fridge, "
                     "toilet, sink, bathtub, shower, tv, lamp, plant, rug, pouf, stairs, car, tree, shrub, pool")
PHOTO_ROOM_PROMPT = (
    "Picture 1 is one photo of a real home. Say what it shows, as JSON alone:\n"
    '{"room": "kitchen", "storey": "ground", "outdoor": false, "size": [4.2, 3.5], "taken_from": "the door, looking at the window", '
    '"walls": {"facing": "two windows, the sink below them", "left": "the fridge and tall cupboards", "right": "an opening to the dining room"}, '
    '"openings": [{"kind": "window", "wall": "facing", "width": 1.2}, {"kind": "passage", "wall": "right", "width": 1.6, "to": "dining room"}], '
    '"items": [{"what": "kitchen counter", "shape": "counter", "wall": "facing", "size": [3.0, 0.6]}], '
    '"next_to": ["dining room"], "details": "white tiles 30 cm, black worktop", "clues": "the door is 0.8 m wide; about 14 floor tiles across"}\n'
    '"room" is what the room is, in English, with a number when a home has several (bedroom 1, bedroom 2, bathroom 2), "main bedroom" '
    'for the largest one, or "facade", "garden", "terrace", "garage", "hall", "corridor", "stairs". "storey": ground, upper, basement '
    'or unknown. "size": the room\'s width and depth in metres as well as you can judge them (null if the photo shows too little). '
    '"walls": what is on the far wall in front of the camera ("facing") and on the side walls ("left", "right"), and "behind" when you '
    'can tell. "openings": every door, window and opening you see, on its wall, "kind" door, window or passage, "style" sliding or '
    'double when it is one, "to" the room or "outside" it leads to when you can see or guess it. "items": the furniture and fittings '
    f'you see, "shape" one of: {PHOTO_PLAN_SHAPES}, on which wall or "middle", with their size in metres. "next_to": rooms you can '
    'see through an opening or that must be beside it. "details": floor, colours and anything that tells this room from others like '
    'it (so that two photos of one room can be matched). Judge sizes from things of known size: a door is 0.8 to 0.9 m wide and 2.0 to '
    '2.1 m high, a double bed 1.5 to 1.6 by 2.0 m, a kitchen counter 0.6 m deep and 0.9 m high, a toilet 0.7 m deep, floor tiles. '
    "{user}Reply with the JSON object alone.")
PLAN_FROM_PHOTOS_INTRO = (
    "You are an architect drawing the floor plan of a REAL home that you know only from {count} photos of it. Below is what each photo "
    "shows. Draw the plan of that home, as a floor plan for each storey, as JSON alone:\n")
PLAN_FROM_PHOTOS_RULES = (
    " Draw it from the photos: one room for every distinct room they show (several photos of one room give one room: match them by "
    "name, details and furniture, and weigh their sizes); every room's size from what the photos judged; every \"to\" and \"next_to\" "
    "kept (rooms that see each other share a wall with that opening in it, an opening with no door between two spaces makes them one "
    "open space, listed in \"open\"); doors and windows on the walls the photos put them on, a façade's windows on the outside walls; "
    "the furniture each photo shows, against the wall it was seen on. Where the photos say nothing, give what a real home like this "
    "one needs, as small as it can be (a hall at the entrance, a corridor to the bedrooms), and nothing more. If the photos show more "
    "than one storey, give one floor each.")


PLAN_LAYOUT_ONLY = (
    " This answer is the LAYOUT alone, to keep it short: every \"items\" list empty ([]) except the stairs (shape \"stairs\" or "
    "\"stairs_down\"); the furniture is asked for afterwards, room by room. Give every room a \"photos\" list: the numbers of the photos "
    "that show it (for example \"photos\": [4, 10, 12]). Keep the JSON compact: no comments, no explanation.")
ROOM_FURNITURE_PROMPT = (
    "You are furnishing one room of a real home's floor plan, from what photos of it show. The room: \"{room}\", {width} m wide "
    "(x, to the right) and {depth} m deep (z, down the page), north up. Its doors and openings: {openings}. What the photos of it "
    "show:\n{seen}\n\nList the furniture and fittings these photos show (and what such a room obviously has that they did not catch), "
    "as JSON alone: {\"items\": [{\"what\": \"sofa\", \"shape\": \"sofa\", \"x\": 0.4, \"z\": 1.0, \"width\": 0.9, \"depth\": 2.2, "
    "\"faces\": \"right\"}, ...]}. x, z are each piece's top-left corner in metres from the room's top-left corner, width along x and "
    f"depth along z as it stands, inside the room; \"faces\" up, down, left or right; shape one of: {PHOTO_PLAN_SHAPES}. Real sizes; "
    "pieces against the wall the photos show them on; keep doors and passages clear. Name the pieces in {language}. Reply with the "
    "JSON object alone.")


def design_data(reply: str) -> dict[str, Any] | None:
    """The design's JSON in Deepy's answer ({"floors": [...]} or one storey's {"rooms": [...]}); v151: if the answer was cut off,
    what is whole of it."""
    text = loose_json(reply)
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            value = None
        if isinstance(value, dict) and (isinstance(value.get("floors"), list) or isinstance(value.get("rooms"), list)):
            return value
        start = text.find("{", start + 1)
    value = close_cut_json(reply)
    if isinstance(value, dict) and (isinstance(value.get("floors"), list) or isinstance(value.get("rooms"), list)):
        print("[Previs 3D] Deepy's plan was cut off: what was whole of it is used")
        return value
    return None


def resolve_overlaps(house: dict[str, Any]) -> dict[str, Any]:
    """v140: two rooms read over one another (a foyer's box run into the living room): the larger keeps its box; the smaller is cut
    back along the axis that leaves it the more floor."""
    rooms = [dict(room) for room in house.get("rooms") or []]
    for _ in range(3):
        changed = False
        for i, a in enumerate(rooms):
            for j, b in enumerate(rooms):
                if i >= j or a.get("outdoor") != b.get("outdoor"):
                    continue
                ix = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
                iz = min(a["z"] + a["depth"], b["z"] + b["depth"]) - max(a["z"], b["z"])
                if ix <= 0.15 or iz <= 0.15:
                    continue
                small, big = (a, b) if a["width"] * a["depth"] <= b["width"] * b["depth"] else (b, a)
                options = []
                left, right = big["x"] - small["x"], small["x"] + small["width"] - (big["x"] + big["width"])
                top, bottom = big["z"] - small["z"], small["z"] + small["depth"] - (big["z"] + big["depth"])
                if left > 0.6:  # what is left of the small room on each side of the big one
                    options.append((left * small["depth"], {"width": left}))
                if right > 0.6:
                    options.append((right * small["depth"], {"x": big["x"] + big["width"], "width": right}))
                if top > 0.6:
                    options.append((top * small["width"], {"depth": top}))
                if bottom > 0.6:
                    options.append((bottom * small["width"], {"z": big["z"] + big["depth"], "depth": bottom}))
                if not options:
                    continue
                small.update({key: round(value, 3) for key, value in max(options, key=lambda option: option[0])[1].items()})
                changed = True
        if not changed:
            break
    return {**house, "rooms": rooms}


def snap_touching(rooms: list[dict[str, Any]], reach: float = 0.35) -> list[dict[str, Any]]:
    """v133: rooms a designer meant to share a wall (sides within reach, apart or overlapping) made to share it exactly."""
    rooms = [dict(room) for room in rooms]
    for pair in room_pairs(rooms):
        if abs(pair["gap"]) > reach or abs(pair["gap"]) < 0.005:
            continue
        a, b, line = rooms[pair["a"]], rooms[pair["b"]], pair["line"]
        if pair["upright"]:
            a["width"] = round(max(0.6, line - a["x"]), 3)
            b["width"], b["x"] = round(max(0.6, b["x"] + b["width"] - line), 3), round(line, 3)
        else:
            a["depth"] = round(max(0.6, line - a["z"]), 3)
            b["depth"], b["z"] = round(max(0.6, b["z"] + b["depth"] - line), 3), round(line, 3)
    return rooms


def draw_designed_plan(house: dict[str, Any], out: Path, per_metre: float = 60.0, origin: tuple[float, float] = (0.0, 0.0),
                       size: tuple[int, int] | None = None) -> tuple[int, int]:
    """v133: the floor plan of a designed storey, drawn as an architect's plan: thick walls (none between the areas of an open space),
    doors with their swing, windows as thin lines, the furniture outlined with its usual marks, each room's name and size. The house's
    metres map to pixels as (x - origin) * per_metre, so the plan is the review's picture and the plan sheet under the 3D house."""
    from PIL import Image, ImageDraw, ImageFont
    k, (ox, oz) = per_metre, origin
    rooms = house.get("rooms") or []
    if size is None:
        x1 = max(room["x"] + room["width"] for room in rooms) + 1.0
        z1 = max(room["z"] + room["depth"] for room in rooms) + 1.0
        size = (int((x1 - ox) * k), int((z1 - oz) * k))
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    px = lambda x: (x - ox) * k  # noqa: E731
    pz = lambda z: (z - oz) * k  # noqa: E731
    wall = max(4, int(0.15 * k))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", max(11, int(0.28 * k)))
        small = ImageFont.truetype("DejaVuSans.ttf", max(9, int(0.2 * k)))
    except OSError:
        font = small = ImageFont.load_default()
    for room in rooms:  # floors: outside ones tinted
        colour = {"grass": (226, 240, 214), "deck": (240, 228, 210), "water": (214, 232, 245)}.get(room.get("ground") or "", (246, 246, 246) if room.get("outdoor") else None)
        if colour:
            draw.rectangle([px(room["x"]), pz(room["z"]), px(room["x"] + room["width"]), pz(room["z"] + room["depth"])], fill=colour)
    for room in rooms:  # walls: a low one round an outside room
        thick = max(2, wall // 3) if room.get("outdoor") else wall
        draw.rectangle([px(room["x"]) - thick / 2, pz(room["z"]) - thick / 2, px(room["x"] + room["width"]) + thick / 2,
                        pz(room["z"] + room["depth"]) + thick / 2], outline=(70, 70, 70), width=thick)
    names = {room["room"]: room for room in rooms}
    for join in house.get("joins") or []:  # no wall between the areas of one open space
        if not join.get("open") or join["a"] not in names or join["b"] not in names:
            continue
        for pair in room_pairs([names[join["a"]], names[join["b"]]]):
            if pair["upright"]:
                draw.rectangle([px(pair["line"]) - wall, pz(pair["lo"]) + wall / 2, px(pair["line"]) + wall, pz(pair["hi"]) - wall / 2], fill="white")
            else:
                draw.rectangle([px(pair["lo"]) + wall / 2, pz(pair["line"]) - wall, px(pair["hi"]) - wall / 2, pz(pair["line"]) + wall], fill="white")
    for opening in house.get("openings") or []:  # on the wall nearest to it
        x, z, half = opening["x"], opening["z"], opening["width"] / 2
        upright = min([abs(x - side) for room in rooms for side in (room["x"], room["x"] + room["width"]) if room["z"] - 0.2 <= z <= room["z"] + room["depth"] + 0.2] or [9e9])
        across = min([abs(z - side) for room in rooms for side in (room["z"], room["z"] + room["depth"]) if room["x"] - 0.2 <= x <= room["x"] + room["width"] + 0.2] or [9e9])
        vertical = upright < across
        a0, a1 = ((px(x) - wall, pz(z - half), px(x) + wall, pz(z + half)) if vertical else (px(x - half), pz(z) - wall, px(x + half), pz(z) + wall))[:2], \
            ((px(x) - wall, pz(z - half), px(x) + wall, pz(z + half)) if vertical else (px(x - half), pz(z) - wall, px(x + half), pz(z) + wall))[2:]
        draw.rectangle([a0[0], a0[1], a1[0], a1[1]], fill="white")
        if opening["kind"] == "window":
            for shift in (-wall / 3, 0, wall / 3):
                if vertical:
                    draw.line([px(x) + shift, pz(z - half), px(x) + shift, pz(z + half)], fill=(60, 60, 60), width=1)
                else:
                    draw.line([px(x - half), pz(z) + shift, px(x + half), pz(z) + shift], fill=(60, 60, 60), width=1)
        elif opening["kind"] == "door":
            r = opening["width"] * k if opening.get("style") not in ("double",) else opening["width"] * k / 2
            if opening.get("style") in ("sliding", "garage"):
                if vertical:
                    draw.line([px(x), pz(z - half), px(x), pz(z + half)], fill=(60, 60, 60), width=3)
                else:
                    draw.line([px(x - half), pz(z), px(x + half), pz(z)], fill=(60, 60, 60), width=3)
            else:
                hinges = [(x - half, z)] if not vertical else [(x, z - half)]
                if opening.get("style") == "double":
                    hinges.append((x + half, z) if not vertical else (x, z + half))
                for n, (hx, hz) in enumerate(hinges):
                    sign = 1 if n == 0 else -1
                    if vertical:
                        draw.line([px(hx), pz(hz), px(hx) + r, pz(hz)], fill=(60, 60, 60), width=2)
                        box = [px(hx) - r, pz(hz) - r, px(hx) + r, pz(hz) + r]
                        draw.arc(box, 0 if sign > 0 else 270, 90 if sign > 0 else 360, fill=(120, 120, 120), width=1)
                    else:
                        draw.line([px(hx), pz(hz), px(hx), pz(hz) + r], fill=(60, 60, 60), width=2)
                        box = [px(hx) - r, pz(hz) - r, px(hx) + r, pz(hz) + r]
                        draw.arc(box, 0 if sign > 0 else 90, 90 if sign > 0 else 180, fill=(120, 120, 120), width=1)
    grey = (110, 110, 110)
    for item in house.get("items") or []:  # the furniture, outlined, with its usual marks
        x0, z0, x1, z1 = px(item["x"]), pz(item["z"]), px(item["x"] + item["width"]), pz(item["z"] + item["depth"])
        shape, faces = item.get("shape") or "", item.get("faces") or "down"
        if shape in ("tree", "shrub", "plant"):
            draw.ellipse([x0, z0, x1, z1], outline=(90, 140, 80), width=2)
            continue
        if shape in ("sink", "toilet", "table") and abs((x1 - x0) - (z1 - z0)) < 0.1 * k and shape == "table":
            draw.ellipse([x0, z0, x1, z1], outline=grey, width=2)
            continue
        draw.rectangle([x0, z0, x1, z1], outline=grey, width=2)
        back = {"up": (x0, z1, x1, z1), "down": (x0, z0, x1, z0), "left": (x1, z0, x1, z1), "right": (x0, z0, x0, z1)}[faces]
        if shape == "bed":  # the pillows at its head
            inset = 0.08 * k
            if faces in ("up", "down"):
                zz = back[1] + (0.12 * k if faces == "down" else -0.12 * k - 0.3 * k)
                draw.rectangle([x0 + inset, zz, x1 - inset, zz + 0.3 * k], outline=grey, width=1)
            else:
                xx = back[0] + (0.12 * k if faces == "right" else -0.12 * k - 0.3 * k)
                draw.rectangle([xx, z0 + inset, xx + 0.3 * k, z1 - inset], outline=grey, width=1)
        elif shape in ("sofa", "armchair"):  # its back
            t = 0.2 * k
            box = {"up": [x0, z1 - t, x1, z1], "down": [x0, z0, x1, z0 + t], "left": [x1 - t, z0, x1, z1], "right": [x0, z0, x0 + t, z1]}[faces]
            draw.rectangle(box, outline=grey, width=1)
        elif shape in ("toilet", "sink", "bathtub"):
            inset = 0.08 * k
            draw.ellipse([x0 + inset, z0 + inset, x1 - inset, z1 - inset], outline=grey, width=1)
        elif shape == "shower":
            draw.line([x0, z0, x1, z1], fill=grey, width=1)
            draw.line([x1, z0, x0, z1], fill=grey, width=1)
        elif shape == "wardrobe":
            draw.line([x0, z0, x1, z1], fill=grey, width=1)
        elif shape in ("stairs", "stairs_down"):
            along_z = faces in ("up", "down")
            count = int(item.get("steps") or 12)
            for n in range(1, count):
                if along_z:
                    zz = z0 + (z1 - z0) * n / count
                    draw.line([x0, zz, x1, zz], fill=grey, width=1)
                else:
                    xx = x0 + (x1 - x0) * n / count
                    draw.line([xx, z0, xx, z1], fill=grey, width=1)
        elif shape == "fridge":
            draw.text(((x0 + x1) / 2, (z0 + z1) / 2), "REF", fill=grey, font=small, anchor="mm")
    for room in rooms:  # names and sizes
        cx, cz = px(room["x"] + room["width"] / 2), pz(room["z"] + room["depth"] / 2)
        draw.text((cx, cz - 0.18 * k), room["room"].upper(), fill=(30, 30, 30), font=font, anchor="mm")
        draw.text((cx, cz + 0.18 * k), f"{room['width']:.2f} x {room['depth']:.2f} m".replace(".", ","), fill=(60, 60, 60), font=small, anchor="mm")
    image.save(out)
    return size


def plan_for_reading(path: Path, out: Path) -> Path:
    """v131: the plan as Deepy is given it: its faint grey lines (furniture, fixtures, often drawn in light grey and lost when Deepy sees
    the plan made small) made black and a little thicker, the walls and their fills as they are. Levels, not an image model: nothing
    moves or is invented. The thickness grows with the picture (Deepy sees about 900 pixels of it)."""
    import cv2
    import numpy as np
    gray = read_picture(path)
    if gray is None:
        return path
    h, w = gray.shape
    k = max(3, int(round(max(h, w) * min(1.0, 1600 / max(h, w)) / 260 / min(1.0, 1600 / max(h, w)))))
    thick = cv2.morphologyEx((gray < 200).astype(np.uint8), cv2.MORPH_OPEN, np.ones((k, k), np.uint8))  # the walls
    grow = max(1, int(round(max(h, w) / 1400)))  # 1 px for a 1400 px plan, 3 for a 4200 px one
    dark = cv2.dilate((gray < 120).astype(np.uint8), np.ones((2 * grow + 1, 2 * grow + 1), np.uint8))  # text and black lines: as they are
    faint = ((gray < 246) & (thick == 0) & (dark == 0)).astype(np.uint8)  # the light grey strokes
    count, labels, stats, _ = cv2.connectedComponentsWithStats(faint, connectivity=8)
    specks = np.nonzero(stats[:, cv2.CC_STAT_AREA] < 10)[0]  # the grey fringe of letters and dots: not strokes
    faint[np.isin(labels, specks[specks > 0])] = 0
    faint = cv2.dilate(faint, np.ones((grow, grow), np.uint8)) if grow > 1 else faint
    result = gray.copy()
    result[(faint > 0) & (thick == 0) & (dark == 0)] = 0
    cv2.imwrite(str(out), result)
    return out


def plan_inside(walls: Any, radius: int) -> Any:
    """v128: the inside of the building on a plan's wall mask: what the outside (flooded from the picture's edges) does not reach once
    the doors and gaps up to about two radii are closed. A porch open on one side stays outside."""
    import cv2
    import numpy as np
    radius = max(2, int(radius))
    closed = cv2.dilate(walls, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1)))
    free = (closed == 0).astype(np.uint8)
    height, width = free.shape
    flood = free.copy()
    mask = np.zeros((height + 2, width + 2), np.uint8)
    for x, y in [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)] + [(x, 0) for x in range(0, width, 25)] + [(x, height - 1) for x in range(0, width, 25)] \
            + [(0, y) for y in range(0, height, 25)] + [(width - 1, y) for y in range(0, height, 25)]:
        if flood[y, x] == 1:
            cv2.floodFill(flood, mask, (x, y), 2)
    outside = cv2.dilate((flood == 2).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1)))
    return ((outside == 0) & (walls == 0)).astype(np.uint8)


def grow_rooms(walls: Any, inside: Any, boxes: list[list[float] | None], radius: int, small: float = 0.0,
               fixed: set[int] | None = None) -> tuple[list[list[float] | None], list[list[bool]]]:
    """v128: Deepy draws a room's box round its label and its furniture, often well short of its walls (an open-plan dining area read
    as half its size, 3 m short of the kitchen). Each box inside the building grows, all of them a little at a time, side by side, while
    the strip past a side is floor (no wall there, the doors closed by the radius, inside the building) and no other room's box: so a
    room reaches its walls, and two areas of one open space grow until they meet. A side that overshoots out of the building is first
    pulled in. A box smaller than small (pixels², a closet, a pantry) does not grow. Flags per side (left, top, right, bottom): stopped at
    a wall (the drawing is right there; a side that met another room is not: the written size places it)."""
    import cv2
    import numpy as np
    height, width = walls.shape
    blocked = cv2.dilate(walls, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))) > 0
    blocked_wall = walls > 0
    out = [list(box) if box else None for box in boxes]
    grows = [False] * len(out)
    for index, box in enumerate(out):
        if not box:
            continue
        x0, y0, x1, y1 = (int(max(0, min(limit, v))) for v, limit in zip(box, (width, height, width, height)))
        if x1 - x0 < 4 or y1 - y0 < 4 or inside[y0:y1, x0:x1].mean() < 0.3:
            continue  # outside (a porch, a terrace): as read
        grows[index] = (x1 - x0) * (y1 - y0) >= small and index not in (fixed or set())
        # pull in each side that lies out of the building (Deepy's box overshooting the outer wall)
        for _ in range(0 if index in (fixed or set()) else 400):
            x0, y0, x1, y1 = (int(v) for v in out[index])
            moved = False
            for edge in range(4):
                if edge in (0, 2):
                    column = x0 if edge == 0 else x1 - 1
                    strip = inside[max(0, y0):min(height, y1), max(0, min(width - 1, column))]
                else:
                    row = y0 if edge == 1 else y1 - 1
                    strip = inside[max(0, min(height - 1, row)), max(0, x0):min(width, x1)]
                if strip.size and strip.mean() < 0.3 and (x1 - x0) > 8 and (y1 - y0) > 8:
                    out[index][edge] += 2 if edge in (0, 1) else -2
                    moved = True
            if not moved:
                break
    flags = [[False] * 4 for _ in out]
    active = {(index, edge) for index in range(len(out)) if grows[index] for edge in range(4)}
    for index in range(len(out)):  # a box pulled in but too small to grow: its sides are where they are
        if out[index] is not None and not grows[index]:
            flags[index] = [False] * 4
    step = 2
    for _ in range(2000):
        if not active:
            break
        for index, edge in sorted(active):
            x0, y0, x1, y1 = out[index]
            # the strip just past this side, over its middle 80%
            if edge in (0, 2):
                column = int(x0 - step) if edge == 0 else int(x1 + step - 1)
                a, b = int(y0 + 0.1 * (y1 - y0)), int(y1 - 0.1 * (y1 - y0))
                if column < 0 or column >= width or b <= a:
                    active.discard((index, edge))
                    continue
                strip_block, strip_wall, strip_in = blocked[a:b, column], blocked_wall[a:b, column], inside[a:b, column]
                new = [column, y0, x1, y1] if edge == 0 else [x0, y0, column + 1, y1]
            else:
                row = int(y0 - step) if edge == 1 else int(y1 + step - 1)
                a, b = int(x0 + 0.1 * (x1 - x0)), int(x1 - 0.1 * (x1 - x0))
                if row < 0 or row >= height or b <= a:
                    active.discard((index, edge))
                    continue
                strip_block, strip_wall, strip_in = blocked[row, a:b], blocked_wall[row, a:b], inside[row, a:b]
                new = [x0, row, x1, y1] if edge == 1 else [x0, y0, x1, row + 1]
            hits_room = any(other is not None and j != index and new[0] < other[2] and new[2] > other[0] and new[1] < other[3] and new[3] > other[1]
                            and not (x0 < other[2] and x1 > other[0] and y0 < other[3] and y1 > other[1])  # already overlapping: ignore it
                            for j, other in enumerate(out))
            if strip_wall.mean() > 0.15 or strip_in.mean() < 0.6 or hits_room:
                flags[index][edge] = not hits_room and strip_wall.mean() > 0.15
                active.discard((index, edge))
                continue
            out[index] = [float(v) for v in new]
    return out, flags


def snap_box(walls: Any, box: list[float], reach: int) -> tuple[list[float], list[bool]]:
    """v113: a room's box (left, top, right, bottom, in the mask's pixels) with each side moved to the face of the nearest wall within
    reach (the face on the room's side), as Deepy's boxes come out a little off the drawing; flags: which sides found a wall."""
    import numpy as np
    x0, y0, x1, y1 = box
    height, width = walls.shape
    out, flags = list(box), [False] * 4
    for edge in range(4):
        upright = edge in (0, 2)
        at = [x0, y0, x1, y1][edge]
        lo, hi = int(max(0, at - reach)), int(min((width if upright else height) - 1, at + reach))
        a0, a1 = (y0, y1) if upright else (x0, x1)
        s0, s1 = int(max(0, a0 + 0.15 * (a1 - a0))), int(a0 + 0.85 * (a1 - a0))  # its middle: away from the corners and doors
        if hi <= lo or s1 - s0 < 4:
            continue
        region = walls[s0:s1, lo:hi + 1] if upright else walls[lo:hi + 1, s0:s1]
        profile = region.mean(axis=0 if upright else 1) >= 0.35
        bands, index = [], 0
        while index < len(profile):
            if profile[index]:
                end = index
                while end + 1 < len(profile) and profile[end + 1]:
                    end += 1
                bands.append((lo + index, lo + end))
                index = end + 1
            else:
                index += 1
        if not bands:
            continue
        face = (lambda band: band[1] + 1) if edge in (0, 1) else (lambda band: band[0])
        out[edge] = float(face(min(bands, key=lambda band: abs(face(band) - at))))
        flags[edge] = True
    if out[2] - out[0] < 4 or out[3] - out[1] < 4:
        return list(box), [False] * 4
    return out, flags


def align_to_walls(walls: Any, boxes: list[list[float]]) -> tuple[tuple[float, float], tuple[float, float]]:
    """v113: Deepy's boxes all come out shifted and stretched a little the same way. The one stretch and shift along x (and along y)
    that lays the most room sides onto the plan's walls, found by trying them: ((scale, shift) along x, (scale, shift) along y), in the
    mask's pixels, about the picture's middle. (1, 0) where nothing does better than the boxes as they are."""
    import numpy as np
    height, width = walls.shape
    thick = max(3, int(max(height, width) / 160))

    def score(axis: int, scale: float, shift: float) -> float:
        middle = (width if axis == 0 else height) / 2
        total = 0.0
        for box in boxes:
            lo, hi = (box[0], box[2]) if axis == 0 else (box[1], box[3])
            a0, a1 = (box[1], box[3]) if axis == 0 else (box[0], box[2])
            s0, s1 = int(max(0, a0 + 0.15 * (a1 - a0))), int(min(height if axis == 0 else width, a0 + 0.85 * (a1 - a0)))
            if s1 - s0 < 4:
                continue
            for edge, outward in ((lo, -1), (hi, 1)):
                at = int(round((edge - middle) * scale + middle + shift))
                c0, c1 = sorted((at + outward, at + outward * thick))
                c0, c1 = max(0, c0), min((width if axis == 0 else height) - 1, c1)
                if c1 < c0:
                    continue
                band = walls[s0:s1, c0:c1 + 1] if axis == 0 else walls[c0:c1 + 1, s0:s1]
                total += float(band.mean(axis=0 if axis == 0 else 1).max())
        return total

    found = []
    for axis in (0, 1):
        reach = int(0.06 * (width if axis == 0 else height))
        base = score(axis, 1.0, 0.0)
        best = (base, 1.0, 0.0)
        for scale in np.linspace(0.88, 1.12, 13):
            for shift in range(-reach, reach + 1, max(1, reach // 30)):
                value = score(axis, float(scale), float(shift))
                if value > best[0]:
                    best = (value, float(scale), float(shift))
        found.append((best[1], best[2]) if best[0] > base * 1.15 + 0.2 else (1.0, 0.0))
    return found[0], found[1]


SHORT_BACK = {"bed", "toilet"}  # the back of these is a short side (a bed's head, a toilet's tank); of the rest, a long side


def orient_items(house: dict[str, Any]) -> dict[str, Any]:
    """v113: a piece of furniture standing against a wall has its back to it: its front looks away from that wall, whatever Deepy read
    (it read the facing of several pieces wrong). Of the walls within 30 cm, the one along the side that is a back for that kind of
    piece; Deepy's facing is kept when it agrees, and for pieces standing free."""
    opposite = {"top": "down", "bottom": "up", "left": "right", "right": "left"}
    for item in house.get("items") or []:
        if abs(float(item.get("spin") or 0.0)) > 2 or item.get("shape") in PLAN_SPECIAL:
            continue  # set at an angle by hand; stairs face the way their arrow climbs
        cx, cz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
        room = next((r for r in house.get("rooms") or [] if r["x"] - 0.05 <= cx <= r["x"] + r["width"] + 0.05
                     and r["z"] - 0.05 <= cz <= r["z"] + r["depth"] + 0.05), None)
        if room is None:
            continue
        gaps = {"top": item["z"] - room["z"], "bottom": room["z"] + room["depth"] - item["z"] - item["depth"],
                "left": item["x"] - room["x"], "right": room["x"] + room["width"] - item["x"] - item["width"]}
        near = [side for side, gap in gaps.items() if gap <= 0.3]
        if not near:
            continue
        if any(opposite[side] == item["faces"] for side in near):
            continue  # Deepy's facing has its back to one of these walls
        wide = item["width"] >= item["depth"]  # its long side runs along x
        short_back = item.get("shape") in SHORT_BACK
        # the sides that can be its back: top/bottom are along x, left/right along z
        fits = [side for side in near if (side in ("top", "bottom")) == (wide != short_back)]
        side = min(fits or near, key=lambda side: gaps[side])
        item["faces"] = opposite[side]
    return house


def reading_score(house: dict[str, Any], layers: tuple[Any, Any, float] | None) -> float:
    """v136: how sound a reading of a plan is, to keep the better of Deepy's two (the second look is now and then worse than the
    first): the share of the rooms' floor that lies inside the building, less the share that rooms overlap one another."""
    rooms = house.get("rooms") or []
    image = house.get("plan_image") or {}
    if not rooms:
        return -1.0
    total = sum(room["width"] * room["depth"] for room in rooms) or 1.0
    overlap = 0.0
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            ix = max(0.0, min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]))
            iz = max(0.0, min(a["z"] + a["depth"], b["z"] + b["depth"]) - max(a["z"], b["z"]))
            overlap += ix * iz
    inside_share = 1.0
    if layers is not None and image.get("metres_per_pixel"):
        try:
            import numpy as np
            per_metre = layers[2] / float(image["metres_per_pixel"])
            inside = plan_inside(layers[0], int(1.0 * per_metre)) | (layers[0] > 0).astype(np.uint8)
            covered = counted = 0
            for room in rooms:
                x0, z0 = int(room["x"] * per_metre), int(room["z"] * per_metre)
                x1, z1 = int((room["x"] + room["width"]) * per_metre), int((room["z"] + room["depth"]) * per_metre)
                patch = inside[max(0, z0):max(0, z1), max(0, x0):max(0, x1)]
                area = max(1, (x1 - x0) * (z1 - z0))
                covered += int(patch.sum()) if not room.get("outdoor") else area  # an outdoor room may lie outside
                counted += area
            inside_share = covered / max(1, counted)
        except Exception:
            traceback.print_exc()
    return round(inside_share - overlap / total, 4)


OUTSIDE_OK = ("tree", "shrub", "hedge", "pool", "fence", "car", "plant")  # v134: what may stand outside every room
# v144: what is never outside a house on a plan (fitted, plumbed or built in): read outside the building, it is a misreading
INDOOR_ONLY = ("cabinet", "wardrobe", "shelf", "counter", "fridge", "tv", "toilet", "sink", "bathtub", "shower", "bed", "nightstand", "desk")


def drop_outside_items(house: dict[str, Any], tolerance: float = 0.15, layers: tuple[Any, Any, float] | None = None) -> dict[str, Any]:
    """v134: a piece read outside the building (a lounger, a table on a terrace not drawn as a room; or a misreading the user deletes)
    is marked "outside": it is built where the plan has it, not pulled into the nearest room. Outside: in no room and, when the plan's
    walls are known, not inside the building either (a hall nobody named a room keeps its lockers, pulled into the nearest room)."""
    rooms = house.get("rooms") or []
    if not rooms:
        return house
    inside_mask, per_metre = None, 0.0
    image = house.get("plan_image") or {}
    if layers is not None and image.get("metres_per_pixel"):
        try:
            import cv2
            import numpy as np
            per_metre = layers[2] / float(image["metres_per_pixel"])
            inside_mask = cv2.dilate(plan_inside(layers[0], int(1.0 * per_metre)) | (layers[0] > 0).astype(np.uint8), np.ones((5, 5), np.uint8))
        except Exception:
            traceback.print_exc()
            inside_mask = None
    kept, dropped = [], []
    items = [dict(item) for item in house.get("items") or []]
    for item in items:
        cx, cz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
        inside = any(room["x"] - tolerance <= cx <= room["x"] + room["width"] + tolerance and room["z"] - tolerance <= cz <= room["z"] + room["depth"] + tolerance
                     for room in rooms)
        if not inside and inside_mask is not None:
            mx, mz = int(cx * per_metre), int(cz * per_metre)
            inside = 0 <= mz < inside_mask.shape[0] and 0 <= mx < inside_mask.shape[1] and bool(inside_mask[mz, mx])
        if inside:
            item.pop("outside", None)
            kept.append(item)
        else:  # v134 (as the user wants): a lounger, a table, a pot outside stays outside, where the plan has it
            item["outside"] = True
            dropped.append(item)
    # v144: but not a built-in or a fixture (a fridge, a cabinet, a basin outside the walls is a misreading), nor a copy of a piece
    # of its kind standing just inside (the same piece read twice, once in the wrong place)
    outside, wrong = [], []
    for item in dropped:
        cx, cz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
        copy = (item.get("shape") or "") not in PLAN_SPECIAL and any(same_family(item.get("shape"), other.get("shape"))
                   and math.hypot(cx - other["x"] - other["width"] / 2, cz - other["z"] - other["depth"] / 2) <= 2.0 for other in kept)
        (wrong if (item.get("shape") or "") in INDOOR_ONLY or copy else outside).append(item)
    if outside:
        print(f"[Previs 3D] Plan read: {len(outside)} pieces outside the house, kept where they are: " + ", ".join(item["what"] for item in outside[:8]))
    if wrong:
        print(f"[Previs 3D] Plan read: {len(wrong)} pieces read outside the walls left out (built in, or a copy of one inside): "
              + ", ".join(item["what"] for item in wrong[:10]))
    return {**house, "items": kept + outside}


def face_furniture(house: dict[str, Any]) -> dict[str, Any]:
    """v129: seats turned to what they are for, which Deepy often reads the wrong way: a chair or a stool to the table, desk or counter
    it stands at (within 0.8 m), a sofa, an armchair or a pouf to its coffee table (within 1.8 m) or else to the TV (within 5 m). The
    front looks towards the nearest point of that piece."""
    items = house.get("items") or []
    def gap(a, b):
        dx = max(b["x"] - (a["x"] + a["width"]), a["x"] - (b["x"] + b["width"]), 0.0)
        dz = max(b["z"] - (a["z"] + a["depth"]), a["z"] - (b["z"] + b["depth"]), 0.0)
        return math.hypot(dx, dz)
    for item in items:
        targets = SEATS_AT.get(item.get("shape") or "")
        if not targets or abs(float(item.get("spin") or 0.0)) > 2 or item.get("faced"):  # v130: turned by hand: left so
            continue
        reach = {"chair": 0.8, "stool": 0.8, "bench": 0.8}.get(item["shape"], 1.8)
        best = None
        for kind in targets:
            limit = 5.0 if kind == "tv" else reach
            near = [(gap(item, other), other) for other in items if other is not item and other.get("shape") == kind]
            near = [entry for entry in near if entry[0] <= limit]
            if near:
                best = min(near, key=lambda entry: entry[0])[1]
                break  # the first kind found wins (the coffee table before the TV)
        if best is None:
            continue
        cx, cz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
        px = min(max(cx, best["x"]), best["x"] + best["width"])
        pz = min(max(cz, best["z"]), best["z"] + best["depth"])
        dx, dz = px - cx, pz - cz
        if abs(dx) < 1e-6 and abs(dz) < 1e-6:  # over it: from the middles
            dx, dz = best["x"] + best["width"] / 2 - cx, best["z"] + best["depth"] / 2 - cz
        item["faces"] = ("right" if dx > 0 else "left") if abs(dx) >= abs(dz) else ("down" if dz > 0 else "up")
    return house


def house_from_boxes(raw: dict[str, Any], image_size: tuple[int, int], walls: tuple[Any, float] | None = None) -> dict[str, Any]:
    """v108: Deepy's rooms as boxes in the picture (thousandths) with the sizes written on the plan, turned into metres: the scale (metres
    per pixel) is the middle one of the rooms with a size; every room is placed where its box is, at that scale, with the written size
    where it has one. Deepy reads boxes and labels well; adding up metres on its own it went wrong (the lesson of the rooms from photos).
    The picture's size and the scale are kept, so the review can draw the house back over the plan."""
    width, height = image_size
    rooms = [room for room in raw.get("rooms") or [] if isinstance(room, dict)]
    if not rooms or not all(isinstance(room.get("box"), (list, tuple)) and len(room["box"]) == 4 for room in rooms if "x" not in room):
        return raw  # metres already (the user's table, or the older way)

    def pixels(box):
        try:
            x0, y0, x1, y1 = (float(value) for value in box[:4])
        except (TypeError, ValueError):
            return None
        x0, x1 = sorted((x0 * width / 1000, x1 * width / 1000))
        y0, y1 = sorted((y0 * height / 1000, y1 * height / 1000))
        return (x0, y0, x1, y1) if x1 - x0 > 2 and y1 - y0 > 2 else None

    # v113: first the one stretch and shift that lays Deepy's boxes best on the plan's walls, for everything it read (rooms, doors and
    # windows, furniture); then each box's sides moved onto the nearest wall, so that the rooms follow the drawing
    if walls is not None:
        mask, factor = walls
        boxes = [[value * factor for value in box] for box in (pixels(room.get("box") or []) for room in rooms) if box]
        # off for now: tried on the user's ground floor, it stretched the rooms the wrong way (the plan's walls have gaps where its
        # windows are, and furniture lines in between): kept for a later try with a better wall mask
        (sx, tx), (sy, ty) = ((1.0, 0.0), (1.0, 0.0)) if True else (align_to_walls(mask, boxes) if boxes else ((1.0, 0.0), (1.0, 0.0)))
        if (sx, tx, sy, ty) != (1.0, 0.0, 1.0, 0.0):
            mx, my = mask.shape[1] / 2, mask.shape[0] / 2
            fx = lambda v: (((v * width / 1000) * factor - mx) * sx + mx + tx) / factor / width * 1000  # noqa: E731 (thousandths)
            fy = lambda v: (((v * height / 1000) * factor - my) * sy + my + ty) / factor / height * 1000  # noqa: E731
            move = lambda box: [fx(float(box[0])), fy(float(box[1])), fx(float(box[2])), fy(float(box[3]))]  # noqa: E731
            for room in rooms:
                if isinstance(room.get("box"), (list, tuple)) and len(room["box"]) == 4:
                    try:
                        room["box"] = move(room["box"])
                    except (TypeError, ValueError):
                        pass
            for entry in raw.get("items") or []:
                if isinstance(entry, dict) and isinstance(entry.get("box"), (list, tuple)) and len(entry["box"]) == 4:
                    try:
                        entry["box"] = move(entry["box"])
                    except (TypeError, ValueError):
                        pass
            for entry in raw.get("openings") or []:
                if isinstance(entry, dict) and isinstance(entry.get("at"), (list, tuple)) and len(entry["at"]) >= 2:
                    try:
                        entry["at"] = [fx(float(entry["at"][0])), fy(float(entry["at"][1]))]
                    except (TypeError, ValueError):
                        pass
            print(f"[Previs 3D] Plan read: Deepy's boxes moved onto the walls (x {sx:.3f} {tx:+.0f}px, y {sy:.3f} {ty:+.0f}px)")
    snapped: dict[int, tuple[tuple[float, float, float, float], list[bool]]] = {}
    if walls is not None:
        mask, factor = walls
        reach = int(0.035 * max(mask.shape))
        for index, room in enumerate(rooms):
            box = pixels(room.get("box") or [])
            if box:
                moved, flags = snap_box(mask, [value * factor for value in box], reach)
                snapped[index] = (tuple(value / factor for value in moved), flags)
    if walls is not None and snapped:
        # v128: each room grown to its walls (or to the next area of an open space) from Deepy's box, which is often well short of them
        mask, factor = walls
        rough = []
        for index, room in enumerate(rooms):
            size = room.get("size")
            if index in snapped and isinstance(size, (list, tuple)) and len(size) >= 2:
                try:
                    a, b = sorted((float(size[0]), float(size[1])))
                except (TypeError, ValueError):
                    continue
                short, long = sorted((snapped[index][0][2] - snapped[index][0][0], snapped[index][0][3] - snapped[index][0][1]))
                if a > 0.3 and short > 2:
                    rough += [a / short, b / long]
        if rough:
            rough.sort()
            per_metre = factor / rough[len(rough) // 2]  # mask pixels per metre, from the boxes as read
            try:
                inside = plan_inside(mask, int(1.0 * per_metre))
                order = sorted(snapped)
                grown, sides = grow_rooms(mask, inside, [[value * factor for value in snapped[i][0]] for i in order], int(0.45 * per_metre),
                                          small=2.5 * per_metre * per_metre)
                for i, box, flags in zip(order, grown, sides):
                    if box:
                        snapped[i] = (tuple(value / factor for value in box), [flag or old for flag, old in zip(flags, snapped[i][1])] if box == [v * factor for v in snapped[i][0]] else flags)
            except Exception:  # the boxes as snapped
                traceback.print_exc()
    fit = None  # v144: how Deepy's coordinates of the whole plan map onto the drawing, from the room sides that landed on a wall
    if snapped:
        pairs: dict[str, list[tuple[float, float]]] = {"x": [], "y": []}
        for index, (box, flags) in snapped.items():
            raw_box = pixels(rooms[index].get("box") or [])
            if not raw_box:
                continue
            for side, axis in ((0, "x"), (1, "y"), (2, "x"), (3, "y")):
                if flags[side]:
                    pairs[axis].append((raw_box[side], box[side]))
        fit = {axis: line_fit(pairs[axis], (width if axis == "x" else height)) for axis in ("x", "y")}
    scales = []
    for index, room in enumerate(rooms):
        box, size = (snapped[index][0] if index in snapped else pixels(room.get("box") or [])), room.get("size")
        if not box or not isinstance(size, (list, tuple)) or len(size) < 2:
            continue
        try:
            a, b = sorted((float(size[0]), float(size[1])))
        except (TypeError, ValueError):
            continue
        short, long = sorted((box[2] - box[0], box[3] - box[1]))
        if a > 0.3 and short > 2:
            scales += [a / short, b / long]
    # v124: what else gives the scale, as an architect reads it: a room's written area (m2, as most European plans give), the dimension
    # lines (cotas) with their measurement, and the scale bar
    for index, room in enumerate(rooms):
        if isinstance(room.get("size"), (list, tuple)) and len(room["size"]) >= 2:
            continue
        box = snapped[index][0] if index in snapped else pixels(room.get("box") or [])
        try:
            area = float(str(room.get("area") or 0).replace(",", "."))
        except ValueError:
            area = 0.0
        if box and area > 0.5 and (box[2] - box[0]) > 2 and (box[3] - box[1]) > 2:
            scales.append(math.sqrt(area / ((box[2] - box[0]) * (box[3] - box[1]))))
    lines = [entry for entry in raw.get("dimensions") or [] if isinstance(entry, dict)]
    if isinstance(raw.get("scale_bar"), dict):
        lines.append(raw["scale_bar"])
    for entry in lines:
        try:
            (x0, y0), (x1, y1) = entry["from"][:2], entry["to"][:2]
            metres = float(str(entry["metres"]).replace(",", "."))
            pixels_long = math.hypot((float(x1) - float(x0)) * width / 1000, (float(y1) - float(y0)) * height / 1000)
        except (KeyError, TypeError, ValueError):
            continue
        if metres > 0.3 and pixels_long > 10:
            scales += [metres / pixels_long] * 2  # a dimension line is measured: it counts twice
    if not scales:
        # v154: a plan with no size written on it (an illustrated one, as an AI draws it): the furniture of known size gives the scale,
        # as an architect would judge it (a double bed is 2.0 m long, a bath 1.7 m, a toilet 0.7 m deep), a rough one, said in the log
        known = {"bed": (2.0, None), "bathtub": (1.7, 0.75), "toilet": (0.7, None), "sofa": (None, 0.9), "fridge": (None, 0.65)}
        for item in raw.get("items") or []:
            if not isinstance(item, dict) or str(item.get("shape") or "") not in known:
                continue
            box = pixels(item.get("box") or [])
            if not box:
                continue
            short, long = sorted((box[2] - box[0], box[3] - box[1]))
            long_m, short_m = known[str(item["shape"])]
            if long_m and long > 8:
                scales.append(long_m / long)
            if short_m and short > 6:
                scales.append(short_m / short)
        if scales:
            print(f"[Previs 3D] Plan read: no size written on the plan; the scale is judged from {len(scales)} measures of its furniture "
                  "(beds, baths, toilets…). Rough: write one real size in the notes to make it right.")
    if not scales:
        raise RuntimeError("Deepy found no size on the plan (no room size, area, dimension line or scale bar, nor a bed or a bath to judge it by): write one size in the notes (\"the bedroom is 3.66 x 3.05 m\").")
    scales.sort()
    scale = scales[len(scales) // 2]
    out_rooms = []
    for index, room in enumerate(rooms):
        box = snapped[index][0] if index in snapped else pixels(room.get("box") or [])
        flags = snapped[index][1] if index in snapped else [False] * 4
        if not box:
            continue
        x, z, w, d = box[0] * scale, box[1] * scale, (box[2] - box[0]) * scale, (box[3] - box[1]) * scale
        size = room.get("size")
        if isinstance(size, (list, tuple)) and len(size) >= 2:
            try:
                first, second = float(size[0]), float(size[1])
                # the written size, turned to match the box: the longer number along the box's longer side
                if (w >= d) != (first >= second):
                    first, second = second, first
                # v113, each way: both sides on walls, the drawing wins; one side on a wall, the size runs from it; none, centred
                left, top, right, bottom = flags
                if not (left and right):
                    x = x if left else (x + w - first if right else x + (w - first) / 2)
                    w = first
                if not (top and bottom):
                    z = z if top else (z + d - second if bottom else z + (d - second) / 2)
                    d = second
            except (TypeError, ValueError):
                pass
        written = None  # v136: the size written on the plan, kept for the room tool
        if isinstance(room.get("size"), (list, tuple)) and len(room["size"]) >= 2:
            try:
                written = [round(float(room["size"][0]), 3), round(float(room["size"][1]), 3)]
            except (TypeError, ValueError):
                written = None
        out_rooms.append({"room": room.get("room") or room.get("name"), "x": x, "z": z, "width": w, "depth": d, "box": list(room["box"][:4]),
                          **({"written": written} if written else {}),
                          **({"outdoor": bool(room["outdoor"])} if room.get("outdoor") is not None else {}),
                          **{key: room[key] for key in ("void", "ground", "floor_level", "roof", "ridge", "low", "knee", "pitch") if room.get(key) is not None}})
    openings = []
    for opening in raw.get("openings") or []:
        if not isinstance(opening, dict):
            continue
        at = opening.get("at")
        if isinstance(at, (list, tuple)) and len(at) >= 2:
            try:
                openings.append({**opening, "x": float(at[0]) * width / 1000 * scale, "z": float(at[1]) * height / 1000 * scale})
            except (TypeError, ValueError):
                continue
        elif "x" in opening:
            openings.append(opening)
    items = []
    for item in raw.get("items") or []:  # v111: the furniture drawn on the plan, at the same scale
        if not isinstance(item, dict):
            continue
        box = pixels(item.get("box") or [])
        if not box:
            continue
        items.append({"what": item.get("what") or item.get("shape") or "", "shape": item.get("shape") or "", "faces": item.get("faces") or "down",
                      "x": box[0] * scale, "z": box[1] * scale, "width": (box[2] - box[0]) * scale, "depth": (box[3] - box[1]) * scale,
                      **({"steps": item["steps"]} if item.get("steps") is not None else {}),
                      **({"flight": item["flight"]} if item.get("flight") is not None else {})})
    return {"height": raw.get("height"), "rooms": out_rooms, "openings": openings, "items": items,
            "plan_image": {"width": width, "height": height, "metres_per_pixel": scale}, **({"fit": fit} if fit else {})}


def line_fit(pairs: list[tuple[float, float]], extent: float) -> list[float] | None:
    """v144: the stretch and shift (a, b: drawn = a × read + b, in pixels) that best carries the positions Deepy read onto where they
    are drawn, by the middle of the slopes between every two of them (Theil-Sen: one room grown far, or set by its written size, does not
    pull it). None when there is too little to go on, when it is not a plausible stretch, or when it changes nothing worth it."""
    points = [(float(a), float(b)) for a, b in pairs]
    slopes = sorted((b2 - b1) / (a2 - a1) for i, (a1, b1) in enumerate(points) for a2, b2 in points[i + 1:] if abs(a2 - a1) > 0.05 * extent)
    if len(points) < 4 or len(slopes) < 3:
        return None
    a = slopes[len(slopes) // 2]
    if not 0.75 <= a <= 1.33:
        return None
    shifts = sorted(b - a * x for x, b in points)
    b = shifts[len(shifts) // 2]
    off = sorted(abs(a * x + b - y) for x, y in points)
    if off[len(off) // 2] > 0.03 * extent:  # the sides do not follow one line: leave it
        return None
    if max(abs((a - 1) * value + b) for value in (0.0, extent)) < 0.01 * extent:
        return None  # it would move nothing by more than 1 %
    return [round(a, 5), round(b, 2)]


def fit_whole_reading(raw: dict[str, Any], fit: dict[str, Any], size: tuple[int, int]) -> dict[str, Any]:
    """v144: the furniture and the doors and windows Deepy read on the whole plan, carried by the same stretch and shift as its rooms
    (which the walls put right): on the user's ground floor it read the house about 10 % wider than drawn, so a fridge or a built-in on
    the right wall landed outside the house, and the same piece seen in an enlarged part no longer matched it."""
    width, height = size

    def carry(value: float, axis: str) -> float:
        line = fit.get(axis)
        if not line:
            return value
        extent = width if axis == "x" else height
        return (line[0] * value * extent / 1000 + line[1]) / extent * 1000

    out = dict(raw)
    items = []
    for item in raw.get("items") or []:
        if isinstance(item, dict) and isinstance(item.get("box"), (list, tuple)) and len(item["box"]) >= 4:
            try:
                l, t, r, b = (float(value) for value in item["box"][:4])
                item = {**item, "box": [carry(l, "x"), carry(t, "y"), carry(r, "x"), carry(b, "y")]}
            except (TypeError, ValueError):
                pass
        items.append(item)
    openings = []
    for opening in raw.get("openings") or []:
        if isinstance(opening, dict) and isinstance(opening.get("at"), (list, tuple)) and len(opening["at"]) >= 2:
            try:
                opening = {**opening, "at": [carry(float(opening["at"][0]), "x"), carry(float(opening["at"][1]), "y")]}
            except (TypeError, ValueError):
                pass
        openings.append(opening)
    out["items"], out["openings"] = items, openings
    return out


def parse_house(text: str) -> dict[str, Any] | None:
    """The house object in Deepy's reply (the one with "rooms"), forgiving fences, comments and trailing commas."""
    text = loose_json(text)
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            value = None
        if isinstance(value, dict) and isinstance(value.get("rooms"), list):
            return value
        start = text.find("{", start + 1)
    return None


def box_overlap(a: dict[str, Any], b: dict[str, Any]) -> float:
    """v127: how much two pieces of a house (x, z, width, depth in metres) cover each other, as a share of the smaller."""
    ix = max(0.0, min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]))
    iz = max(0.0, min(a["z"] + a["depth"], b["z"] + b["depth"]) - max(a["z"], b["z"]))
    smaller = min(a["width"] * a["depth"], b["width"] * b["depth"])
    return ix * iz / smaller if smaller > 0 else 0.0


def parse_items(text: str) -> dict[str, Any] | None:
    """v127: the object with "items" in Deepy's reply (a part of a plan looked at closer), forgiving like parse_house."""
    text = loose_json(text)
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            value = None
        if isinstance(value, dict) and isinstance(value.get("items"), list):
            return value
        start = text.find("{", start + 1)
    return None


OUTDOOR_WALL = 1.0  # v122: the parapet round a patio, a terrace or a balcony
OUTDOOR_WORDS = re.compile(r"\b(patio|pati|terrace|terrassa|terraza|porch|porxo|porche|deck|balcony|balc[oó]|balc[oó]n|garden|jard[ií]n?|yard|courtyard|veranda|"
                           r"lanai|pergola|p[eé]rgola|solarium|sol[aà]rium)\b", re.IGNORECASE)
STAIRS_DOWN_WORDS = re.compile(r"\b(dn|down|going down|baixa|baixen|baja|bajada|descend\w*)\b", re.IGNORECASE)
STAIRS_UP_WORDS = re.compile(r"\b(up|going up|puja|pugen|pujada|sube|subida|ascend\w*)\b", re.IGNORECASE)  # v145
OVERHEAD_WORDS = re.compile(r"\b(above|overhead|upper cabinets?|wall cabinets?|hood|range hood|extractor|beam|skylight|a sobre|damunt|"
                            r"armaris? alts?|campana|encima|altillo)\b", re.IGNORECASE)
SEATS_AT = {"chair": ("table", "desk", "counter"), "stool": ("counter", "table"), "bench": ("table",),
            "sofa": ("table", "tv"), "armchair": ("table", "tv"), "pouf": ("table",)}  # v129: what each seat looks to
PLAN_FEATURES = ("tree", "shrub", "hedge", "pool", "fence")  # v123: the garden's things, built as simple shapes in their colours
GROUNDS = {"grass": "#6f9a4a", "paving": "#b9b3a8", "deck": "#9a7451", "gravel": "#c8c0b0", "sand": "#d9c9a0", "water": "#4f93c4"}
FEATURE_COLOURS = {"trunk": "#6b4a2b", "crown": "#4f7d3a", "shrub": "#5b8a3c", "hedge": "#3f6b2f", "pool": "#4f93c4", "fence": "#8a7a66"}
STAIR_SHAPES = ("stairs", "stairs_down", "column")  # v119: a column too: drawn on the plan, built floor to ceiling, never turned  # v118: a flight going up from this floor (built), and the one coming up from below (not built)
ROOF_KINDS = ("gable", "shed")  # v124: two slopes meeting at a ridge, or one slope
PLAN_SPECIAL = STAIR_SHAPES + PLAN_FEATURES  # not furniture: built by room_objects from spec["stairs"]
DOOR_STYLES = ("single", "double", "sliding", "folding", "garage")


def tidy_house(raw: Any) -> dict[str, Any]:
    """Deepy's (or the user's) house made safe: rooms with a name and a sensible rectangle, openings with a kind, a point and a width."""
    def number(value, default, low, high):
        try:
            value = float(str(value).replace(",", "."))
        except (TypeError, ValueError):
            return default
        return min(high, max(low, value)) if math.isfinite(value) else default
    raw = raw if isinstance(raw, dict) else {}
    rooms, names = [], set()
    for entry in raw.get("rooms") or []:
        if not isinstance(entry, dict):
            continue
        name = re.sub(r"\s+", " ", str(entry.get("room") or entry.get("name") or "")).strip()[:40] or f"Room {len(rooms) + 1}"
        base, count = name, 2
        while name.casefold() in names:
            name, count = f"{base} {count}", count + 1
        names.add(name.casefold())
        room = {"room": name, "x": round(number(entry.get("x"), 0.0, -100.0, 200.0), 3), "z": round(number(entry.get("z"), 0.0, -100.0, 200.0), 3),
                "width": round(number(entry.get("width"), 3.0, 0.6, 30.0), 3), "depth": round(number(entry.get("depth"), 3.0, 0.6, 30.0), 3)}
        outdoor = entry.get("outdoor")
        if outdoor is None:  # v122: what Deepy did not say, from the name
            outdoor = bool(OUTDOOR_WORDS.search(name))
        if outdoor:
            room["outdoor"] = True
        if entry.get("placed"):  # v136: drawn up to its walls by the user's click (the room tool): it stops the next ones
            room["placed"] = True
        opened = []  # v145: the stretches of its sides the plan draws no wall along, and whether the user wants its walls anyway
        for side in entry.get("open") or []:
            if isinstance(side, dict) and side.get("side") in ("back", "front", "left", "right"):
                a, b = sorted((number(side.get("from"), 0.0, 0.0, 60.0), number(side.get("to"), 0.0, 0.0, 60.0)))
                if b - a >= 0.3:
                    opened.append({"side": side["side"], "from": round(a, 3), "to": round(b, 3)})
        if opened:
            room["open"] = opened
        if entry.get("keep_walls"):
            room["keep_walls"] = True
        if isinstance(entry.get("written"), (list, tuple)) and len(entry["written"]) == 2:  # v136: its size as the plan writes it
            room["written"] = [round(number(value, 3.0, 0.5, 40.0), 3) for value in entry["written"]]
        if entry.get("void"):  # v123: open to below (a double-height space, a light well above the ground): no floor, a railing round it
            room["void"] = True
        ground = str(entry.get("ground") or "").strip().casefold()
        if ground in GROUNDS:  # v123: what an outdoor room's floor is
            room["ground"] = ground
        level = number(entry.get("floor_level"), 0.0, -3.0, 3.0)
        if abs(level) >= 0.02:  # v124: a floor above or below the storey's (a sunken living room, a raised terrace, a garden below)
            room["floor_level"] = round(level, 3)
        roof = str(entry.get("roof") or "").strip().casefold()
        if roof in ROOF_KINDS:  # v124: under a sloped roof (an attic)
            room["roof"] = roof
            room["ridge"] = "z" if str(entry.get("ridge") or "").strip().casefold() in ("z", "down", "up", "vertical") else "x"
            low = str(entry.get("low") or "").strip().casefold()
            if low in ("up", "down", "left", "right"):
                room["low"] = low
            room["knee"] = round(number(entry.get("knee"), 1.0, 0.0, 2.5), 3)
            room["pitch"] = round(number(entry.get("pitch"), 35.0, 10.0, 60.0), 1)
        rooms.append(room)
    openings = []
    for entry in raw.get("openings") or []:
        if not isinstance(entry, dict):
            continue
        kind = str(entry.get("kind") or "door").strip().casefold()
        # v206 (the user's office: «it did not know the glass»): a glass partition, floor to ceiling, is a window as tall as the storey
        glass = kind.startswith(("glass", "glaz", "vidre", "vidrio", "mampara", "curtain", "partition")) or entry.get("glass") is True  # v209: kept on review
        kind = "window" if kind.startswith("win") or glass else "passage" if kind.startswith(("pass", "open", "arch")) else "door"
        opening = {"kind": kind, "x": round(number(entry.get("x"), 0.0, -100.0, 200.0), 3), "z": round(number(entry.get("z"), 0.0, -100.0, 200.0), 3),
                   "width": round(number(entry.get("width"), 1.2 if kind == "window" else 0.8, 0.3, 6.0), 3)}
        for key in ("sill", "top"):
            if entry.get(key) is not None:
                opening[key] = round(number(entry.get(key), 0.9, 0.0, 5.0), 3)
        if glass:
            opening.update({"glass": True, "sill": 0.0, "top": 5.0})  # up to the ceiling, whatever the storey's height
        panes = str(entry.get("panes") or "").strip().casefold()
        if kind == "window" and panes in ("grid", "many", "industrial"):  # v206: steel bars, many small panes
            opening["panes"] = "grid"
        elif kind == "window" and panes == "large":
            opening["panes"] = "large"
        elif glass:  # v206: a partition's big panes between steel posts
            opening["panes"] = "large"
        style = str(entry.get("style") or "").strip().casefold()  # v118: how the plan draws the door
        if kind == "door" and style in DOOR_STYLES:
            opening["style"] = style
        if kind == "door" and entry.get("open"):  # v169: left open
            opening["open"] = True
        openings.append(opening)
    items = []
    for entry in raw.get("items") or []:  # v111: furniture, a rectangle in the plan's metres and the side its front looks to
        if not isinstance(entry, dict):
            continue
        shape = str(entry.get("shape") or "").strip().casefold()
        faces = str(entry.get("faces") or "down").strip().casefold()
        shape = {"stair": "stairs", "staircase": "stairs", "stairs_up": "stairs", "stairs down": "stairs_down", "stair_down": "stairs_down",
                 "pillar": "column", "post": "column", "bush": "shrub", "shrubs": "shrub", "palm": "tree", "palm tree": "tree",
                 "pond": "pool", "swimming pool": "pool", "railing": "fence", "wall": "fence", "planter": "plant", "pot": "plant",
                 "shaft": "column", "duct": "column", "chimney": "column"}.get(shape, shape)
        item = {"what": re.sub(r"\s+", " ", str(entry.get("what") or shape or "thing")).strip()[:60], "shape": shape if shape in SHAPES or shape in PLAN_SPECIAL else "",
                      "faces": faces if faces in ("up", "down", "left", "right") else "down",
                      "x": round(number(entry.get("x"), 0.0, -100.0, 200.0), 3), "z": round(number(entry.get("z"), 0.0, -100.0, 200.0), 3),
                      "width": round(number(entry.get("width"), 0.6, 0.1, 12.0), 3), "depth": round(number(entry.get("depth"), 0.6, 0.1, 12.0), 3),
                      # v114: a turn on top of its facing, -45 to 45 degrees (an armchair set at an angle), around its middle
                      "spin": round(number(entry.get("spin"), 0.0, -45.0, 45.0), 1)}
        if OVERHEAD_WORDS.search(item["what"]) and item["shape"] not in STAIR_SHAPES:
            continue  # v129: "cabinets above", "upper cabinets", a hood: drawn dashed overhead, not on the floor
        # v129: "staircase going down (labelled DN)"; v145: not "staircase (UP/DN run)", a flight that goes up as well (it was lost)
        if item["shape"] == "stairs_down" and STAIRS_UP_WORDS.search(item["what"]):  # v145: "staircase (UP/DN run)" goes up too
            item["shape"] = "stairs"
        elif item["shape"] == "stairs" and STAIRS_DOWN_WORDS.search(item["what"]) and not STAIRS_UP_WORDS.search(item["what"]):
            item["shape"] = "stairs_down"
        if item["shape"] in STAIR_SHAPES[:2] and min(item["width"], item["depth"]) < 0.5:
            continue  # v129: an UP or DN label read as a flight
        if entry.get("faced"):  # v130: its front chosen by hand in the review
            item["faced"] = True
        if entry.get("outside"):  # v134: outside the house: built where it is
            item["outside"] = True
        if item["shape"] in STAIR_SHAPES and entry.get("steps") not in (None, ""):  # v118: the treads counted on the plan
            item["steps"] = int(number(entry.get("steps"), 16, 2, 40))
        if item["shape"] == "stairs" and entry.get("flight") not in (None, ""):  # v125: its place in the climb (1 = where UP starts)
            item["flight"] = int(number(entry.get("flight"), 1, 1, 9))
        items.append(item)
    house = {"height": round(number(raw.get("height"), 2.6, 2.0, 6.0), 3), "rooms": rooms, "openings": openings, "items": items}
    names = {room["room"] for room in rooms}
    house["joins"] = [{"a": str(join.get("a")), "b": str(join.get("b")), "open": bool(join.get("open"))}  # v117: which touching rooms are one space
                      for join in raw.get("joins") or [] if isinstance(join, dict) and join.get("a") in names and join.get("b") in names]
    image = raw.get("plan_image")
    if isinstance(image, dict):  # v108: the plan's picture and its scale, to draw the house back over it in the review
        try:
            house["plan_image"] = {"width": int(image["width"]), "height": int(image["height"]), "metres_per_pixel": float(image["metres_per_pixel"])}
        except (KeyError, TypeError, ValueError):
            pass
    if isinstance(raw, dict) and raw.get("shared_origin"):  # v174: a designed house: its storeys in one frame, as Deepy laid them
        house["shared_origin"] = True
    if isinstance(raw, dict) and isinstance(raw.get("traced"), list):  # v177: the walls the user traced over the plan
        lines = []
        for line in raw["traced"][:2000]:
            try:
                if isinstance(line, (list, tuple)) and len(line) == 4:
                    lines.append([round(float(value), 3) for value in line])
            except (TypeError, ValueError):
                continue
        house["traced"] = lines
    if house.get("items"):  # v210: the office's screens already in the review, where they can be seen, moved or taken away
        house["items"] = office_screens(house["items"])
    return house


PAIR_REACH = 0.9  # v126: sides this close (apart or overlapping) face each other: in an open plan nothing snaps Deepy's boxes together


def room_pairs(rooms: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """v117: the rooms that touch (facing sides within PAIR_REACH, apart or overlapping by less than 40% of the smaller room, and
    overlapping along them by more than 20 cm): which sides, and the stretch they share, in the plan's metres. "line" is where their
    shared wall runs (the middle of the gap or of the overlap); "gap" how far apart the sides are (below 0: overlapping)."""
    pairs = []
    for i, a in enumerate(rooms):
        for j, b in enumerate(rooms):
            if i == j:
                continue
            ax1, az1, bx1, bz1 = a["x"] + a["width"], a["z"] + a["depth"], b["x"] + b["width"], b["z"] + b["depth"]
            lo, hi = max(a["z"], b["z"]), min(az1, bz1)
            gap = b["x"] - ax1
            if (hi - lo > 0.2 and -PAIR_REACH <= gap < PAIR_REACH and -gap < 0.4 * min(a["width"], b["width"])
                    and a["x"] + a["width"] / 2 < b["x"] + b["width"] / 2):
                pairs.append({"a": i, "b": j, "side_a": "right", "side_b": "left", "upright": True, "line": (ax1 + b["x"]) / 2, "lo": lo, "hi": hi, "gap": gap})
            lo, hi = max(a["x"], b["x"]), min(ax1, bx1)
            gap = b["z"] - az1
            if (hi - lo > 0.2 and -PAIR_REACH <= gap < PAIR_REACH and -gap < 0.4 * min(a["depth"], b["depth"])
                    and a["z"] + a["depth"] / 2 < b["z"] + b["depth"] / 2):
                pairs.append({"a": i, "b": j, "side_a": "bottom", "side_b": "top", "upright": False, "line": (az1 + b["z"]) / 2, "lo": lo, "hi": hi, "gap": gap})
    return pairs


def align_open(house: dict[str, Any]) -> dict[str, Any]:
    """v126: two areas of one open space (a kitchen and a dining area) meet exactly: their facing sides, read a little apart or
    overlapping, both moved to the line between them, so that there is neither a gap in the floor nor two floors on top of each other."""
    opened = {frozenset((join["a"], join["b"])) for join in house.get("joins") or [] if join.get("open")}
    if not opened:
        return house
    rooms = [dict(room) for room in house.get("rooms") or []]
    for pair in room_pairs(rooms):
        a, b = rooms[pair["a"]], rooms[pair["b"]]
        if frozenset((a["room"], b["room"])) not in opened or abs(pair["gap"]) < 0.01:
            continue
        line = pair["line"]
        if pair["upright"]:
            a["width"] = round(max(0.6, line - a["x"]), 3)
            b["width"], b["x"] = round(max(0.6, b["x"] + b["width"] - line), 3), round(line, 3)
        else:
            a["depth"] = round(max(0.6, line - a["z"]), 3)
            b["depth"], b["z"] = round(max(0.6, b["z"] + b["depth"] - line), 3), round(line, 3)
    return {**house, "rooms": rooms}


def detect_joins(house: dict[str, Any], walls: tuple[Any, float] | None) -> dict[str, Any]:
    """v117: an open-plan space (a kitchen, a dining room and a living room with no wall between them) is read as several rooms; where two
    rooms touch and the plan draws no wall along what they share, they are one space: that side stays open (no wall is built there)."""
    image = house.get("plan_image") or {}
    if walls is None or not image.get("metres_per_pixel"):
        return house
    mask, factor = walls
    k = factor / float(image["metres_per_pixel"])  # mask pixels per metre
    rooms = house["rooms"]
    joins = []
    for pair in room_pairs(rooms):
        lo, hi = pair["lo"] + 0.15, pair["hi"] - 0.15
        if hi - lo < 0.1:
            continue
        across = max(3, int((abs(pair["gap"]) / 2 + 0.12) * k))  # v126: the whole gap between the two boxes, where a wall would be
        line = int(round(pair["line"] * k))
        span = slice(max(0, int(lo * k)), max(0, int(hi * k)))
        band = mask[span, max(0, line - across): line + across + 1] if pair["upright"] else mask[max(0, line - across): line + across + 1, span]
        if band.size == 0:
            continue
        coverage = float(band.max(axis=1 if pair["upright"] else 0).mean())
        joins.append({"a": rooms[pair["a"]]["room"], "b": rooms[pair["b"]]["room"], "open": coverage < 0.45})
    house["joins"] = joins
    return align_open(house)


OPEN_BAND = 0.3  # v145: metres each side of a room's side where the plan's wall is looked for
OPEN_LEAST = 0.6  # v145: a stretch without wall shorter than this stays wall (a door's jamb, a gap in the drawing)


def open_sides(house: dict[str, Any], walls: tuple[Any, float] | None) -> dict[str, Any]:
    """v145: every room is a rectangle built with its four walls, so wherever its sides do not lie on the plan's walls (an open plan
    whose areas Deepy read as rooms, a corridor that is no one's room, a porch open on one side) the house got walls the plan does not
    have. Now each side of each room is followed along the plan's walls (those CubiCasa and the RT-DETR find, or the drawing's own): a
    stretch of at least 0.6 m with no wall within 0.3 m of it, which no door or window of the house takes, is left open, floor to
    ceiling. Stored on the room as "open": [{"side", "from", "to"}] (metres along the side from its left or top end, as the plan is
    seen). A room standing mostly outside the building (a strip outside its wall, a porch) becomes an outdoor one (low walls)."""
    image = house.get("plan_image") or {}
    if walls is None or not image.get("metres_per_pixel"):
        return house
    import numpy as np
    mask, factor = walls
    k = factor / float(image["metres_per_pixel"])  # mask pixels per metre
    across = max(2, int(OPEN_BAND * k))
    height, width = mask.shape[:2]
    try:
        import cv2
        inside = cv2.dilate(plan_inside(mask, int(1.0 * k)) | (mask > 0).astype(np.uint8), np.ones((5, 5), np.uint8))
    except Exception:
        traceback.print_exc()
        inside = None
    openings = house.get("openings") or []
    for room in house.get("rooms") or []:
        room.pop("open", None)
        if room.get("void"):
            continue
        x0, z0, x1, z1 = room["x"], room["z"], room["x"] + room["width"], room["z"] + room["depth"]
        if inside is not None and room.get("outdoor") is None and not room.get("placed"):
            box = inside[max(0, int(z0 * k)): max(0, int(z1 * k)), max(0, int(x0 * k)): max(0, int(x1 * k))]
            if box.size and float(box.mean()) < 0.35:
                room["outdoor"] = True
                print(f"[Previs 3D] Plan read: {room['room']} stands outside the building: made an outdoor space (low walls)")
        found = []
        for side, line, lo, hi, upright in (("back", z0, x0, x1, False), ("front", z1, x0, x1, False),
                                             ("left", x0, z0, z1, True), ("right", x1, z0, z1, True)):
            centre = int(round(line * k))
            a, b = max(0, int(lo * k)), int(hi * k)
            if upright:
                band = mask[a: min(b, height), max(0, centre - across): min(width, centre + across + 1)]
                present = band.max(axis=1) > 0 if band.size else np.zeros(0, bool)
            else:
                band = mask[max(0, centre - across): min(height, centre + across + 1), a: min(b, width)]
                present = band.max(axis=0) > 0 if band.size else np.zeros(0, bool)
            if present.size < 2:
                continue
            # where the house has a door or a window on this side, the gap is theirs
            taken = []
            for opening in openings:
                ox, oz, span = float(opening.get("x", 0)), float(opening.get("z", 0)), float(opening.get("width", 0.9))
                near, along = (abs(ox - line), oz) if upright else (abs(oz - line), ox)
                if near <= WALL_THICKNESS / 2 + 0.4 and lo - span / 2 <= along <= hi + span / 2 and opening.get("kind") != "passage":
                    taken.append((along - span / 2 - 0.1, along + span / 2 + 0.1))
            runs, start = [], None
            for index, here in enumerate(list(present) + [True]):
                if not here and start is None:
                    start = index
                elif here and start is not None:
                    runs.append((lo + start / k, lo + index / k))
                    start = None
            for run_lo, run_hi in runs:
                pieces = [(run_lo, run_hi)]
                for t0, t1 in taken:
                    pieces = [part for p0, p1 in pieces for part in ((p0, min(p1, t0)), (max(p0, t1), p1)) if part[1] - part[0] > 0.01]
                for p0, p1 in pieces:
                    p0, p1 = max(lo, p0 + 0.05), min(hi, p1 - 0.05)
                    if p1 - p0 < OPEN_LEAST:
                        continue
                    if inside is not None and not room.get("outdoor"):
                        # an indoor room's side facing the outside of the building is its façade: a gap there is a window or a door
                        # the wall finder missed, not an open plan; it stays wall
                        out = {"back": -1, "front": 1, "left": -1, "right": 1}[side] * 0.6
                        middle = (p0 + p1) / 2
                        bx, bz = (line + out, middle) if upright else (middle, line + out)
                        mx, mz = int(bx * k), int(bz * k)
                        if not (0 <= mz < height and 0 <= mx < width) or not inside[mz, mx]:
                            continue
                    found.append({"side": side, "from": round(p0 - lo, 3), "to": round(p1 - lo, 3)})
        if found:
            room["open"] = found
    opened = [room["room"] + " (" + ", ".join(f"{entry['side']} {entry['to'] - entry['from']:.1f} m" for entry in room["open"]) + ")"
              for room in house.get("rooms") or [] if room.get("open")]
    if opened:
        print("[Previs 3D] Plan read: sides with no wall on the plan, left open: " + "; ".join(opened))
    return house


# a plan gives no heights: the usual one of each kind of furniture
PLAN_HEIGHTS = {"car": 1.45, "bed": 0.55, "sofa": 0.85, "armchair": 0.85, "chair": 0.9, "stool": 0.75, "bench": 0.45, "table": 0.75, "desk": 0.75,
                "nightstand": 0.55, "wardrobe": 2.2, "cabinet": 0.9, "shelf": 1.8, "counter": 0.9, "fridge": 1.85, "toilet": 0.75, "sink": 0.9,
                "bathtub": 0.58, "shower": 2.0, "tv": 0.65, "lamp": 1.5, "plant": 1.0, "rug": 0.01, "pouf": 0.45, "lounger": 0.4,
                "monitor": 0.45, "beam": 0.5, "pendant": 0.9}  # v206; a glass partition is as tall as its storey
CEILING_SHAPES = ("beam", "pendant")  # v206: hung from the ceiling: their top against it


DIRECTIONS = {"up": (0.0, -1.0), "down": (0.0, 1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}


def chain_stairs(house: dict[str, Any], rise: float | None = None, arrivals: list[tuple[float, float]] | None = None) -> dict[str, Any]:
    """v125: the flights of one staircase (an L, a U: two or more flights with a landing between) climb one after the other. A flight
    starts where the one before it ends (its foot near the other's top, across the landing); the first is the one nothing ends at, and
    where that is unclear, the last is the one whose top is where the stairs arrive on the storey above (its plan's DN flight,
    "arrivals", in this storey's metres). The storey's rise is shared out by their steps (or lengths); each gets its bottom and its
    height, and each landing a block up to its height."""
    items = house.get("items") or []
    flights = [item for item in items if item.get("shape") == "stairs" and item.get("faces") in DIRECTIONS]
    if len(flights) < 2:
        return house
    rise = float(rise or (house.get("height") or 2.6) + 0.3)
    info = []
    for item in flights:
        dx, dz = DIRECTIONS[item["faces"]]
        length = item["depth"] if dz else item["width"]
        across = item["width"] if dz else item["depth"]
        cx, cz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
        info.append({"item": item, "dir": (dx, dz), "length": length, "across": across,
                     "foot": (cx - dx * length / 2, cz - dz * length / 2), "top": (cx + dx * length / 2, cz + dz * length / 2),
                     "weight": float(item.get("steps") or max(2.0, length / 0.28))})
    reach = 2.5
    near = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])  # noqa: E731
    # staircases: flights linked top to foot
    parent = list(range(len(info)))
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i, a in enumerate(info):
        for j, b in enumerate(info):
            if i != j and near(a["top"], b["foot"]) <= reach:
                parent[root(i)] = root(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(info)):
        groups.setdefault(root(i), []).append(i)
    landings = []
    for members in groups.values():
        if len(members) < 2:
            continue
        # the order: from the last (its top nearest where the stairs arrive, else the one no flight starts from) back to the first
        def next_of(i, pool):
            best = min(pool, key=lambda j: near(info[i]["top"], info[j]["foot"]), default=None)
            return best if best is not None and near(info[i]["top"], info[best]["foot"]) <= reach else None
        starts = [i for i in members if not any(j != i and near(info[j]["top"], info[i]["foot"]) <= reach for j in members)]
        numbered = [i for i in members if info[i]["item"].get("flight")]
        if len(numbered) == len(members):  # Deepy numbered them in climbing order (the one with UP first)
            order = sorted(members, key=lambda i: info[i]["item"]["flight"])
            first = None
        elif len(starts) == 1:
            first = starts[0]
        elif arrivals:
            last = min(members, key=lambda i: min(near(info[i]["top"], point) for point in arrivals))
            first = next((i for i in members if i != last and next_of(i, [last]) == last), min(members))
            # walk back from the last as far as the chain goes
            order_back, current = [last], last
            while True:
                before = [i for i in members if i not in order_back and next_of(i, [current]) == current]
                if not before:
                    break
                current = before[0]
                order_back.append(current)
            first = order_back[-1]
        else:
            first = min(members, key=lambda i: info[i]["foot"][1] * 0 + members.index(i))
        if first is not None:
            order, current, pool = [first], first, [i for i in members if i != first]
        else:
            pool = []
        while pool:
            following = next_of(current, pool)
            if following is None:
                break
            order.append(following)
            pool.remove(following)
            current = following
        order += pool  # what did not link, last
        total = sum(info[i]["weight"] for i in order)
        bottom = 0.0
        for position, i in enumerate(order):
            height = rise * info[i]["weight"] / total
            info[i]["item"]["bottom"] = round(bottom, 3)
            info[i]["item"]["flight_h"] = round(height, 3)
            bottom += height
            if position + 1 < len(order):  # the landing between this flight and the next: up to where the next starts
                a, b = info[i], info[order[position + 1]]
                points = []
                for flight, sign in ((a, 1.0), (b, -1.0)):
                    end = flight["top"] if sign > 0 else flight["foot"]
                    dx, dz = flight["dir"]
                    px, pz = -dz, dx  # across the flight
                    for reach_out in (0.0, flight["across"]):
                        for side in (-0.5, 0.5):
                            points.append((end[0] + sign * dx * reach_out + px * side * flight["across"], end[1] + sign * dz * reach_out + pz * side * flight["across"]))
                xs, zs = [point[0] for point in points], [point[1] for point in points]
                landings.append({"what": "Replà", "shape": "landing", "faces": "down", "x": round(min(xs), 3), "z": round(min(zs), 3),
                                 "width": round(max(xs) - min(xs), 3), "depth": round(max(zs) - min(zs), 3), "landing_h": round(bottom, 3), "spin": 0.0})
    if landings:
        house = {**house, "items": items + landings}
        print(f"[Previs 3D] Stairs: {len(landings)} landings, the flights stacked one after the other")
    return house


def office_screens(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """v206 (the user's office: «it did not find the computers»): where a plan has an office's desks (three or more), each desk with no
    screen on it gets one, at its back edge, facing the way the desk does; a long bench of desks one every 1.2 m along it. A plan rarely
    draws the computers, and a newsroom without them is not one."""
    desks = [item for item in items if item.get("shape") == "desk" or (item.get("shape") == "table" and re.search(
        r"desk|escriptori|escritorio|workstation|work station|bench|puesto|lloc de treball|taula de treball|mesa de trabajo", str(item.get("what") or ""), re.I))]
    if len(desks) < 3:
        return items
    screens = [item for item in items if item.get("shape") == "monitor"]
    added = []
    for desk in desks:
        x0, z0, x1, z1 = desk["x"], desk["z"], desk["x"] + desk["width"], desk["z"] + desk["depth"]
        if any(x0 <= screen["x"] + screen["width"] / 2 <= x1 and z0 <= screen["z"] + screen["depth"] / 2 <= z1 for screen in screens):
            continue
        faces = desk.get("faces") if desk.get("faces") in DIRECTIONS else "down"
        across = faces in ("up", "down")  # its front runs along x
        length = desk["width"] if across else desk["depth"]
        count = max(1, int(length // 1.2))
        dx, dz = DIRECTIONS[faces]
        for index in range(count):
            t = (index + 0.5) / count
            # a screen 0.6 wide and 0.4 deep, at the desk's back edge: away from where the desk's front looks
            cx = x0 + (x1 - x0) * t if across else (x0 + 0.2 if dx > 0 else x1 - 0.2)
            cz = z0 + (z1 - z0) * t if not across else (z0 + 0.2 if dz > 0 else z1 - 0.2)
            w, d = (0.6, 0.4) if across else (0.4, 0.6)
            added.append({"what": "ordinador", "shape": "monitor", "faces": faces, "x": round(cx - w / 2, 3), "z": round(cz - d / 2, 3),
                          "width": w, "depth": d, "spin": 0.0})
    if added:
        print(f"[Previs 3D] House: {len(added)} computer screens put on the office's desks")
    return items + added


def house_rooms(house: dict[str, Any]) -> list[dict[str, Any]]:
    """Each room of a house as a room spec for room_objects (its size and the openings on each of its walls) and the centre of its inside
    in the plan's metres. Two rooms whose facing sides are closer than a wall's thickness meet at a shared wall: each moves its side back
    half a wall, so their two walls are one. An opening goes on every wall it lies on (within half a wall and a little); a door shared by
    two rooms has its leaf in the first only, a plain gap in the second."""
    t = WALL_THICKNESS
    house = chain_stairs(house, house.get("_rise"), house.get("_arrivals"))  # v125
    house = align_open(house)  # v126: what the user opened by hand in the review, made to meet too
    house = face_furniture(json.loads(json.dumps(house)))  # v130: pieces added by hand in the review turn to their table too
    boxes = [{"room": room["room"], "x0": room["x"], "z0": room["z"], "x1": room["x"] + room["width"], "z1": room["z"] + room["depth"]}
             for room in house.get("rooms") or []]
    # shared walls: sides facing each other closer than a wall, with some overlap along them
    for a in boxes:
        for b in boxes:
            if a is b:
                continue
            # v108: sides read from boxes come out a little apart or overlapping: within 0.35 m they are one wall
            if min(a["z1"], b["z1"]) - max(a["z0"], b["z0"]) > 0.2 and -0.35 <= b["x0"] - a["x1"] < 0.35:  # a's right meets b's left
                middle = (a["x1"] + b["x0"]) / 2
                a["x1"], b["x0"] = middle - t / 2, middle + t / 2
            if min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) > 0.2 and -0.35 <= b["z0"] - a["z1"] < 0.35:  # a's bottom meets b's top
                middle = (a["z1"] + b["z0"]) / 2
                a["z1"], b["z0"] = middle - t / 2, middle + t / 2
    specs = [{"room": box["room"], "box": box, "openings": []} for box in boxes]
    outdoor_of = {room["room"]: bool(room.get("outdoor") or room.get("void")) for room in house.get("rooms") or []}
    kind_of = {room["room"]: {key: room[key] for key in ("outdoor", "void", "ground", "floor_level", "roof", "ridge", "low", "knee", "pitch")
                              if room.get(key) not in (None, "", False)} for room in house.get("rooms") or []}
    reach = t / 2 + 0.4  # v108: points read on the picture are a little off the wall line
    for index, opening in enumerate(house.get("openings") or []):
        px, pz, span = opening["x"], opening["z"], opening["width"]
        placed = 0
        for spec in sorted(specs, key=lambda spec: bool(outdoor_of.get(spec["room"]))):  # v122: indoors first: the door's leaf is the house's
            box = spec["box"]
            sides = [("back", abs(pz - box["z0"]), box["x0"] <= px <= box["x1"], px - box["x0"]),
                     ("front", abs(pz - box["z1"]), box["x0"] <= px <= box["x1"], box["x1"] - px),
                     ("left", abs(px - box["x0"]), box["z0"] <= pz <= box["z1"], box["z1"] - pz),
                     ("right", abs(px - box["x1"]), box["z0"] <= pz <= box["z1"], pz - box["z0"])]
            wall, distance, inside, along = min(sides, key=lambda side: side[1] if side[2] else 1e9)
            if not inside or distance > reach:
                continue
            kind = opening["kind"] if not (placed and (opening["kind"] == "door" or opening.get("glass"))) else "passage"  # v206: one pane
            if outdoor_of.get(spec["room"]):  # a patio's low wall: a window there belongs to the house's wall; a door is a gap in it
                if kind == "window":
                    continue
                kind = "passage"
            entry = {"wall": wall, "kind": kind, "width": span, "start": round(max(0.0, along - span / 2), 3), "house_opening": index}
            for key in ("sill", "top"):
                if key in opening and (kind == "window" or not opening.get("glass")):
                    entry[key] = opening[key]
            if opening.get("panes") and kind == "window":
                entry["panes"] = opening["panes"]
            if opening.get("glass") and kind == "window":
                entry["glass"] = True
            if opening.get("style") == "double":
                entry["double"] = True
            elif kind == "door" and not opening.get("style") and span > 1.05:  # v122: a door measured wide on the plan (v121) is not
                # shrunk to one leaf: up to 1.9 m two leaves, wider a sliding one
                entry.update({"double": True} if span <= 1.9 else {"style": "sliding"})
            if opening.get("style") in ("sliding", "folding", "garage"):
                entry["style"] = opening["style"]
            if kind == "door" and opening.get("open"):  # v169: a door left open (as the plan draws it, or the user says)
                entry["open"] = True
            spec["openings"].append(entry)
            placed += 1
    # v117: two rooms that are one space (an open plan): no wall along what they share, on either side
    opened = {frozenset((join["a"], join["b"])) for join in house.get("joins") or [] if join.get("open")}
    if opened:
        flat = [{"room": spec["room"], "x": spec["box"]["x0"], "z": spec["box"]["z0"], "width": spec["box"]["x1"] - spec["box"]["x0"],
                 "depth": spec["box"]["z1"] - spec["box"]["z0"]} for spec in specs]
        names = {"right": "right", "left": "left", "top": "back", "bottom": "front"}
        for pair in room_pairs(flat):
            if frozenset((flat[pair["a"]]["room"], flat[pair["b"]]["room"])) not in opened:
                continue
            for index, side in ((pair["a"], pair["side_a"]), (pair["b"], pair["side_b"])):
                box, wall = specs[index]["box"], names[side]
                start = {"back": pair["lo"] - box["x0"], "front": box["x1"] - pair["hi"], "left": box["z1"] - pair["hi"], "right": pair["lo"] - box["z0"]}[wall]
                specs[index]["openings"].append({"wall": wall, "kind": "passage", "width": round(pair["hi"] - pair["lo"], 3),
                                                 "start": round(max(0.0, start), 3), "top": house["height"], "open_join": True})
    # v145: the stretches of a room's sides with no wall on the plan, open floor to ceiling (unless the user keeps its walls)
    for spec, room in zip(specs, house.get("rooms") or []):
        if room.get("keep_walls"):
            continue
        box = spec["box"]
        for entry in room.get("open") or []:
            side, a = entry["side"], room["x"] if entry["side"] in ("back", "front") else room["z"]
            lo, hi = a + entry["from"], a + entry["to"]
            first, last = (box["x0"], box["x1"]) if side in ("back", "front") else (box["z0"], box["z1"])
            lo, hi = max(lo, first), min(hi, last)
            if hi - lo < 0.3:
                continue
            start = {"back": lo - box["x0"], "front": box["x1"] - hi, "left": box["z1"] - hi, "right": lo - box["z0"]}[side]
            spec["openings"].append({"wall": side, "kind": "passage", "width": round(hi - lo, 3), "start": round(max(0.0, start), 3),
                                     "top": house["height"], "open_join": True})
    # v209: a glass partition on a side the plan leaves open (or a join left open): the glass stands there, the opening is the rest
    for spec in specs:
        panes = [(entry["wall"], entry["start"], entry["start"] + entry["width"]) for entry in spec["openings"] if entry.get("glass")]
        if not panes:
            continue
        kept = []
        for entry in spec["openings"]:
            if not entry.get("open_join"):
                kept.append(entry)
                continue
            pieces = [(entry["start"], entry["start"] + entry["width"])]
            for wall, lo, hi in panes:
                if wall != entry["wall"]:
                    continue
                pieces = [piece for a, b in pieces for piece in ((a, min(b, lo)), (max(a, hi), b)) if piece[1] - piece[0] >= 0.3]
            kept += [{**entry, "start": round(a, 3), "width": round(b - a, 3)} for a, b in pieces]
        spec["openings"] = kept
    # v111: each piece of furniture in the room that holds its middle; against a wall when its back is within 35 cm of one (then it
    # stands flush on it, as in a room from photos), else free, where the plan has it
    items_of: dict[int, list[dict[str, Any]]] = {index: [] for index in range(len(specs))}
    stairs_of: dict[int, list[dict[str, Any]]] = {index: [] for index in range(len(specs))}
    back_wall = {"down": "back", "up": "front", "right": "left", "left": "right"}
    turn_name = {"down": "front", "up": "back", "left": "left", "right": "right"}
    house = {**house, "items": office_screens(house.get("items") or [])}  # v206
    for item in house.get("items") or []:
        cx, cz = item["x"] + item["width"] / 2, item["z"] + item["depth"] / 2
        index = next((i for i, spec in enumerate(specs) if spec["box"]["x0"] - 0.05 <= cx <= spec["box"]["x1"] + 0.05
                      and spec["box"]["z0"] - 0.05 <= cz <= spec["box"]["z1"] + 0.05), None)
        if index is None and specs:  # v116: a piece whose middle falls just outside every room (a box read a little off) goes to the nearest
            distance = lambda spec: math.hypot(max(spec["box"]["x0"] - cx, 0, cx - spec["box"]["x1"]), max(spec["box"]["z0"] - cz, 0, cz - spec["box"]["z1"]))  # noqa: E731
            nearest = min(range(len(specs)), key=lambda i: distance(specs[i]))
            index = nearest if distance(specs[nearest]) <= (30.0 if item.get("outside") else 1.0) else None
        if index is not None and item.get("outside") and item["shape"] not in PLAN_SPECIAL:  # v134: built where it is, outside the house
            box = specs[index]["box"]
            faces = item["faces"]
            across = faces in ("up", "down")
            w, d = (item["width"], item["depth"]) if across else (item["depth"], item["width"])
            entry = {"what": item["what"], "w": round(w, 3), "d": round(d, 3), "h": PLAN_HEIGHTS.get(item["shape"], 0.8), "plan_item": True,
                     "wall": "none", "outside": True, "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3),
                     "turn": {"down": 0, "right": 90, "up": 180, "left": -90}[faces] + float(item.get("spin") or 0.0)}
            if item["shape"]:
                entry["shape"] = item["shape"]
            items_of[index].append(entry)
            continue
        if index is None:
            print(f"[Previs 3D] House: {item['what']} is in no room, left out")
            continue
        box = specs[index]["box"]
        if item["shape"] == "stairs_down":
            continue
        if item["shape"] == "landing":  # v125: a stair's landing, a block up to its height
            stairs_of[index].append({"kind": "landing", "what": item["what"], "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3),
                                     "w": round(item["width"], 3), "d": round(item["depth"], 3), "h": item.get("landing_h", 1.5)})
            continue
        if item["shape"] in PLAN_FEATURES:  # v123: a tree, a shrub, a hedge, a pool or a fence, where the plan has it
            stairs_of[index].append({"kind": item["shape"], "what": item["what"], "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3),
                                     "w": round(item["width"], 3), "d": round(item["depth"], 3)})
            continue
        if item["shape"] == "column":  # v119: a column or pillar, floor to ceiling where the plan draws it
            stairs_of[index].append({"kind": "column", "what": item["what"], "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3),
                                     "w": round(item["width"], 3), "d": round(item["depth"], 3)})
            continue  # v118: the flight from the storey below, seen from above: it is built with that storey
        if item["shape"] == "stairs":  # v118: a flight up to the next storey, where the plan has it (not pulled into the room: a stair well
            # often spans two)
            along_z = item["faces"] in ("up", "down")
            rise = house["height"] + 0.3  # to the next storey's floor: this one's ceiling and the slab
            riser = rise / max(1, round(rise / 0.175))
            stairs_of[index].append({"what": item["what"], "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3),
                                     "w": round(item["width"] if along_z else item["depth"], 3), "d": round(item["depth"] if along_z else item["width"], 3),
                                     "h": item["flight_h"] if item.get("flight_h") else round(min(rise, item["steps"] * riser) if item.get("steps") else rise, 3),
                                     **({"bottom": item["bottom"]} if item.get("bottom") else {}),
                                     "turn": round(((({"down": 0, "right": 90, "up": 180, "left": -90}[item["faces"]] + 180 + float(item.get("spin") or 0.0)) + 180) % 360) - 180, 1)})
            continue
        # inside its room: a piece read a little off is pulled in
        cx = min(max(cx, box["x0"] + min(item["width"], box["x1"] - box["x0"]) / 2), box["x1"] - min(item["width"], box["x1"] - box["x0"]) / 2)
        cz = min(max(cz, box["z0"] + min(item["depth"], box["z1"] - box["z0"]) / 2), box["z1"] - min(item["depth"], box["z1"] - box["z0"]) / 2)
        item = {**item, "x": cx - item["width"] / 2, "z": cz - item["depth"] / 2}
        faces = item["faces"]
        across = faces in ("up", "down")  # its width runs along x
        w, d = (item["width"], item["depth"]) if across else (item["depth"], item["width"])
        room_w, room_d = (box["x1"] - box["x0"], box["z1"] - box["z0"]) if across else (box["z1"] - box["z0"], box["x1"] - box["x0"])
        w, d = min(w, room_w - 0.05), min(d, room_d - 0.05)  # v132: never wider than its room (a rug read a little big)
        entry = {"what": item["what"], "w": round(w, 3), "d": round(d, 3), "h": PLAN_HEIGHTS.get(item["shape"], 0.8), "plan_item": True}
        if item["shape"]:
            entry["shape"] = item["shape"]
        if item["shape"] == "tv":
            entry["bottom"] = 1.0  # a plan shows a TV on its wall
        if item["shape"] in CEILING_SHAPES:  # v206: a beam, a hanging light: their top against the ceiling
            entry["bottom"] = round(max(0.0, float(house.get("height") or 2.6) - entry["h"]), 3)
        if item["shape"] == "glass_wall":  # v206: floor to ceiling
            entry["h"] = round(float(house.get("height") or 2.6), 3)
        wall = back_wall[faces]
        gap = {"back": item["z"] - box["z0"], "front": box["z1"] - (item["z"] + item["depth"]),
               "left": item["x"] - box["x0"], "right": box["x1"] - (item["x"] + item["width"])}[wall]
        spin = float(item.get("spin") or 0.0)
        if abs(spin) > 2:  # v114: set at an angle: free, turned by its facing and its spin
            entry.update({"wall": "none", "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3),
                          "turn": {"down": 0, "right": 90, "up": 180, "left": -90}[faces] + spin})
        elif gap <= 0.35:
            entry["wall"] = wall
            entry["along"] = round({"back": cx - box["x0"], "front": box["x1"] - cx, "left": box["z1"] - cz, "right": cz - box["z0"]}[wall], 3)
        else:
            entry.update({"wall": "none", "x": round(cx - box["x0"], 3), "z": round(cz - box["z0"], 3), "faces": turn_name[faces]})
        items_of[index].append(entry)
    out = []
    for index, spec in enumerate(specs):
        box = spec["box"]
        out.append({"room": spec["room"], "centre": ((box["x0"] + box["x1"]) / 2, (box["z0"] + box["z1"]) / 2),
                    "spec": {"room": {"width": round(box["x1"] - box["x0"], 3), "depth": round(box["z1"] - box["z0"], 3),
                                      # v122: a patio, a terrace or a balcony: open to the sky, a low wall (a parapet) round it
                                      "height": house["height"]},
                             **({"wall_height": OUTDOOR_WALL} if outdoor_of.get(spec["room"]) else
                                {"wall_height": max(0.3, float(kind_of[spec["room"]].get("knee", 1.0)))} if kind_of.get(spec["room"], {}).get("roof") else {}),
                             **kind_of.get(spec["room"], {}),
                             "openings": spec["openings"], "items": items_of[index], **({"stairs": stairs_of[index]} if stairs_of[index] else {})}})
    return out


def tidy_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """What Deepy wrote, made ready to show as a table: every piece has "what", its "bottom" is a key of its own, and a piece written
    twice (the same kind on the same wall within 40 cm) is kept once."""
    kept, seen = [], []
    for raw in spec.get("items") or []:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        item["what"] = str(item.get("what") or item.pop("name", "") or item.get("shape") or "").strip()
        item.pop("name", None)
        if isinstance(item.get("style"), dict) and "bottom" in item["style"]:
            style = dict(item["style"])
            if item.get("bottom") is None:
                item["bottom"] = style["bottom"]
            style.pop("bottom")
            item["style"] = style
        try:
            key = (item["what"].casefold(), str(item.get("wall") or "none").casefold(), str(item.get("corner") or ""),
                   float(item.get("along") if item.get("along") is not None else item.get("x") or 0), float(item.get("z") or 0))
        except (TypeError, ValueError):
            key = (item["what"].casefold(), "none", "", 0.0, 0.0)
        if any(entry[:3] == key[:3] and abs(entry[3] - key[3]) < 0.4 and abs(entry[4] - key[4]) < 0.4 for entry in seen):
            continue
        seen.append(key)
        kept.append(item)
    return {**spec, "items": kept}


def overlaps(objects: list[dict[str, Any]]) -> list[str]:
    """Pieces standing on the floor that cross each other in plan by more than 8 cm: the sign that Deepy misread a size or a wall."""
    floor = [item for item in objects if item.get("shape") and item["shape"] not in ("picture", "window", "door", "rug", "lamp", "plant")
             and item["position"][1] < 0.05 and item["size"]["h"] > 0.3]
    found = []
    for index, one in enumerate(floor):
        for other in floor[index + 1:]:
            boxes = []
            for item in (one, other):
                quarter = round(item["rotation"][1] / 90) % 2 == 1
                half_w, half_d = ((item["size"]["d"], item["size"]["w"]) if quarter else (item["size"]["w"], item["size"]["d"]))
                boxes.append((item["position"][0], item["position"][2], half_w / 2, half_d / 2))
            across_x = boxes[0][2] + boxes[1][2] - abs(boxes[0][0] - boxes[1][0])
            across_z = boxes[0][3] + boxes[1][3] - abs(boxes[0][1] - boxes[1][1])
            if across_x > 0.08 and across_z > 0.08:
                found.append(f"{one['name']} / {other['name']}")
    return found[:6]


# Sizes a piece can have, (lowest, highest) for its width, height and depth: Deepy sometimes gives a bed the size of a wall or a door
# the width of a sideboard, and a room built from that is useless. Out of range, a size is brought back into it, and said so.
SIZE_LIMITS = {
    "bed": ((0.8, 2.0), (0.25, 1.3), (1.8, 2.3)),
    "nightstand": ((0.3, 0.75), (0.3, 0.85), (0.25, 0.6)),
    "cabinet": ((0.4, 2.6), (0.3, 1.4), (0.25, 0.7)),
    "wardrobe": ((0.5, 4.0), (1.4, 2.8), (0.35, 0.8)),
    "tv": ((0.5, 2.4), (0.3, 1.4), (0.02, 0.3)),
    "pouf": ((0.3, 0.9), (0.25, 0.55), (0.3, 0.9)),
    "chair": ((0.35, 0.7), (0.7, 1.1), (0.35, 0.7)),
    "armchair": ((0.6, 1.1), (0.6, 1.2), (0.6, 1.0)),
    "sofa": ((1.2, 3.5), (0.6, 1.1), (0.7, 1.8)),
    "desk": ((0.7, 2.2), (0.65, 0.85), (0.45, 1.0)),
    "table": ((0.5, 3.0), (0.4, 1.15), (0.5, 1.5)),
    "lamp": ((0.12, 0.7), (0.2, 1.9), (0.12, 0.7)),
    "picture": ((0.15, 3.0), (0.15, 2.2), (0.01, 0.08)),
}
DOOR_LIMITS = ((0.6, 1.0), (1.9, 2.4))  # a door's width and its top; wider ones are double doors and say so ("double")


def fit_size(shape: str, w: float, h: float, d: float, name: str, resized: list[str]) -> tuple[float, float, float]:
    """A piece's size brought into the sizes its kind can have (SIZE_LIMITS); what was changed goes into `resized`."""
    limits = SIZE_LIMITS.get(shape)
    if not limits:
        return w, h, d
    if shape == "bed" and w > limits[0][1] and limits[2][0] <= d <= limits[0][1]:
        w, d = d, w  # width and length swapped
    fitted = tuple(min(max(value, low), high) for value, (low, high) in zip((w, h, d), limits))
    if name and any(abs(a - b) > 0.01 for a, b in zip(fitted, (w, h, d))):
        resized.append(f"{name} ({w:.2f}×{h:.2f}×{d:.2f} → {fitted[0]:.2f}×{fitted[1]:.2f}×{fitted[2]:.2f} m)")
    return fitted


def slide_door(gap: dict[str, Any], blocked: list[tuple[float, float]], gaps: list[dict[str, Any]], length: float) -> bool:
    """Moves a door off the pieces it runs into (`blocked`, spans along its wall): to the nearest place beside them where it fits
    without running into another opening or piece. False if there is none, and then it stays."""
    span = gap["end"] - gap["start"]
    middle = (gap["start"] + gap["end"]) / 2
    taken = [(other["start"], other["end"]) for other in gaps if other is not gap] + list(blocked)
    places = []
    for left_edge, right_edge in blocked:
        places += [(right_edge + 0.1, right_edge + 0.1 + span), (left_edge - 0.1 - span, left_edge - 0.1)]
    for left, right in sorted(places, key=lambda place: abs((place[0] + place[1]) / 2 - middle)):
        if left >= 0.05 and right <= length - 0.05 and not any(a < right - 0.01 and left + 0.01 < b for a, b in taken):
            gap["start"], gap["end"] = left, right
            return True
    return False


# Shapes whose front is shown with its own picture cut from the photo (a painting, a screen, a door, a wardrobe's doors); the others take
# only their colour.
TEXTURED_SHAPES = ("picture", "tv", "door", "wardrobe")


def photo_looks(folder: Path, objects: list[dict[str, Any]], spec: dict[str, Any], views: list[dict[str, Any]], prefix: str) -> None:
    """Colours from the room's photos, given to its clay: each piece, door and window takes the colour of its box in a photo ("look":
    {"picture", "box"} in its row of the table, chosen in the review), and a flat one (TEXTURED_SHAPES) its picture too, kept under
    textures/; each wall takes the colour of its band in the photos, and the floor of the bottom of the photos, leaving out the boxes of
    the things in front. A robust colour: the median, of the middle of the box (its edges are often the wall behind)."""
    import numpy as np
    from PIL import Image
    cache: dict[str, Any] = {}

    def picture(path: str):
        if path not in cache:
            try:
                with Image.open(folder / path) as image:
                    cache[path] = image.convert("RGB")
            except (OSError, ValueError):
                cache[path] = None
        return cache[path]

    def hex_of(pixels) -> str | None:
        if pixels is None or len(pixels) < 20:
            return None
        median = np.median(pixels.reshape(-1, 3), axis=0)
        return "#%02x%02x%02x" % tuple(int(v) for v in median)

    def crop(path: str, box, inset: float):
        image = picture(path)
        if image is None:
            return None
        try:
            left, top, right, bottom = (float(value) / 1000 for value in box)
        except (TypeError, ValueError):
            return None
        width, height = image.size
        dx, dy = (right - left) * inset, (bottom - top) * inset
        area = (int((left + dx) * width), int((top + dy) * height), int((right - dx) * width), int((bottom - dy) * height))
        if area[2] - area[0] < 4 or area[3] - area[1] < 4:
            return None
        return image.crop(area)

    items, openings = spec.get("items") or [], spec.get("openings") or []
    textures = folder / "textures"
    for item in objects:
        rows, index = (items, item.get("spec_item")) if item.get("spec_item", -1) >= 0 else (openings, item.get("spec_opening", -1))
        if index is None or not 0 <= index < len(rows) or not isinstance(rows[index], dict):
            continue
        look = rows[index].get("look")
        if not isinstance(look, dict) or not look.get("picture") or not isinstance(look.get("box"), list) or len(look["box"]) != 4:
            continue
        middle = crop(look["picture"], look["box"], 0.2)
        colour = hex_of(np.asarray(middle)) if middle is not None else None
        if colour:
            item["color"] = colour
        if item.get("shape") in TEXTURED_SHAPES:
            whole = crop(look["picture"], look["box"], 0.02)
            if whole is not None:
                textures.mkdir(exist_ok=True)
                name = f"{prefix}_{'i' if rows is items else 'o'}{index}.jpg"
                whole.thumbnail((1024, 1024))
                whole.save(textures / name, quality=88)
                item["texture"] = f"textures/{name}"
    # The walls and the floor, from the bands the photos paint and the bottom of the photos, without the things in front.
    samples: dict[str, list] = {}
    for view in views:
        image = picture(view.get("picture") or "")
        if image is None:
            continue
        small = np.asarray(image.resize((200, max(1, round(200 * image.height / image.width)))))
        height, width = small.shape[:2]
        ys, xs = np.mgrid[0:height, 0:width]
        u, v = xs / width * 1000, ys / height * 1000
        free = np.ones((height, width), bool)
        for entry in view.get("seen") or []:
            left, top, right, bottom = entry["box"]
            free &= ~((u >= left) & (u <= right) & (v >= top) & (v <= bottom))
        walls, splits = view.get("walls") or [], view.get("splits") or []
        band = np.full((height, width), len(walls) - 1)
        for index in range(len(splits) - 1, -1, -1):
            line = splits[index]["top"] + (splits[index]["bottom"] - splits[index]["top"]) * v / 1000
            band[u < line] = index
        for index, wall in enumerate(walls):
            pick = free & (band == index) & (v > 80) & (v < 600)
            samples.setdefault(wall, []).append(small[pick])
        samples.setdefault("floor", []).append(small[free & (v > 880)])
    colours = {key: hex_of(np.concatenate(parts)) for key, parts in samples.items() if parts and sum(len(part) for part in parts) >= 20}
    for item in objects:
        colour = colours.get(item.get("spec_wall") or "")
        if colour:
            item["color"] = colour


def cut_stair_holes(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """v124: the hole in the floor above a staircase: every flight of a house's plan (plan_stairs) opens the floor of the storey above
    where it stands, so that it reaches the floor above instead of running into it. A floor (a flat plane) is cut into the pieces
    round the hole."""
    flights = [item for item in objects if item.get("type") == "stairs" and item.get("plan_stairs")]
    if not flights:
        return objects
    storeys = sorted({int(item.get("level") or 0) for item in objects})
    holes: dict[int, list[tuple[float, float, float, float]]] = {}
    for flight in flights:
        level = int(flight.get("level") or 0)
        above = next((value for value in storeys if value > level), None)
        if above is None:
            continue
        size = flight.get("size") or {}
        w, d = float(size.get("w") or 1.0), float(size.get("d") or 2.5)
        if round(float((flight.get("rotation") or [0, 0, 0])[1]) / 90) % 2:
            w, d = d, w
        x, z = float(flight["position"][0]), float(flight["position"][2])
        holes.setdefault(above, []).append((x - w / 2 - 0.05, z - d / 2 - 0.05, x + w / 2 + 0.05, z + d / 2 + 0.05))
    out = []
    for item in objects:
        level = int(item.get("level") or 0)
        if item.get("type") != "plane" or item.get("spec_wall") != "floor" or level not in holes:
            out.append(item)
            continue
        size = item.get("size") or {}
        pw, pd = float(size.get("w") or 0), float(size.get("d") or 0)
        px, pz = float(item["position"][0]), float(item["position"][2])
        pieces = [(px - pw / 2, pz - pd / 2, px + pw / 2, pz + pd / 2)]
        for hx0, hz0, hx1, hz1 in holes[level]:
            kept = []
            for x0, z0, x1, z1 in pieces:
                if hx1 <= x0 or hx0 >= x1 or hz1 <= z0 or hz0 >= z1:
                    kept.append((x0, z0, x1, z1))
                    continue
                cx0, cx1, cz0, cz1 = max(x0, hx0), min(x1, hx1), max(z0, hz0), min(z1, hz1)
                kept += [(x0, z0, cx0, z1), (cx1, z0, x1, z1), (cx0, z0, cx1, cz0), (cx0, cz1, cx1, z1)]
            pieces = [piece for piece in kept if piece[2] - piece[0] > 0.02 and piece[3] - piece[1] > 0.02]
        if len(pieces) == 1 and pieces[0] == (px - pw / 2, pz - pd / 2, px + pw / 2, pz + pd / 2):
            out.append(item)
            continue
        for number, (x0, z0, x1, z1) in enumerate(pieces):
            out.append({**item, "id": f"{item.get('id', 'floor')}_h{number}", "position": [round((x0 + x1) / 2, 3), item["position"][1], round((z0 + z1) / 2, 3)],
                        "size": {**size, "w": round(x1 - x0, 3), "d": round(z1 - z0, 3)}})
    return out


def roof_objects(spec: dict[str, Any], width: float, depth: float, knee: float, t: float) -> list[dict[str, Any]]:
    """v124: a sloped roof over a room whose walls stop at the knee height: the roof's planes (thin boxes at the pitch), and the walls up
    under them at the gable ends (triangles) or, for a one-slope roof, the high wall and the two side triangles. The room's inside runs
    from -W/2 to W/2 (x) and -D/2 to D/2 (z); its back wall is at -D/2, the top of the plan."""
    pitch = math.radians(min(60.0, max(10.0, float(spec.get("pitch") or 35.0))))
    W, D = width + 2 * t, depth + 2 * t  # outside to outside
    overhang, thick = 0.3, 0.12
    out: list[dict[str, Any]] = []

    def panel(name: str, centre: tuple[float, float, float], across: float, run: float, rise_dir: tuple[int, int]) -> None:
        # a plate run long down the slope and across long along it, rising towards rise_dir (dx, dz)
        dx, dz = rise_dir
        length = run / math.cos(pitch) + overhang
        if dz:
            size, rotation = {"w": across + 2 * overhang, "h": thick, "d": length}, [-math.degrees(pitch) * dz, 0, 0]
        else:
            size, rotation = {"w": length, "h": thick, "d": across + 2 * overhang}, [0, 0, math.degrees(pitch) * dx]
        out.append({"type": "box", "name": name, "position": [round(c, 3) for c in centre], "rotation": [round(r, 2) for r in rotation],
                    "size": {key: round(value, 3) for key, value in size.items()}, "roof_part": True})

    if spec.get("roof") == "gable":
        along_x = spec.get("ridge", "x") == "x"  # the ridge runs along x: the slopes go down to the back and front walls
        span = D if along_x else W
        rise = span / 2 * math.tan(pitch)
        y = knee + rise / 2
        if along_x:
            panel("Teulada (vessant del fons)", (0.0, y, -span / 4), W, span / 2, (0, 1))
            panel("Teulada (vessant de davant)", (0.0, y, span / 4), W, span / 2, (0, -1))
            for sign, name in ((-1, "esquerra"), (1, "dreta")):
                out.append({"type": "gable", "name": f"Paret {name} (capçal)", "position": [round(sign * (width / 2 + t / 2), 3), round(knee, 3), 0.0],
                            "rotation": [0, 90, 0], "size": {"w": round(D, 3), "h": round(rise, 3), "d": round(t, 3)}, "roof_part": True})
        else:
            panel("Teulada (vessant esquerre)", (-span / 4, y, 0.0), D, span / 2, (1, 0))
            panel("Teulada (vessant dret)", (span / 4, y, 0.0), D, span / 2, (-1, 0))
            for sign, name in ((-1, "del fons"), (1, "de davant")):
                out.append({"type": "gable", "name": f"Paret {name} (capçal)", "position": [0.0, round(knee, 3), round(sign * (depth / 2 + t / 2), 3)],
                            "rotation": [0, 0, 0], "size": {"w": round(W, 3), "h": round(rise, 3), "d": round(t, 3)}, "roof_part": True})
    else:  # one slope, low on the side "low" (up = the back wall), high on the other
        low = spec.get("low") or "up"
        rise_dir = {"up": (0, 1), "down": (0, -1), "left": (1, 0), "right": (-1, 0)}[low]
        dx, dz = rise_dir
        span = D if dz else W
        rise = span * math.tan(pitch)
        panel("Teulada", (0.0, knee + rise / 2, 0.0), W if dz else D, span, rise_dir)
        # the high wall, from the knee up to the roof
        if dz:
            out.append({"type": "wall", "name": "Paret alta", "position": [0.0, round(knee, 3), round(dz * (depth / 2 + t / 2), 3)], "rotation": [0, 0, 0],
                        "size": {"w": round(W, 3), "h": round(rise, 3), "d": round(t, 3)}, "roof_part": True})
        else:
            out.append({"type": "wall", "name": "Paret alta", "position": [round(dx * (width / 2 + t / 2), 3), round(knee, 3), 0.0], "rotation": [0, 0, 0],
                        "size": {"w": round(t, 3), "h": round(rise, 3), "d": round(D, 3)}, "roof_part": True})
        # the two side triangles, their high end towards the high wall: a slope's high end is at its +x, turned to (dx, dz)
        turn = round(math.degrees(math.atan2(-dz, dx)), 1)
        for sign in (-1, 1):
            if dz:
                position = [round(sign * (width / 2 + t / 2), 3), round(knee, 3), 0.0]
            else:
                position = [0.0, round(knee, 3), round(sign * (depth / 2 + t / 2), 3)]
            out.append({"type": "slope", "name": "Paret lateral (sota la teulada)", "position": position, "rotation": [0, turn, 0],
                        "size": {"w": round(span, 3), "h": round(rise, 3), "d": round(t, 3)}, "roof_part": True})
    return out


def room_objects(spec: dict[str, Any], walls_only: bool = False) -> dict[str, Any]:
    """A room described by its size, the openings on each wall and where each thing stands, built as clay objects: walls of full height
    with gaps for doors and windows (and the wall under and over each), a door or window in each gap, and the furniture turned with its
    back to its wall, standing on the floor or hanging at its height. The room's inside runs from x = -W/2 (left) to W/2 and from z = -D/2
    (back) to D/2 (front); a distance along a wall is measured from the corner it names ("corner": the neighbouring wall), or else
    from its left end as you face it from inside."""
    def number(value, default, low=0.0, high=50.0):
        try:
            value = float(str(value).replace(",", "."))
        except (TypeError, ValueError):
            return default
        return min(high, max(low, value)) if math.isfinite(value) else default
    room = spec.get("room") or {}
    width, depth = number(room.get("width"), 4.0, 1.0, 30.0), number(room.get("depth"), 4.0, 1.0, 30.0)
    height = number(room.get("height"), 2.6, 2.0, 6.0)
    # v123: outside (a patio, a terrace) or round a void, the walls are a low one (a parapet, a railing); what stands there keeps its height
    wall_top = number(spec.get("wall_height"), height, 0.3, height)
    t = WALL_THICKNESS
    # Each wall: its length, and how a point "along" it (from its left end, seen from inside) maps to x, z; the inward direction.
    walls = {
        "back": {"length": width, "point": lambda a: (-width / 2 + a, -depth / 2), "inward": (0, 1), "turn": 0},
        "front": {"length": width, "point": lambda a: (width / 2 - a, depth / 2), "inward": (0, -1), "turn": 180},
        "left": {"length": depth, "point": lambda a: (-width / 2, depth / 2 - a), "inward": (1, 0), "turn": 90},
        "right": {"length": depth, "point": lambda a: (width / 2, -depth / 2 + a), "inward": (-1, 0), "turn": -90},
    }
    objects: list[dict[str, Any]] = [{"id": "floor", "type": "plane", "name": "Terra", "position": [0, 0, 0], "rotation": [0, 0, 0], "spec_wall": "floor",
                                      "size": {"w": round(width + 2 * t, 3), "h": 0.02, "d": round(depth + 2 * t, 3)}}]
    if spec.get("void"):  # v123: open to the storey below: no floor
        objects = []
    elif spec.get("ground") in GROUNDS:  # v123: grass, paving, deck... in its colour
        objects[0]["color"] = GROUNDS[spec["ground"]]
    elif spec.get("outdoor"):
        objects[0]["color"] = GROUNDS["paving"]
    # Deepy says which corner a distance is measured from (the neighbouring wall): far less confusing than "from the left end as you face
    # it", which it read one way in one answer and the other way in the next. A wall's left end, seen from inside, is at this neighbour.
    left_end = {"back": "left", "front": "right", "left": "front", "right": "back"}
    ends = {"back": ("left", "right"), "front": ("left", "right"), "left": ("back", "front"), "right": ("back", "front")}

    def from_left(wall: str, raw: dict[str, Any], key: str, span: float, default: float) -> float:
        """A distance along a wall from its left end, from "corner" + key (or "from"/"along" measured from the left end, as before)."""
        corner = str(raw.get("corner") or "").strip().casefold()
        length = walls[wall]["length"]
        value = number(raw.get(key), None, 0.0, length) if key in raw else None
        if value is None:
            return default
        if corner in ends[wall] and corner != left_end[wall]:
            return length - value - span  # measured from the other end
        return value

    openings: dict[str, list[dict[str, float]]] = {name: [] for name in walls}
    resized: list[str] = []
    for opening_index, raw in enumerate(spec.get("openings") or []):
        if not isinstance(raw, dict):
            continue
        wall = str(raw.get("wall") or "").strip().casefold()
        if wall not in walls:
            continue
        kind = str(raw.get("kind") or "door").strip().casefold()
        kind = "window" if kind.startswith("win") else "passage" if kind.startswith(("pass", "open", "arch")) else "door"
        length = walls[wall]["length"]
        span = number(raw.get("width"), DOOR_SIZE[0] if kind != "window" else 1.0, 0.3, length)
        wide = str(raw.get("style") or "") in ("sliding", "folding", "garage")  # v122: these are as wide as they are drawn
        if kind == "door" and not raw.get("double") and not wide and not (DOOR_LIMITS[0][0] <= span <= DOOR_LIMITS[0][1]):
            resized.append(f"porta ({span:.2f} m → {min(max(span, DOOR_LIMITS[0][0]), DOOR_LIMITS[0][1]):.2f} m)")
            span = min(max(span, DOOR_LIMITS[0][0]), DOOR_LIMITS[0][1])
        start = from_left(wall, raw, "start" if "start" in raw else "from", span, (length - span) / 2)
        start = min(max(start, 0.0), max(0.0, length - span))
        sill = 0.0 if kind != "window" else number(raw.get("sill"), 0.9, 0.0, height - 0.3)
        top = number(raw.get("top"), (min(height, 2.3) if str(raw.get("style") or "") == "garage" else DOOR_SIZE[1]) if kind != "window" else min(height - 0.3, 2.1), sill + 0.3, height)
        if kind == "door":
            top = min(max(top, DOOR_LIMITS[1][0]), DOOR_LIMITS[1][1], height)
        gap = {"kind": kind, "start": start, "end": start + span, "sill": sill, "top": top, "spec": opening_index,
               "open_join": bool(raw.get("open_join")), "open": bool(raw.get("open")) and kind == "door"}
        if kind == "window":  # how it looks: a deep sill inside to put pots on, a blind
            look = clean_style("window", {**(raw.get("style") if isinstance(raw.get("style"), dict) else {}),
                                          **{key: raw[key] for key in ("ledge", "blind", "panes") if key in raw}})
            if look:
                gap["style"] = look
        openings[wall].append(gap)
    # Built-in wardrobes: a niche in their wall, as deep as they are, so their doors are flush with the wall around them instead of
    # standing out in front of it. The wall goes on over a wardrobe that stops short of the ceiling.
    niches: dict[int, dict[str, float]] = {}
    for index, raw in enumerate(spec.get("items") or [] if not walls_only else []):
        if not isinstance(raw, dict) or not is_built_in(raw):
            continue
        if raw.get("plan_item"):  # v132: a plan draws a built-in inside the room, in front of its wall: no niche cut out behind it
            continue
        wall = str(raw.get("wall") or "").strip().casefold()
        if wall not in walls:
            continue
        length = walls[wall]["length"]
        w, h, d = fit_size(str(raw.get("shape") or "wardrobe").strip().casefold(), number(raw.get("w"), 1.2, 0.3, 10.0),
                           number(raw.get("h"), height, 0.5, height), number(raw.get("d"), 0.6, 0.2, 1.2), "", [])
        w, h = min(w, length), min(h, height)
        if h > height - 0.25:
            h = height  # up to the ceiling, as most are
        along = from_left(wall, raw, "along", 0.0, length / 2)
        along = min(max(along, w / 2), length - w / 2)
        start, end = along - w / 2, along + w / 2
        clash = [gap for gap in openings[wall] if gap["start"] < end - 0.02 and start + 0.02 < gap["end"]]
        for gap in [gap for gap in clash if gap["kind"] != "window"]:
            # A door can't open through a built-in wardrobe: it was misplaced. Put it just beside the wardrobe.
            if slide_door(gap, [(start, end)], openings[wall], length):
                clash.remove(gap)
        if clash:
            continue  # it would cut through a window: Deepy misread one of them; leave it standing in front
        niche = {"kind": "niche", "start": along - w / 2, "end": along + w / 2, "sill": 0.0, "top": h, "depth": d, "along": along, "h": h}
        openings[wall].append(niche)
        niches[index] = {**niche, "wall": wall}
    # A door can't open into a piece standing against its wall (a sideboard, a TV hung at its height): put the door beside it.
    against: dict[str, list[tuple[float, float]]] = {name: [] for name in walls}
    for index, raw in enumerate(spec.get("items") or [] if not walls_only else []):
        if not isinstance(raw, dict) or index in niches:
            continue
        wall = str(raw.get("wall") or "").strip().casefold()
        shape = str(raw.get("shape") or "").strip().casefold()
        if wall not in walls or shape in ("picture", "plant", "lamp", "rug"):
            continue
        w, h, d = fit_size(shape, number(raw.get("w"), 0.6, 0.02, 10.0), number(raw.get("h"), 0.8, 0.005, height),
                           number(raw.get("d"), 0.6, 0.01, 10.0), "", [])
        bottom = number(raw.get("bottom"), 0.0, 0.0, height)
        if bottom > 1.9 or w > walls[wall]["length"]:
            continue
        along = from_left(wall, raw, "along", 0.0, walls[wall]["length"] / 2)
        against[wall].append((along - w / 2, along + w / 2))
    for wall, gaps in openings.items():
        for gap in [gap for gap in gaps if gap["kind"] == "door"]:
            blocking = [span for span in against[wall] if span[0] < gap["end"] - 0.02 and gap["start"] + 0.02 < span[1]]
            if blocking:
                slide_door(gap, against[wall], gaps, walls[wall]["length"])
    count = 0

    def add(item: dict[str, Any]) -> None:
        nonlocal count
        count += 1
        objects.append({"id": f"o{count}", "rotation": [0, 0, 0], **item})

    for name, wall in walls.items():
        # The back and front walls run on over the corners, so the four meet.
        extra = t if name in ("back", "front") else 0.0
        inward = wall["inward"]
        centre_of = lambda a: (wall["point"](a)[0] - inward[0] * t / 2, wall["point"](a)[1] - inward[1] * t / 2)
        along_x = name in ("back", "front")
        def piece(a0: float, a1: float, y0: float, y1: float, label: str) -> None:
            if a1 - a0 < 0.02 or y1 - y0 < 0.02:
                return
            x, z = centre_of((a0 + a1) / 2)
            add({"type": "wall", "name": f"{WALL_NAMES[name]}{label}", "position": [round(x, 3), round(y0, 3), round(z, 3)],
                 "size": {"w": round(a1 - a0, 3) if along_x else t, "h": round(y1 - y0, 3), "d": t if along_x else round(a1 - a0, 3)}, "spec_wall": name})
        cursor = -extra
        # v145: two gaps that overlap, one of them an opening without a door (an open plan's side over Deepy's narrower passage),
        # are one opening as wide as both: before, the second was dropped and a wall stood beside the narrow one
        # v169: a door drawn on a side read as open means that side has a wall (the plan draws a door only in a wall): the open stretch
        # across it goes, and the wall stands round the door. Before, the door was swallowed by the open stretch and never built.
        doors = [gap for gap in openings[name] if gap["kind"] in ("door", "window") and not gap.get("open_join")]
        openings[name] = [gap for gap in openings[name] if not (gap.get("open_join") and any(
            gap["start"] < door["end"] - 0.01 and door["start"] < gap["end"] - 0.01 for door in doors))]
        joined: list[dict[str, Any]] = []
        for gap in sorted(openings[name], key=lambda entry: entry["start"]):
            last = joined[-1] if joined else None
            if last and gap["start"] < last["end"] - 0.01 and "passage" in (last["kind"], gap["kind"]) and "niche" not in (last["kind"], gap["kind"]):
                last.update(kind="passage", start=min(last["start"], gap["start"]), end=max(last["end"], gap["end"]), sill=0.0,
                            top=max(last["top"], gap["top"]))
                last.pop("style", None)
                continue
            joined.append(dict(gap))
        for gap in joined:
            if gap["start"] < cursor - 0.01:
                continue  # overlaps the one before
            piece(cursor, gap["start"], 0.0, wall_top, "")
            piece(gap["start"], gap["end"], 0.0, gap["sill"], " (sota la finestra)")
            piece(gap["start"], gap["end"], gap["top"], wall_top, " (sobre l'armari)" if gap["kind"] == "niche"
                  else " (sobre la " + ("finestra)" if gap["kind"] == "window" else "porta)"))
            if gap["kind"] == "niche":  # the niche's back and sides, behind the wall's face
                deep = gap["depth"]
                for a0, a1, offset, thick in ((gap["start"] - t, gap["end"] + t, deep + t / 2, t),
                                              (gap["start"] - t, gap["start"], (deep + t) / 2, deep - t),
                                              (gap["end"], gap["end"] + t, (deep + t) / 2, deep - t)):
                    if thick < 0.02:
                        continue
                    px, pz = wall["point"]((a0 + a1) / 2)
                    px, pz = px - inward[0] * offset, pz - inward[1] * offset
                    add({"type": "wall", "name": f"{WALL_NAMES[name]} (nínxol de l'armari)", "position": [round(px, 3), 0.0, round(pz, 3)],
                         "size": {"w": round(a1 - a0, 3) if along_x else round(thick, 3), "h": round(gap["top"], 3),
                                  "d": round(thick, 3) if along_x else round(a1 - a0, 3)}})
            elif gap["kind"] == "door" and gap.get("open") and not gap.get("style"):
                # v169: an open door: its leaf turned on its hinge (the opening's left end) into the room, square to the wall
                hx, hz = centre_of(gap["start"])
                span = gap["end"] - gap["start"]
                x, z = hx + inward[0] * (span / 2 + t / 2), hz + inward[1] * (span / 2 + t / 2)
                add({"type": "box", "shape": "door", "name": "Porta (oberta)", "position": [round(x, 3), 0.0, round(z, 3)],
                     "rotation": [0, (wall["turn"] + 90) % 360, 0], "size": {"w": round(span, 3), "h": round(gap["top"], 3), "d": 0.04},
                     "spec_opening": gap["spec"]})
            elif gap["kind"] != "passage":
                x, z = centre_of((gap["start"] + gap["end"]) / 2)
                add({"type": "box", "shape": gap["kind"], "name": ("Finestral" if gap["sill"] < 0.05 else "Finestra") if gap["kind"] == "window" else "Porta",
                     "position": [round(x, 3), round(gap["sill"], 3), round(z, 3)], "rotation": [0, wall["turn"], 0],
                     "size": {"w": round(gap["end"] - gap["start"], 3), "h": round(gap["top"] - gap["sill"], 3), "d": t}, "spec_opening": gap["spec"],
                     **({"style": gap["style"]} if gap.get("style") else {})})
            cursor = gap["end"]
        piece(cursor, wall["length"] + extra, 0.0, wall_top, "")
    if not walls_only:
        faces_turn = {"back": 180, "front": 0, "left": -90, "right": 90}  # a free item's front looking at that wall
        seen: list[tuple[str, str, float, float, str]] = []
        first = len(objects)
        for index, raw in enumerate(spec.get("items") or []):
            if not isinstance(raw, dict):
                continue
            niche = niches.get(index)
            # Deepy sometimes writes a piece twice (the same thing seen in two photos): the same kind on the same wall within 40 cm is one.
            key_name = str(raw.get("what") or raw.get("name") or raw.get("shape") or "").strip().casefold()
            key_wall = str(raw.get("wall") or "none").strip().casefold()
            try:
                key_along = float(raw.get("along") if raw.get("along") is not None else raw.get("x") or 0)
                key_corner = str(raw.get("corner") or "")
                key_z = float(raw.get("z") or 0)
            except (TypeError, ValueError):
                key_along, key_corner, key_z = 0.0, "", 0.0
            twin = next((entry for entry in seen if entry[0] == key_name and entry[1] == key_wall and entry[4] == key_corner
                         and abs(entry[2] - key_along) < 0.4 and abs(entry[3] - key_z) < 0.4), None)
            if twin:
                continue
            seen.append((key_name, key_wall, key_along, key_z, key_corner))
            shape = str(raw.get("shape") or "").strip().casefold()
            shape = shape if shape in SHAPES else "box"
            w, h, d = number(raw.get("w"), 0.6, 0.02, 10.0), number(raw.get("h"), 0.8, 0.005, height), number(raw.get("d"), 0.6, 0.01, 10.0)
            w, h, d = fit_size(shape, w, h, d, str(raw.get("what") or raw.get("name") or shape), resized)
            lifted = raw.get("bottom")
            if lifted is None and isinstance(raw.get("style"), dict):  # Deepy sometimes writes it inside "style"
                lifted = raw["style"].get("bottom")
            if lifted is None and shape == "picture":  # a picture or mirror with no height given hangs at about eye level
                lifted = min(1.2, max(0.0, height - h))
            bottom = number(lifted, 0.0, 0.0, height - h if height > h else 0.0)
            wall_name = str(raw.get("wall") or "none").strip().casefold()
            if niche:  # in its niche: its front on the wall's face
                wall = walls[niche["wall"]]
                w, h, d = niche["end"] - niche["start"], niche["h"], niche["depth"]
                x, z = wall["point"](niche["along"])
                x, z = x - wall["inward"][0] * d / 2, z - wall["inward"][1] * d / 2
                turn, bottom = wall["turn"], 0.0
            elif wall_name in walls:
                wall = walls[wall_name]
                along = from_left(wall_name, raw, "along", 0.0, wall["length"] / 2)
                along = min(max(along, w / 2), wall["length"] - w / 2) if wall["length"] > w else wall["length"] / 2
                if bottom == 0.0 and h < 0.6 and shape in ("plant", "box", "lamp"):  # a pot under a window sits on its sill
                    sill = next((gap["sill"] for gap in openings[wall_name] if gap["kind"] == "window" and gap["sill"] > 0.3
                                 and gap["start"] - 0.05 <= along <= gap["end"] + 0.05), None)
                    if sill is not None and sill + h <= height:
                        bottom = sill
                x, z = wall["point"](along)
                x, z = x + wall["inward"][0] * d / 2, z + wall["inward"][1] * d / 2
                turn = wall["turn"]
            else:
                spread = 30.0 if raw.get("outside") else 0.0  # v134: a piece outside the house stands where it is
                x = number(raw.get("x"), width / 2, -spread, width + spread) - width / 2
                z = number(raw.get("z"), depth / 2, -spread, depth + spread) - depth / 2
                turn = faces_turn.get(str(raw.get("faces") or "front").strip().casefold(), 0)
                if isinstance(raw.get("turn"), (int, float)):  # v114: any angle (a piece from a plan set askew)
                    turn = round(float(raw["turn"]), 1)
            label = raw.get("what") or raw.get("name") or raw.get("label") or shape
            item = {"type": "box", "name": str(label)[:80], "position": [round(x, 3), round(bottom, 3), round(z, 3)],
                    "rotation": [0, turn, 0], "size": {"w": round(w, 3), "h": round(h, 3), "d": round(d, 3)}, "spec_item": index}
            if shape != "box":
                item["shape"] = shape
                style = clean_style(shape, raw.get("style"))
                if niche and shape in STYLES and "built_in" in STYLES[shape]:
                    style["built_in"] = "yes"
                if style:
                    item["style"] = style
            add(item)
        stack_small(objects[first:], walls, openings, height)
    # v118: the stairs of a house's plan: a flight from this floor up to the next, where the plan draws it, rising the way its arrow points
    for flight in spec.get("stairs") or []:
        if not isinstance(flight, dict):
            continue
        kind = flight.get("kind")
        fx = round(number(flight.get("x"), width / 2, -1.0, width + 1.0) - width / 2, 3)
        fz = round(number(flight.get("z"), depth / 2, -1.0, depth + 1.0) - depth / 2, 3)
        fw, fd = number(flight.get("w"), 1.0, 0.05, 30.0), number(flight.get("d"), 1.0, 0.05, 30.0)
        label = str(flight.get("what") or kind or "")[:80]
        if kind == "landing":  # v125
            add({"type": "box", "name": label or "Replà", "position": [fx, 0.0, fz], "rotation": [0, 0, 0],
                 "size": {"w": round(fw, 3), "h": round(number(flight.get("h"), 1.5, 0.1, 8.0), 3), "d": round(fd, 3)}, "plan_landing": True})
            continue
        if kind == "tree":  # v123: a trunk and a crown as wide as the plan draws it
            crown = min(max((fw + fd) / 2, 1.2), 14.0)
            add({"type": "cylinder", "name": f"{label} (tronc)", "position": [fx, 0.0, fz], "size": {"w": 0.3, "h": round(min(3.0, 0.9 + crown * 0.25), 3), "d": 0.3},
                 "color": FEATURE_COLOURS["trunk"], "plan_feature": "tree"})
            add({"type": "sphere", "name": label, "position": [fx, round(min(3.0, 0.9 + crown * 0.25) - 0.3, 3), fz],
                 "size": {"w": round(fw, 3), "h": round(crown * 0.85, 3), "d": round(fd, 3)}, "color": FEATURE_COLOURS["crown"], "plan_feature": "tree"})
            continue
        if kind in ("shrub", "hedge", "pool", "fence"):
            size = {"shrub": {"w": fw, "h": min(1.5, max(0.4, 0.7 * max(fw, fd))), "d": fd},
                    "hedge": {"w": fw, "h": 1.4, "d": fd},
                    "pool": {"w": fw, "h": 0.04, "d": fd},
                    "fence": {"w": fw if fw >= fd else 0.06, "h": 1.2, "d": fd if fd > fw else 0.06}}[kind]
            add({"type": "sphere" if kind == "shrub" else "box", "name": label, "position": [fx, 0.0, fz], "rotation": [0, 0, 0],
                 "size": {key: round(value, 3) for key, value in size.items()}, "color": FEATURE_COLOURS[kind], "plan_feature": kind})
            continue
        if kind == "column":
            add({"type": "box", "name": str(flight.get("what") or "Pilar")[:80], "rotation": [0, 0, 0],
                 "position": [round(number(flight.get("x"), width / 2, -1.0, width + 1.0) - width / 2, 3), 0.0,
                              round(number(flight.get("z"), depth / 2, -1.0, depth + 1.0) - depth / 2, 3)],
                 "size": {"w": round(number(flight.get("w"), 0.3, 0.1, 2.0), 3), "h": round(height, 3), "d": round(number(flight.get("d"), 0.3, 0.1, 2.0), 3)},
                 "plan_column": True})
            continue
        sw, sd = number(flight.get("w"), 1.0, 0.5, 6.0), number(flight.get("d"), 2.8, 0.6, 12.0)
        sh = number(flight.get("h"), height + 0.3, 0.2, 8.0)
        add({"type": "stairs", "name": str(flight.get("what") or "Escala")[:80], "rotation": [0, round(number(flight.get("turn"), 0.0, -720.0, 720.0), 1), 0],
             "position": [round(number(flight.get("x"), width / 2, -1.0, width + 1.0) - width / 2, 3), round(number(flight.get("bottom"), 0.0, 0.0, 8.0), 3),
                          round(number(flight.get("z"), depth / 2, -1.0, depth + 1.0) - depth / 2, 3)],
             "size": {"w": round(sw, 3), "h": round(sh, 3), "d": round(sd, 3)}, "plan_stairs": True})
    if spec.get("roof") in ROOF_KINDS:  # v124: an attic: low walls (knee walls) and the roof's slopes over the room, with its gable walls
        for item in roof_objects(spec, width, depth, wall_top, t):
            add(item)
    camera = spec.get("camera") if isinstance(spec.get("camera"), dict) else {}
    cx = number(camera.get("x"), width * 0.85, 0.0, width) - width / 2
    cz = number(camera.get("z"), depth * 0.9, 0.0, depth) - depth / 2
    cy = number(camera.get("height"), 1.5, 0.3, height)
    # Photo 1 faces the back wall: look at its middle, a little lower than the eye.
    view = {"position": [round(cx, 3), round(cy, 3), round(cz, 3)], "target": [0.0, round(min(cy, 1.3), 3), round(-depth / 2, 3)],
            "lens": number(camera.get("lens"), 26, 12, 120)}
    return {"objects": objects, "camera": view, "warnings": overlaps(objects), "resized": resized}


def ffmpeg_executable() -> str:
    try:
        import imageio_ffmpeg  # WanGP ships it
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        found = shutil.which("ffmpeg")
        if not found:
            raise RuntimeError("ffmpeg is needed to read frames of the scan's video.")
        return found


def video_rate(video: Path) -> float | None:
    """Frames per second of a video, read from ffmpeg's description of it."""
    completed = subprocess.run([ffmpeg_executable(), "-hide_banner", "-i", str(video)], capture_output=True, text=True, timeout=60)
    match = re.search(r"([\d.]+) fps", completed.stderr)
    return float(match.group(1)) if match else None


def extract_frame(video: Path, index: int, target: Path) -> None:
    """One frame of a video by its number, as a JPEG. A long walkthrough is not decoded from its start: ffmpeg seeks to the frame's
    time, which it reaches exactly from the keyframe before it."""
    temporary = target.with_suffix(".tmp.jpg")
    rate = video_rate(video)
    if rate:
        command = [ffmpeg_executable(), "-v", "error", "-y", "-ss", f"{int(index) / rate:.4f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(temporary)]
    else:
        command = [ffmpeg_executable(), "-v", "error", "-y", "-i", str(video), "-vf", f"select=eq(n\\,{int(index)})", "-vsync", "0", "-frames:v", "1", "-q:v", "2", str(temporary)]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=180)
    if completed.returncode != 0 or not temporary.is_file():
        raise RuntimeError(f"Could not read frame {index} of the scan's video: {completed.stderr.strip()[-300:]}")
    temporary.replace(target)


EDIT_MODELS = ("qwen_image_21_7B", "qwen_image_21_turbo_7B", "h3", "qwen_image_edit_plus2_20B")  # image editors for Restore and the second pass of Keep positions
EDIT_2511 = "qwen_image_edit_plus2_20B"  # v84: Qwen Image Edit Plus 2511, the base of the realism LoRAs (Anything2Real…)
# v84, the description of the capture (the user's idea, and Anything2Real's template): every visible thing told, nothing else
CAPTURE_PROMPT = ("Transform the image to realistic photograph, {description} Keep everything exactly where it is; add nothing and remove "
                  "nothing.")  # v85: the realism LoRAs' trigger first (Anything2Real 2601A and Anything2Real for Qwen 2.1)


def lora_list(text: str) -> tuple[list[str], str]:
    """'a.safetensors:0.9, https://…/b.safetensors' -> (["a.safetensors", "https://…/b.safetensors"], "0.9 1"): WanGP's activated_loras and
    loras_multipliers (v85)."""
    files, strengths = [], []
    for part in re.split(r",\s*(?=\S)", str(text or "").strip()):
        part = part.strip()
        if not part:
            continue
        match = re.match(r"^(.*?):(\d+(?:\.\d+)?)$", part)
        name, strength = (match.group(1).strip(), float(match.group(2))) if match and not part.endswith((".safetensors", ".pt")) else (part, 1.0)
        files.append(name)
        strengths.append(f"{max(0.05, min(2.0, strength)):g}")
    return files, " ".join(strengths)


def edit_settings(config: dict[str, Any], model: str, aspect: str, prompt: str, refs: list[str], realism: bool | str = False,
                  lora_scale: float = 1.0) -> dict[str, Any]:
    """WanGP settings for an edit with references: H3-Image at about 16 megapixels, or Qwen Image 2.1 (full or turbo)."""
    if model == "h3":
        return {"model_type": config["realistic_model"], "prompt": prompt, "image_mode": 1, "video_prompt_type": "KI",
                "image_refs": refs, "resolution": H3_IMAGE_SIZES.get(aspect, "5472x3072")}
    if model == EDIT_2511:
        # v84: Qwen Image Edit Plus 2511, with the realism LoRA when one is set (its own steps and guidance are WanGP's defaults)
        settings = {"model_type": model, "prompt": prompt, "image_mode": 1, "video_prompt_type": "KI", "image_refs": refs[:3],
                    "resolution": QWEN_SIZES.get(aspect, "1920x1088")}
        lora = str(config.get("realism_lora") or "").strip()
        strength = max(0.1, min(1.5, float(config.get('realism_lora_strength') or 0.85))) * max(0.0, min(1.5, float(lora_scale)))
        if lora and strength >= 0.02:  # v101: the run's own share of it (the slider of «Make it more real»); none at 0
            settings.update({"activated_loras": [lora], "loras_multipliers": f"{round(strength, 3):g}"})
        else:  # v292: without a LoRA, its own full steps: else WanGP takes the last ones used with this model (4, of a fast LoRA: a grey picture)
            settings.update({"activated_loras": [], "loras_multipliers": "", "num_inference_steps": 30, "guidance_scale": 4.0})
        return settings
    turbo = "turbo" in model
    settings = {"model_type": model, "prompt": prompt, "image_mode": 1, "video_prompt_type": "KI", "image_refs": refs[:10],
                "resolution": QWEN_SIZES.get(aspect, "1920x1088"), "num_inference_steps": 8 if turbo else 40,
                "guidance_scale": 1.0 if turbo else 4.0, "sample_solver": "qwen21_turbo" if turbo else "default"}
    if realism and model.startswith("qwen_image_21"):
        files, strengths = lora_list(config.get(realism if isinstance(realism, str) else "qwen21_loras") or "")  # v87: each phase its LoRAs
        scale = max(0.0, min(1.5, float(lora_scale)))
        if files and scale >= 0.02:  # v85: the realism LoRAs for Qwen Image 2.1, only for Texture + realism and "make it more real"
            if abs(scale - 1.0) > 1e-3:  # v101: all of them at a share of their weights
                strengths = " ".join(f"{round(float(value) * scale, 3):g}" for value in strengths.split())
            settings.update({"activated_loras": files, "loras_multipliers": strengths})
    return settings

def posed_composite(picture: Path, clay: Path, mask: Path) -> Path:
    """The picture with the clay frame's mannequins pasted back where the figures' mask is: a model that painted them out cannot lose
    them, and the next pass sees each one exactly in place and pose."""
    import numpy as np
    from PIL import Image, ImageFilter
    with Image.open(picture) as base_image:
        base = base_image.convert("RGB")
    size = base.size
    with Image.open(clay) as clay_image:
        figures = clay_image.convert("RGB").resize(size, Image.LANCZOS)
    with Image.open(mask) as mask_image:
        alpha = mask_image.convert("L").resize(size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(1))
    base.paste(figures, mask=alpha)
    target = picture.with_name(f"{picture.stem}_posed.png")
    base.save(target)
    return target


def grown_mask(mask: Path, like: Path, grow: float = 0.045) -> Path:
    """The figures' mask at the size of a picture, grown by a share of its height: the repainted area takes in the shadows and the
    bedding around each person, so they sit in the room naturally."""
    from PIL import Image, ImageFilter
    with Image.open(like) as picture:
        size = picture.size
    with Image.open(mask) as mask_image:
        grey = mask_image.convert("L").resize(size, Image.BILINEAR).point(lambda value: 255 if value > 100 else 0)
    # Grown on a picture a quarter the size (a max filter's cost grows with the square of its window), then brought back.
    small = grey.resize((max(1, size[0] // 4), max(1, size[1] // 4)), Image.BILINEAR)
    radius = max(1, int(small.size[1] * grow))
    grown = small.filter(ImageFilter.MaxFilter(radius * 2 + 1)).resize(size, Image.BILINEAR).point(lambda value: 255 if value > 60 else 0)
    target = like.with_name(f"{like.stem}_mask.png")
    grown.convert("RGB").save(target)
    return target


FRAMING_MATCH = 0.45  # below it, a picture does not keep the framing of what it was made from


IDEOGRAM_MAX_REFS = 10     # Ideogram 4.6 takes about 20480 reference tokens (one per 32x32 pixels): image 1 and ten pictures of 1024
IDEOGRAM_REF_SIDE = 1024


def cardinal(box) -> str:
    """Where a box is in the frame, as Ideogram's edit captions say it (viewer's left and right)."""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    row = "top" if y < 0.34 else "bottom" if y > 0.66 else "center"
    column = "left" if x < 0.34 else "right" if x > 0.66 else "center"
    return "center" if row == column == "center" else f"{row}-{column}" if row != "center" else f"center-{column}"


def colour_words(colour: Any) -> str:
    """A colour from the photos ("#3a2e28") in plain words for a prompt: "dark brown (#3a2e28)"."""
    import colorsys
    text = str(colour or "").strip()
    try:
        red, green, blue = (int(text.lstrip("#")[index:index + 2], 16) / 255 for index in (0, 2, 4))
    except ValueError:
        return text
    hue, light, saturation = colorsys.rgb_to_hls(red, green, blue)
    shade = "very dark" if light < 0.18 else "dark" if light < 0.38 else "light" if light > 0.72 else ""
    if light > 0.84 and saturation < 0.45:
        return f"off-white ({text})" if saturation > 0.08 else f"white ({text})"
    if saturation < 0.12:
        name = "black" if light < 0.12 else "grey"
        shade = "" if name == "black" else shade
    else:
        degrees = hue * 360
        name = ("red" if degrees < 15 or degrees >= 345 else "orange" if degrees < 40 else "yellow" if degrees < 65 else "green" if degrees < 170
                else "blue" if degrees < 260 else "purple" if degrees < 300 else "pink")
        if name in ("orange", "red", "yellow") and light < 0.66 and saturation < 0.65:
            name = "brown"
        elif name in ("orange", "yellow") and saturation < 0.6:
            name = "beige"
    return f"{f'{shade} ' if shade else ''}{name} ({text})"


def absent_line(absent: list[str]) -> str:
    """The things the user says are not in the room (v57), as a sentence for a prompt; empty if none."""
    things = [str(thing).strip().rstrip(".") for thing in absent if str(thing).strip()]
    return f" Not in this room, so never in the picture: {'; '.join(things)}." if things else ""


# Object by object (v55): things smaller than this share of the frame keep what the structure photo drew (a pass each costs a generation),
# and at most this many things are painted; the last pass, for coherence, starts from the finished picture with this much noise: enough
# to bring light, shadows and edges together, too little to move or change a thing.
OBJECT_MIN_SHARE = 0.004
OBJECT_MAX_PASSES = 12
MAP_MAX_ITEMS = 16  # v64: "each picture in its region" paints at most this many things in one go
COHERENCE_DENOISE = 0.3
# The walls and floor are half the picture: drawn again from pure noise, the model fills them (paintings, a screen, a chest of drawers)
# whatever the prompt says. From the structure photo with this much noise they change colour and finish but keep what is there (v58).
ROOM_DENOISE = 0.7
COHERENCE_PROMPT = ("A real photograph of {room}, exactly as in <image1>: the same camera, the same walls, floor, windows and every thing in the "
                    "same place, size, shape, colour and material. Only make it one coherent photo: the same light and shadows across the whole "
                    "picture, seamless edges between things, natural contact shadows. Do not add, remove, move or change anything. No text, no watermark.")

# Texture + realism (v66): the set's capture with every thing in its own picture and colour (a textured render), made into a photo by one
# light pass that starts from it. TEXTURE_CHANGE is how much that pass may change it by default (0.2 keeps it almost as it is, 0.8 is
# nearly a new picture); the user sets it.
TEXTURE_CHANGE = 0.85
TEXTURE_MAX_REFS = 3
# v67: said as a change of style, not as "keep everything": told to keep it all exactly, an edit model kept the render's look too (the user's
# first tries came out as the same 3D render at 0.5 and at 0.6 with 40 steps)
TEXTURE_PROMPT = ("Convert this 3D render into a real photograph of {room}, as if taken with a full-frame camera and a 24mm lens in natural "
                  "daylight. Replace every flat computer-graphics surface with the real material: real wood with grain and soft reflections, "
                  "real fabric with folds and texture on beds, seats and cushions, matt painted plaster on the walls, a real floor, real glass and "
                  "a real view through the window, real frames around the pictures. Real light: soft daylight from the window, gentle shadows, "
                  "contact shadows under the furniture, natural bounce light and slight grain. "
                  "The layout stays as in the render: the same camera angle and framing, each piece of furniture, each picture, the window and "
                  "the doors where they are and the size they are, and the pictures show the same images. Nothing is added or taken away. "
                  "No text, no watermark.")

# v68, "make it more real" (the user's idea): a finished, almost real picture made more real in one more light pass over itself. It is a
# photo already, so the pass can ask for light and texture without the strength that would move things.
POLISH_CHANGE = 0.4
POLISH_PROMPT = ("Make this photograph of {room} look more real and more unified, as one photo taken with a good full-frame camera: one coherent "
                 "natural light across the whole picture, soft realistic shadows and contact shadows where things meet the floor and the walls, "
                 "natural bounce light, real textures with fine detail (wood grain, fabric weave and folds, matt plaster, glass), seamless edges "
                 "between things, true-to-life colour and a little photographic grain. The camera, the framing and every thing stay as they are: "
                 "the same place, size and shape, the pictures show the same images. Nothing is added or taken away. No text, no watermark.")

# v81, the minimal text (the user's idea): the more a prompt names (a view through the window, frames, cushions, the whole room's
# description), the more the model adds what is not in the picture. Told almost nothing, it keeps what the textured picture has.
TEXTURE_PROMPT_SIMPLE = ("Transform the image to realistic photograph. Convert this 3D render into a real photograph: real materials and textures, real light, real shadows and photographic "
                         "detail instead of the flat computer-graphics look. Everything in it stays exactly where it is, with its size, shape and "
                         "colour, from the same camera; nothing is added and nothing is taken away.")
POLISH_PROMPT_SIMPLE = ("Transform the image to realistic photograph. Make this image look like a real photograph: real textures, real light and real shadows wherever it still looks "
                        "generated. Everything in it stays exactly where it is, with its size, shape and colour, from the same camera; nothing is "
                        "added and nothing is taken away.")

# v95: a few words of the scene's conditions the user adds to any text, the minimal one too ("night, the lamps are on"): only the light
# and the moment change, never what is in the picture or where. A text that names daylight would fight them, so it gives way.
def mood_line(mood: str) -> str:
    mood = re.sub(r"\s+", " ", str(mood or "")).strip().rstrip(".")
    if not mood:
        return ""
    return (f" Scene conditions: {mood}. The light, the time of day and what is lit follow them; every thing stays exactly where it is, "
            "nothing is added and nothing is taken away. No new lamp or light source appears: only lights already in the picture can be "
            "on, and matt surfaces such as wood stay matt, without reflections.")


def fix_line(fix: str) -> str:
    """v101: what the user asks to correct in the picture, in their words ("take away the lamp on the right; the wardrobe is wood, not
    glass: no reflections on it"): said as an edit to make, before everything else is kept."""
    fix = re.sub(r"\s+", " ", str(fix or "")).strip().rstrip(".")
    return f" Corrections to make, exactly as asked: {fix}. Apart from these corrections, everything else stays as it is." if fix else ""


def without_daylight(text: str, mood: str) -> str:
    """The base text with its own idea of the light taken out when the user says what the light is."""
    if not str(mood or "").strip():
        return text
    return text.replace("natural daylight, ", "real light, ").replace("natural daylight", "real light")


# When an edit keeps redrawing the place from another viewpoint, it starts from the picture itself with this much of the noise: enough to
# turn a clay or structure photo into the real room's look, too little to move a wall (v54).
LOCKED_DENOISE = 0.78


def framing_match(reference: Path, picture: Path) -> float:
    """How well a picture keeps the framing of another: the correlation of their brightness, both brought down to 48x27 and blurred.
    The same place seen from the same camera scores about 0.75 even from a rough scan capture; the place redrawn from another viewpoint
    scores about 0.15 (measured on real Previs frames)."""
    import numpy as np
    from PIL import Image, ImageFilter

    def small(path: Path):
        with Image.open(path) as image:
            return np.asarray(image.convert("L").resize((48, 27), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1)), dtype=np.float64).ravel()

    a, b = small(reference), small(picture)
    if a.std() < 1e-6 or b.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])

def full_mask(like: Path) -> Path:
    """A white mask the size of a picture: the whole picture is edited (with a denoising strength, it starts from the picture itself)."""
    from PIL import Image
    with Image.open(like) as picture:
        size = picture.size
    target = like.with_name(f"{like.stem}_all.png")
    if not target.is_file():
        Image.new("RGB", size, (255, 255, 255)).save(target)
    return target

# Object by object (v44) ---------------------------------------------------------------------------------------------------------------
# The capture's object-id map says which object of the set each pixel shows. With it, the realistic pass is given a close-up from the
# room's photos of each thing that is really in view (never the whole photos, whose other furniture the model copies in), and its result
# is checked thing by thing: a piece whose colour is wrong (gone, painted over) or a bare wall that grew a painting or a screen is
# repainted alone, with a mask, from its own close-up.

SHAPE_WORDS = {"chair": "chair", "armchair": "armchair", "sofa": "sofa", "stool": "stool", "bench": "bench", "table": "table", "desk": "desk",
               "bed": "bed", "nightstand": "bedside table", "wardrobe": "wardrobe", "cabinet": "chest of drawers", "shelf": "bookcase",
               "counter": "counter", "fridge": "fridge", "toilet": "toilet", "sink": "sink", "bathtub": "bathtub", "shower": "shower",
               "tv": "television screen", "car": "car", "lamp": "lamp", "plant": "plant", "lounger": "lounger", "rug": "rug", "pouf": "pouf",
               "picture": "framed picture", "door": "door", "window": "window"}
WALL_SIDES = ("back", "front", "left", "right")
# Flat things whose clay colour is the middle of a picture (a painting, a screen, a door, a window, a rug): their colour says nothing
# about whether they came out right, so the automatic check leaves them to the review (with v44 it repainted two good portraits as one).
FLAT_SHAPES = {"picture", "tv", "door", "window", "rug"}


def room_pictures(record: dict[str, Any], hidden: bool = False) -> list[str]:
    """A room's photos: the ones it was made from, then the ones added by hand to mark a thing on (v53, "extra_pictures"), less the
    ones the user put aside because they show things that are not so (v57, "hidden_pictures"; hidden=True lists them too)."""
    pictures = [path for path in record.get("pictures") or [] if isinstance(path, str)]
    pictures += [path for path in record.get("extra_pictures") or [] if isinstance(path, str) and path not in pictures]
    put_aside = set() if hidden else {path for path in record.get("hidden_pictures") or [] if isinstance(path, str)}
    return [path for path in pictures if path not in put_aside]


def room_prefix(room: str) -> str:
    """The short name a room's files go under (rooms/<prefix>.json, its cameras, its objects' ids)."""
    return re.sub(r"[^a-z0-9]+", "_", str(room or "").casefold()).strip("_")[:20] or "room"


def object_key(object_id: str) -> str:
    """The name an object's files go under (looks/alone_<key>_*, its masks, crops and textures). v92: the whole id, not cut at 20
    characters like room_prefix: objects of a room with a long name (ids "<room>_<n>_<hex>") all had the same 20 first characters, so
    drawing one alone deleted the others' pictures (the set then painted their fronts black) and the review took one's picture for
    another's. For short ids it is the same name as before, so older files are still found."""
    return re.sub(r"[^a-z0-9]+", "_", str(object_id or "").casefold()).strip("_")[:80] or "object"


def object_files(folder: Path, kind: str, object_id: str) -> list[Path]:
    """An object's own files of a kind (looks/<kind>_<key>_<6 hex>.*), and no other object's: a plain glob on the key would also
    take those of an id that starts the same way."""
    pattern = re.compile(rf"{re.escape(kind)}_{re.escape(object_key(object_id))}_[0-9a-f]{{6}}\.[a-z]+$")
    looks = folder / "looks"
    return [path for path in looks.iterdir() if pattern.match(path.name)] if looks.is_dir() else []


def object_labels(ids: Path, legend: list[dict[str, Any]], size: tuple[int, int]):
    """The object-id map at a size, as an array of indices into the legend (-1: nothing, a figure, or an edge between two objects)."""
    import numpy as np
    from PIL import Image
    with Image.open(ids) as image:
        pixels = np.asarray(image.convert("RGB").resize(size, Image.NEAREST), dtype=np.int16)
    labels = np.full(pixels.shape[:2], -1, np.int16)
    for index, entry in enumerate(legend):
        colour = np.array(entry["color"], np.int16)
        labels[np.abs(pixels - colour).max(axis=2) <= 12] = index
    return labels


def erode(mask, steps: int):
    """A boolean mask shrunk by a few pixels (each step takes away one pixel on every side)."""
    import numpy as np
    out = mask.copy()
    for _ in range(steps):
        inner = out.copy()
        inner[1:, :] &= out[:-1, :]; inner[:-1, :] &= out[1:, :]
        inner[:, 1:] &= out[:, :-1]; inner[:, :-1] &= out[:, 1:]
        out = inner
    return out


def lab(pixels):
    """sRGB (0-255) to CIE Lab, for colour differences that match the eye."""
    import numpy as np
    rgb = np.asarray(pixels, np.float64) / 255.0
    rgb = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    xyz = rgb @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def object_kind(item: dict[str, Any]) -> str:
    """'wall', 'floor' or 'thing' for an object of a room made from photos."""
    side = str(item.get("spec_wall") or "")  # only while the room is being made: the set keeps the type
    if side == "floor" or item.get("type") == "plane":
        return "floor"
    if item.get("type") == "wall" or side in WALL_SIDES:
        return "wall"
    return "thing"


def object_words(item: dict[str, Any]) -> str:
    """How the prompt calls a thing: its kind in English and the name it has in the set ("the wardrobe (Armari encastat)")."""
    word = SHAPE_WORDS.get(str(item.get("shape") or ""), "")
    name = str(item.get("name") or "").strip()
    if word and name and word.casefold() not in name.casefold():
        return f"the {word} ({name})"
    return f"the {word or name or 'object'}"


def frame_objects(ids: Path, legend: list[dict[str, Any]], objects: list[dict[str, Any]], size: tuple[int, int]) -> list[dict[str, Any]]:
    """What the frame shows, object by object: {"item", "index", "share", "box": (x0, y0, x1, y1) as shares of the frame}, largest first."""
    import numpy as np
    labels = object_labels(ids, legend, size)
    by_id = {item.get("id"): item for item in objects}
    found = []
    total = labels.size
    for index, entry in enumerate(legend):
        mask = labels == index
        count = int(mask.sum())
        item = by_id.get(entry["id"])
        if item is None or count < total * 0.002:
            continue
        ys, xs = np.nonzero(mask)
        found.append({"item": item, "index": index, "share": count / total,
                      "box": (xs.min() / size[0], ys.min() / size[1], (xs.max() + 1) / size[0], (ys.max() + 1) / size[1])})
    found.sort(key=lambda entry: -entry["share"])
    return found


def where_in_frame(box) -> str:
    """Where a box is in the frame, in words."""
    middle = (box[0] + box[2]) / 2
    side = "at the left" if middle < 0.3 else "at the right" if middle > 0.7 else "in the middle" if 0.42 <= middle <= 0.58 else "left of centre" if middle < 0.5 else "right of centre"
    return f"{side}, filling the full height of the frame" if box[1] < 0.05 and box[3] > 0.95 else side


def look_crop(folder: Path, look: Any, target: Path) -> Path | None:
    """The close-up of a thing in the room's photos (its "look": {"picture", "box"[, "mask"]} in the review), with a little room around it.
    With a mask (its outline, v56) everything but the thing is light grey."""
    from PIL import Image
    if not isinstance(look, dict) or not look.get("picture") or not isinstance(look.get("box"), list) or len(look["box"]) != 4:
        return None
    try:
        left, top, right, bottom = (float(value) / 1000 for value in look["box"])
        with Image.open(folder / str(look["picture"])) as image:
            picture = image.convert("RGB")
    except (OSError, ValueError, TypeError):
        return None
    width, height = picture.size
    if look.get("mask"):  # v56: the thing's own outline (freehand or SAM 3): only it, on light grey, nothing around it
        try:
            with Image.open(folder / str(look["mask"])) as image:
                outline = image.convert("L").resize(picture.size, Image.NEAREST)
            picture = Image.composite(picture, Image.new("RGB", picture.size, (200, 200, 200)), outline.point(lambda value: 255 if value > 127 else 0))
        except (OSError, ValueError):
            pass
    dx, dy = (right - left) * 0.04, (bottom - top) * 0.04
    area = (max(0, int((left - dx) * width)), max(0, int((top - dy) * height)), min(width, int((right + dx) * width)), min(height, int((bottom + dy) * height)))
    if area[2] - area[0] < 16 or area[3] - area[1] < 16:
        return None
    crop = picture.crop(area)
    crop.thumbnail((1024, 1024))
    target.parent.mkdir(parents=True, exist_ok=True)
    crop.save(target, quality=90)
    return target


def check_by_object(picture: Path, guide: Path, ids: Path, legend: list[dict[str, Any]], objects: list[dict[str, Any]]) -> dict[str, Any]:
    """The realistic picture checked against the colour guide, object by object, at 480 pixels wide.

    things: [(item, how far off)] whose colour in the picture is far from the guide's at the same spot (the piece is gone or painted
    over: a wall drawn where the wardrobe is). Lightness counts 0.6, so a lit or shaded surface is not taken for a wrong one.
    walls: a boolean mask (or None) of patches of bare wall in the guide that have something on them in the picture (a painting, a
    screen, a piece of furniture: strong detail where the guide is flat), grown down into the floor below them."""
    import numpy as np
    from PIL import Image
    with Image.open(picture) as image:
        aspect = image.height / image.width
        width, height = 480, max(8, round(480 * aspect))
        result = np.asarray(image.convert("RGB").resize((width, height), Image.BILINEAR))
    with Image.open(guide) as image:
        colours = np.asarray(image.convert("RGB").resize((width, height), Image.BILINEAR))
    labels = object_labels(ids, legend, (width, height))
    by_id = {item.get("id"): item for item in objects}
    result_lab, guide_lab = lab(result), lab(colours)
    things = []
    wall = np.zeros((height, width), bool)
    floor = np.zeros((height, width), bool)
    for index, entry in enumerate(legend):
        item = by_id.get(entry["id"])
        if item is None:
            continue
        mask = labels == index
        kind = object_kind(item)
        if kind == "wall":
            wall |= mask
            continue
        if kind == "floor":
            floor |= mask
            continue
        if mask.mean() < 0.012 or str(item.get("shape") or "") in FLAT_SHAPES or item.get("type") == "opening":
            continue
        inner = erode(mask, 3)
        if inner.sum() < 60:
            continue
        a, b = np.median(result_lab[inner], axis=0), np.median(guide_lab[inner], axis=0)
        off = float(np.sqrt((0.6 * (a[0] - b[0])) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2))
        if off > 28:
            things.append((item, round(off, 1)))
    things.sort(key=lambda pair: -pair[1])
    # Bare wall that is not bare any more, in blocks of 12 pixels: a block of a wall (well inside it: the picture's walls may sit a little
    # off the guide's) that, in the picture, is busy or far from the colour of the rest of that wall, where the guide is plain there.
    grey_result, grey_guide = result.mean(axis=2), colours.mean(axis=2)
    block = 12
    rows, columns = height // block, width // block
    flagged = np.zeros((rows, columns), bool)
    floor_busy = np.zeros((rows, columns), bool)

    def far(values, reference):
        return np.sqrt((0.6 * (values[..., 0] - reference[0])) ** 2 + (values[..., 1] - reference[1]) ** 2 + (values[..., 2] - reference[2]) ** 2)

    for index, entry in enumerate(legend):
        item = by_id.get(entry["id"])
        if item is None or object_kind(item) != "wall":
            continue
        inner = erode(labels == index, 6)
        if inner.sum() < 200:
            continue
        own_result, own_guide = np.median(result_lab[inner], axis=0), np.median(guide_lab[inner], axis=0)
        off_result, off_guide = far(result_lab, own_result), far(guide_lab, own_guide)
        for row in range(rows):
            for column in range(columns):
                area = (slice(row * block, (row + 1) * block), slice(column * block, (column + 1) * block))
                if inner[area].mean() < 0.9:
                    continue
                busy, plain = grey_result[area].std(), grey_guide[area].std() < 8 and np.median(off_guide[area]) < 14
                flagged[row, column] = plain and (busy > 20 or np.median(off_result[area]) > 26)
    inner_floor = erode(floor, 3)
    for row in range(rows):
        for column in range(columns):
            area = (slice(row * block, (row + 1) * block), slice(column * block, (column + 1) * block))
            if inner_floor[area].mean() > 0.9:
                floor_busy[row, column] = grey_result[area].std() > 16
    # Patches, 4-connected; a piece of furniture standing on the floor under a painted-in screen joins its patch
    seen = np.zeros_like(flagged)
    patches = np.zeros_like(flagged)
    for row in range(rows):
        for column in range(columns):
            if not flagged[row, column] or seen[row, column]:
                continue
            stack, members = [(row, column)], []
            seen[row, column] = True
            while stack:
                r, c = stack.pop()
                members.append((r, c))
                for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if 0 <= nr < rows and 0 <= nc < columns and not seen[nr, nc] and (flagged[nr, nc] or floor_busy[nr, nc]):
                        seen[nr, nc] = True
                        stack.append((nr, nc))
            if sum(1 for r, c in members if flagged[r, c]) * block * block >= 0.006 * width * height:
                for r, c in members:
                    patches[r, c] = True
    walls = None
    if patches.any():
        grown = patches.copy()
        for _ in range(2):  # two blocks around, so that what grew on the wall is inside the mask whole, not cut in half
            before = grown.copy()
            grown[1:, :] |= before[:-1, :]; grown[:-1, :] |= before[1:, :]; grown[:, 1:] |= before[:, :-1]; grown[:, :-1] |= before[:, 1:]
        walls = np.zeros((height, width), bool)
        walls[:rows * block, :columns * block] = np.kron(grown, np.ones((block, block), bool))
        walls &= ~erode(~(wall | floor), 2)  # never over the other things of the room
    return {"things": things, "walls": walls, "labels": labels, "size": (width, height)}


def trim_to_object(picture: Path, target: Path) -> Path:
    """A picture of an object alone on a plain background, cut to the object (with a small margin): what the set paints on its clay,
    from the front, and what the realistic pass is shown as "this is how it looks"."""
    import numpy as np
    from PIL import Image
    with Image.open(picture) as image:
        rgb = image.convert("RGB")
    pixels = np.asarray(rgb, np.int16)
    border = np.concatenate([pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]])
    background = np.median(border, axis=0)
    spread = float(np.median(np.abs(border - background).max(axis=1)))
    found = np.abs(pixels - background).max(axis=2) > max(24.0, spread * 3)
    rows, columns = np.nonzero(found.any(axis=1))[0], np.nonzero(found.any(axis=0))[0]
    if spread < 20 and len(rows) and len(columns) and found.mean() > 0.02:  # a plain background: cut to the object
        height, width = found.shape
        top, bottom, left, right = rows[0], rows[-1] + 1, columns[0], columns[-1] + 1
        margin = int(0.02 * max(bottom - top, right - left))
        rgb = rgb.crop((max(0, left - margin), max(0, top - margin), min(width, right + margin), min(height, bottom + margin)))
    target.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(target)
    return target


def zone_mask(entry: dict[str, Any], size: tuple[int, int]):
    """A drawn area as a boolean mask: "points" (a line or freehand outline, [[x, y], ...] as shares of the frame) or a "box"."""
    import numpy as np
    from PIL import Image, ImageDraw
    width, height = size
    canvas = Image.new("L", size, 0)
    draw = ImageDraw.Draw(canvas)
    points = entry.get("points")
    if isinstance(points, list) and len(points) >= 3:
        try:
            outline = [(max(0.0, min(1.0, float(x))) * width, max(0.0, min(1.0, float(y))) * height) for x, y in points[:2000]]
        except (TypeError, ValueError):
            outline = []
        if len(outline) >= 3:
            draw.polygon(outline, fill=255)
    elif isinstance(entry.get("box"), list) and len(entry["box"]) >= 4:
        x0, y0, x1, y1 = (max(0.0, min(1.0, float(value))) for value in entry["box"][:4])
        draw.rectangle((min(x0, x1) * width, min(y0, y1) * height, max(x0, x1) * width, max(y0, y1) * height), fill=255)
    return np.asarray(canvas) > 0


def sketch_guide(clay: Path, ids: Path | None, legend: list[dict[str, Any]], target: Path) -> Path:
    """The capture as a line drawing for Z-Image's ControlNet (v63, the user's idea), white lines on black: the exact outline of every
    object from the capture's object-id map (every frame, window, door, the wardrobe, each wall and the floor), and the edges of the
    clay's shapes (drawers, pillows, the legs of a table). A depth map cannot show a painting or a window: they are flat on their
    wall, so the structure model made them up; the outlines show them where they are."""
    import numpy as np
    from PIL import Image, ImageFilter
    with Image.open(clay) as image:
        grey = image.convert("L")
    size = grey.size
    lines = np.zeros((size[1], size[0]), bool)
    if ids is not None and legend:
        labels = object_labels(ids, legend, size)
        edge = np.zeros_like(lines)
        edge[:, 1:] |= labels[:, 1:] != labels[:, :-1]
        edge[1:, :] |= labels[1:, :] != labels[:-1, :]
        lines |= edge
    # the clay's own edges: a gradient on the grey picture, kept where it is strong
    values = np.asarray(grey.filter(ImageFilter.GaussianBlur(1.2)), np.float32)
    gx = np.zeros_like(values); gy = np.zeros_like(values)
    gx[:, 1:-1] = values[:, 2:] - values[:, :-2]
    gy[1:-1, :] = values[2:, :] - values[:-2, :]
    strength = np.hypot(gx, gy)
    lines |= strength > max(18.0, float(np.percentile(strength, 93)))
    drawing = Image.fromarray(lines.astype(np.uint8) * 255)
    width = max(1, round(size[1] / 900))  # about two pixels at 1080
    drawing = drawing.filter(ImageFilter.MaxFilter(width * 2 + 1)) if width > 1 else drawing.filter(ImageFilter.MaxFilter(3))
    drawing.convert("RGB").save(target)
    return target


MAP_TINTS = [(230, 70, 60), (60, 150, 230), (90, 190, 90), (240, 180, 40), (170, 90, 210), (40, 190, 190), (240, 120, 170),
             (150, 120, 70), (120, 160, 40), (230, 130, 50), (80, 100, 220), (200, 60, 120), (60, 140, 110), (190, 170, 120),
             (110, 110, 110), (210, 90, 40)]


def reference_map(sketch: Path, labels, entries: list[tuple[int, Any, str, Path | None]], target: Path) -> Path:
    """The reference map (v64, the user's idea): the sketch of the capture with each region tinted and numbered, and under it each number
    with its name and the picture it is painted from ("1 · painting → its picture alone"). It is what the repaint does, region by
    region, drawn as one picture so the user sees it in Compare. entries: (number, boolean mask at the labels' size, name, picture)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    height, width = labels.shape
    with Image.open(sketch) as image:
        lines = np.asarray(image.convert("L").resize((width, height), Image.BILINEAR)) > 100
    canvas = np.full((height, width, 3), 24, np.uint8)
    spots = []
    for number, mask, name, picture in entries:
        tint = MAP_TINTS[(number - 1) % len(MAP_TINTS)]
        canvas[mask] = (np.asarray(tint) * 0.55 + 24 * 0.45).astype(np.uint8)
        ys, xs = np.nonzero(mask)
        if len(xs):
            # the number where the region is thickest along its middle row: inside the region even when it is not convex
            row = int(np.median(ys))
            cols = xs[ys == row] if (ys == row).any() else xs
            spots.append((number, int(np.median(cols)), row, tint))
    canvas[lines] = 255
    try:
        font = ImageFont.load_default(size=max(14, height // 26))
        small = ImageFont.load_default(size=max(12, height // 40))
    except TypeError:  # Pillow before 10.1
        font = small = ImageFont.load_default()
    picture_height = max(60, height // 6)
    rows = (len(entries) + 3) // 4
    sheet = Image.new("RGB", (width, height + rows * (picture_height + 16) + 8), (24, 24, 24))
    sheet.paste(Image.fromarray(canvas), (0, 0))
    draw = ImageDraw.Draw(sheet)
    radius = max(11, height // 34)
    for number, x, y, tint in spots:
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=tint, outline=(255, 255, 255), width=2)
        draw.text((x, y), str(number), fill=(255, 255, 255), font=font, anchor="mm")
    cell = width // 4
    for position, (number, _, name, picture) in enumerate(entries):
        left, top = (position % 4) * cell + 8, height + 8 + (position // 4) * (picture_height + 16)
        tint = MAP_TINTS[(number - 1) % len(MAP_TINTS)]
        draw.ellipse((left, top, left + 2 * radius, top + 2 * radius), fill=tint)
        draw.text((left + radius, top + radius), str(number), fill=(255, 255, 255), font=font, anchor="mm")
        draw.text((left + 2 * radius + 6, top + 2), str(name)[:22], fill=(235, 235, 235), font=small)
        if picture is not None and Path(picture).is_file():
            try:
                with Image.open(picture) as image:
                    thumb = image.convert("RGB")
                    thumb.thumbnail((cell - 2 * radius - 24, picture_height - radius))
                    sheet.paste(thumb, (left + 2 * radius + 6, top + radius + 8))
            except OSError:
                pass
        else:
            draw.text((left + 2 * radius + 6, top + radius + 12), "-", fill=(150, 150, 150), font=small)
    sheet.save(target)
    return target


FLAT_WORDS = ("window", "painting", "picture", "poster", "door", "mirror", "screen", "tv", "television", "photo", "frame", "print", "rug", "carpet")


def is_flat(item: dict[str, Any]) -> bool:
    """A thing flat on a wall or the floor (a painting, a window, a door, a rug): its picture can go on it as it is, like a sticker."""
    if str(item.get("shape") or "") in FLAT_SHAPES:
        return True
    words = f"{item.get('name') or ''} {object_words(item)}".lower()
    return any(re.search(rf"\b{word}s?\b", words) for word in FLAT_WORDS)


def straighten_quad(image, points: list, ratio: float = 0.0, long_side: int = 1536):
    """The piece of a picture inside four corners (shares of the picture, any order), straightened out of its perspective into a rectangle
    of width / height = ratio (or its own proportions): a canvas, a door, a wardrobe's front seen from the side made a straight front."""
    import cv2
    import numpy as np
    height, width = image.shape[:2]
    corners = np.array([[float(x) * width, float(y) * height] for x, y in points], np.float32)
    total, diff = corners.sum(1), np.diff(corners, axis=1).ravel()
    ordered = np.array([corners[total.argmin()], corners[diff.argmin()], corners[total.argmax()], corners[diff.argmax()]], np.float32)
    top, bottom = np.linalg.norm(ordered[1] - ordered[0]), np.linalg.norm(ordered[2] - ordered[3])
    left, right = np.linalg.norm(ordered[3] - ordered[0]), np.linalg.norm(ordered[2] - ordered[1])
    aspect = float(ratio) if ratio and ratio > 0 else max(top, bottom) / max(1.0, max(left, right))
    out_w, out_h = (long_side, max(16, int(long_side / aspect))) if aspect >= 1 else (max(16, int(long_side * aspect)), long_side)
    matrix = cv2.getPerspectiveTransform(ordered, np.array([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]], np.float32))
    return cv2.warpPerspective(image, matrix, (out_w, out_h), flags=cv2.INTER_CUBIC)


def face_quad(item: dict[str, Any], camera: dict[str, Any], size: tuple[int, int], mask_u8) -> Any:
    """v100: where a thing's front is in a frame, from the set itself rather than from the outline of what shows: the four corners of the
    one upright face of its box (the camera of the capture, three.js's way: lookAt, roll, setFocalLength on a 35 mm film gauge) that
    covers its visible area best. A front cut by the edge of the frame, or partly hidden, still gets its whole picture, in its true
    perspective. None when the camera is not known or no face matches."""
    import cv2
    import numpy as np
    try:
        width, height = size
        position = np.array(camera["position"], float)
        target = np.array(camera["target"], float)
        lens = float(camera.get("lens") or 35)
        roll = np.radians(float(camera.get("roll") or 0))
        w, h, d = (float((item.get("size") or {}).get(key) or 0) for key in ("w", "h", "d"))
        if min(w, h, d) <= 0:
            return None
    except (KeyError, TypeError, ValueError):
        return None
    aspect = width / height
    fov = 2 * np.arctan(35.0 / max(aspect, 1.0) / 2 / lens)  # three.js setFocalLength with filmGauge 35
    z_axis = position - target
    z_axis /= np.linalg.norm(z_axis) or 1.0
    x_axis = np.cross([0.0, 1.0, 0.0], z_axis)
    if np.linalg.norm(x_axis) < 1e-6:
        x_axis = np.array([1.0, 0.0, 0.0])
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    x_axis, y_axis = x_axis * np.cos(roll) + y_axis * np.sin(roll), -x_axis * np.sin(roll) + y_axis * np.cos(roll)
    rx, ry, rz = (np.radians(float(value)) for value in (item.get("rotation") or [0, 0, 0])[:3])
    turn_x = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    turn_y = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    turn_z = np.array([[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]])
    matrix = turn_x @ turn_y @ turn_z  # three.js Euler order XYZ
    scale = np.array([float(value) for value in (item.get("scale") or [1, 1, 1])[:3]])
    origin = np.array([float(value) for value in (item.get("position") or [0, 0, 0])[:3]])  # the bottom centre of its box

    def world(x, y, z):
        return origin + matrix @ (np.array([x, y, z]) * scale)

    def project(point):
        local = point - position
        depth = -float(local @ z_axis)
        if depth <= 0.02:
            return None
        slope = np.tan(fov / 2)
        return [((float(local @ x_axis) / depth) / (slope * aspect) + 1) / 2 * width, (1 - (float(local @ y_axis) / depth) / slope) / 2 * height]

    # the four upright faces, each top-left, top-right, bottom-right, bottom-left as seen from outside
    faces = [[(-w / 2, h, d / 2), (w / 2, h, d / 2), (w / 2, 0, d / 2), (-w / 2, 0, d / 2)],
             [(w / 2, h, -d / 2), (-w / 2, h, -d / 2), (-w / 2, 0, -d / 2), (w / 2, 0, -d / 2)],
             [(w / 2, h, d / 2), (w / 2, h, -d / 2), (w / 2, 0, -d / 2), (w / 2, 0, d / 2)],
             [(-w / 2, h, -d / 2), (-w / 2, h, d / 2), (-w / 2, 0, d / 2), (-w / 2, 0, -d / 2)]]
    shown = mask_u8 > 0
    if not shown.any():
        return None
    best, best_score = None, 0.0
    for face in faces:
        corners = [project(world(*corner)) for corner in face]
        if any(corner is None for corner in corners):
            continue
        quad = np.array(corners, np.float32)
        if cv2.contourArea(quad) <= 0:  # its back is to the camera
            continue
        drawn = np.zeros(shown.shape, np.uint8)
        cv2.fillConvexPoly(drawn, np.clip(quad, -20000, 20000).round().astype(np.int32), 1)
        inside = drawn > 0
        score = float((inside & shown).sum()) / float((inside | shown).sum() or 1)
        if score > best_score:
            best, best_score = quad, score
    return best if best_score >= 0.35 else None


def _quad(mask_u8):
    """The four corners (top-left, top-right, bottom-right, bottom-left) of a region that is a flat thing seen in perspective, or None."""
    import cv2
    import numpy as np
    contours, _ = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    for share in (0.01, 0.02, 0.03, 0.05, 0.08):
        corners = cv2.approxPolyDP(hull, share * perimeter, True)
        if len(corners) == 4:
            points = corners.reshape(4, 2).astype(np.float32)
            total, diff = points.sum(1), np.diff(points, axis=1).ravel()
            return np.array([points[total.argmin()], points[diff.argmin()], points[total.argmax()], points[diff.argmax()]], np.float32)
    x, y, w, h = cv2.boundingRect(contour)
    return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], np.float32)


def prefill(picture: Path, mask, target: Path, paste: Path | None = None, colour: str | None = None, corners_from: Any = None) -> Path:
    """The picture with its masked area cleared before a repaint (v65): what was there (two faces where a window goes, dark wood where
    the wall is white) is what the model copies back, because it is shown the picture as it is. paste: a picture put on the area in its
    perspective, like a texture (a flat thing's picture alone); colour: a plain colour (a wall's finish); neither: the area filled from
    around it (taken away)."""
    import cv2
    import numpy as np
    image = cv2.imread(str(picture), cv2.IMREAD_COLOR)
    height, width = image.shape[:2]
    area = cv2.resize(np.asarray(mask, np.uint8) * 255, (width, height), interpolation=cv2.INTER_NEAREST)
    area = cv2.dilate(area, np.ones((5, 5), np.uint8))
    inside = area > 0
    made = None
    if paste is not None and Path(paste).is_file():
        source = cv2.imread(str(paste), cv2.IMREAD_COLOR)
        # v100: the front's corners from the set (corners_from: a function of the picture's size and the area), else from the outline
        corners = corners_from((width, height), area) if corners_from is not None else None
        corners = corners if corners is not None else _quad(area)
        if source is not None and corners is not None:
            sh, sw = source.shape[:2]
            matrix = cv2.getPerspectiveTransform(np.array([[0, 0], [sw, 0], [sw, sh], [0, sh]], np.float32), corners)
            made = cv2.warpPerspective(source, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if made is None and colour and re.fullmatch(r"#?[0-9a-fA-F]{6}", colour):
        value = colour.lstrip("#")
        made = np.empty_like(image)
        made[:] = (int(value[4:6], 16), int(value[2:4], 16), int(value[0:2], 16))
        # a little of the light of the room: the large shading around, not what was drawn there
        light = cv2.GaussianBlur(cv2.cvtColor(cv2.inpaint(cv2.resize(image, (width // 8, height // 8)), cv2.resize(area, (width // 8, height // 8)), 3,
                                                          cv2.INPAINT_TELEA), cv2.COLOR_BGR2GRAY), (0, 0), 6)
        light = cv2.resize(light, (width, height)).astype(np.float32)
        made = np.clip(made.astype(np.float32) * (0.85 + 0.15 * light[..., None] / max(1.0, float(light[inside].mean()) if inside.any() else 1.0)), 0, 255).astype(np.uint8)
    if made is None:
        small = cv2.inpaint(cv2.resize(image, (width // 4, height // 4)), cv2.resize(area, (width // 4, height // 4), interpolation=cv2.INTER_NEAREST), 5, cv2.INPAINT_TELEA)
        made = cv2.GaussianBlur(cv2.resize(small, (width, height), interpolation=cv2.INTER_CUBIC), (0, 0), 2)
    out = image.copy()
    out[inside] = made[inside]
    cv2.imwrite(str(target), out)
    return target


def glb_textured(path: Path) -> bool:
    """Whether a GLB mesh has a texture of its own (a base colour picture on one of its materials): SUPRA-Tex, Hunyuan3D Paint, TRELLIS.2."""
    import struct
    try:
        with open(path, "rb") as handle:
            header = handle.read(20)
            if len(header) < 20 or header[:4] != b"glTF":
                return False
            length, kind = struct.unpack("<II", header[12:20])
            if kind != 0x4E4F534A:  # JSON
                return False
            document = json.loads(handle.read(length).decode("utf-8", "replace"))
    except (OSError, ValueError):
        return False
    if not document.get("images") or not document.get("textures"):
        return False
    return any(isinstance(material, dict) and ((material.get("pbrMetallicRoughness") or {}).get("baseColorTexture") is not None
                                               or "KHR_materials_pbrSpecularGlossiness" in (material.get("extensions") or {}))
               for material in document.get("materials") or [])


def prepare_capture(capture: Path, depth: Path | None, target: Path, shadows: bool = True, colour_from: Path | None = None,
                    grain: bool = True, colour_amount: float = 0.6) -> Path:
    """The capture made closer to a photo before any model sees it (v87, phase 0; nothing can be invented here):
    shadows: the corners, the edges where things meet and the gaps under the furniture darkened, from the depth map (near is bright:
             a spot farther than what is around it is a corner or a gap: a screen-space ambient occlusion);
    colour_from: the colour of a real photo of the room (its mean and spread in Lab, by colour_amount);
    grain: a little photographic grain and a soft vignette."""
    import cv2
    import numpy as np
    image = cv2.imread(str(capture), cv2.IMREAD_COLOR).astype(np.float32)
    height, width = image.shape[:2]
    if shadows and depth is not None and Path(depth).is_file():
        near = cv2.imread(str(depth), cv2.IMREAD_GRAYSCALE)
        if near is not None:
            small = cv2.resize(near, (width // 4, height // 4), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            occlusion = np.zeros_like(small)
            for sigma in (2.0, 6.0, 14.0):  # small creases, the space under furniture, the corners of the room
                around = cv2.GaussianBlur(small, (0, 0), sigma)
                occlusion += np.clip((around - small) * (18.0 / sigma ** 0.5), 0, 1)
            occlusion = np.clip(occlusion / 1.6, 0, 1)
            occlusion[small <= 0.003] = 0  # no depth (sky, the empty around a scan)
            occlusion = cv2.GaussianBlur(cv2.resize(occlusion, (width, height), interpolation=cv2.INTER_LINEAR), (0, 0), 2)
            image *= (1.0 - 0.55 * occlusion)[..., None]
    if colour_from is not None and Path(colour_from).is_file():
        reference = cv2.imread(str(colour_from), cv2.IMREAD_COLOR)
        if reference is not None:
            lab = cv2.cvtColor(np.clip(image, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
            ref = cv2.cvtColor(cv2.resize(reference, (512, int(512 * reference.shape[0] / reference.shape[1]))), cv2.COLOR_BGR2LAB).astype(np.float32)
            mean, spread = lab.reshape(-1, 3).mean(0), lab.reshape(-1, 3).std(0) + 1e-3
            ref_mean, ref_spread = ref.reshape(-1, 3).mean(0), ref.reshape(-1, 3).std(0) + 1e-3
            moved = (lab - mean) * (ref_spread / spread) + ref_mean
            lab = lab + (moved - lab) * max(0.0, min(1.0, colour_amount))
            image = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR).astype(np.float32)
    if grain:
        ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
        distance = np.sqrt(((xs - width / 2) / (width / 2)) ** 2 + ((ys - height / 2) / (height / 2)) ** 2) / np.sqrt(2)
        image *= (1.0 - 0.18 * np.clip(distance, 0, 1) ** 2)[..., None]
        noise = np.random.default_rng(7).normal(0, 4.0, (height, width, 1)).astype(np.float32)
        image += cv2.GaussianBlur(noise, (0, 0), 0.6)[..., None] if noise.ndim == 2 else cv2.GaussianBlur(noise[..., 0], (0, 0), 0.6)[..., None]
    cv2.imwrite(str(target), np.clip(image, 0, 255).astype(np.uint8))
    return target


def paste_inside(before: Path, made: Path, mask, target: Path, margin: float = 0.004, feather: float = 1.5) -> Path:
    """The repainted picture kept only inside the exact mask (v62), a hair larger and with a soft edge: the model works in blocks of 16
    pixels and the repaint went past the outline (or fell short of it), and everything outside drifted a little through its decoder.
    Outside the mask the picture before stays pixel for pixel."""
    import numpy as np
    from PIL import Image, ImageFilter
    with Image.open(before) as image:
        base = image.convert("RGB")
    with Image.open(made) as image:
        painted = image.convert("RGB").resize(base.size, Image.LANCZOS)
    shape = Image.fromarray(np.asarray(mask, np.uint8) * 255).resize(base.size, Image.NEAREST)
    radius = max(1, int(base.size[1] * margin))
    shape = shape.filter(ImageFilter.MaxFilter(radius * 2 + 1)).filter(ImageFilter.GaussianBlur(feather))
    Image.composite(painted, base, shape).save(target)
    return target


def mask_file(mask, like: Path, target: Path, grow: float = 0.02) -> Path:
    """A boolean mask (at any size) as a white-on-black PNG at the size of a picture, grown by a share of its height."""
    import numpy as np
    from PIL import Image, ImageFilter
    with Image.open(like) as picture:
        size = picture.size
    small = Image.fromarray(np.asarray(mask, np.uint8) * 255)
    radius = max(1, int(small.size[1] * grow))
    grown = small.filter(ImageFilter.MaxFilter(radius * 2 + 1)).resize(size, Image.BILINEAR).point(lambda value: 255 if value > 100 else 0)
    grown.convert("RGB").save(target)
    return target


def depth_guide(path: Path) -> Path:
    """The depth map as the structure model gets it from a scan. Something near the camera (a door frame, the edge of a cut wall) takes
    the white end and leaves the whole room in a narrow band of greys: a bed is then hardly darker than the floor, and the ControlNet
    draws it as floor. Three quarters of each value is replaced by its rank among the frame's depths (histogram equalisation): the room spreads
    over the whole range and the order of every depth is kept. Empty pixels (0) stay empty."""
    import numpy as np
    from PIL import Image
    target = path.with_name(f"{path.stem}_guide.png")
    if target.is_file() and target.stat().st_mtime >= path.stat().st_mtime:
        return target
    with Image.open(path) as picture:
        values = np.asarray(picture.convert("L")).astype(np.float64)
    filled = values > 0
    if filled.sum() >= 100:
        histogram = np.bincount(values[filled].astype(np.int64), minlength=256).astype(np.float64)
        rank = (np.cumsum(histogram) - histogram / 2) / filled.sum()
        mapped = 2 + 253 * rank[values.astype(np.int64)]
        values = np.where(filled, np.clip(np.round(0.25 * values + 0.75 * mapped), 2, 255), 0)
    Image.fromarray(values.astype(np.uint8)).convert("RGB").save(target)
    return target


def scan_colour_guide(clay: Path, photo: Path | None = None) -> Path:
    """The real colours of a scan seen from the frame's camera, as a guide that lines up with the structure photo: the clay frame of a
    scan, with its holes (the flat background colour between the points) filled by the colours around them, and the large areas the scan
    never saw taken from the structure photo. Without holes or grey voids, H3-Image takes colours from it instead of copying its gaps."""
    import numpy as np
    from PIL import Image, ImageFilter
    with Image.open(clay) as picture:
        image = np.asarray(picture.convert("RGB")).astype(np.float64)
    height, width = image.shape[:2]
    base = image
    if photo is not None:  # the large areas the scan never saw: from this photo, or else left as they are
        with Image.open(photo) as picture:
            base = np.asarray(picture.convert("RGB").resize((width, height), Image.LANCZOS)).astype(np.float64)
    # The background is one flat colour: the most common one, when it covers a fair share of the frame.
    packed = (image[..., 0].astype(np.int64) << 16) | (image[..., 1].astype(np.int64) << 8) | image[..., 2].astype(np.int64)
    colours, counts = np.unique(packed[::4, ::4], return_counts=True)
    valid = np.ones((height, width), bool)
    if counts.max() > packed[::4, ::4].size * 0.03:
        flat = colours[counts.argmax()]
        background = np.array([(flat >> 16) & 255, (flat >> 8) & 255, flat & 255], np.float64)
        valid = np.abs(image - background).max(axis=2) > 3
    colour, weight = image * valid[..., None], valid.astype(np.float64)
    # Holes between points: each empty pixel takes the mean of its filled neighbours, a few pixels at a time.
    for _ in range(10):
        if weight.min() > 0:
            break
        total, count = np.zeros_like(colour), np.zeros_like(weight)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    total += np.roll(np.roll(colour, dy, 0), dx, 1)
                    count += np.roll(np.roll(weight, dy, 0), dx, 1)
        grow = (weight == 0) & (count > 0)
        colour[grow] = total[grow] / count[grow][:, None]
        weight = np.where(grow, 1.0, weight)
    guide = np.where(weight[..., None] > 0, colour, base)
    target = clay.with_name(f"{clay.stem}_{'colours' if photo is not None else 'filled'}.png")
    picture = Image.fromarray(np.clip(guide, 0, 255).astype(np.uint8))
    (picture.filter(ImageFilter.GaussianBlur(1.5)) if photo is not None else picture).save(target)
    return target


def _overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """v199: how much two boxes (x0, y0, x1, y1) share, over the smaller one."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max(1e-6, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))


def _same_piece(name_a: str, box_a: tuple, name_b: str, box_b: tuple) -> bool:
    """v203: two findings of one thing? Of the same kind, overlapping; of different kinds only when they fill much the same place and are
    much the same size (a hob on an island, a rug under a sofa, a sink in a counter are two things)."""
    from . import furnitureplan
    kind_a, kind_b = furnitureplan.kind_of(name_a)[0], furnitureplan.kind_of(name_b)[0]
    if kind_a is None and kind_b is None:  # two things the plugin does not know: the same kind only by the same name
        kind_a, kind_b = furnitureplan.singular(furnitureplan.plain(name_a)), furnitureplan.singular(furnitureplan.plain(name_b))
    if kind_a == kind_b:
        return _overlap(box_a, box_b) > 0.3
    area = lambda box: max(1e-6, (box[2] - box[0]) * (box[3] - box[1]))
    return _overlap(box_a, box_b) > 0.85 and min(area(box_a), area(box_b)) / max(area(box_a), area(box_b)) > 0.6


def _furniture_entries(text: str) -> list[tuple[str, tuple[float, float, float, float]]]:
    """v198: the pieces in Deepy's answer, whatever shape the JSON took: {"items": [...]}, a bare list, other keys ("objects",
    "furniture"), the box as "box", "bbox", "bbox_2d" or "bounding_box", a list of four or {x0, y0, x1, y1} / {x, y, w, h}; the name as
    "name", "label" or "type"."""
    found: list[Any] = []
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\[{]", text):  # the first JSON value in the text that parses (inside ```json fences or not)
        try:
            value, _end = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        if isinstance(value, (list, dict)) and value:
            found.append(value)
            break

    def walk(value: Any) -> list[dict]:
        if isinstance(value, list):
            return [entry for item in value for entry in walk(item)]
        if isinstance(value, dict):
            if any(key in value for key in ("box", "bbox", "bbox_2d", "bounding_box", "rect")):
                return [value]
            return [entry for item in value.values() for entry in walk(item)]
        return []

    entries = []
    for item in walk(found[0] if found else None):
        name = str(item.get("name") or item.get("label") or item.get("type") or item.get("object") or "moble")
        box = next((item[key] for key in ("box", "bbox", "bbox_2d", "bounding_box", "rect") if key in item), None)
        try:
            if isinstance(box, dict):
                if all(key in box for key in ("x0", "y0", "x1", "y1")):
                    box = [box["x0"], box["y0"], box["x1"], box["y1"]]
                elif all(key in box for key in ("x", "y", "w", "h")):
                    box = [box["x"], box["y"], float(box["x"]) + float(box["w"]), float(box["y"]) + float(box["h"])]
            x0, y0, x1, y1 = (float(v) for v in list(box)[:4])
        except (TypeError, ValueError, KeyError):
            continue
        entries.append((name, (x0, y0, x1, y1)))
    return entries


def unique_title(title: str) -> str:
    """A title for a Deepy request: WanGP names the request's temporary workspace after it and refuses a name already taken (an earlier
    request's workspace may still be there), so each one gets the time and a short id."""
    suffix = f" {time.strftime('%H.%M.%S')} {uuid.uuid4().hex[:4]}"
    return title[:120 - len(suffix)] + suffix

def normalized_cameras(path: Path) -> Path:
    """A scan's cameras file in the form the plugin reads: {"cameras": [...]}, each view named "photo N" (the N-th photo given) or
    "frame N" (that frame of the video). WorldMirror 2.0 writes a bare list and names them "image N" and "video frame N"."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cameras = data.get("cameras") if isinstance(data, dict) else data
    if not isinstance(cameras, list):
        return path
    changed = not isinstance(data, dict)
    for camera in cameras:
        source = str(camera.get("source") or "")
        renamed = re.sub(r"^image (\d+)$", r"photo \1", re.sub(r"^video frame (\d+)$", r"frame \1", source))
        if renamed != source:
            camera["source"] = renamed
            changed = True
    if not changed:
        return path
    target = Path(path).with_name(f"{Path(path).stem}_named.json")
    target.write_text(json.dumps({"cameras": cameras}, indent=1), encoding="utf-8")
    return target

def rgb_copy(path: Path) -> Path:
    """The picture without its alpha channel. Browsers save canvases as RGBA PNG; image models and ControlNets expect three channels
    (Z-Image's control encoder fails on four). The copy sits next to the picture and is made once."""
    from PIL import Image
    with Image.open(path) as picture:
        if picture.mode == "RGB":
            return path
        target = path.with_name(f"{path.stem}_rgb.png")
        if not target.is_file() or target.stat().st_mtime < path.stat().st_mtime:
            background = Image.new("RGB", picture.size, (0, 0, 0))
            converted = picture.convert("RGBA")
            background.paste(converted, mask=converted.getchannel("A"))
            background.save(target)
        return target


class PrevisService:
    def __init__(self, root: Path, plugin):
        self.root = Path(root)
        self.models = use_models_folder(self.root / "models" / "plans")  # v153
        self.store = SceneStore(self.root)
        self.plugin = plugin
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._gpu = threading.Lock()  # one of our generations at a time: they share WanGP's queue anyway

    # Settings -------------------------------------------------------------------------------------------------------------------------------

    def config(self) -> dict[str, Any]:
        path = self.root / "config.json"
        stored = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if stored and not stored.get("turbo_first"):  # settings saved before v51 kept the full Qwen: Turbo first, once
            stored.update({"photo_model": "qwen_image_21_turbo_7B", "edit_model": "qwen_image_21_turbo_7B", "repaint_model": "qwen_image_21_turbo_7B",
                           "turbo_first": True})
            path.write_text(json.dumps({**DEFAULT_CONFIG, **{key: value for key, value in stored.items() if key in DEFAULT_CONFIG}}, indent=1), encoding="utf-8")
        return {**DEFAULT_CONFIG, **{key: value for key, value in stored.items() if key in DEFAULT_CONFIG}}

    def save_config(self, **fields: Any) -> dict[str, Any]:
        # an empty value keeps the old one, except where empty means "none" (v84: no realism LoRA)
        config = {**self.config(), **{key: value for key, value in fields.items()
                                      if key in DEFAULT_CONFIG and value is not None and (value != "" or key in ("realism_lora", "qwen21_loras", "polish_loras"))}}
        (self.root / "config.json").write_text(json.dumps(config, indent=1), encoding="utf-8")
        return config

    def status(self) -> dict[str, Any]:
        try:
            client = self.plugin.deepy
            reason, kind = client.unavailable_reason, client.deepy_type
        except RuntimeError as error:  # before the web UI has started
            reason, kind = str(error), None
        return {"version": SERVER_VERSION, "deepy": {"available": not reason, "reason": reason, "type": kind}, "config": self.config(), "anyangle_lora": self.anyangle_lora() is not None, "pose_lora": self.pose_lora() is not None, "deepbump": self.deepbump_model() is not None,
                "difix": difix_module.installed(self.root / "models" / "difix"),
                "plan_models": weights_module.status(self.models, _has_ultralytics()),
                "recon_models": [{"id": key, **value} for key, value in RECON_MODELS.items()]}

    # Jobs -----------------------------------------------------------------------------------------------------------------------------------

    def jobs(self, scene_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            jobs = [job for job in self._jobs.values() if scene_id in (None, job.scene_id)]
        recent = time.time() - 600
        return [job.describe() for job in sorted(jobs, key=lambda job: job.started) if job.finished is None or job.finished > recent]

    def job(self, job_id: str) -> dict[str, Any]:
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(f"No job {job_id!r}.")
        return job.describe()

    def cancel(self, job_id: str) -> dict[str, Any]:
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(f"No job {job_id!r}.")
        job.cancel()
        return job.describe()

    def _start(self, kind: str, scene_id: str, label: str, work: Callable[[Job], Any]) -> dict[str, Any]:
        self.store.folder(scene_id)  # refuses an unknown scene before anything starts
        job = Job(kind, scene_id, label)
        with self._lock:
            self._jobs[job.id] = job

        def run():
            job.status = "running"
            try:
                job.result = work(job)
                job.status = "cancelled" if job.cancelled else "done"
                job.update(text="Cancelled" if job.cancelled else "Done", progress=1.0)
            except Exception as error:  # reported on the job: the page shows it where the user started the request
                job.status, job.error = ("cancelled", "") if job.cancelled else ("error", str(error) or error.__class__.__name__)
                if not job.cancelled:
                    traceback.print_exc()
            finally:
                job.finished, job.handle = time.time(), None

        threading.Thread(target=run, name=f"previs3d-{kind}", daemon=True).start()
        return job.describe()

    # WanGP generation -----------------------------------------------------------------------------------------------------------------------

    def _workspace(self) -> str:
        return self.plugin.deepy.ensure_workspace("Previs 3D", self.root / "gallery")

    def _has_model(self, model_type: str) -> bool | None:
        """Whether this WanGP knows a model type (v60): True, False, or None when it cannot say (an older session without the call).
        Ideogram 4.6 came to WanGP in December 2026: on an older WanGP the job would make the structure photo and then fail."""
        try:
            session = self.plugin.deepy.web_session(self._workspace())
            lookup = getattr(session, "get_model_def", None)
            return None if lookup is None else lookup(model_type) is not None
        except Exception:
            return None

    def _english_parts(self, job: Job, text: str) -> str:
        """v247: the user's Catalan or Spanish sentences inside a prompt (a figure's look, a place's description) put into English, each
        by `_english` (Deepy, once each); the rest of the prompt as it is."""
        for part in foreign_parts(text):
            english = self._english(job, part)
            if english and english != part:
                text = text.replace(part, english if english.endswith((".", "!", "?")) else english + ".")
        return text

    def _generate(self, job: Job, settings: dict[str, Any], low: float = 0.0, high: float = 1.0) -> list[Path]:
        if job.cancelled:
            raise RuntimeError("Cancelled.")
        if settings.get("prompt") and foreign_parts(settings["prompt"]):
            settings = {**settings, "prompt": self._english_parts(job, str(settings["prompt"]))}
        with self._gpu:
            session = self.plugin.deepy.web_session(self._workspace())
            task = session.submit_task({key: value for key, value in settings.items() if value is not None}, callbacks=_TaskProgress(job, low, high))
            job.handle = task
            result = task.result()
            job.handle = None
        if getattr(result, "cancelled", False) or job.cancelled:
            raise RuntimeError("Cancelled.")
        files = [Path(path) for path in getattr(result, "generated_files", None) or []]
        job.side_files = {}  # v224: the companions a model gives with its media (WanGP's side files: SAM 3D Body's _pose.json)
        for artifact in getattr(result, "artifacts", None) or ():
            job.side_files.update({str(name): content for name, content in (getattr(artifact, "side_files", None) or {}).items() if isinstance(content, bytes)})
        if not getattr(result, "success", False) or not files:
            raise RuntimeError("; ".join(str(error) for error in getattr(result, "errors", None) or []) or f"{settings.get('model_type')} made no file.")
        return files

    def _texture_mesh(self, job: Job, mesh: Path, texturer: str, picture: Path, low: float = 0.0, high: float = 1.0) -> Path | None:
        """A mesh textured afterwards by WanGP's late post-processing (v78), from the picture it was made from. WanGP from 10 December
        2026 drops the Texturer of a 3D generation (it clears the temporal slot of every image-mode generation, and its 3D models run in
        image mode), so the mesh comes out bare; the late post-processing of a mesh file still runs it."""
        if job.cancelled:
            raise RuntimeError("Cancelled.")
        parameters = dict(TEXTURERS[texturer])
        with self._gpu:
            session = self.plugin.deepy.web_session(self._workspace())
            if hasattr(session, "submit_media_postprocessing"):
                task = session.submit_media_postprocessing(str(mesh), temporal_upsampling=texturer, temporal_postprocessing_parameters=parameters,
                                                           postprocessing_reference_images=[str(picture)], callbacks=_TaskProgress(job, low, high))
            else:
                task = session.submit_task({"mode": "edit_postprocessing", "video_source": str(mesh), "image_mode": 0, "temporal_upsampling": texturer,
                                            "spatial_upsampling": "", "temporal_postprocessing_parameters": parameters,
                                            "postprocessing_reference_images": [str(picture)]}, callbacks=_TaskProgress(job, low, high))
            job.handle = task
            result = task.result()
            job.handle = None
        if getattr(result, "cancelled", False) or job.cancelled:
            raise RuntimeError("Cancelled.")
        files = [Path(path) for path in getattr(result, "generated_files", None) or [] if str(path).lower().endswith(".glb")]
        if not getattr(result, "success", False) or not files:
            print(f"[Previs 3D] Texturing afterwards failed: {'; '.join(str(error) for error in getattr(result, 'errors', None) or []) or 'no file'}")
            return None
        textured = [path for path in files if glb_textured(path)]
        print(f"[Previs 3D] Texturing afterwards: {[(path.name, glb_textured(path)) for path in files]}")
        return textured[-1] if textured else None

    def _sharpen_picture(self, job: Job, picture: Path, creativity: int = 3, low: float = 0.0, high: float = 1.0, factor: int = 1) -> Path:
        """v226: Kandinsky ImageSR 2.0 Flash at ×1 (WanGP 24): the same picture, the same size, sharper and with finer real detail.
        Creativity 0 to 8: how freely it redraws the fine detail (low keeps small text and thin lines as they are)."""
        if job.cancelled:
            raise RuntimeError("Cancelled.")
        method = f"kandinsky_imagesr_flash*{factor if factor in (1, 2, 4) else 1}"  # v287: ×2 and ×4 too (a background looked at closer)
        parameters = {"creativity": int(max(0, min(8, creativity)))}
        with self._gpu:
            session = self.plugin.deepy.web_session(self._workspace())
            if hasattr(session, "submit_media_postprocessing"):
                task = session.submit_media_postprocessing(str(picture), spatial_upsampling=method, spatial_postprocessing_parameters=parameters,
                                                           callbacks=_TaskProgress(job, low, high), image_mode=1)  # a picture, not a video
            else:
                task = session.submit_task({"mode": "edit_postprocessing", "video_source": str(picture), "image_mode": 1, "temporal_upsampling": "",
                                            "spatial_upsampling": method, "spatial_postprocessing_parameters": parameters},
                                           callbacks=_TaskProgress(job, low, high))
            job.handle = task
            result = task.result()
            job.handle = None
        if getattr(result, "cancelled", False) or job.cancelled:
            raise RuntimeError("Cancelled.")
        files = [Path(path) for path in getattr(result, "generated_files", None) or [] if Path(path).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
        if not getattr(result, "success", False) or not files:
            errors = "; ".join(str(error) for error in getattr(result, "errors", None) or [])
            raise RuntimeError(f"ImageSR 2.0 Flash did not sharpen the picture ({errors or 'no picture'}). It needs WanGP 24 or later.")
        return files[-1]

    def sharpen(self, scene_id: str, frame_id: str, version: int = -1, creativity: int = 3) -> dict[str, Any]:
        """v226: a realistic version sharpened at its own size (ImageSR 2.0 Flash ×1), as a new version."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        realistic = frame.get("realistic") or []
        if not realistic:
            raise ValueError("This frame has no realistic picture yet.")
        version = version if 0 <= version < len(realistic) else len(realistic) - 1

        def work(job: Job) -> dict[str, Any]:
            job.update(text="Sharpening it at its own size (Kandinsky ImageSR 2.0 Flash ×1)", progress=0.05)
            source = rgb_copy(self.store.resolve(scene_id, realistic[version]))
            picture = self._sharpen_picture(job, source, creativity, 0.05, 1.0)
            updated = self.store.add_realistic(scene_id, frame_id, picture, f"Sharpened (ImageSR 2.0 Flash ×1, creativity {int(creativity)}) from version {version + 1}")
            return {"frame": frame_id, "picture": updated["realistic"][-1]}

        return self._start("realistic", scene_id, f"Sharpen: {frame.get('label') or frame.get('camera_name') or 'frame'}", work)

    def texture_object_mesh(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """Texture the mesh an object wears now (v78), from the picture it was made from, without making its shape again: for the meshes
        that came out bare."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None or not str(item.get("src") or "").lower().endswith(".glb"):
            raise KeyError("This object has no mesh to texture.")
        folder = self.store.folder(scene_id)
        picture = next((folder / path for path in (item.get("image"), item.get("look_image")) if path and (folder / path).is_file()), None) \
            or self._alone_of(scene_id, object_id)
        if picture is None:
            raise ValueError("This mesh has no picture to take its texture from: mark it in a photo first.")
        texturer = str(self.config().get("shape_texture") or "none")
        texturer = texturer if texturer in TEXTURERS else "supratex"  # FLiTo's own materials come only with a new mesh: SUPRA-Tex here

        def work(job: Job):
            job.update(text=f"Texturing {item['name']} ({texturer})", progress=0.05)
            made = self._texture_mesh(job, folder / item["src"], texturer, Path(picture), 0.05, 1.0)
            if made is None:
                raise RuntimeError("The Texturer gave no texture: see WanGP's log.")
            src = self.store.keep_file(scene_id, made, "assets", item["name"])
            self.store.patch_objects(scene_id, [{"id": object_id, "src": src}], author="models")
            return {"object": object_id, "src": src}

        return self._start("model", scene_id, f"Texture: {item['name']}", work)

    # Deepy lays out a scene -----------------------------------------------------------------------------------------------------------------

    def _apply_cast(self, scene_id: str) -> None:
        """v254: each figure Deepy gave a person of the set's own cast (its cast field, or her name) takes her photo, how she is and her
        body: the realistic picture is drawn from her photo, and «3D character» or «Painted from a photo» can start from it."""
        scene = self.store.get(scene_id)
        cast = scene.get("cast") or []
        if not cast:
            return
        changes = []
        for item in scene["objects"]:
            if item.get("type") != "figure":
                continue
            member = next((entry for entry in cast if entry["id"] == item.get("cast")), None) or next(
                (entry for entry in cast if entry["name"].casefold() == str(item.get("name") or "").casefold()), None)
            if member is None:
                continue
            change = {"id": item["id"], "cast": member["id"], "name": member["name"]}
            if member.get("photo") and not item.get("photo"):
                change["photo"] = member["photo"]
            if member.get("description") and not item.get("description"):
                change["description"] = member["description"]
            if member.get("body") in ("man", "woman"):
                change["body"] = member["body"]
            elif member.get("body") == "child":
                change["age"] = "child"
            changes.append(change)
        if changes:
            self.store.patch_objects(scene_id, changes, author="cast")
            print(f"[Previs 3D] The set's cast given to {len(changes)} figures: {[change['name'] for change in changes]}")

    def build_scene(self, scene_id: str, request: str, context: str = "", make_models: bool = False, keep_existing: bool = False) -> dict[str, Any]:
        request = str(request or "").strip()
        if not request:
            raise ValueError("Describe the set first: the place, who is in it and what they do.")
        own = self.store.get(scene_id).get("cast") or []
        if own:  # v254: the set's own cast, for Deepy to put each one in it (a figure each, with her cast id and her name)
            context = "\n".join(filter(None, [context, "Cast (put a figure for each person the description mentions; set each figure's cast field to "
                                                         "its id and its name to the person's name): " + "; ".join(
                f"{entry['name']} [id {entry['id']}]" + (f": {entry['description']}" if entry.get("description") else "")
                + (f" ({ {'man': 'a man', 'woman': 'a woman', 'child': 'a child'}[entry['body']] })" if entry.get("body") else "") for entry in own)]))

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            scene = self.store.get(scene_id)
            before = int(scene.get("revision") or 0)
            existing = ""
            if keep_existing and scene["objects"]:
                existing = "\nThe scene already holds these objects; keep them (same ids) unless the request changes them:\n" + json.dumps(
                    {"objects": scene["objects"], "cameras": scene["cameras"]}, separators=(",", ":"))[:12000]
            prompt = (f"Lay out the previs set of scene_id \"{scene_id}\" for this request:\n{request}\n"
                      + (f"\nShot context from the production:\n{context.strip()}\n" if context.strip() else "")
                      + f"\nFrame aspect: {scene['aspect']}.{existing}\n\n{FALLBACK_SCHEMA}")
            job.update(text="Waiting for Deepy")
            started = time.time()
            with deepy_ask(client, prompt, workspace="temporary", title=unique_title(f"Previs 3D - {scene['title']}"), instructions=BUILD_INSTRUCTIONS) as deepy_job:
                job.handle = deepy_job
                for event in deepy_job.events():
                    if event.kind == "queued":
                        job.update(text="Waiting for Deepy to finish another task")
                    elif event.kind == "started":
                        job.update(text="Deepy is laying out the set", progress=0.05)
                    elif event.kind == "status" and event.data.get("text"):
                        job.update(text=deepy_status(event.data["text"], prompt, started))
                    elif event.kind == "tool":
                        job.update(text=f"Deepy: {event.data.get('label') or event.data.get('name')} ({event.data.get('status_text') or event.data.get('status')})")
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return None
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            if int(self.store.get(scene_id).get("revision") or 0) == before:  # Deepy answered without the tool: take the JSON from its reply
                parsed = extract_json(result.reply) or extract_json(result.text)
                if parsed is None:
                    raise RuntimeError("Deepy finished without writing the scene. Try again, or describe the set in more detail.")
                self.store.save(scene_id, {**parsed, "prompt": request}, author="deepy")
            else:
                current = self.store.get(scene_id)
                if current.get("prompt") != request:
                    self.store.save(scene_id, {**current, "prompt": request}, author="deepy")
            laid_out = self.store.get(scene_id)
            if not laid_out["cameras"]:  # frames are captured from a camera: never leave a set without one
                self.store.save(scene_id, {**laid_out, "cameras": scene["cameras"] or [{"id": "cam_main", "name": "Camera 1", "position": [0, 1.6, 7], "target": [0, 1.2, 0], "lens": 35}]}, author="deepy")
            job.update(text="Set laid out", progress=0.3 if make_models else 1.0)
            if make_models:
                assets = [item for item in self.store.get(scene_id)["objects"] if item["type"] == "asset" and not item.get("src")]
                for index, item in enumerate(assets):
                    if job.cancelled:
                        break
                    share = 0.7 / max(1, len(assets))
                    self._make_model(job, scene_id, item, 0.3 + index * share, 0.3 + (index + 1) * share)
            self._apply_cast(scene_id)  # v254
            return {"revision": self.store.get(scene_id)["revision"]}

        return self._start("build", scene_id, "Lay out the set", work)

    # An object's clay model: H3-Image draws it, a shape model makes its mesh ----------------------------------------------------------------

    def make_model(self, scene_id: str, object_id: str) -> dict[str, Any]:
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None or item["type"] != "asset":
            raise KeyError("Only a described object (an asset) gets a generated model.")

        def work(job: Job):
            return self._make_model(job, scene_id, item, 0.0, 1.0)

        return self._start("model", scene_id, f"Model: {item['name']}", work)

    def _make_model(self, job: Job, scene_id: str, item: dict[str, Any], low: float, high: float) -> dict[str, Any]:
        config = self.config()
        middle = low + (high - low) * 0.45
        job.update(text=f"Drawing {item['name']}", progress=low)
        picture_prompt = (f"A single {item.get('prompt') or item['name']}, the whole object fully visible and centred, three-quarter view from slightly "
                          "above, plain light grey seamless studio background, soft even lighting, matte surfaces, no people, no text, no other objects.")
        picture = next(path for path in self._generate(job, {"model_type": config["image_model"], "prompt": picture_prompt, "image_mode": 1,
                                                              "video_prompt_type": "", "resolution": config["image_resolution"]}, low, middle)
                       if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
        src, image = self._shape_from_picture(job, scene_id, item, picture, middle, high)
        self.store.patch_objects(scene_id, [{"id": item["id"], "src": src, "image": image}], author="models")
        return {"object": item["id"], "src": src}

    def _shape_from_picture(self, job: Job, scene_id: str, item: dict[str, Any], picture: Path, low: float, high: float) -> tuple[str, str]:
        """A picture of one object -> its mesh (textured by the chosen Texturer, v48), kept in the set's assets with the picture. Returns both paths."""
        config = self.config()
        middle = low
        job.update(text=f"Shaping {item['name']}", progress=middle)
        shape = {"model_type": config["shape_model"], "prompt": re.sub(r"[^A-Za-z0-9]+", "_", item["name"]).strip("_")[:40] or "object",
                 "image_refs": [str(picture)], "video_prompt_type": "I"}
        if config["shape_model"].startswith("trellis2"):
            shape["model_mode"] = int(config["shape_mode"])
        texturer = str(config.get("shape_texture") or "none")
        flito = FLITO_MODELS.get(config["shape_model"])
        if flito:  # v208: FLiTo (WanGP 22): its model, its checkpoint, a mesh (its own materials when its native PBR is the Texturer)
            shape.update({"model_type": flito["model_type"], "config": flito["config"], "remove_background_images_ref": 1,
                          "model_mode": "pbr" if texturer == "flito_pbr" else "shape"})
        elif texturer == "flito_pbr":  # FLiTo's own materials only come with FLiTo: the most faithful Texturer instead
            texturer = "supratex"
        if config.get("shape_refine") == "direct3d_v3" and shape.get("model_mode") != "pbr":  # v208: the picture's fine detail added
            shape.update({"spatial_upsampling": "direct3d_v3", "remove_background_images_ref": 1,
                          "spatial_postprocessing_parameters": {"direct3d_level": int(config.get("shape_refine_level") or 1024), "direct3d_max_faces": 0}})
            job.update(text=f"Shaping {item['name']} (with Direct3D-V3's detail)", progress=middle)
        if texturer in TEXTURERS:  # textured in the same generation, from the same picture: the set then shows the mesh in its real colours
            shape.update({"temporal_upsampling": texturer, "temporal_postprocessing_parameters": dict(TEXTURERS[texturer]), "remove_background_images_ref": 1})
            job.update(text=f"Shaping and texturing {item['name']}", progress=middle)
        outputs = [path for path in self._generate(job, shape, middle, high) if path.suffix.lower() in (".glb", ".gltf", ".obj", ".ply")]
        # v76: with a Texturer the generation can give the bare shape and the textured mesh: the textured one is the one to keep (the user's
        # bed came out without its SUPRA-Tex texture)
        textured = [path for path in outputs if path.suffix.lower() == ".glb" and glb_textured(path)]
        print(f"[Previs 3D] Shape of {item['name']}: {[(path.name, glb_textured(path) if path.suffix.lower() == '.glb' else None) for path in outputs]}"
              f" (Texturer: {texturer})")
        mesh = textured[-1] if textured else (outputs[0] if outputs else None)
        if mesh is None:
            raise RuntimeError(f"{config['shape_model']} made no mesh.")
        if texturer == "flito_pbr" and mesh.suffix.lower() == ".glb" and not glb_textured(mesh):
            job.update(text=f"{item['name']}: FLiTo gave no materials; the mesh is kept bare (its picture is laid over it)")
        if texturer in TEXTURERS and not textured and mesh.suffix.lower() == ".glb":
            # v78: WanGP dropped the Texturer (see _texture_mesh): the texture is put on afterwards, from the same picture
            job.update(text=f"Texturing {item['name']} afterwards ({texturer})", progress=high)
            try:
                mesh = self._texture_mesh(job, mesh, texturer, picture, high, high) or mesh
            except RuntimeError:
                raise
            except Exception as error:
                print(f"[Previs 3D] Texturing afterwards failed: {error}")
            if not glb_textured(mesh):
                job.update(text=f"{item['name']}: the Texturer gave no texture; the mesh is kept bare (its picture is laid over it)")
        if mesh.suffix.lower() != ".glb":
            raise RuntimeError(f"{config['shape_model']} made a {mesh.suffix} file; choose a shape model that writes GLB.")
        src = self.store.keep_file(scene_id, mesh, "assets", item["name"])
        image = self.store.keep_file(scene_id, picture, "assets", f"{item['name']}_picture")
        return src, image

    # v216: a character from photos, on a figure -------------------------------------------------------------------------------------------

    # v262 (the user: «can you bring in OpenPersonGS? when it asks for the front, the sides and the back, with pictures this good the
    # figure it makes will be better»): OpenPersonGS's first step, its turnaround: one photo becomes a video of the person turning round
    # on the spot in front of a camera that does not move (not a camera going round: that one breathes and drags the background along).
    # Its frames a quarter turn apart are the four views a 3D character is made from, all of the same person, light and distance.
    TURNAROUND_MODELS = ("minimax_h3_ref2va", "minimax_h3_ref2v", "minimax_h3_pruned", "minimax_h3", "minimax_h3_fl2va", "minimax_h3_i2v")

    def _wangp_models(self) -> list[tuple[str, str]]:
        """v263: the models of this WanGP as (model type, name), read from its own model files (defaults/ and finetunes/ next to plugins/):
        a model is found by the name WanGP shows («FastH3 Omni 8-Step Ref2VA 20B»), whatever its file is called."""
        found = []
        here = Path(__file__).resolve()
        for root in here.parents[:4]:
            for folder in (root / "defaults", root / "finetunes"):
                for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                    try:
                        data = json.loads(path.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    model = data.get("model") if isinstance(data.get("model"), dict) else data
                    found.append((path.stem, str(model.get("name") or path.stem)))
            if found:
                break
        return found

    def _model_ready(self, kind: str) -> int:
        """v274: 2 if the model's weights are already in ckpts/, 1 if WanGP can download them (a URL), 0 if neither (a model listed
        whose file is not there and cannot be fetched: «was not found locally and no URL was provided»)."""
        here = Path(__file__).resolve()
        for root in here.parents[:4]:
            for folder in (root / "defaults", root / "finetunes"):
                path = folder / f"{kind}.json"
                if not path.is_file():
                    continue
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return 1
                model = data.get("model") if isinstance(data.get("model"), dict) else data
                urls = model.get("URLs")
                if isinstance(urls, str):  # the weights of another model type
                    return self._model_ready(urls) if urls != kind else 1
                urls = [str(url) for url in (urls or []) if url]
                if not urls:
                    return 1
                ckpts = root / "ckpts"
                if any((ckpts / Path(url.replace("\\", "/")).name).is_file() or Path(url).is_file() for url in urls):
                    return 2
                return 1 if any(url.lower().startswith("http") for url in urls) else 0
        return 1

    def _turnaround_model(self, wanted: str) -> str:
        """The video model for the turnaround: the one named in Models (by its type or by the name WanGP shows), else FastH3 Omni Ref2VA
        (8 steps: the user's choice, fast and good at 720p and 1080p), else MiniMax H3 Ref2VA, else the first H3 video model known."""
        models = self._wangp_models()
        fold = lambda text: re.sub(r"[^a-z0-9]+", "", str(text).lower())  # noqa: E731
        if wanted and wanted != "auto":
            for kind, name in models:
                if fold(wanted) in (fold(kind), fold(name)):
                    return kind
            return wanted
        # v274: FastH3 Omni before any other Ref2VA (a «Singularity» finetune was taken first), and a model with its weights at hand
        # before one to download; one whose weights are missing with no URL is never taken
        ready = {}
        for words in (("fasth3", "omni", "ref2va"), ("fasth3", "omni"), ("fasth3", "ref2va"), ("h3", "ref2va")):
            found = []
            for kind, name in models:
                text = fold(f"{kind} {name}")
                if all(word in text for word in words) and "image" not in text and "nvfp4" not in text:
                    ready.setdefault(kind, self._model_ready(kind))
                    if ready[kind]:
                        found.append(kind)
            if found:
                return max(found, key=lambda kind: (ready[kind], -len(kind)))
        known = [name for name in self.TURNAROUND_MODELS if self._has_model(name)]
        if not known and any(self._has_model(name) is False for name in self.TURNAROUND_MODELS):
            raise RuntimeError("This WanGP has no MiniMax H3 video model: update WanGP, or write the model's name in Models → «Turnaround video model».")
        return known[0] if known else self.TURNAROUND_MODELS[0]
    TURNAROUND_PROMPT = ("The person of <Picture 1>, the same face, hair, body and clothes, stands on the spot in the middle of the frame and "
                         "slowly turns round once to their left, at an even speed, a whole turn, until facing the camera again: the front, "
                         "their right side, their back, their left side, the front. The camera does not move at all: no orbit, no zoom, no pan. "
                         "The whole body always in the frame, from the head to the feet, the feet on the floor, standing straight, the arms a "
                         "little away from the body. A plain light grey studio background, soft even light, no shadows on the wall. Silent.")

    # v273 (OpenPersonGS's idea for a building): the camera goes round the house in the photo, for Scan a place (LingBot, WorldMirror)
    ORBIT_PROMPTS = {
        "arc": ("The building of <Picture 1>, exactly as it is: the same shape, storeys, walls, windows, doors, materials and colours, the same "
                "garden around it. The camera starts at exactly the view of <Picture 1> and moves slowly sideways in a wide arc around the "
                "building at the same distance and height, first a quarter turn to the left, then back past the start and a quarter turn to the "
                "right, always looking at the middle of the building, the whole building always in the frame. Even speed, no zoom, no cuts, "
                "no people, nothing in the scene moves, clear daylight. Silent."),
        "full": ("The building of <Picture 1>, exactly as it is: the same shape, storeys, walls, windows, doors, materials and colours, the same "
                 "garden around it. The camera starts at exactly the view of <Picture 1> and orbits slowly once all the way round the building "
                 "at the same distance and height, always looking at its middle, the whole building always in the frame, the sides and the back "
                 "of the house built in the same style as its front, until it is back at the start. Even speed, no zoom, no cuts, no people, "
                 "nothing in the scene moves, clear daylight. Silent."),
    }

    def _spread_frames(self, scene_id: str, frames: list, count: int, stem: str, taken: list[int] | None = None) -> list[str]:
        """v275: `count` frames spread over the video, none a repeat of one already taken (the arc camera passes the start twice and
        often ends where it began): a frame too like a kept one (small, grey, mean difference) gives way to the next one along."""
        import cv2
        small = [cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36)).astype(np.float32) for frame in frames]
        candidates = np.linspace(0, len(frames) - 1, max(count * 4, count)).round().astype(int)
        # v276: `taken` are frames already among the photos (more are added, none like them)
        before = [int(index) for index in (taken or []) if 0 <= int(index) < len(frames)]
        kept: list[int] = list(before)
        goal = len(before) + count
        for limit in (14.0, 9.0, 5.0, 0.0):  # loosen if the video moves too little to give that many different frames
            for wanted in np.linspace(0, len(frames) - 1, goal):
                if len(kept) >= goal:
                    break
                for index in sorted(candidates, key=lambda value: abs(value - wanted)):
                    if index not in kept and all(np.abs(small[index] - small[other]).mean() > limit for other in kept):
                        kept.append(int(index))
                        break
            if len(kept) >= goal:
                break
        views = []
        for index in sorted(set(kept) - set(before)):
            path = self.store.folder(scene_id) / "plates" / f"orbit_{object_key(stem)}_f{index:04d}_{uuid.uuid4().hex[:5]}.jpg"
            cv2.imwrite(str(path), frames[index], [cv2.IMWRITE_JPEG_QUALITY, 94])
            views.append(f"plates/{path.name}")
        return views

    def orbit_last(self, scene_id: str) -> dict[str, Any]:
        """v277: the last building video of the scene and the photos kept from it (plates/orbit_last.json), and the job still making one,
        so Scan a place shows them again after it was closed (or the page reloaded) while the video was being made."""
        path = self.store.folder(scene_id) / "plates" / "orbit_last.json"
        try:
            record = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            record = {}
        folder = self.store.folder(scene_id)
        record["views"] = [view for view in record.get("views", []) if (folder / view).is_file()]
        if record.get("video") and not (folder / record["video"]).is_file():
            record = {"views": []}
        with self._lock:
            making = [job for job in self._jobs.values() if job.kind == "turnaround" and job.scene_id == scene_id
                      and job.label == "Camera round the building" and job.status in ("queued", "running")]
        record["job"] = making[-1].id if making else ""
        return record

    def orbit_keep(self, scene_id: str, video: str, views: list[str]) -> dict[str, Any]:
        """v277: the photos of the building video the user keeps (after adding and removing)."""
        folder = self.store.folder(scene_id)
        (folder / "plates").mkdir(exist_ok=True)
        record = {"video": video, "views": [view for view in views if view.startswith("plates/") and (folder / view).is_file()]}
        (folder / "plates" / "orbit_last.json").write_text(json.dumps(record), encoding="utf-8")
        return record

    def orbit_frames(self, scene_id: str, video: str, count: int, taken: list[int] | None = None) -> dict[str, Any]:
        """v275: the frames of a building's orbit video again, as many as asked (6, 8, 16…)."""
        import cv2
        capture = cv2.VideoCapture(str(self.store.resolve(scene_id, video)))
        frames = []
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(frame)
        capture.release()
        if not frames:
            raise ValueError("The video could not be read.")
        return {"views": self._spread_frames(scene_id, frames, max(1, min(64, int(count))), Path(video).stem, taken)}

    def turnaround(self, scene_id: str, photo: Path, kind: str = "person", resolution: str = "", count: int = 8) -> dict[str, Any]:
        building = kind in self.ORBIT_PROMPTS
        kept = self.store.keep_file(scene_id, photo, "plates", f"turn_{photo.stem}")
        source = self.store.resolve(scene_id, kept)

        def work(job: Job):
            import cv2
            config = self.config()
            model = self._turnaround_model(str(config.get("turnaround_model") or "auto").strip())
            names = dict(self._wangp_models())
            fast = any(word in f"{model} {names.get(model, '')}".lower() for word in ("fast", "8-step", "8step", "distill"))
            size = "1080x1920" if str(resolution or config.get("turnaround_resolution")) == "1080p" else "720x1280"
            if building:  # a house is wide: the frame lies down, and the scan wants more frames (H3: blocks of 17, +5)
                size = "x".join(reversed(size.split("x")))
            # H3 makes its length in blocks of 17 frames (+5): 124 frames, about five seconds at 24 per second, as OpenPersonGS
            settings = {"model_type": model, "prompt": self.ORBIT_PROMPTS[kind] if building else self.TURNAROUND_PROMPT, "resolution": size,
                        "video_length": 175 if building else 124}
            if fast:  # a distilled model is trained for its 8 steps at guidance 1
                settings.update({"num_inference_steps": 8, "guidance_scale": 1.0})
            else:
                settings["num_inference_steps"] = 20
            if any(word in model for word in ("fl2v", "i2v")):  # a first-frame model: the photo is where it starts
                settings.update({"image_start": str(rgb_copy(source)), "image_prompt_type": "S"})
            else:  # a reference model (Ref2VA): the photo as the person to keep
                settings.update({"image_refs": [str(rgb_copy(source))], "video_prompt_type": "KI"})
            job.update(text=(f"The camera round the building ({names.get(model, model)}, {size}, {settings['video_length']} frames)" if building
                             else f"Turning the person round on the spot ({names.get(model, model)}, {size}, 124 frames)"), progress=0.03)
            files = self._generate(job, settings, 0.03, 0.9)
            video = next((path for path in files if path.suffix.lower() in (".mp4", ".webm", ".mov", ".mkv")), None)
            if video is None:
                raise RuntimeError(f"The video model gave no video ({', '.join(path.name for path in files) or 'nothing'}).")
            kept_video = self.store.keep_file(scene_id, video, "plates", f"turnaround_{photo.stem}{video.suffix}")
            capture = cv2.VideoCapture(str(self.store.resolve(scene_id, kept_video)))
            frames = []
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                frames.append(frame)
            capture.release()
            if len(frames) < 8:
                raise RuntimeError("The turnaround video has too few frames.")
            if building:  # the video goes to Scan a place, or the frames picked from it (v275: as many as asked, no repeats)
                views = self._spread_frames(scene_id, frames, int(count or 8), photo.stem)
                self.orbit_keep(scene_id, kept_video, views)  # v277: found again when Scan a place opens, even if it was closed meanwhile
                return {"video": kept_video, "views": views, "model": model, "kind": kind}
            # a whole turn over the video: front, right side, back, left side a quarter apart (the last frame is the front again)
            span = len(frames) - 1
            views = []
            for index, name in enumerate(("front", "right", "back", "left")):
                frame = frames[min(span, round(index * span / 4))]
                path = self.store.folder(scene_id) / "plates" / f"turn_{object_key(photo.stem)}_{name}_{uuid.uuid4().hex[:5]}.png"
                cv2.imwrite(str(path), frame)
                views.append(f"plates/{path.name}")
            return {"video": kept_video, "views": views, "model": model}

        return self._start("turnaround", scene_id, "Camera round the building" if building else "Turnaround video of the person", work)

    def character_from_photos(self, scene_id: str, object_id: str, photos: list[Path], apart: bool = True) -> dict[str, Any]:
        """A person's (or a character's) 3D mesh from its photos, for a figure: four views (front, right, back, left: Pixal3D Multi-View,
        which builds the back and the sides from them, then paints it from the same four) or one (the shape model chosen in «Models»,
        with its Texturer). The figure shows it on its skeleton (character.js), and keeps the front photo for the realistic picture."""
        scene = self.store.get(scene_id)
        figure = next((item for item in scene["objects"] if item["id"] == object_id), None)
        if figure is None or figure.get("type") != "figure":
            raise ValueError("Choose a figure first.")
        if len(photos) not in (1, 4):
            raise ValueError("Give one photo, or four: front, right, back and left.")
        name = re.sub(r"[^A-Za-z0-9]+", "_", str(figure.get("name") or "character")).strip("_")[:40] or "character"

        def work(job: Job):
            posed = None  # v241: the A-pose picture the mesh was made from, when it was
            if len(photos) == 4:
                job.update(text=f"Shaping {figure['name']} from its four views (Pixal3D Multi-View) and painting it", progress=0.05)
                settings = {"model_type": "pixal3d_mv_shape", "prompt": name, "image_refs": [str(path) for path in photos], "video_prompt_type": "I",
                            "remove_background_images_ref": 1, "custom_settings": {"max_faces": 150000},  # light enough to bend in the browser
                            "temporal_upsampling": "pixal3d_texture", "temporal_postprocessing_parameters": {"texture_size": 2048, "texture_max_faces": 0}}
                outputs = [path for path in self._generate(job, settings, 0.05, 1.0) if path.suffix.lower() == ".glb"]
                textured = [path for path in outputs if glb_textured(path)]
                mesh = textured[-1] if textured else (outputs[-1] if outputs else None)
                if mesh is None:
                    raise RuntimeError("Pixal3D Multi-View made no mesh.")
                src = self.store.keep_file(scene_id, mesh, "assets", f"{name}_character")
            else:
                source = photos[0]
                if apart:
                    # v241: from one photo, the person first stood with the arms away from the body (an A-pose, as charbaby starts from):
                    # with a hand on the hip, the mesh joins the arm to the body and bending it tore the jacket
                    job.update(text=f"Standing {figure['name']} with the arms away from the body, to make the mesh", progress=0.03)
                    stood = {"model_type": self.config().get("edit_model") or "qwen_image_21_turbo_7B", "image_mode": 1, "video_prompt_type": "KI",
                             "image_refs": [str(rgb_copy(photos[0]))], "resolution": "768x1344",
                             "prompt": "The same person: the same face, hair, glasses, clothes, colours and shoes. Standing straight, facing the camera, "
                                       "in an A-pose: the arms straight and held away from the body, the hands open and not touching anything, "
                                       "the legs a little apart. The whole body from head to feet, on a plain light grey background."}
                    if "turbo" in stood["model_type"]:
                        stood.update({"num_inference_steps": 8, "guidance_scale": 1.0, "sample_solver": "qwen21_turbo"})
                    try:
                        made = next((path for path in self._generate(job, stood, 0.03, 0.2) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                        if made is not None:
                            source = made
                    except RuntimeError as error:
                        if job.cancelled:
                            raise
                        print(f"[Previs 3D] The person could not be stood in an A-pose; the mesh is made from the photo as it is: {error}")
                src, _ = self._shape_from_picture(job, scene_id, {"id": object_id, "name": f"{name}_character"}, source, 0.2, 0.95)
                if source is not photos[0]:
                    posed = self.store.keep_file(scene_id, source, "plates", f"{name}_apose")
            front = self.store.keep_file(scene_id, photos[0], "plates", f"{name}_front")
            shaped = posed or front  # the picture the mesh was made from
            change = {"id": object_id, "model": src, "model_turn": 0, "model_photo": shaped}
            change.update(self._character_bind_pose(job, scene_id, shaped))  # v237: the pose it is in, so its arms move with the mannequin's
            self._character_photo_pose(job, scene_id, change, front, shaped)  # v246: then in its photo's pose
            if not figure.get("photo"):
                change["photo"] = front
            self.store.patch_objects(scene_id, [change], author="models")
            return {"object": object_id, "model": src}
        return self._start("character", scene_id, f"Character: {figure['name']}", work)

    # v224: poses from a photo (SAM 3D Body, WanGP 24) ------------------------------------------------------------------------------------------

    def _body_poses(self, job: Job, photo: Path, person: int, low: float = 0.0, high: float = 1.0) -> dict[str, Any]:
        """SAM 3D Body on one photo: its _pose.json (each person's 70 landmarks in 3D). person: 0 the largest, -1 everyone, 1.. from the left."""
        settings = {"model_type": "sam_3d_body_dinov3", "prompt": "Previs pose", "image_refs": [str(photo)], "video_prompt_type": "I",
                    "model_mode": "full", "custom_settings": {"person": int(person), "backbone": "dinov3"}}
        try:
            files = self._generate(job, settings, low, high)
        except RuntimeError as error:
            if "model" in str(error).lower() and "sam_3d_body" in str(error):
                raise RuntimeError("This needs SAM 3D Body: update WanGP (version 24 or later).") from error
            raise
        for name, content in (getattr(job, "side_files", None) or {}).items():
            if name.endswith("_pose.json"):
                return json.loads(content.decode("utf-8"))
        for path in files:  # saved beside the mesh
            companion = path.with_name(path.stem + "_pose.json")
            if companion.is_file():
                return json.loads(companion.read_text(encoding="utf-8"))
        raise RuntimeError("SAM 3D Body gave no pose (_pose.json). Update WanGP to version 24 or later.")

    def _character_photo_pose(self, job: Job, scene_id: str, change: dict[str, Any], photo: str | None, shaped: str) -> None:
        """v246 (the user: «Tie it in its photo's pose does nothing»): a character made with its arms apart is tied in that A-pose, but the
        figure then takes the pose of the person's own photo (arms down, hands on the hips...): what the user sees in the photo."""
        if not change.get("model_pose") or not photo or photo == shaped or not self.store.resolve(scene_id, photo).is_file():
            return
        try:
            job.update(text="Putting the character in the pose of its photo (SAM 3D Body)")
            people = bodypose.people_from_pose(self._body_poses(job, self.store.resolve(scene_id, photo), 0, 0.95, 1.0))
        except RuntimeError as error:
            if job.cancelled:
                raise
            print(f"[Previs 3D] The pose of the character's photo could not be read; it stays in its A-pose: {error}")
            return
        if people:
            change["joints"] = people[0]["joints"]

    def _character_bind_pose(self, job: Job, scene_id: str, photo: str) -> dict[str, Any]:
        """v237: the pose a 3D character made from a photo is in (SAM 3D Body on that photo): the mannequin takes it to tie the mesh to its
        bones, and the figure starts in it. Nothing (the character tied to a standing mannequin, as before) when SAM 3D Body is not there."""
        try:
            job.update(text="Reading the character's pose in its photo (SAM 3D Body), to tie its arms and legs to the mannequin's")
            # v244: with its turn: a mesh made from a photo faces the way the person faces in it, and the mannequin must too (with the turn
            # taken away, a person turned a little in the photo had the mannequin's arms elsewhere than the character's)
            people = bodypose.people_from_pose(self._body_poses(job, self.store.resolve(scene_id, photo), 0, 0.95, 1.0), keep_turn=True)
        except RuntimeError as error:
            if job.cancelled:
                raise
            print(f"[Previs 3D] The character's pose could not be read; it is tied to a standing mannequin: {error}")
            return {}
        if not people:
            return {}
        joints = people[0]["joints"]
        return {"model_pose": joints, "pose": "stand", "joints": joints}

    def paint_from_photo(self, scene_id: str, object_id: str, photo: Path, back: bool = True, keep_pose: bool = False) -> dict[str, Any]:
        """v242 (charbaby's last step, without Blender): the figure's realistic body painted from a photo of the person. SAM 3D Body reads the
        person's pose, height and where each joint is in the photo; the body takes that pose (and keeps it as its start), and the viewer
        paints it from the photo through the photo's camera. Qwen Image 2.1 draws the same person from behind for the back. The body keeps
        its skeleton: every pose and joint moves it, the colours with it."""
        scene = self.store.get(scene_id)
        figure = next((item for item in scene["objects"] if item["id"] == object_id), None)
        if figure is None or figure.get("type") != "figure":
            raise ValueError("Choose a figure first.")
        kept = self.store.keep_file(scene_id, photo, "plates", f"skin_{object_id}")
        name = re.sub(r"[^A-Za-z0-9]+", "_", str(figure.get("name") or "person")).strip("_")[:40] or "person"

        def work(job: Job):
            from PIL import Image
            job.update(text=f"Reading {figure.get('name') or 'the person'}'s pose and body in the photo (SAM 3D Body)", progress=0.03)
            data = self._body_poses(job, self.store.resolve(scene_id, kept), 0, 0.03, 0.4)
            person = next((item for item in data.get("people") or [] if len(item.get("keypoints_3d_m") or []) >= 70), None)
            if person is None:
                raise RuntimeError("No one was found in the photo.")
            pose = bodypose.joints_from_landmarks(person["keypoints_3d_m"])
            t = np.asarray(person.get("translation_m") or [0, 0, 0], dtype=float)[:3]
            keys = np.asarray(person["keypoints_3d_m"], dtype=float)[:, :3] + t
            pick = {"l_shoulder": [5], "r_shoulder": [6], "l_elbow": [7], "r_elbow": [8], "l_wrist": [62], "r_wrist": [41], "l_hip": [9], "r_hip": [10],
                    "l_knee": [11], "r_knee": [12], "l_ankle": [13], "r_ankle": [14], "neck": [69], "hips": [9, 10]}
            points = {joint: [round(float(v), 4) for v in keys[index].mean(axis=0)] for joint, index in pick.items()}
            with Image.open(self.store.resolve(scene_id, kept)) as opened:
                size = list(opened.size)
                rgb = np.asarray(opened.convert("RGB"))
            box = [int(v) for v in (person.get("bbox_xyxy") or [0, 0, size[0], size[1]])[:4]]
            middle = rgb[box[1] + (box[3] - box[1]) // 3: box[1] + 2 * (box[3] - box[1]) // 3, box[0] + (box[2] - box[0]) // 3: box[0] + 2 * (box[2] - box[0]) // 3]
            fill = "#%02x%02x%02x" % tuple(int(v) for v in (np.median(middle.reshape(-1, 3), axis=0) if middle.size else (107, 101, 96)))
            behind = ""
            if back:
                job.update(text="Drawing the same person from behind, for the back (Qwen Image 2.1)", progress=0.45)
                model = self.config().get("edit_model") or "qwen_image_21_turbo_7B"
                settings = {"model_type": model, "image_mode": 1, "video_prompt_type": "KI", "image_refs": [str(rgb_copy(self.store.resolve(scene_id, kept)))],
                            "resolution": f"{size[0] // 16 * 16}x{size[1] // 16 * 16}" if size[0] * size[1] <= 2_400_000 else "768x1344",
                            "prompt": "The same person seen from directly behind: the back of the same head, hair, clothes and shoes, in the same pose, "
                                      "the same size and place in the picture, on the same background."}
                if "turbo" in model:
                    settings.update({"num_inference_steps": 8, "guidance_scale": 1.0, "sample_solver": "qwen21_turbo"})
                try:
                    made = next((path for path in self._generate(job, settings, 0.45, 0.95) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                    if made is not None:
                        with Image.open(made) as opened:
                            opened.convert("RGB").resize(tuple(size), Image.LANCZOS).save(made)
                        behind = self.store.keep_file(scene_id, made, "plates", f"{name}_back")
                except RuntimeError as error:
                    if job.cancelled:
                        raise
                    print(f"[Previs 3D] The person could not be drawn from behind; the back gets a plain colour: {error}")
            skin = {"photo": kept, "back": behind, "points": points, "focal": float(data.get("focal_length_px") or max(size)), "size": size,
                    "pose": pose["joints"], "fill": fill}
            height = pose["height"] if 1.0 <= pose["height"] <= 2.1 else figure.get("height") or 1.75
            change = {"id": object_id, "human": True, "plain": False, "skin": skin, "pose": "stand", "joints": pose["joints"], "height": round(height, 2),
                      "outfit": {}}
            if keep_pose:  # v254: a figure Deepy laid out keeps its pose (sitting, walking...): the paint follows the body into it
                for key in ("pose", "joints"):
                    change.pop(key)
            if not figure.get("photo"):
                change["photo"] = kept
            self.store.patch_objects(scene_id, [change], author="models")
            return {"object": object_id}
        return self._start("pose", scene_id, f"Painted from a photo: {figure.get('name') or object_id}", work)

    def cast_photos(self, scene_id: str, people: list[tuple[Path, str, str]], paint: bool = True) -> dict[str, Any]:
        """v254 (the user: «when Deepy describes a scene, put the photos of the characters, as in Showrunner's cast, and have them applied
        to the 3D figures»): each person given with a photo, a name and a body goes to the figure Deepy named so (or, failing that, the
        next figure with no photo of that body): the photo becomes the figure's real photo (the realistic picture draws her from it), and
        with paint the figure's realistic body is painted from it (SAM 3D Body), in the pose Deepy gave it."""
        scene = self.store.get(scene_id)
        figures = [item for item in scene["objects"] if item.get("type") == "figure"]
        fold = lambda text: re.sub(r"\s+", " ", str(text or "")).strip().casefold()  # noqa: E731
        taken: set[str] = set()
        matched, jobs, missing = [], [], []
        for path, name, body in people:
            named = (next((item for item in figures if item["id"] not in taken and fold(item.get("name")) == fold(name)), None)
                     or next((item for item in figures if item["id"] not in taken and fold(name) and (fold(item.get("name")).startswith(fold(name))
                                                                                                  or fold(name) in fold(item.get("name")).split())), None))
            figure = named or next((item for item in figures if item["id"] not in taken and not item.get("photo") and (not body or item.get("body") == body)), None)
            if figure is None:
                missing.append(name)
                continue
            taken.add(figure["id"])
            kept = self.store.keep_file(scene_id, path, "plates", f"cast_{name or figure['id']}")
            change = {"id": figure["id"], "photo": kept}
            if name and named is None:  # a figure Deepy did not name so takes the person's name
                change["name"] = name[:80]
            if body in ("man", "woman", "child"):
                change["body"] = body
            self.store.patch_objects(scene_id, [change], author="cast")
            matched.append({"figure": figure["id"], "name": name})
            if paint:
                try:
                    jobs.append(self.paint_from_photo(scene_id, figure["id"], self.store.resolve(scene_id, kept), True, keep_pose=True))
                except ValueError as error:
                    print(f"[Previs 3D] {name}: not painted from the photo ({error})")
        return {"matched": matched, "missing": missing, "jobs": jobs}

    def character_pose(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """v237: for a 3D character made before: read the pose of its photo and tie it again."""
        scene = self.store.get(scene_id)
        figure = next((item for item in scene["objects"] if item["id"] == object_id), None)
        if figure is None or not figure.get("model"):
            raise ValueError("This figure has no 3D character.")
        photo = figure.get("model_photo") or figure.get("photo")
        if not photo or not self.store.resolve(scene_id, photo).is_file():
            raise ValueError("The photo this character was made from is not kept: make the character again.")

        def work(job: Job):
            change = self._character_bind_pose(job, scene_id, photo)
            if not change:
                raise RuntimeError("SAM 3D Body could not read the pose (it needs WanGP 24).")
            self._character_photo_pose(job, scene_id, change, figure.get("photo"), photo)  # v246: the figure in its own photo's pose
            self.store.patch_objects(scene_id, [{"id": object_id, **change}], author="models")
            return {"object": object_id}
        return self._start("pose", scene_id, f"Character's pose: {figure.get('name') or object_id}", work)

    def pose_from_photo(self, scene_id: str, object_id: str, photo: Path, person: int = 0) -> dict[str, Any]:
        """A figure takes the pose of a person in a photo: every joint, the hands' and the head's too. It keeps where it stands and the way
        it faces; its body stays the same."""
        scene = self.store.get(scene_id)
        figure = next((item for item in scene["objects"] if item["id"] == object_id), None)
        if figure is None or figure.get("type") != "figure":
            raise ValueError("Choose a figure first.")
        kept = self.store.keep_file(scene_id, photo, "plates", f"pose_{object_id}")

        def work(job: Job):
            job.update(text=f"Reading the pose in the photo (SAM 3D Body) for {figure.get('name') or 'the figure'}", progress=0.05)
            data = self._body_poses(job, self.store.resolve(scene_id, kept), int(person), 0.05, 0.95)
            people = bodypose.people_from_pose(data)
            if not people:
                raise RuntimeError("No one was found in the photo.")
            found = people[0]
            self.store.patch_objects(scene_id, [{"id": object_id, "pose": "stand", "joints": found["joints"], "pose_photo": kept}], author="models")
            return {"object": object_id, "people": len(people)}
        return self._start("pose", scene_id, f"Pose from a photo: {figure.get('name') or object_id}", work)

    def people_from_photo(self, scene_id: str, photo: Path, at: list[float] | None = None, level: int = 0, facing: float = 0.0) -> dict[str, Any]:
        """Everyone in a photo becomes a figure in the set, each with its pose, its place among the others and the way it faces, as the
        camera of the photo saw them: they stand round `at` (x, z), the camera of the photo looking the way `facing` says (degrees about
        the vertical; 0: towards -Z, as a set's camera unturned)."""
        kept = self.store.keep_file(scene_id, photo, "plates", "people_photo")
        centre = [float(value) for value in (at or [0.0, 0.0])[:2]]

        def work(job: Job):
            job.update(text="Finding the people in the photo and their poses (SAM 3D Body)", progress=0.05)
            data = self._body_poses(job, self.store.resolve(scene_id, kept), -1, 0.05, 0.95)
            people = bodypose.people_from_pose(data)
            if not people:
                raise RuntimeError("No one was found in the photo.")
            mx = sum(item["x"] for item in people) / len(people)
            mz = sum(item["z"] for item in people) / len(people)
            turn = math.radians(facing)
            changes = []
            for number, item in enumerate(people, start=1):
                dx, dz = item["x"] - mx, item["z"] - mz
                x = centre[0] + dx * math.cos(turn) + dz * math.sin(turn)
                z = centre[1] - dx * math.sin(turn) + dz * math.cos(turn)
                height = item["height"] if 1.3 <= item["height"] <= 2.05 else 1.72
                body = "child" if item["height"] < 1.35 else ("woman" if height < 1.69 else "man")
                changes.append({"id": f"photo_person_{uuid.uuid4().hex[:6]}", "type": "figure", "name": f"Persona {number}", "level": int(level),
                                "position": [round(x, 3), 0.0, round(z, 3)], "rotation": [0, round(item["yaw"] + facing, 1), 0],
                                "body": body, "height": round(height, 2), "pose": "stand", "joints": item["joints"], "pose_photo": kept,
                                "human": body != "child", "outfit": {"top": "tshirt", "bottom": "trousers", "shoes": True,
                                                                     "hair": "long" if body == "woman" else "short"}})
            self.store.patch_objects(scene_id, changes, author="models")
            return {"objects": [change["id"] for change in changes]}
        return self._start("people", scene_id, "People from a photo", work)

    # v227: a figure's motion from a video (ActionMesh V2, WanGP 24) ------------------------------------------------------------------------

    def motion_from_video(self, scene_id: str, object_id: str, video: Path, frames: int = 46, step: int = 1, use_character: bool = False) -> dict[str, Any]:
        """The figure becomes the subject of a video, moving as it moves: ActionMesh V2 makes its mesh from the first frame (painted by the
        Texturer chosen in «Models», SUPRA-Tex if none) or takes the figure's own 3D character, and gives it the video's motion. The figure
        shows one moment of it, chosen with a slider."""
        scene = self.store.get(scene_id)
        figure = next((item for item in scene["objects"] if item["id"] == object_id), None)
        if figure is None or figure.get("type") != "figure":
            raise ValueError("Choose a figure first.")
        folder = self.store.folder(scene_id)
        kept = self.store.keep_file(scene_id, video, "uploads", f"motion_{object_id}")
        character = folder / figure["model"] if use_character and figure.get("model") and (folder / figure["model"]).is_file() else None
        frames = int(max(16, min(301, frames)))
        frames = 16 + (frames - 16) // 15 * 15  # 16, 31, 46...: every pass used fully
        name = re.sub(r"[^A-Za-z0-9]+", "_", str(figure.get("name") or "figure")).strip("_")[:40] or "figure"

        def work(job: Job):
            job.update(text=f"Giving {figure.get('name') or 'the figure'} the motion of the video (ActionMesh V2)", progress=0.03)
            texturer = str(self.config().get("shape_texture") or "none")
            texturer = texturer if texturer in TEXTURERS else "supratex"
            settings = {"model_type": "actionmesh_v2", "prompt": f"{name} motion", "image_mode": 1, "video_prompt_type": "V",
                        "video_guide": str(folder / kept), "num_inference_steps": 15, "guidance_scale": 1.4,
                        "custom_settings": {"max_frames": frames, "frame_step": int(max(1, min(10, step))), "smoothing": 0.5, "max_faces": 100000},
                        "custom_guide": str(character) if character else None}
            if character is None:  # made from the first frame: painted from it too
                settings.update({"temporal_upsampling": texturer, "temporal_postprocessing_parameters": dict(TEXTURERS[texturer])})
            try:
                files = self._generate(job, settings, 0.03, 1.0)
            except RuntimeError as error:
                if "actionmesh" in str(error).lower() and "model" in str(error).lower():
                    raise RuntimeError("This needs ActionMesh V2: update WanGP (version 24 or later).") from error
                raise
            meshes = [path for path in files if path.suffix.lower() == ".glb"]
            moving = [path for path in meshes if sceneobjects.animation_length(path) > 0]
            chosen = (moving or meshes or [None])[-1]
            if chosen is None:
                raise RuntimeError("ActionMesh V2 made no animated mesh.")
            src = self.store.keep_file(scene_id, chosen, "assets", f"{name}_motion")
            length = sceneobjects.animation_length(folder / src)
            self.store.patch_objects(scene_id, [{"id": object_id, "animation": src, "animation_length": length, "moment": 0.0}], author="models")
            return {"object": object_id, "animation": src, "length": length}
        return self._start("motion", scene_id, f"Motion from a video: {figure.get('name') or object_id}", work)

    # v225: a room's furniture from one photo, piece by piece (Magic Mask finds them, SAM 3D Objects makes and places them) --------------------

    def furniture_from_photo(self, scene_id: str, photo: Path, at: list[float] | None = None, level: int = 0, facing: float = 0.0,
                             words: str = "", camera: bool = True) -> dict[str, Any]:
        """Every piece of furniture in one photo becomes an object of the set with its own mesh and colours, where it stands and turned as
        it is in the photo, in metres. They gather round `at` (x, z), the photo's camera looking the way `facing` says; that camera is
        added too (the photo over its view), to check them against it."""
        from PIL import Image, ImageOps
        with Image.open(photo) as opened:
            picture = ImageOps.exif_transpose(opened).convert("RGB")
        if max(picture.size) > 2048:  # SAM 3D Objects works on far less; a smaller photo is quicker to mask
            picture.thumbnail((2048, 2048))
        folder = self.store.folder(scene_id)
        kept = f"plates/furniture_{uuid.uuid4().hex[:6]}.png"
        (folder / "plates").mkdir(parents=True, exist_ok=True)
        picture.save(folder / kept)
        written = words
        centre = [float(value) for value in (at or [0.0, 0.0])[:2]]

        def work(job: Job):
            extra = self._sam_words(job, written)  # v283: in English for SAM 3
            rgb = np.asarray(picture)
            job.update(text="Finding each piece of furniture in the photo (Magic Mask: the first time it downloads it)", progress=0.03)
            try:
                from shared import magic_mask
                from shared.utils.download import process_files_def_if_needed
            except ImportError as error:
                raise RuntimeError("This needs WanGP's Magic Mask and SAM 3D Objects: update WanGP (version 24 or later).") from error
            palette = [(number, 0, 0) for number in range(1, 101)]
            with self._gpu:
                process_files_def_if_needed(magic_mask.query_download_def())

                def segment(word: str) -> np.ndarray:
                    if job.cancelled:
                        raise RuntimeError("Cancelled.")
                    return magic_mask.generate_keyword_masks(rgb[None], [word], colorize_objects=True, color_palette=palette)[0, :, :, 0]

                labels, pieces = sceneobjects.label_masks(rgb, segment, extra,
                                                          lambda word, share: job.update(text=f"Looking for: {word}", progress=0.03 + 0.17 * share))
            if not pieces:
                raise RuntimeError("No furniture was found in the photo. Add what to look for (in English), for example: sofa, chair.")
            mask_path = folder / kept.replace(".png", "_mask.png")
            Image.fromarray(labels).save(mask_path)
            job.update(text=f"Making {len(pieces)} pieces where they stand (SAM 3D Objects)", progress=0.2)
            settings = {"model_type": "sam_3d_objects", "prompt": "Previs room", "image_guide": str(folder / kept), "image_mask": str(mask_path),
                        "video_prompt_type": "VA", "model_mode": "objects", "custom_settings": {"reconstruction": "detailed", "person_masks": 0}}
            files = self._generate(job, settings, 0.2, 0.92)
            meshes = [path for path in files if path.suffix.lower() == ".glb"]
            if not meshes:
                raise RuntimeError("SAM 3D Objects made no mesh. Update WanGP to version 24 or later.")
            data = {}
            for name, content in (getattr(job, "side_files", None) or {}).items():
                if name.endswith("_scene.json"):
                    data = json.loads(content.decode("utf-8"))
            companion = meshes[-1].with_name(meshes[-1].stem + "_scene.json")
            if not data and companion.is_file():
                data = json.loads(companion.read_text(encoding="utf-8"))
            parts = sceneobjects.read_parts(meshes[-1])
            by_colour = {tuple(piece["color"]): piece for piece in pieces}
            nodes = data.get("nodes") or []
            matched = []
            for index, part in enumerate(parts):
                node = nodes[index] if index < len(nodes) else {}
                colour = tuple(node.get("source_mask_color") or node.get("mask_color") or ())
                matched.append(by_colour.get(colour) or (pieces[index] if index < len(pieces) else {"name": part["name"]}))
            job.update(text="Standing the pieces on the floor, in metres", progress=0.94)
            made = sceneobjects.to_set(parts, matched)
            # the group round `at`, turned by `facing` (the photo's camera looks along -Z before it)
            middle = np.mean([item["position"] for item in made["objects"]], axis=0)
            turn = math.radians(facing)
            cos, sin = math.cos(turn), math.sin(turn)
            place = lambda x, z: (centre[0] + (x - middle[0]) * cos + (z - middle[2]) * sin,  # noqa: E731
                                  centre[1] - (x - middle[0]) * sin + (z - middle[2]) * cos)
            counts: dict[str, int] = {}
            changes = []
            for item in made["objects"]:
                counts[item["name"]] = counts.get(item["name"], 0) + 1
                total = sum(1 for other in made["objects"] if other["name"] == item["name"])
                name = item["name"] if total == 1 else f"{item['name']} {counts[item['name']]}"
                key = f"photo_{re.sub(r'[^a-z0-9]+', '_', item['keyword'].lower()).strip('_') or 'piece'}_{uuid.uuid4().hex[:5]}"
                target = folder / "assets" / f"{key}.glb"
                target.parent.mkdir(parents=True, exist_ok=True)
                sceneobjects.write_glb(target, item["local"], item["triangles"], item["colors"], item["normals"])
                x, z = place(item["position"][0], item["position"][2])
                bottom = item["position"][1] if item["position"][1] > 0.05 else 0.0
                w, h, d = item["size"]
                changes.append({"id": key, "type": "asset", "name": name, "level": int(level), "src": f"assets/{key}.glb", "image": kept,
                                "prompt": f"{name} (from the photo)", "position": [round(x, 3), round(bottom, 3), round(z, 3)],
                                "rotation": [0, round(item["yaw"] + facing, 1), 0], "size": {"w": round(w, 3), "h": round(h, 3), "d": round(d, 3)}})
            self.store.patch_objects(scene_id, changes, author="models")
            camera_id = ""
            if camera:
                eye = made["camera"]["position"]
                ahead = made["camera"]["forward"]
                ex, ez = place(eye[0], eye[2])
                tx, tz = place(eye[0] + ahead[0] * 3, eye[2] + ahead[2] * 3)
                lens = float(data.get("focal_length_px") or 0) / max(picture.size[0], 1) * 36 if data.get("focal_length_px") else 28.0
                scene = self.store.get(scene_id)
                camera_id = f"cam_photo_{uuid.uuid4().hex[:5]}"
                scene["cameras"].append({"id": camera_id, "name": "Càmera de la foto", "position": [round(ex, 3), round(eye[1], 3), round(ez, 3)],
                                         "target": [round(tx, 3), round(eye[1] + ahead[1] * 3, 3), round(tz, 3)], "lens": round(min(max(lens, 12.0), 200.0), 1),
                                         "plate": kept, "plate_opacity": 0.5, "notes": "Where the photo of the furniture was taken (SAM 3D Objects)"})
                self.store.save(scene_id, scene, author="models")
            return {"objects": [change["id"] for change in changes], "camera": camera_id, "level": made["level"], "scale": round(made["scale"], 4)}
        return self._start("furniture_photo", scene_id, "Furniture from a photo", work)

    # Clay from the photo: one piece of furniture of a room from photos, shaped like the real one ---------------------------------------------

    def _as_block(self, scene_id: str, item: dict[str, Any]) -> dict[str, Any]:
        """v162: a round thing as a block that holds all of it: a tree's crown with its trunk below (the trunk is taken away), from the
        ground to the top of the crown; a shrub or a ball as the box round it."""
        scene = self.store.get(scene_id)
        x, y, z = (float(value) for value in item["position"][:3])
        size = item.get("size") or {}
        w, h, d = float(size.get("w") or 1), float(size.get("h") or 1), float(size.get("d") or 1)
        bottom, remove = y, []
        if item["type"] == "sphere":
            trunk = next((entry for entry in scene["objects"] if entry.get("type") == "cylinder" and entry["id"] != item["id"]
                          and (entry.get("level") or 0) == (item.get("level") or 0) and entry.get("position")
                          and math.hypot(float(entry["position"][0]) - x, float(entry["position"][2]) - z) < 0.3
                          and float(entry["position"][1]) <= y + 0.05), None)
            if trunk is not None:
                bottom = min(bottom, float(trunk["position"][1]))
                remove.append(trunk["id"])
        elif item["type"] == "cylinder":
            crown = next((entry for entry in scene["objects"] if entry.get("type") == "sphere" and (entry.get("level") or 0) == (item.get("level") or 0)
                          and entry.get("position") and math.hypot(float(entry["position"][0]) - x, float(entry["position"][2]) - z) < 0.3
                          and float(entry["position"][1]) >= y - 0.05), None)
            if crown is not None:  # the trunk was chosen: the tree is its crown and its trunk
                return self._as_block(scene_id, crown)
        top = y + h
        name = str(item.get("name") or "").replace(" (tronc)", "") or "tree"
        change = {"id": item["id"], "type": "box", "shape": "box", "name": name, "position": [round(x, 3), round(bottom, 3), round(z, 3)],
                  "size": {"w": round(w, 3), "h": round(top - bottom, 3), "d": round(d, 3)}, "color": ""}
        self.store.patch_objects(scene_id, [change], remove=remove, author="models")
        return next(entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == item["id"])

    BUILDING_WORDS = re.compile(r"edifici|building|casa\b|house|bloc|torre|tower|església|church|iglesia|edificio|nau|warehouse|castell|castle|pis|apartment|barn|garage|garatge|cabin|cabanya", re.I)

    def _as_place(self, item: dict[str, Any]) -> bool:
        """v250 (the user: «a building marked in a photo came out badly; Scan a place made it quite well»): a building, or anything as
        big as one, is shaped like a scanned place (Grog3D, from the piece of the photo marked) and not like an object: the object
        models are made for things on a table and Qwen redraws it alone first, both of which lose a building's own shape."""
        size = item.get("size") or {}
        big = max(float(size.get("w") or 0), float(size.get("h") or 0), float(size.get("d") or 0)) >= 6.0
        return big or bool(self.BUILDING_WORDS.search(f"{item.get('name') or ''} {item.get('prompt') or ''}"))

    def _grog_generate(self, job: Job, settings: dict[str, Any], low: float, high: float) -> list[Path]:
        """v282: Grog3D, tried again when it «found no surface in this scene» (its first flow saw nothing solid in the scene cube: the
        outdoor filters can leave a cut-out piece of a photo too few points, and the seed counts too): once keeping every point (indoor),
        then once more with another seed."""
        tries = [dict(settings)]
        custom = dict(settings.get("custom_settings") or {})
        if custom.get("scene") == "outdoor":
            tries.append({**settings, "custom_settings": {**custom, "scene": "indoor"}})
        tries.append({**tries[-1], "seed": random.randint(0, 999_999_999)})
        for number, attempt in enumerate(tries):
            try:
                return self._generate(job, attempt, low, high)
            except RuntimeError as error:
                if "found no surface" not in str(error):
                    raise
                if number == len(tries) - 1:
                    raise RuntimeError("Grog3D saw nothing solid in this picture, even after trying again: mark a larger piece of the photo "
                                       "around it, with some of the ground it stands on, or try another photo.") from error
                print(f"[Previs 3D] Grog3D found no surface; trying again ({'keeping every point' if number == 0 and len(tries) == 3 else 'another seed'})")
                job.update(text="Grog3D saw nothing solid: trying again", progress=low)
        return []

    def _shape_as_place(self, job: Job, scene_id: str, item: dict[str, Any], crop: Path, low: float, high: float) -> str:
        """The marked piece of the photo as a scanned place (Grog3D, one view, outdoors), stood on the ground and turned so that the photo
        looks at its front (+Z), as the object models give it. The ground and the crumbs around it are trimmed when it is shown."""
        from .align import align_scan, bake_glb, glb_points, write_ply_points
        name = re.sub(r"[^A-Za-z0-9]+", "_", str(item.get("name") or "place")).strip("_")[:40] or "place"
        settings = {"model_type": "grog3d", "prompt": name, "image_refs": [str(crop)], "video_prompt_type": "I", "model_mode": "textured",
                    "num_inference_steps": 12, "guidance_scale": 7.5,
                    "custom_settings": {"max_frames": 8, "scene": "outdoor", "gravity": 1, "texture_size": 4096}}
        job.update(text=f"Shaping {item['name']} like a scanned place (Grog3D)", progress=low)
        files = self._grog_generate(job, settings, low, high - 0.05)
        glb = next((path for path in files if path.suffix.lower() == ".glb"), None)
        if glb is None:
            raise RuntimeError(f"Grog3D gave no mesh (files: {', '.join(path.name for path in files) or 'none'}).")
        cameras = next(iter(sorted(glb.parent.glob(f"{glb.stem}*cameras*.json"))), None)
        glb = self._photos_on_mesh(job, glb, cameras, [crop], None)  # v278: the photo's own pixels where it sees the mesh
        cameras = normalized_cameras(cameras) if cameras else None
        points = write_ply_points(glb_points(glb), glb.with_name(f"{glb.stem}_vertices.ply"))
        try:
            placement = align_scan(points, cameras, False)
        except Exception:  # noqa: BLE001 - as Grog3D gave it
            traceback.print_exc()
            placement = {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]}
        baked = glb.with_name(f"{glb.stem}_placed.glb")
        bake_glb(glb, baked, placement)
        return self.store.keep_file(scene_id, baked, "assets", f"{name}_place")

    def style_from_photo(self, scene_id: str, source_id: str, object_ids: list[str], shapes: bool = False) -> dict[str, Any]:
        """v253 (the user: «the supermarket took the photo's shape, but its porch, its column... did not: select several objects and
        give them the style of the real photo, not necessarily in the same place»): the pieces around a thing marked in a photo take
        their look from that photo too. Deepy finds, for each piece (by what it is, its size and where it stands from the marked
        thing), the part of the photo that is it or most like it: that part becomes its material (and its colour), and its mark in the
        photo, for its 3D shape from there if asked (one job each, after this one)."""
        scene = self.store.get(scene_id)
        by_id = {item["id"]: item for item in scene["objects"]}
        source = by_id.get(source_id)
        if source is None:
            raise KeyError(f"No object {source_id!r}.")
        spot = self._look_of(scene_id, source)
        if not spot or not spot.get("picture"):
            raise ValueError("Mark this object in a photo first: the others take their style from that photo.")
        folder = self.store.folder(scene_id)
        picture = folder / spot["picture"]
        pieces = [by_id[key] for key in dict.fromkeys(object_ids) if key in by_id and key != source_id
                  and by_id[key].get("type") in ("box", "asset", "cylinder", "sphere", "wall", "plane", "stairs")]
        if not pieces:
            raise ValueError("Choose the pieces that take the photo's style.")
        sx, sy, sz = (float(value) for value in source["position"])
        size = source.get("size") or {}

        def where(item: dict[str, Any]) -> str:
            x, y, z = (float(value) for value in item["position"])
            dx, dz = x - sx, z - sz
            angle = math.radians(float((source.get("rotation") or [0, 0, 0])[1]))
            # seen from in front of it (as in a photo of it): its own +X is on the left of the picture
            right, front = -(dx * math.cos(angle) - dz * math.sin(angle)), dx * math.sin(angle) + dz * math.cos(angle)
            sides = []
            if abs(right) > 0.5:
                sides.append(f"{abs(right):.1f} m to the {'right' if right > 0 else 'left'} as seen from its front")
            if abs(front) > 0.5:
                sides.append(f"{abs(front):.1f} m {'in front of' if front > 0 else 'behind'} its front")
            return ", ".join(sides) or "at its middle"

        lines = []
        for item in pieces:
            item_size = item.get("size") or {}
            lines.append(f'- id "{item["id"]}": {item.get("name") or item.get("shape") or item["type"]}'
                         f' ({item.get("shape") or item["type"]}, {float(item_size.get("w") or 0):.2f} m wide, {float(item_size.get("h") or 0):.2f} m high,'
                         f' {float(item_size.get("d") or 0):.2f} m deep, its bottom {float(item["position"][1]) - sy:.1f} m above the ground; {where(item)})')
        request = (f"This is a photo of {source.get('name') or 'a building'} (about {float(size.get('w') or 0):.0f} m wide, {float(size.get('h') or 0):.0f} m "
                   "high). In a 3D set it is surrounded by these simple pieces, which belong to it or stand by it (a porch, a canopy, a column, "
                   "a sign, a wall...):\n" + "\n".join(lines) + "\n\nFor each piece, find in the photo the part that is that piece, or, if it is "
                   "not there, the part most like what it should be (the same kind of thing, the same material): it does not need to be in the "
                   "same place. Answer with one JSON object and nothing else: {\"pieces\": [{\"id\": the piece's id, \"box\": [left, top, right, "
                   "bottom] around that part, each from 0 to 1000 of the photo's width or height, or null if nothing in the photo fits, "
                   "\"color\": its main colour as \"#rrggbb\", \"material\": one or two words}]}.")

        def work(job: Job):
            from PIL import Image
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            job.update(text=f"Deepy looks for {len(pieces)} pieces in the photo of {source.get('name')}", progress=0.05)
            with deepy_ask(client, request, media=[str(picture)], workspace="temporary", title=unique_title("Previs 3D - style from the photo"),
                            instructions=LOOK_ONCE + " Answer with the JSON object alone.") as deepy_job:
                job.handle = deepy_job
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return None
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            found = (any_json(str(result.reply or result.text or "")) or {}).get("pieces") or []
            with Image.open(picture) as opened:
                photo = opened.convert("RGB")
            width, height = photo.size
            styled, coloured, marked = [], [], []
            known = {item["id"] for item in pieces}
            for answer in found if isinstance(found, list) else []:
                if not isinstance(answer, dict) or answer.get("id") not in known:
                    continue
                object_id = answer["id"]
                colour = str(answer.get("color") or "").strip().lower()
                box = answer.get("box")
                try:
                    left, top, right, bottom = (float(value) for value in box)
                except (TypeError, ValueError):
                    box = None
                if box is not None:
                    if max(left, top, right, bottom) <= 1.0:
                        left, top, right, bottom = (value * 1000 for value in (left, top, right, bottom))
                    left, right = sorted((max(0, left), min(1000, right)))
                    top, bottom = sorted((max(0, top), min(1000, bottom)))
                    if right - left < 8 or bottom - top < 8:
                        box = None
                if box is not None:
                    # its material: the middle of its part (the edges are often the next thing), as its texture all over it
                    mx, my = (right - left) * 0.15, (bottom - top) * 0.15
                    crop = photo.crop((int((left + mx) * width / 1000), int((top + my) * height / 1000),
                                       int((right - mx) * width / 1000), int((bottom - my) * height / 1000)))
                    if crop.width >= 8 and crop.height >= 8:
                        made = folder / "looks" / f"style_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
                        made.parent.mkdir(parents=True, exist_ok=True)
                        crop.save(made)
                        self.set_texture(scene_id, object_id, made)
                        made.unlink(missing_ok=True)
                        styled.append(object_id)
                    try:  # its place in the photo, for its 3D shape from there
                        self.set_look(scene_id, object_id, spot["picture"], [round(left), round(top), round(right), round(bottom)])
                        marked.append(object_id)
                    except (ValueError, KeyError) as error:
                        print(f"[Previs 3D] {object_id} not marked in the photo: {error}")
                elif re.fullmatch(r"#[0-9a-f]{6}", colour):
                    self.store.patch_objects(scene_id, [{"id": object_id, "color": colour}], author="review")
                    coloured.append(object_id)
            print(f"[Previs 3D] Style from the photo of {source.get('name')}: textured {styled}, coloured {coloured}, marked {marked}")
            shaped = []
            if shapes:
                for object_id in marked:
                    item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
                    if item is None or item.get("type") not in ("box", "asset") or house_part(item):
                        continue
                    try:
                        shaped.append(self.model_from_photo(scene_id, object_id, "object")["id"])
                    except (ValueError, KeyError) as error:
                        print(f"[Previs 3D] {object_id}: no shape from the photo ({error})")
            return {"textured": styled, "coloured": coloured, "marked": marked, "shape_jobs": shaped}

        return self._start("style", scene_id, f"Style from the photo: {source.get('name')}", work)

    def model_from_photo(self, scene_id: str, object_id: str, how: str = "auto") -> dict[str, Any]:
        """Deepy finds the object in the room's photos; that part of the photo is cut out, Qwen Image draws the object alone and whole (the
        parts hidden behind other things completed) on a plain background, and the shape model makes its mesh. The mesh then fills the
        object's box exactly, turned like its clay shape: the layout stays as measured, only the silhouette changes."""
        scene = self.store.get(scene_id)
        item = next((entry for entry in scene["objects"] if entry["id"] == object_id), None)
        if item is not None and item["type"] in ("sphere", "cylinder") and not house_part(item):
            # v162: a tree (its trunk and its crown), a shrub, any round thing: one block from the ground to its top, then shaped from the
            # photo like a piece of furniture (the user: «I should be able to give a shape to anything seen in the picture»)
            item = self._as_block(scene_id, item)
        if item is None or item["type"] not in ("box", "asset") or house_part(item):
            raise KeyError("Only a thing in the room (a piece of furniture, a tree, a plant...) can be shaped from a photo, not a wall or a floor.")
        if item.get("shape") in ("picture", "tv", "rug", "window", "door"):
            # A painting, a mirror, a screen, a rug are flat: a mesh of them comes out as a torn relief. Restore the capture paints them
            # from the photos, flat, where the clay has them.
            raise ValueError("A painting, mirror, TV, rug, door or window is flat: it has no 3D model. Put its picture on it with Canvas picture (Crop a photo, four corners with Lines), or give it Colour or Texture.")
        folder = self.store.folder(scene_id)
        photos = [path for path in item.get("photos") or [] if (folder / path).is_file()]
        if not photos:  # an object laid out by hand: the pictures traced over the set's cameras
            photos = [camera["plate"] for camera in scene["cameras"] if camera.get("plate") and (folder / camera["plate"]).is_file()]
            photos = [path for index, path in enumerate(photos) if path not in photos[:index]][:4]
        if not photos and self._alone_of(scene_id, item["id"]) is None and not self._look_of(scene_id, item):
            raise ValueError("This object has no photo to look at: make the room from photos, or set a picture to trace on a camera.")
        name = item.get("prompt") if item["type"] == "asset" and item.get("prompt") else item["name"]
        size = item["size"]

        # v49: what the review already knows comes first. The picture of it alone (drawn, uploaded, or from an earlier mesh) goes
        # straight to the mesh; else its place in the photos (marked by hand, or from the room's review) is cut out and drawn alone.
        # Deepy is asked only when neither exists: it can point at the wrong thing (the bed's box was a bedside table).
        # v250: a building (or anything as big) marked in a photo: shaped like a scanned place, from the piece of the photo itself
        place = how == "place" or (how == "auto" and self._as_place(item))
        if place and self._has_model("grog3d") is not False:
            spot = self._look_of(scene_id, item)
            # the piece as it is in the photo, with what is round it (a grey cut-out would be scanned as a grey wall)
            spot = {key: value for key, value in spot.items() if key != "mask"} if isinstance(spot, dict) else spot
            crop = look_crop(folder, spot, folder / "looks" / f"place_{object_key(item['id'])}_{uuid.uuid4().hex[:6]}.jpg") if spot else None
            if crop is not None:
                def place_work(job: Job):
                    src = self._shape_as_place(job, scene_id, item, crop, 0.02, 1.0)
                    self.store.patch_objects(scene_id, [{"id": item["id"], "type": "asset", "src": src, "image": "", "prompt": name,
                                                         "fit": "stretch"}], author="models")
                    return {"object": item["id"], "src": src}

                return self._start("model", scene_id, f"Clay from the photo, like a scanned place: {item['name']}", place_work)
            if how == "place":
                raise ValueError("Mark it in a photo first: its piece of the photo is what is scanned.")
        elif how == "place":
            raise ValueError("This WanGP has no Grog3D yet: update WanGP from Pinokio.")

        alone = self._alone_of(scene_id, item["id"])
        known = None if alone else look_crop(folder, self._look_of(scene_id, item), folder / "looks" / f"crop_{object_key(item['id'])}_{uuid.uuid4().hex[:6]}.jpg")
        if alone is not None or known is not None:
            def known_work(job: Job):
                picture = alone
                if picture is None:
                    config = self.config()
                    job.update(text=f"Drawing {item['name']} alone", progress=0.05)
                    picture = next(path for path in self._generate(job, edit_settings(config, config.get("photo_model") or "qwen_image_21_turbo_7B", "1:1",
                                                                                      self.ALONE_PROMPT.format(name=name, view=self.ALONE_MESH), [str(known)]), 0.05, 0.4)
                                   if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
                    self._set_alone(scene_id, item["id"], picture)
                src, image = self._shape_from_picture(job, scene_id, item, picture, 0.4 if alone is None else 0.05, 1.0)
                self.store.patch_objects(scene_id, [{"id": item["id"], "type": "asset", "src": src, "image": image, "prompt": name,
                                                     "fit": "stretch"}], author="models")
                return {"object": item["id"], "src": src}

            return self._start("model", scene_id, f"Clay from the photo: {item['name']}", known_work)

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            request = (f"Find the {name} (about {size['w']:.2f} m wide, {size['h']:.2f} m high, {size['d']:.2f} m deep) in these "
                       f"{len(photos)} photos of a room. Choose the photo where it is seen best: most whole, least hidden. Answer with one JSON "
                       "object and nothing else: {\"photo\": its number (1 for the first), \"box\": [left, top, right, bottom] around the whole "
                       "object in that photo, each from 0 to 1000 of the photo's width or height}. If it is in none of them: {\"photo\": 0}.")
            job.update(text=f"Deepy is looking for {item['name']}", progress=0.02)
            with deepy_ask(client, request, media=[str(folder / path) for path in photos], workspace="temporary",
                            title=unique_title("Previs 3D - clay from the photo"),
                            instructions=LOOK_ONCE + " Answer with the JSON object alone.") as deepy_job:
                job.handle = deepy_job
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return None
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            found = any_json(str(result.reply or result.text or "")) or {}
            try:
                index = int(found.get("photo") or 0)
                left, top, right, bottom = (float(value) for value in found.get("box"))
            except (TypeError, ValueError):
                index = 0
            if not 1 <= index <= len(photos):
                raise RuntimeError(f"Deepy did not find {item['name']} in the photos.")
            from PIL import Image
            with Image.open(folder / photos[index - 1]) as opened:
                photo = opened.convert("RGB")
            width, height = photo.size
            if max(left, top, right, bottom) <= 1.0:  # fractions instead of thousandths
                left, top, right, bottom = (value * 1000 for value in (left, top, right, bottom))
            left, right = sorted((left, right))
            top, bottom = sorted((top, bottom))
            margin_x, margin_y = (right - left) * 0.08, (bottom - top) * 0.08
            box = (max(0, int((left - margin_x) * width / 1000)), max(0, int((top - margin_y) * height / 1000)),
                   min(width, int((right + margin_x) * width / 1000)), min(height, int((bottom + margin_y) * height / 1000)))
            if box[2] - box[0] < 24 or box[3] - box[1] < 24:
                raise RuntimeError(f"Deepy marked too small a part of the photo for {item['name']}.")
            crop = folder / "assets" / f"crop_{uuid.uuid4().hex[:6]}.png"
            crop.parent.mkdir(parents=True, exist_ok=True)
            photo.crop(box).save(crop)
            config = self.config()
            job.update(text=f"Drawing {item['name']} alone", progress=0.1)
            prompt = self.ALONE_PROMPT.format(name=name, view=self.ALONE_MESH)
            picture = next(path for path in self._generate(job, edit_settings(config, config.get("photo_model") or "qwen_image_21_turbo_7B", "1:1",
                                                                               prompt, [str(crop)]), 0.1, 0.5)
                           if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            self._set_alone(scene_id, item["id"], picture)  # the review and the realistic pass show it as "this is how it looks"
            src, image = self._shape_from_picture(job, scene_id, item, picture, 0.5, 1.0)
            self.store.patch_objects(scene_id, [{"id": item["id"], "type": "asset", "src": src, "image": image, "prompt": name,
                                                 "fit": "stretch"}], author="models")
            return {"object": item["id"], "src": src}

        return self._start("model", scene_id, f"Clay from the photo: {item['name']}", work)

    # v251: a tour of the house (the user's Instagram video: «rebuild the house room by room, trace a camera route through it and a photo of
    # each room, then a video walking through it»): a camera in each room, entering it by the door from the room before, in the order a
    # visitor would walk; the frames, made realistic, are the start and end pictures of the walk's shots.

    # v252 (the user's Instagram video: «turn this into a clean, detailed plan with each room's measurements»): a hand sketch of a plan
    # redrawn clean by Qwen Image (Turbo first), to see and to read instead of the sketch
    CLEAN_SKETCH_PROMPT = ("Redraw this hand-drawn floor plan sketch as a clean, precise architectural floor plan seen from above. Keep exactly "
                           "the same layout: the same rooms in the same places, the same proportions, the same doors and windows, and every "
                           "measurement and room name exactly as written in the sketch. Straight black walls of even thickness, doors drawn as "
                           "quarter-circle arcs, windows as thin double lines in the walls, each room's name and size written inside it. Draw "
                           "only the furniture that the sketch shows. White background, black lines, no colour, no shading, no perspective.")

    def clean_sketch(self, scene_id: str, picture: Path, name: str = "") -> dict[str, Any]:
        kept = self.store.keep_file(scene_id, picture, "plans", name or picture.name)
        source = self.store.resolve(scene_id, kept)
        from PIL import Image
        with Image.open(source) as image:
            width, height = image.size
        ratio = width / max(1, height)
        aspect = min(QWEN_SIZES, key=lambda key: abs(math.log(ratio * int(QWEN_SIZES[key].split("x")[1]) / int(QWEN_SIZES[key].split("x")[0]))))

        def work(job: Job):
            config = self.config()
            model = config.get("photo_model") or "qwen_image_21_turbo_7B"
            job.update(text="Redrawing the sketch as a clean plan", progress=0.05)
            made = next(path for path in self._generate(job, edit_settings(config, model, aspect, self.CLEAN_SKETCH_PROMPT, [str(rgb_copy(source))]), 0.05, 0.98)
                        if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            clean = self.store.keep_file(scene_id, made, "plans", f"{Path(name or picture.name).stem}_clean{made.suffix}")
            return {"sketch": kept, "clean": clean}

        return self._start("sketch", scene_id, "A clean plan from the sketch", work)

    TOUR_START = re.compile(r"entrad|rebedor|recibidor|vest[íi]bul|hall|entrance|foyer|lobby|porxo|porch|passad[íi]s|pasillo|corridor", re.I)

    def house_tour(self, scene_id: str, level: int | None = None, lens: float = 18.0) -> dict[str, Any]:
        scene = self.store.get(scene_id)
        objects = scene["objects"]
        if level is None:
            levels = sorted({int(entry.get("level") or 0) for entry in objects if entry.get("room")})
            level = 0 if 0 in levels or not levels else levels[0]
        elevation = next((float(entry.get("elevation") or 0) for entry in scene.get("levels") or [] if int(entry.get("id") or 0) == level), 3.0 * level)

        def corners(item: dict[str, Any]) -> list[tuple[float, float]]:
            size, scale = item.get("size") or {}, item.get("scale") or [1, 1, 1]
            w, d = float(size.get("w") or 0) * float(scale[0]) / 2, float(size.get("d") or 0) * float(scale[2]) / 2
            angle = math.radians(float((item.get("rotation") or [0, 0, 0])[1]))
            x, z = float(item["position"][0]), float(item["position"][2])
            c, s_ = math.cos(angle), math.sin(angle)
            return [(x + dx * c + dz * s_, z - dx * s_ + dz * c) for dx, dz in ((-w, -d), (w, -d), (w, d), (-w, d))]

        rooms: dict[str, list[float]] = {}
        walls_of: dict[str, bool] = {}
        for item in objects:
            room = str(item.get("room") or "").strip()
            if not room or int(item.get("level") or 0) != level or item.get("type") in ("figure", "camera", "light", "scan"):
                continue
            is_wall = item.get("type") == "wall"
            if walls_of.get(room) and not is_wall:
                continue
            if is_wall and not walls_of.get(room):
                rooms.pop(room, None)
                walls_of[room] = True
            box = rooms.setdefault(room, [math.inf, math.inf, -math.inf, -math.inf])
            for x, z in corners(item):
                box[0], box[1], box[2], box[3] = min(box[0], x), min(box[1], z), max(box[2], x), max(box[3], z)
        rooms = {name: box for name, box in rooms.items() if box[2] - box[0] > 0.8 and box[3] - box[1] > 0.8}
        if not rooms:
            raise ValueError("There are no rooms on this storey: make the house first (A house from its plans).")
        centre = {name: ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2) for name, box in rooms.items()}
        inside = lambda box, x, z, reach: box[0] - reach <= x <= box[2] + reach and box[1] - reach <= z <= box[3] + reach  # noqa: E731
        doors = []
        for item in objects:
            if item.get("shape") != "door" or int(item.get("level") or 0) != level:
                continue
            x, z = float(item["position"][0]), float(item["position"][2])
            doors.append({"x": x, "z": z, "rooms": [name for name, box in rooms.items() if inside(box, x, z, 0.35)]})
        links: dict[str, list[tuple[str, dict[str, Any]]]] = {name: [] for name in rooms}
        for door in doors:
            for a in door["rooms"]:
                for b in door["rooms"]:
                    if a != b:
                        links[a].append((b, door))
        # where the visit starts: the hall (by its name), else the room with a door to the outside, else the largest
        area = lambda name: (rooms[name][2] - rooms[name][0]) * (rooms[name][3] - rooms[name][1])  # noqa: E731
        outside = {name for door in doors if len(door["rooms"]) == 1 for name in door["rooms"]}
        start = (next((name for name in rooms if self.TOUR_START.search(name)), None) or (max(outside, key=area) if outside else None)
                 or max(rooms, key=area))
        # the walk: each next room through a door of a room already seen (the nearest), else the nearest room not seen yet
        order, entered, seen = [start], {start: next((door for door in doors if start in door["rooms"] and len(door["rooms"]) == 1), None)}, {start}
        while len(order) < len(rooms):
            here = order[-1]
            choice = next(((room, door) for room, door in links[here] if room not in seen), None)
            if choice is None:
                for back in reversed(order):
                    choice = next(((room, door) for room, door in links[back] if room not in seen), None)
                    if choice:
                        break
            if choice is None:
                rest = [name for name in rooms if name not in seen]
                room = min(rest, key=lambda name: math.dist(centre[name], centre[here]))
                choice = (room, None)
            order.append(choice[0])
            entered[choice[0]] = choice[1]
            seen.add(choice[0])
        cameras = [entry for entry in scene["cameras"] if not str(entry.get("shot") or "").startswith("Tour")]
        tour = []
        for number, room in enumerate(order, 1):
            box, (cx, cz), door = rooms[room], centre[room], entered[room]
            if door is not None:  # in the doorway, a little inside, looking across the room
                dx, dz = cx - door["x"], cz - door["z"]
                length = math.hypot(dx, dz) or 1.0
                dx, dz = dx / length, dz / length
                ex, ez = door["x"] + dx * 0.45, door["z"] + dz * 0.45
            else:  # no door: from the corner farthest from the middle of what is in it, looking at the middle
                ex, ez = max(((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])), key=lambda corner: math.dist(corner, (cx, cz)))
                ex, ez = ex + (0.4 if ex < cx else -0.4), ez + (0.4 if ez < cz else -0.4)
                dx, dz = cx - ex, cz - ez
                length = math.hypot(dx, dz) or 1.0
                dx, dz = dx / length, dz / length
            ex = min(max(ex, box[0] + 0.25), box[2] - 0.25)
            ez = min(max(ez, box[1] + 0.25), box[3] - 0.25)
            reach = max(1.5, math.hypot(box[2] - box[0], box[3] - box[1]) * 0.6)
            tour.append({"name": f"Tour {number} - {room}"[:80], "shot": f"Tour {number}", "lens": lens, "roll": 0,
                         "position": [round(ex, 3), round(elevation + 1.55, 3), round(ez, 3)],
                         "target": [round(ex + dx * reach, 3), round(elevation + 1.2, 3), round(ez + dz * reach, 3)],
                         "notes": f"Room {number} of the tour: {room}" + (" (entered by its door)" if door else "")})
        saved = self.store.save(scene_id, {**scene, "cameras": cameras + tour,
                                           "active_camera": scene.get("active_camera")}, author="tour")
        made = [entry for entry in saved["cameras"] if str(entry.get("shot") or "").startswith("Tour")]
        return {"revision": saved["revision"], "cameras": [entry["id"] for entry in made], "rooms": order, "level": level}

    # Photos or a video of a real place become a point cloud ---------------------------------------------------------------------------------

    def _photos_on_mesh(self, job: Job, glb: Path, cameras_path: Path | None, pictures: list[Path], video: Path | None) -> Path:
        """v278: the photos' own pixels on Grog3D's mesh where they see it (photoproject.py), its texture kept where none does. Grog3D
        names its views "photo N" (the N-th photo given) and "frame N" (that frame of the video)."""
        from PIL import Image, ImageOps
        from .photoproject import project_photos
        if not cameras_path:
            return glb
        data = json.loads(Path(cameras_path).read_text(encoding="utf-8"))
        cameras = data.get("cameras") if isinstance(data, dict) else data
        cameras = [camera for camera in cameras or [] if isinstance(camera.get("camera_to_world"), list) and camera.get("intrinsics")]
        shown: dict[str, np.ndarray] = {}
        for camera in cameras:
            source = str(camera.get("source") or "")
            found = re.match(r"^(photo|frame) (\d+)$", source)
            if not found:
                continue
            number = int(found.group(2))
            if found.group(1) == "photo" and 1 <= number <= len(pictures):
                with Image.open(pictures[number - 1]) as picture:
                    picture = picture.convert("RGB")
                    turned = ImageOps.exif_transpose(picture)
                    # the way round Grog3D read it: its views keep the first photo's shape
                    aspect = float(camera["width"]) / float(camera["height"])
                    if number == 1 and abs(turned.width / turned.height - aspect) > abs(picture.width / picture.height - aspect):
                        turned = picture
                    shown[source] = np.asarray(turned)
            elif found.group(1) == "frame" and video is not None:
                import cv2
                capture = cv2.VideoCapture(str(video))
                capture.set(cv2.CAP_PROP_POS_FRAMES, number)
                ok, frame = capture.read()
                capture.release()
                if ok:
                    shown[source] = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if not shown:
            return glb
        job.update(text=f"Putting the photos' own pixels on the mesh ({len(shown)} views)", progress=job.progress)
        target = glb.with_name(f"{glb.stem}_photos.glb")  # Grog3D's own file stays as it was in the gallery
        try:
            result = project_photos(glb, cameras, shown, target)
            print(f"[Previs 3D] Photos on the mesh: {result['views']} views, {result['share']:.0%} of the surface from a photo, "
                  f"texture {result['texture'][0]}x{result['texture'][1]}")
            return target
        except Exception:  # Grog3D's own texture stays
            traceback.print_exc()
            return glb

    # v281: the things Magic Mask looks for in a scan's first photo, outdoors first (in English for it, with their names in the set)
    SPLIT_WORDS = {"sun lounger": "Gandula", "outdoor chair": "Cadira", "swimming pool": "Piscina", "tree": "Arbre", "bush": "Arbust",
                   "potted plant": "Planta", "bicycle": "Bicicleta", "parasol": "Para-sol", "car": "Cotxe", "towel": "Tovallola",
                   "painting": "Quadre", "pendant lamp": "Llum penjant"}

    def split_scan(self, scene_id: str, object_id: str, words: str = "") -> dict[str, Any]:
        """v281 (the user: «Review object by object finds only one: if you found them I could give each one its photo»): a Grog3D
        scan split into the things in it (scansplit.py), each its own object of the set where it stood; the rest keeps the scan's name."""
        scene = self.store.get(scene_id)
        item = next((entry for entry in scene["objects"] if entry["id"] == object_id), None)
        if item is None or item.get("type") != "asset" or not item.get("scan_mesh"):
            raise ValueError("Choose a Grog3D scan first.")
        if not item.get("mesh_cameras") or not item.get("sources"):
            raise ValueError("This scan was made before version 281 and does not keep its cameras: make it again with Scan a place.")
        folder = self.store.folder(scene_id)

        def work(job: Job):
            import cv2
            from PIL import Image, ImageOps
            from . import sceneobjects
            from .scansplit import placed_parts, split_scan
            data = json.loads((folder / item["mesh_cameras"]).read_text(encoding="utf-8"))
            camera = next((entry for entry in data.get("cameras") or [] if entry.get("source") == "photo 1"), None)
            photo_entry = next((entry for entry in item["sources"] if entry.get("name") == "photo 1"), None)
            if camera is None or photo_entry is None:
                raise RuntimeError("The scan's first photo or its camera is missing.")
            with Image.open(folder / photo_entry["path"]) as opened:
                plain = opened.convert("RGB")
                turned = ImageOps.exif_transpose(plain)
            aspect = float(camera["width"]) / float(camera["height"])
            picture = turned if abs(turned.width / turned.height - aspect) <= abs(plain.width / plain.height - aspect) else plain
            photo = np.asarray(picture)
            try:
                from shared import magic_mask
                from shared.utils.download import process_files_def_if_needed
            except ImportError as error:
                raise RuntimeError("This needs WanGP's Magic Mask: update WanGP (version 24 or later).") from error
            asked = self._sam_words(job, words)
            extra = asked + [word for word in self.SPLIT_WORDS if word not in asked]

            def marks_of(rgb: np.ndarray):
                small = rgb
                if max(rgb.shape[:2]) > 1536:
                    k = 1536 / max(rgb.shape[:2])
                    small = cv2.resize(rgb, (round(rgb.shape[1] * k), round(rgb.shape[0] * k)), interpolation=cv2.INTER_AREA)
                palette = [(number, 0, 0) for number in range(1, 101)]
                with self._gpu:
                    process_files_def_if_needed(magic_mask.query_download_def())

                    def segment(word: str) -> np.ndarray:
                        if job.cancelled:
                            raise RuntimeError("Cancelled.")
                        return magic_mask.generate_keyword_masks(small[None], [word], colorize_objects=True, color_palette=palette)[0, :, :, 0]

                    image, pieces = sceneobjects.label_masks(small, segment, extra,
                                                             lambda word, share: job.update(text=f"Looking for: {word}", progress=0.05 + 0.6 * share))
                marks = np.zeros(image.shape[:2], np.int64)
                names = {}
                for number, piece in enumerate(pieces, start=1):
                    marks[np.all(image == np.array(piece["color"], np.uint8), axis=-1)] = number
                    names[number] = self.SPLIT_WORDS.get(piece["keyword"], piece["name"])
                print(f"[Previs 3D] Split the scan: found {', '.join(names.values()) or 'nothing'}")
                seen.update(marks=marks, photo=small)  # v284: each thing's own piece of the photo, kept as its real look
                return marks, names

            seen: dict[str, Any] = {}

            job.update(text="Finding the things in the scan's first photo (Magic Mask)", progress=0.03)
            parts_folder = folder / "scans"
            stem = f"{object_key(item.get('name') or 'scan')}_{uuid.uuid4().hex[:5]}"
            parts = split_scan(folder / item["src"], camera, photo, marks_of, parts_folder, stem)
            if len(parts) < 2:
                raise RuntimeError("No separate thing was found in the scan's first photo. Write what to look for (a chair, a table…).")
            job.update(text=f"Putting the {len(parts) - 1} things in the set where they stood", progress=0.9)
            bounds = item.get("scan_bounds") or [parts[0]["low"], parts[0]["high"]]
            places = placed_parts(item, bounds[0], bounds[1], parts)
            counts: dict[str, int] = {}
            changes = []
            for part, place in zip(parts, places):
                src = f"scans/{part['file'].name}"
                low, high = part["low"], part["high"]
                if part["name"] is None:
                    name = item.get("name") or "Scan"
                else:
                    counts[part["name"]] = counts.get(part["name"], 0) + 1
                    name = f"{part['name']} {counts[part['name']]}"
                changes.append({**{key: item[key] for key in ("level", "cameras_file", "video") if key in item},
                                "type": "asset", "name": name, "prompt": name, "src": src, "scan_mesh": True,
                                "mesh_cameras": item["mesh_cameras"], "sources": item["sources"], "scan_bounds": [low, high],
                                "scan_whole": item["src"], **place})
            saved = self.store.patch_objects(scene_id, changes, remove=[object_id], author="split")
            made = [entry["id"] for entry in saved["objects"][-len(changes):]]
            # v284 (the user: «I want it to keep to the real reference pictures»): each thing keeps its own piece of the real photo
            # (only it, on light grey) as its picture alone: the realistic passes then say «the sofa there is exactly the one in picture N»
            from PIL import Image
            # v286 (the user: «I already had each object's picture alone; if I scan again, where are they?»): a piece takes the picture
            # alone of an object the set already had at its place (the same kind first), drawn or uploaded by the user, before its crop
            reused = []
            given: set[str] = set()
            olds = [entry for entry in scene["objects"] if entry["id"] != object_id and entry.get("position")]
            for part, change, made_id in zip(parts, changes, made):
                if part["name"] is None:
                    continue
                spot = np.array(change["position"], dtype=float)
                size = change.get("size") or {}
                reach = max(0.6, 0.6 * float(np.hypot(float(size.get("w") or 0), float(size.get("d") or 0))))
                kind = str(part["name"]).split()[0].lower()
                best = None
                for old in olds:
                    if old["id"] in given:
                        continue
                    apart = float(np.hypot(*(np.array(old["position"], dtype=float)[[0, 2]] - spot[[0, 2]])))
                    if apart > reach:
                        continue
                    alone = self._alone_of(scene_id, old["id"])
                    if alone is None:
                        continue
                    same = kind in str(old.get("name") or "").lower() or kind in str(old.get("prompt") or "").lower()
                    rank = (0 if same else 1, apart)
                    if best is None or rank < best[0]:
                        best = (rank, old, alone)
                if best is not None:
                    _, old, alone = best
                    given.add(old["id"])
                    self._set_alone(scene_id, made_id, alone)
                    part["reused"] = True
                    reused.append(f"{change['name']} ← {old.get('name') or old['id']}")
            if reused:
                print(f"[Previs 3D] Split the scan: pictures alone kept from the set's objects: {'; '.join(reused)}")
            for part, made_id in zip(parts, made):
                if part.get("reused") or not part.get("mark") or "marks" not in seen:
                    continue
                inside = seen["marks"] == part["mark"]
                ys, xs = np.nonzero(inside)
                if len(xs) < 64:
                    continue
                pad_x, pad_y = max(4, int(np.ptp(xs) * 0.06)), max(4, int(np.ptp(ys) * 0.06))
                top, bottom = max(0, ys.min() - pad_y), min(inside.shape[0], ys.max() + pad_y + 1)
                left, right = max(0, xs.min() - pad_x), min(inside.shape[1], xs.max() + pad_x + 1)
                piece = np.where(inside[..., None], seen["photo"], np.uint8(200))[top:bottom, left:right]
                picture = folder / "looks" / f"split_{uuid.uuid4().hex[:8]}.png"
                picture.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(piece).save(picture)
                self._set_alone(scene_id, made_id, picture)
                picture.unlink(missing_ok=True)
            saved = self.store.get(scene_id)
            return {"objects": made, "names": [change["name"] for change in changes], "scene": saved, "reused": reused}

        return self._start("split", scene_id, f"Split: {item.get('name') or 'scan'}", work)

    def photo_cameras(self, scene_id: str, object_id: str, photos: list[str]) -> dict[str, Any]:
        """v287 (the user: «the turnaround video's pictures are perfect: put them straight on the screen, closer, upscaled, with real 3D
        figures over them, and then make it all more real»): a set camera standing exactly where each chosen photo of a Grog3D scan was
        taken (its camera moved with the mesh, and with the scan as it stands in the set now), the photo as its frames' background."""
        from .scansplit import _turn, camera_from_pose
        scene = self.store.get(scene_id)
        item = next((entry for entry in scene["objects"] if entry["id"] == object_id), None)
        if item is None or not item.get("scan_mesh") or not item.get("mesh_cameras") or not item.get("sources"):
            raise ValueError("Choose a Grog3D scan made with version 281 or later (it keeps its cameras).")
        folder = self.store.folder(scene_id)
        data = json.loads((folder / item["mesh_cameras"]).read_text(encoding="utf-8"))
        poses = {entry.get("source"): entry for entry in data.get("cameras") or []}
        paths = {entry.get("name"): entry.get("path") for entry in item["sources"]}
        # the mesh as it stands now: its bottom centre at its position, turned and scaled as the set shows it
        low, high = (np.array(corner, dtype=float) for corner in (item.get("scan_bounds") or [[0, 0, 0], [1, 1, 1]]))
        extent = np.maximum(high - low, 1e-6)
        size = item.get("size") or {}
        wanted = np.array([float(size.get("w") or extent[0]), float(size.get("h") or extent[1]), float(size.get("d") or extent[2])])
        scale = float(np.min(wanted / extent))
        base = np.array([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
        turn = _turn([float(value) for value in (item.get("rotation") or [0, 0, 0])[:3]])
        origin = np.array([float(value) for value in (item.get("position") or [0, 0, 0])[:3]])
        aspect = {"16:9": 16 / 9, "9:16": 9 / 16, "4:3": 4 / 3, "3:4": 3 / 4, "1:1": 1.0, "21:9": 21 / 9, "2.39:1": 2.39}.get(scene.get("aspect") or "16:9", 16 / 9)
        made = []
        for name in photos:
            pose, path = poses.get(name), paths.get(name)
            if pose is None or not path or not (folder / path).is_file():
                continue
            matrix = np.array(pose["camera_to_world"], dtype=float)
            moved = np.eye(4)
            moved[:3, :3] = turn @ matrix[:3, :3]
            moved[:3, 3] = origin + turn @ ((matrix[:3, 3] - base) * scale)
            placed = camera_from_pose({**pose, "camera_to_world": moved.tolist()}, aspect)
            made.append({"id": new_id("cam"), "name": f"{item.get('name') or 'Scan'}: {name}", **placed, "plate": path, "plate_opacity": 1.0,
                         "plate_background": True, "plate_zoom": 1.0, "plate_cx": 0.5, "plate_cy": 0.5,
                         "notes": "The photo's own camera (Grog3D), the photo as the frames' background"})
        if not made:
            raise ValueError("None of those photos has a camera in the scan.")
        # made again (the scan moved, or the button pressed twice): the camera of the same photo is put right, not doubled
        cameras = list(scene["cameras"])
        for camera in made:
            twin = next((index for index, entry in enumerate(cameras) if entry.get("plate_background") and entry.get("name") == camera["name"]), None)
            if twin is None:
                cameras.append(camera)
            else:
                camera["id"] = cameras[twin]["id"]
                cameras[twin] = {**cameras[twin], **{key: camera[key] for key in ("position", "target", "roll", "lens", "plate")}}
        scene["cameras"] = cameras
        saved = self.store.save(scene_id, scene, author="review")
        print(f"[Previs 3D] Cameras from the scan's photos: {', '.join(camera['name'] for camera in made)}")
        return {"cameras": [camera["id"] for camera in made], "scene": saved}

    def sharpen_plate(self, scene_id: str, camera_id: str, factor: int = 2, creativity: int = 2) -> dict[str, Any]:
        """v287: a camera's background picture made sharper (ImageSR 2.0 Flash ×1) or larger (×2, ×4), to look at it closer."""
        scene = self.store.get(scene_id)
        camera = next((entry for entry in scene["cameras"] if entry["id"] == camera_id), None)
        if camera is None or not camera.get("plate"):
            raise ValueError("This camera has no picture.")
        source = self.store.resolve(scene_id, camera["plate"])

        def work(job: Job) -> dict[str, Any]:
            job.update(text=f"Kandinsky ImageSR 2.0 Flash ×{factor} on the camera's picture", progress=0.05)
            picture = self._sharpen_picture(job, source, creativity, 0.05, 0.95, factor)
            kept = self.store.keep_file(scene_id, picture, "plates", f"{Path(camera['plate']).stem}_x{factor}")
            current = self.store.get(scene_id)
            for entry in current["cameras"]:
                if entry["id"] == camera_id:
                    entry["plate"] = kept
            saved = self.store.save(scene_id, current, author="review")
            return {"plate": kept, "scene": saved}

        return self._start("look", scene_id, f"Sharper picture ×{factor}", work)

    def reconstruct(self, scene_id: str, pictures: list[Path], video: Path | None, model: str, name: str, size: str = "room",
                    options: dict[str, Any] | None = None) -> dict[str, Any]:
        options = options or {}
        model = model if model in RECON_MODELS else self.config()["recon_model"]
        spec = RECON_MODELS[model]
        if spec.get("single") and (video is not None or len(pictures) != 1):
            raise ValueError(f"{spec['label'].split(' (')[0]} takes exactly one photo.")
        if video is None and len(pictures) < spec["minimum"]:
            raise ValueError(f"{spec['label'].split(' (')[0]} needs at least {spec['minimum']} overlapping photos of the place, or a video.")
        if video is None and not pictures:
            raise ValueError("Add photos or a video of the place.")
        name = str(name or "Scan").strip()[:60] or "Scan"

        if spec.get("mesh") and self._has_model(model) is False:
            raise ValueError("This WanGP has no Grog3D yet: update WanGP (v21.21, 12 December 2026, or later) from Pinokio.")
        if spec.get("mesh") and len(pictures) > 16:
            raise ValueError("Grog3D takes at most 16 photos.")

        def work(job: Job):
            prompt_type = ("I" if pictures else "") + ("V" if video is not None else "")
            settings = {"model_type": model, "prompt": re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") or "scan",
                        "image_refs": [str(path) for path in pictures] or None, "video_guide": str(video) if video else None,
                        "video_prompt_type": prompt_type}
            if model == "lingbot_map2":  # the other models read at most 64 frames and keep their own defaults
                settings["custom_settings"] = dict(SCAN_SIZES.get(size, SCAN_SIZES["room"]))
            elif model == "worldmirror_2":  # Gaussian splats; more views for a larger place (it reads at most 64)
                settings["model_mode"] = "gaussians"
                settings["custom_settings"] = {"max_views": {"room": 24, "home": 48, "large": 64}.get(size, 24), "max_resolution": 952, "filtering": "sky_edges"}
            if spec.get("mesh"):
                return grog(job, settings, prompt_type)
            files = self._generate(job, settings, 0.0, 0.95)
            plys = [path for path in files if path.suffix.lower() == ".ply"]
            main = plys[0] if plys else files[0]
            points = main.with_name(f"{main.stem}_points.ply")
            if not points.is_file():
                points = next(iter(sorted(main.parent.glob(f"{main.stem}*points*.ply"))), main)
            cameras = next(iter(sorted(main.parent.glob(f"{main.stem}*cameras*.json"))), None)
            src = self.store.keep_file(scene_id, points, "scans", name)
            splats = self.store.keep_file(scene_id, main, "scans", f"{name}_splats") if spec.get("splats") and main != points else ""
            if cameras:
                cameras = normalized_cameras(cameras)
            kept_cameras = self.store.keep_file(scene_id, cameras, "scans", f"{name}_cameras") if cameras else ""
            folder = self.store.folder(scene_id)
            relative = lambda path: Path(path).resolve().relative_to(folder.resolve()).as_posix()
            scan = {"type": "scan", "name": name, "src": src, "metric": spec["metric"], "position": [0, 0, 0], "rotation": [0, 0, 0],
                    "scale": [1, 1, 1], "point_size": 0.02, "cameras_file": kept_cameras,
                    "sources": [{"name": f"photo {index + 1}", "path": relative(path)} for index, path in enumerate(pictures)],
                    "video": relative(video) if video is not None else "", "splats": splats, "show_splats": True}
            job.update(text="Standing the scan on the floor", progress=0.96)
            placement = self._placement(scene_id, scan)
            if placement:
                scan.update({key: placement[key] for key in ("position", "rotation", "scale")})
            scene = self.store.patch_objects(scene_id, [scan], author="scan")
            object_id = scene["objects"][-1]["id"]
            if placement:
                self._after_alignment(scene_id, placement, move_camera=True)
            return {"object": object_id, "src": src, "metric": spec["metric"], "aligned": bool(placement),
                    "scale_estimated": bool(placement and placement["scale_estimated"]), "camera_height": placement and placement.get("camera_height")}

        def grog(job: Job, settings: dict[str, Any], prompt_type: str) -> dict[str, Any]:
            """v115: Grog3D's closed, textured mesh of the room, levelled and scaled like a scan (its vertices stand for the points; the
            photos' cameras give the up and the eye height), baked into the file and put in the set as a model standing on the floor."""
            from .align import align_scan, bake_glb, glb_points, write_ply_points
            frames = {"room": 8, "home": 12, "large": 16}.get(size, 8)
            # v278: «outdoor» for a building seen from outside (Grog3D drops the sky and the far background); «more detail»: more
            # steps and a 4096 texture
            detail = bool(options.get("detail"))
            settings.update({"model_mode": "textured", "num_inference_steps": 24 if detail else 12, "guidance_scale": 7.5,
                             "custom_settings": {"max_frames": max(1, min(frames, 16 - len(pictures))),
                                                 "scene": "outdoor" if options.get("scene") == "outdoor" else "indoor", "gravity": 1,
                                                 "texture_size": 4096 if detail else 2048}})
            files = self._grog_generate(job, settings, 0.0, 0.88)
            glb = next((path for path in files if path.suffix.lower() == ".glb"), None)
            if glb is None:
                raise RuntimeError(f"Grog3D gave no mesh (files: {', '.join(path.name for path in files) or 'none'}).")
            print(f"[Previs 3D] Grog3D gave: {', '.join(path.name for path in files)}")
            cameras = next(iter(sorted(glb.parent.glob(f"{glb.stem}*cameras*.json"))), None)
            if options.get("photos", True):
                job.update(progress=0.9)
                glb = self._photos_on_mesh(job, glb, cameras, pictures, video)
            cameras = normalized_cameras(cameras) if cameras else None
            job.update(text="Standing the room on the floor", progress=0.94)
            points = write_ply_points(glb_points(glb), glb.with_name(f"{glb.stem}_vertices.ply"))
            try:
                placement = align_scan(points, cameras, False)
            except Exception:  # left where Grog3D put it, at its own size
                traceback.print_exc()
                placement = {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1], "scale_estimated": False}
            baked = glb.with_name(f"{glb.stem}_placed.glb")
            low, high = bake_glb(glb, baked, placement)
            src = self.store.keep_file(scene_id, baked, "scans", name)
            kept_cameras = self.store.keep_file(scene_id, cameras, "scans", f"{name}_cameras") if cameras else ""
            mesh_cameras = ""
            if cameras:  # v281: the cameras moved with the mesh, to split it later into the things in it
                from .scansplit import place_cameras
                try:
                    placed = place_cameras(cameras, placement, glb.with_name(f"{glb.stem}_cameras_placed.json"))
                    mesh_cameras = self.store.keep_file(scene_id, placed, "scans", f"{name}_cameras_placed")
                except Exception:
                    traceback.print_exc()
            folder = self.store.folder(scene_id)
            relative = lambda path: Path(path).resolve().relative_to(folder.resolve()).as_posix()  # noqa: E731
            item = {"type": "asset", "name": name, "src": src, "prompt": name, "scan_mesh": True, "cameras_file": kept_cameras,
                    "mesh_cameras": mesh_cameras, "scan_bounds": [list(low), list(high)],
                    "position": [round((low[0] + high[0]) / 2, 4), round(low[1], 4), round((low[2] + high[2]) / 2, 4)], "rotation": [0, 0, 0],
                    "scale": [1, 1, 1], "size": {"w": round(high[0] - low[0], 4), "h": round(high[1] - low[1], 4), "d": round(high[2] - low[2], 4)},
                    "sources": [{"name": f"photo {index + 1}", "path": relative(path)} for index, path in enumerate(pictures)],
                    "video": relative(video) if video is not None else ""}
            scene = self.store.patch_objects(scene_id, [item], author="scan")
            object_id = scene["objects"][-1]["id"]
            if placement.get("first_view") or placement.get("camera_height"):
                self._after_alignment(scene_id, placement, move_camera=True)
            return {"object": object_id, "src": src, "metric": False, "aligned": bool(placement.get("camera_height")), "mesh": True,
                    "scale_estimated": bool(placement.get("scale_estimated")), "camera_height": placement.get("camera_height")}

        return self._start("scan", scene_id, f"Scan: {name}", work)

    # A written description of a place, from its photos ----------------------------------------------------------------------------

    ENGLISH_WORDS = re.compile(r"\b(the|and|is|are|on|in|of|no|not|with|lamp|lights?|night|remove|wood|wardrobe|it|its|to|from|dark|warm)\b", re.I)
    OTHER_WORDS = re.compile(r"[àèéíïòóúüçñ·¿¡]|\b(el|la|els|les|del|amb|que|treu|llum|llums|fusta|armari|nit|és|es|una|un|sense|no hi|los|las|con|quita|madera)\b", re.I)

    def _sam_words(self, job: Job | None, text: str) -> list[str]:
        """v283 (the user: «with SAM 3 I have to write the name in English: could I write it in Catalan and it understand it in English?»):
        each name written (comma separated) in English for SAM 3: the usual things of a set from samwords' dictionary, anything else
        through Deepy (`_english`)."""
        from .samwords import from_dictionary, split_words
        out = []
        for word in split_words(text):
            english = from_dictionary(word) or self._english(job, word) or word
            english = english.strip().strip(".").lower()
            if english != word.lower():
                print(f"[Previs 3D] SAM 3 word: «{word}» → «{english}»")
            if english and english not in out:
                out.append(english)
        return out

    def _english(self, job: Job | None, text: str) -> str:
        """v102 (the user: Deepy understands Catalan and can put it in English): a few words written in any language, in English for
        the image models, which follow English best. Kept once per text; English as it is; the words as they are if Deepy cannot."""
        text = re.sub(r"\s+", " ", str(text or "")).strip()
        if not text:
            return ""
        cache = self.__dict__.setdefault("_english_cache", {})
        if text in cache:
            return cache[text]
        english, other = len(self.ENGLISH_WORDS.findall(text)), len(self.OTHER_WORDS.findall(text))
        if other == 0 and english > 0:
            return text
        client = getattr(self.plugin, "deepy", None)
        if client is None or client.unavailable_reason:
            print(f"[Previs 3D] Not translated (no Deepy): {text}")
            return text
        request = ("Translate this instruction for an image generator into plain, short English. Keep its exact meaning; add nothing, explain "
                   "nothing. Reply with the English text only, on one line.\n\n" + text)
        try:
            if job is not None:
                job.update(text="Deepy is putting the words in English")
            with deepy_ask(client, request, workspace="temporary", title=unique_title("Previs 3D - into English"),
                            instructions="Reply with the translation alone. Do not generate or edit any media.") as deepy_job:
                if job is not None:
                    job.handle = deepy_job
                result = deepy_job.result()
                if job is not None:
                    job.handle = None
            answer = re.sub(r"\s+", " ", str(result.reply or result.text or "")).strip().strip('"').strip("«»")
            if result.status in ("error", "cancelled") or not answer or len(answer) > 4 * len(text) + 80:
                raise RuntimeError(result.error or f"status {result.status}")
        except Exception as error:  # the original words still go
            print(f"[Previs 3D] Deepy did not translate ({error}): {text}")
            return text
        print(f"[Previs 3D] Into English: {text!r} -> {answer!r}")
        cache[text] = answer
        return answer

    def describe_capture(self, scene_id: str, frame_id: str) -> dict[str, Any]:
        """Deepy describes the frame's textured capture (v84): every visible thing, where it is in the picture, its colour and material,
        and nothing that is not visible, for Texture + realism to say exactly what to make real."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        return self.describe_place(scene_id, [self.store.resolve(scene_id, frame.get("textured") or frame["clay"])], kind="capture")

    def describe_place(self, scene_id: str, pictures: list[Path], kind: str = "place") -> dict[str, Any]:
        """Deepy looks at photos of the place and writes what is there, in English, for the structure model: a depth map gives it the
        shapes, this gives it what each shape is (a black leather bed, a Klimt above it) instead of guesses."""
        if not pictures:
            raise ValueError("Add photos of the place first.")

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            request = ("Look at this picture of a room (a 3D render). Write one paragraph of 90 to 170 words, in English, that describes exactly "
                       "what is visible in it and nothing else, for an image generator that will turn it into a photograph of the same room: going "
                       "from left to right, each wall with its colour and material, the floor and the ceiling, then each piece of furniture and "
                       "object with its colour, material and where it is in the picture (left, centre, right, foreground, background), what each "
                       "picture on the walls shows, the window and the light. Do not mention anything that is not visible in this picture; no "
                       "people unless they are visible; no words about 3D, renders or cameras. Reply with the paragraph only. If you cannot look "
                       "at the picture, reply with the single word NO_VISION and nothing else.") if kind == "capture" else (
                       "Look at these photos of one place. Write one paragraph of 60 to 120 words, in English, that describes it for an image "
                       "generator: the kind of room, the walls, floor and ceiling with their colours and materials, each large piece of furniture with "
                       "its colour, material and where it stands, artworks and what they show, lamps, windows and the light. Describe only what the "
                       "photos show; no people, no camera or photography words. Reply with the paragraph only. If you cannot look at the photos, "
                       "reply with the single word NO_VISION and nothing else.")
            job.update(text="Waiting for Deepy")
            with deepy_ask(client, request, media=[str(path) for path in pictures[:4]], dictate=True, workspace="temporary", title=unique_title("Previs 3D - describe a place"),
                            instructions="Answer with the description alone. Do not generate or edit any media.") as deepy_job:
                job.handle = deepy_job
                for event in deepy_job.events():
                    if event.kind == "started":
                        job.update(text="Deepy is looking at the photos", progress=0.2)
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return None
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            text = re.sub(r"\s+", " ", str(result.reply or result.text or "")).strip().strip('"')
            if not text:
                raise RuntimeError("Deepy wrote no description.")
            # Deepy could not see the photos (its visual inspector failed, or is not set up): its explanation is not a description.
            refusal = re.search(r"NO_VISION|\b(?:wasn't|was not|am not|weren't|couldn't|could not|can't|cannot|unable)\b.{0,60}\b(?:inspect|see|look|view|access|open)", text[:400], re.IGNORECASE)
            if refusal:
                detail = re.search(r"`([^`]{5,160})`", text)
                raise RuntimeError("Deepy could not look at the photos" + (f" ({detail.group(1)})" if detail else "") +
                                   ". Check its visual inspector in Configuration > Deepy / Prompt Enhancer, or write the description yourself.")
            return {"text": text[:1500]}

        return self._start("describe", scene_id, "Describe the capture" if kind == "capture" else "Describe the place", work)

    # A room from photos: Deepy looks at real photos of one room and lays it out in clay ------------------------------------------------------

    def build_room_from_photos(self, scene_id: str, pictures: list[str], room: str, level: int = 0, walls_only: bool = False,
                               notes: str = "", plan: str | None = None, captions: list[str] | None = None, inventory: str = "",
                               look_only: bool = False, language: str = "en", spec_json: str = "",
                               checked_json: str = "", look_photo: int = -1, photo_note: str = "",
                               stored_views_json: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Deepy looks at photos of one room (and a plan of it, seen from above, if given) and writes it as clay: its walls, floor, doors and
        windows and, unless walls_only, each piece of furniture as one of the clay shapes. In two turns: first it looks and writes, in plain
        words, an inventory with sizes and places (what a vision model does well); then, without the pictures, it turns that inventory into
        the set's JSON. The room goes into the set beside what is there (or in place of a room of the same name), with a camera matched to
        the first photo and that photo laid over it to trace on."""
        if not pictures and not plan:
            raise ValueError("Add photos of the room first.")
        room = str(room or "").strip()[:60] or "Room"
        folder = self.store.folder(scene_id)
        captions = [str(caption or "")[:200] for caption in (captions or [])]
        given = str(inventory or "").strip()[:12000]
        try:  # the room as the user checked it in the table (what Deepy wrote, with the sizes put right): nothing to ask Deepy
            spec_given = json.loads(spec_json) if str(spec_json or "").strip() else None
        except ValueError:
            raise ValueError("The room to build is not valid.") from None
        if spec_given is not None and not (isinstance(spec_given, dict) and isinstance(spec_given.get("room"), dict)):
            raise ValueError("The room to build is not valid.")
        checked = checked_views(checked_json, pictures)  # what Deepy saw in each photo, as the user put it right in the review
        stored_views = stored_views_json if isinstance(stored_views_json, list) else []  # a room made again: its photos as last checked

        def ask(job: Job, request: str, media: list[str], instructions: str, progress: tuple[float, float]) -> str:
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            with deepy_ask(client, request, media=media, workspace="temporary", title=unique_title("Previs 3D - room from photos"),
                            instructions=instructions) as deepy_job:
                job.handle = deepy_job
                for event in deepy_job.events():
                    if event.kind == "started":
                        job.update(progress=progress[0])
                    elif event.kind == "status" and event.data.get("text"):
                        job.update(text=deepy_status(event.data["text"], request, 0), progress=progress[0])
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return ""
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            job.update(progress=progress[1])
            return str(result.reply or result.text or "")

        def walls_part(inventory: str) -> str:
            """Only the walls of Deepy's inventory (what is on each): enough to name the walls in a photo. The rest (the Klimt over the bed,
            a lamp on each side...) is left out, or Deepy fits it onto every photo instead of looking."""
            match = re.search(r"1\.\s*(?:WALLS|PARETS)?.*?(?=\n\s*\**\s*2\.)", inventory, re.DOTALL | re.IGNORECASE)
            return (match.group(0) if match else inventory[:1200]).strip()[:1500]

        def observe_one(job: Job, inventory: str, index: int, note: str, progress: tuple[float, float]) -> dict[str, Any]:
            """What Deepy sees in one photo on its own: every door, window, piece of furniture... with a box, named by how it looks in
            this photo; the walls it shows, left to right; which wall it faces and where it was taken from."""
            path = pictures[index]
            caption = captions[index].strip() if index < len(captions) else ""
            request = (f"This is photo {index + 1} of a room. Look at it on its own and say what is really in it.\n"
                       + (f"The photographer says about this photo: {caption}\n" if caption else "")
                       + (f"The user, who knows the room, says about this photo (this overrules what you think you see): {note.strip()}\n" if note.strip() else "")
                       + "1. List every door, window, built-in cupboard, piece of furniture, picture, mirror, TV, lamp and plant you can see in THIS "
                       "photo, each with a tight box around it and a label that says what it looks like here (\"large black-and-white portrait of "
                       "a woman\", \"flat TV on the wall\", \"dark wood door\", \"low wooden sideboard\"). Name each thing only by what you see "
                       "in this photo: do not take names, counts or places from what you were told about the room, and leave out anything you "
                       "cannot see here. Count what you see: two lamps only if two are in the photo.\n"
                       "2. Say which walls of the room the photo shows, from left to right, and where each starts and ends across the photo (a "
                       "corner of the room, the vertical line where two walls meet, is where one ends and the next begins). Name them with this "
                       "list of the room's walls, matching each wall by what is on it:\n" + walls_part(inventory) + "\n"
                       "Each thing is on the wall seen behind it in the photo, or on the floor if it stands free in the room.\n"
                       "3. Say which wall the photo faces and where it was taken from.\n"
                       "Answer with one JSON object and nothing else: {\"walls\": [{\"wall\": \"back|left|right|front\", \"from\": 0 to 1000, "
                       "\"to\": 0 to 1000}], \"faces\": \"back|left|right|front\", \"from\": where the camera stands, in a few words, \"seen\": "
                       "[{\"label\": what it looks like, \"wall\": \"back|left|right|front|floor\", \"box\": [left, top, right, bottom], each from 0 "
                       "to 1000 of the photo's width or height}]}."
                       + (" Write the labels and the place in Catalan." if language == "ca" else ""))
            try:
                reply = ask(job, request, [str(folder / path)], LOOK_ONCE + " Answer with the JSON object alone.", progress)
            except RuntimeError:
                reply = ""
            keep_reply(f"photo_{index + 1}.txt", reply)
            data = any_json(reply) or {}
            seen = []
            for entry in data.get("seen") or []:
                try:
                    left, top, right, bottom = (min(1000.0, max(0.0, float(value))) for value in entry["box"])
                    seen.append({"label": str(entry.get("label") or "")[:60], "wall": str(entry.get("wall") or "")[:8],
                                 "box": [min(left, right), min(top, bottom), max(left, right), max(top, bottom)]})
                except (KeyError, TypeError, ValueError):
                    continue
            faces = str(data.get("faces") or "").strip().casefold()
            view = {"picture": path, "faces": faces if faces in VIEW_WALLS else "", "from": str(data.get("from") or "")[:120],
                    "seen": seen[:40], **wall_bands(data.get("walls"))}
            if view.get("walls"):  # each thing is on the wall seen behind it: the walls' bands decide, so one corner put right fixes them all
                for entry in view["seen"]:
                    if entry["wall"] != "floor":
                        entry["wall"] = band_of(view, (entry["box"][0] + entry["box"][2]) / 2, (entry["box"][1] + entry["box"][3]) / 2)
                view["faces"] = band_of(view, 500) or view["faces"]
            return view

        def observe(job: Job, inventory: str) -> list[dict[str, Any]]:
            """What Deepy sees in each photo on its own, shown over the photos, so the user can see what was understood badly before it
            is built."""
            found = []
            count = max(1, len(pictures[:MAX_ROOM_PHOTOS]))
            for index in range(len(pictures[:MAX_ROOM_PHOTOS])):
                start = 0.85 + 0.15 * index / count
                view = observe_one(job, inventory, index, "", (start, start + 0.15 / count))
                if job.cancelled:
                    return []
                found.append(view)
            return found

        def keep_reply(name: str, text: str) -> None:  # what Deepy answered, kept beside the set to see what went wrong
            try:
                (folder / "deepy").mkdir(exist_ok=True)
                (folder / "deepy" / name).write_text(text, encoding="utf-8")
            except OSError:
                pass

        def work(job: Job):
            # 1. Looking: an inventory in plain words. The walls are named by what is on them and tied to each other (which is opposite
            # which), and every photo says which wall it faces: that is what keeps the TV wall from landing beside the bed.
            media = ([str(folder / plan)] if plan else []) + [str(folder / path) for path in pictures[:MAX_ROOM_PHOTOS]]
            first = 2 if plan else 1
            told = "".join(f"Picture {first + index} (photo {index + 1}): the user says it was taken {caption.strip()}.\n"
                           for index, caption in enumerate(captions[:len(pictures)]) if caption and caption.strip())
            job.update(text="Deepy is looking at the photos", progress=0.05)
            look = (
                f"These pictures show one room, \"{room}\". "
                + ("Picture 1 is a plan of it seen from above (a drawing, a floor plan or a sketch): take from it the shape and size of the room, "
                   "which wall is opposite which, and where each door, window and piece of furniture is, with its measurements where it gives them. "
                   "The other pictures are photos of the room.\n" if plan else "\n")
                + told
                + "Write an inventory of the room in plain English, in metres, estimating sizes from everyday things (a door is 0.8 to 0.9 m wide "
                "and 2.1 m high, a seat 0.45 m high, a bed 0.5 m high, a kitchen counter 0.9 m high, a double bed 1.5 to 1.6 by 2 m, a ceiling 2.5 "
                "to 2.8 m). Think about where each photo stands before you write: the same wall seen in two photos is one wall.\n"
                + ("1. WALLS: the room has four walls, named as on the plan seen from above with its top edge up: BACK is the wall along "
                   "the top of the plan, FRONT the one along its bottom, LEFT and RIGHT the ones on its left and right. A photo may face any of "
                   "them. For each," if plan else
                   "1. WALLS: the room has four walls. Call BACK the wall photo 1 faces, FRONT the wall opposite it (behind whoever took photo 1), "
                   "LEFT and RIGHT the walls on the left and right of photo 1. For each,")
                + " say what is on or against it (\"BACK: the bed's headboard "
                "wall\", \"FRONT: the TV wall, opposite the bed\") and its length.\n"
                "2. PHOTOS: for each photo, which wall it faces and from where it was taken.\n"
                "3. ROOM: width (LEFT to RIGHT), depth (BACK to FRONT) and height.\n"
                "4. OPENINGS: on each wall, every door, open passage and window: which corner you measure from (the neighbouring wall, e.g. "
                "\"from the FRONT corner\"), where it starts from that corner, its width, and for a window the height of its sill and of its top, whether it has a wide sill ledge inside (deep enough for pots) and a blind. "
                "A door seen in two photos is ONE door: before you write, count the doors of the room once, wall by wall. A room door leads "
                "out of the room: it sits in a frame (an architrave around it) and usually has a lever handle and a keyhole. The doors of a "
                "built-in wardrobe or cupboard are NOT room doors, even when they are tall: they sit flush in a row along the wall, share the "
                "wardrobe's finish and have long pulls or no handles; they are part of the wardrobe, which goes under 5.\n"
                + ("" if walls_only else
                   "5. FURNITURE AND THINGS: every piece of furniture, every picture, mirror or poster on a wall, lamps, rugs, poufs, plants, the TV: "
                   "one per line, with what it is, its width, height and depth, the wall it stands against or hangs on (or 'free', with its distance "
                   "from two walls), where along that wall (its middle, and which corner you measure from), and for things that are not on "
                   "the floor how high their bottom is (a picture over a bed at about 1.2 to 1.5 m, a lamp on a bedside table at its top). "
                   "Leave out things smaller than about 25 cm (switches, remotes, ornaments), but keep every picture, lamp and plant, and a "
                   "plant on a window sill stands on the window's wall with its bottom at the sill. "
                   "Check each wall: what stands against it, plus its doors and windows, must fit in its length without overlapping. "
                   "The ROOM section must agree with the WALLS: its width is the length of the BACK and FRONT walls, its depth the length of the LEFT and RIGHT walls. "
                   "For each piece of furniture say also how it looks, in a few words, as a sculptor would need it: a bed's headboard (tall, "
                   "low or none; padded or flat) and whether it stands on legs or on a solid base to the floor; how many doors a wardrobe has, "
                   "whether it has drawers at the bottom and vertical slats (fluted) and whether it is built in (set into the wall, its doors flush with the wall around it, usually up to the ceiling); whether a chest has drawers or doors and how many, on legs "
                   "or a plinth; whether a bedside table is a closed box with a drawer or open shelves; a table's tiers, legs (four or one "
                   "pedestal) and top (square or round); whether a sofa or armchair has arms; whether a pouf is round or square.\n")
                + "6. CAMERA: where photo 1 was taken from (how far from the LEFT and BACK walls, how high) and the lens in mm (24 to 35 for a phone).\n"
                + (f"The user, who knows the room, adds (this overrules what you think you see): {notes.strip()}\n" if notes.strip() else "")
                + (checked_text(checked, first) + "\n" if checked else "")
                + "Look at each picture once, whole, with your visual inspector; do not crop or zoom into parts of them. "
                "Write only the inventory. If you cannot look at the pictures, write the single word NO_VISION.")
            if checked:
                keep_reply("photos_checked.txt", checked_text(checked, first))
            if given:  # the user read Deepy's inventory and put it right: build from theirs, without looking again
                inventory = given
                keep_reply("room_inventory_checked.txt", inventory)
            else:
                if language == "ca":  # to be read and put right by the user: in their language, with the walls' names kept for step 2
                    look += ("\nWrite the inventory in Catalan, but keep the words BACK, FRONT, LEFT and RIGHT for the walls and the numbered "
                             "headings as they are.")
                inventory = ask(job, look, media, LOOK_ONCE + " Answer in plain text.", (0.1, 0.5))
                if job.cancelled:
                    return None
                keep_reply("room_inventory.txt", inventory)
                if "NO_VISION" in inventory[:200] or len(inventory.strip()) < 40:
                    raise RuntimeError("Deepy could not look at the photos. Check its visual inspector in Configuration > Deepy / Prompt Enhancer.")
            # 2. Writing: the inventory as a short description of the room (sizes, walls, what is where). The plugin builds the walls,
            # the openings and the furniture's places and turns from it, so nothing floats, hangs through a wall or faces the wrong way.
            job.update(text="Deepy is writing the room", progress=0.5)
            shapes = ", ".join(SHAPES[:-2])
            write = (
                "Turn this inventory of a room into a room description in JSON.\n\nINVENTORY:\n" + inventory.strip()[:12000] + "\n\n"
                + (checked_text(checked, first) + "\n" if checked else "")
                + (f"The user, who knows the room, adds (this overrules the inventory): {notes.strip()}\n\n" if notes.strip() and given else "")
                + 
                "Write one JSON object and nothing else:\n"
                "{\"room\": {\"width\": W, \"depth\": D, \"height\": H},\n"
                " \"openings\": [{\"wall\": \"back|left|right|front\", \"kind\": \"door|passage|window\", \"corner\": the neighbouring "
                "wall the distance is measured from, \"start\": metres from that corner to the opening's near edge, \"width\": m, \"sill\": m "
                "(windows), \"top\": m, and for windows \"ledge\": \"deep\" if it has a wide sill inside (one you can stand pots on) "
                "or \"thin\", \"blind\": \"yes\" if it has a blind or shutter}],\n"
                + ("" if walls_only else
                   " \"items\": [{\"what\": plain name, \"shape\": one of " + shapes + " or \"box\" if none fits, \"w\", \"h\", \"d\": "
                   "width, height and depth as seen from its front, \"wall\": \"back|left|right|front\" it stands against or hangs on, or "
                   "\"none\", \"corner\": the neighbouring wall the distance is measured from, \"along\": metres from that corner to the "
                   "item's middle, \"style\": how it looks, from the inventory, with only these keys for these shapes (leave out what "
                   "the inventory does not say): " + "; ".join(f"{shape}: " + ", ".join(f"{key} " + "|".join(values) for key, values in keys.items())
                                                        for shape, keys in STYLES.items()) + ", \"bottom\": height of its "
                   "bottom (0 on the floor), and for wall \"none\": \"x\" (metres from the LEFT wall to its middle), \"z\" (metres from the "
                   "BACK wall to its middle) and \"faces\": \"back|left|right|front\" (the wall its front looks at)}],\n"
                   "  A built-in wardrobe or cupboard is an item \"wardrobe\" on its wall with style built_in yes, its d the depth of the cupboard; a picture, poster or mirror is \"picture\" with its d about "
                   "0.03; a TV on the wall is \"tv\" with its d about 0.06 and its bottom; a door is in openings, not in items. "
                   "\"bottom\" is a key of the item, not of its style, and every picture, mirror and TV has one. A lamp or ornament standing on furniture has wall \"none\", the x and z of that "
                   "furniture's middle and its bottom at the furniture's top. A pot on a window sill has the window's wall, an \"along\" inside "
                   "the window and its bottom at the sill. Write each piece once, close the list of items with ] and put \"camera\" after it.\n")
                + " \"camera\": {\"x\": metres from the LEFT wall, \"z\": metres from the BACK wall, \"height\", \"lens\"}}")
            spec = None
            for attempt in range(2):  # a reply cut short or with a stray comma gets one more try
                reply = ask(job, write if not attempt else write + "\nOnly valid JSON: double quotes, no comments, no trailing commas.",
                            [], "Answer with the JSON object alone. Do not call tools; do not generate or edit any media.", (0.55, 0.85))
                if job.cancelled:
                    return None
                keep_reply(f"room_json_{attempt + 1}.txt", reply)
                spec = any_json(reply)
                if spec and (isinstance(spec.get("room"), dict) or isinstance(spec.get("objects"), list)):
                    break
                spec = cut_json(reply)  # a list left open before "camera" is mended; one cut short has no items, and asks again
                if spec and (walls_only or isinstance(spec.get("items"), list)):
                    break
                spec = None
            if not spec:  # cut short both times: keep what is whole (the room, its walls and openings, the items written so far)
                spec = cut_json(reply)
                if spec:
                    print("[Previs3D] Deepy's room was cut short; building the part that is whole.")
            if not spec:
                raise RuntimeError("Deepy did not write the room. Try again; its answers are kept in the set's folder, under deepy.")
            if look_only:  # shown to the user as a table to check and give the sizes of, before anything is built
                return {"look": True, "spec": tidy_spec(spec), "inventory": inventory.strip(), "pictures": pictures, "plan": plan or "",
                        "observations": checked or observe(job, inventory)}
            return place(job, spec, inventory)

        def place(job: Job, spec: dict[str, Any], inventory: str):
            parsed = room_objects(spec, walls_only) if isinstance(spec.get("room"), dict) else spec
            if not parsed.get("objects"):
                raise RuntimeError("Deepy did not write the room. Try again; its answers are kept in the set's folder, under deepy.")
            job.update(text="Placing the room in the set", progress=0.9)
            scene = self.store.get(scene_id)
            elevation = next((entry.get("elevation", 3.0 * level) for entry in scene.get("levels") or [] if entry.get("id") == level), 3.0 * level)
            # A room of the same name is replaced where it stands; a new one goes beside what is already on that floor.
            old = [item for item in scene["objects"] if item.get("room") == room]
            new = [item for item in parsed["objects"] if isinstance(item, dict)]
            def footprint(items):
                xs, zs = [], []
                for item in items:
                    position, size = item.get("position") or [0, 0, 0], item.get("size") or {}
                    try:
                        x, z, w, d = float(position[0]), float(position[2]), float(size.get("w", 0)), float(size.get("d", 0))
                    except (TypeError, ValueError, IndexError):
                        continue
                    xs += [x - w / 2, x + w / 2]; zs += [z - d / 2, z + d / 2]
                return (min(xs), max(xs), min(zs), max(zs)) if xs else None
            mine = footprint(new) or (-2.0, 2.0, -2.0, 2.0)
            if old:
                there = footprint(old) or mine
                offset = ((there[0] + there[1]) / 2 - (mine[0] + mine[1]) / 2, (there[2] + there[3]) / 2 - (mine[2] + mine[3]) / 2)
            else:
                others = footprint([item for item in scene["objects"] if (item.get("level") or 0) == level and item["type"] not in ("plane", "scan")])
                offset = (others[1] + 1.0 - mine[0], (others[2] + others[3]) / 2 - (mine[2] + mine[3]) / 2) if others else (0.0, 0.0)
            def moved(point, lift=elevation):
                try:
                    return [round(float(point[0]) + offset[0], 3), round(float(point[1]) + lift, 3), round(float(point[2]) + offset[1], 3)]
                except (TypeError, ValueError, IndexError):
                    return None
            prefix = room_prefix(room)
            if isinstance(spec.get("room"), dict):  # the colours of the photos on the clay (each thing's box, each wall's band)
                try:
                    photo_looks(folder, new, spec, checked or stored_views, prefix)
                except Exception:  # the colours are a help: the room is built without them
                    traceback.print_exc()
            objects = [item for item in scene["objects"] if item.get("room") != room]
            for index, item in enumerate(new):
                position = moved(item.get("position") or [0, 0, 0])
                if position is None:
                    continue
                extra = {"photos": list(pictures[:MAX_ROOM_PHOTOS])} if item.get("shape") and pictures else {}  # for "Clay from the photo"
                objects.append({**item, **extra, "id": f"{prefix}_{index}_{uuid.uuid4().hex[:4]}", "position": position, "room": room, "level": level})
            # A room made again (another size, the table put right) keeps its cameras where the user matched them to the photos.
            kept_cameras = {camera.get("id") for camera in scene["cameras"]} & {f"cam_{prefix}", f"cam_{prefix}_plan"} if old else set()
            cameras = [camera for camera in scene["cameras"] if camera.get("id") not in (f"cam_{prefix}", f"cam_{prefix}_plan") or camera.get("id") in kept_cameras]
            if plan and f"cam_{prefix}_plan" not in kept_cameras:
                # The plan over a camera looking straight down at the room, its top towards the back wall: to trace the layout from above.
                span = max(mine[1] - mine[0], mine[3] - mine[2], 2.0)
                middle = [(mine[0] + mine[1]) / 2, 0, (mine[2] + mine[3]) / 2]
                above = moved([middle[0], span * 1.6 + 1.0, middle[2] + 0.02])
                cameras.append({"id": f"cam_{prefix}_plan", "name": f"{room} (plan)", "position": above, "target": moved(middle), "lens": 24,
                                "roll": 0, "plate": plan, "plate_opacity": 0.5})
            camera = parsed.get("camera") if isinstance(parsed.get("camera"), dict) else {}
            position = moved(camera.get("position") or [0, 1.5, (mine[3] - mine[2]) / 2 - 0.3])
            target = moved(camera.get("target") or [0, 1.2, mine[2]])
            if position and target and f"cam_{prefix}" not in kept_cameras:
                cameras.append({"id": f"cam_{prefix}", "name": f"{room} (photo)", "position": position, "target": target,
                                "lens": camera.get("lens") or 28, "roll": 0, "plate": pictures[0] if pictures else "", "plate_opacity": 0.5})
            saved = self.store.save(scene_id, {**scene, "objects": objects, "cameras": cameras,
                                               "active_camera": f"cam_{prefix}" if position and target else scene.get("active_camera")}, author="deepy")
            if isinstance(spec.get("room"), dict):  # what the room was made from, to make it again at another size
                record = {"room": room, "level": level, "walls_only": walls_only, "elevation": elevation, "offset": list(offset),
                          "pictures": list(pictures[:MAX_ROOM_PHOTOS]), "plan": plan or "", "spec": spec, "views": checked or stored_views}
                rooms = folder / "rooms"
                rooms.mkdir(exist_ok=True)
                (rooms / f"{prefix}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            return {"revision": saved["revision"], "room": room, "camera": f"cam_{prefix}", "count": len(new), "warnings": parsed.get("warnings") or [],
                    "resized": parsed.get("resized") or []}

        if 0 <= look_photo < len(pictures[:MAX_ROOM_PHOTOS]):  # one photo looked at again, from the review, with the user's note about it
            return self._start("look", scene_id, f"Photo {look_photo + 1}: {room}",
                               lambda job: {"observation": observe_one(job, given, look_photo, str(photo_note or "")[:600], (0.1, 0.95)),
                                            "index": look_photo})
        return self._start("build", scene_id, f"Room from photos: {room}", work if not spec_given else (lambda job: place(job, spec_given, "")))

    # A whole house from a floor plan (v107) ---------------------------------------------------------------------------------------------

    def build_house_from_plan(self, scene_id: str, plans: list[dict[str, Any]], notes: str = "", language: str = "en",
                              look_only: bool = True, floors_json: str = "", legend: bool = True, check: bool = True, zoom: bool = True,
                              lines: bool = True, use_cubicasa: bool = True, use_furniture: bool = True,
                              use_structure: bool = True, phase: str = "") -> dict[str, Any]:
        """A whole house from its floor plans (v107; v110: every storey at once). Deepy reads each plan (with its measurements) into its
        rooms, doors and windows, and says which storey it is; the user puts the tables right; then every storey is built at once, each
        on its floor and centred on the same point, so that storeys with the same outline stand one above the other. Each room is a room
        of its own (its name made unique across storeys): «Only this room», «Sizes» and a later «A room from photos» of the same name
        (which takes its place) all work on it.
        plans: [{"plan": path in the set, "level": a storey's id, or None to take the one Deepy reads}]."""
        folder = self.store.folder(scene_id)
        given = None
        if floors_json:
            try:
                raw = json.loads(floors_json)
            except ValueError as error:
                raise ValueError(f"The house table cannot be read: {error}") from error
            raw = raw if isinstance(raw, list) else [{"level": 0, "plan": (plans or [{}])[0].get("plan", ""), "house": raw}]
            given = []
            for entry in raw:
                if not isinstance(entry, dict):
                    continue
                house = tidy_house(entry.get("house"))
                if house["rooms"]:
                    given.append({"level": int(entry.get("level") or 0), "plan": str(entry.get("plan") or ""), "house": house})
            if not given:
                raise ValueError("The house has no rooms.")
        else:
            plans = [entry for entry in plans or [] if entry.get("plan") and (folder / entry["plan"]).is_file()]
            if not plans:
                raise ValueError("Choose the floor plans first.")

        def keep_reply(name: str, text: str) -> None:
            try:
                (folder / "deepy").mkdir(exist_ok=True)
                (folder / "deepy" / name).write_text(text, encoding="utf-8")
            except OSError:
                pass

        def read(job: Job, plan: str, index: int, count: int) -> dict[str, Any] | None:
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            words = {"ca": "Catalan", "es": "Spanish"}.get(str(language or "en")[:2], "English")
            legend_words, legend_media = plan_legend(legend)
            user_notes = f"\n\nThe user's notes, which win over the plan where they disagree: {notes.strip()}" if notes.strip() else ""
            request = HOUSE_PROMPT.replace("{language}", words) + legend_words + user_notes
            low, high = 0.05 + 0.85 * index / count, 0.05 + 0.85 * (index + 1) / count
            from PIL import Image as _Image
            with _Image.open(folder / plan) as _picture:
                tiles = plan_tiles(*_picture.size) if zoom and phase != "rooms" else []  # v146: the rooms first: no furniture parts
            passes = 1 + len(tiles) + (1 if check else 0)

            def ask(text: str, media: list[str], step: int, what: str) -> str | None:
                start = low + (high - low) * step / passes
                job.update(text=what, progress=start)
                with deepy_ask(client, text, media=media, workspace="temporary", title=unique_title("Previs 3D - house from a plan"),
                                instructions=LOOK_ONCE + " Answer with the JSON alone.") as deepy_job:
                    job.handle = deepy_job
                    for event in deepy_job.events():
                        if event.kind == "started":
                            job.update(text=what, progress=start + (high - low) / passes / 2)
                    result = deepy_job.result()
                    job.handle = None
                if result.status == "cancelled":
                    job.cancelled = True
                    return None
                if result.status == "error":
                    raise RuntimeError(result.error or "Deepy stopped on an error.")
                return str(result.reply or result.text or "")

            from PIL import Image
            with Image.open(folder / plan) as picture:
                size = picture.size
            try:
                layers = plan_layers(folder / plan)
            except Exception:  # the boxes as Deepy read them
                traceback.print_exc()
                layers = None
            drawn = layers[0].copy() if layers is not None else None  # v147: the walls the drawing itself has
            cc = None
            if use_cubicasa and cubicasa_available():  # v140: CubiCasa5K finds the walls, the doors and the windows
                job.update(text=f"CubiCasa is reading the walls of plan {index + 1}", progress=low)
                cc = cubicasa_read(folder / plan)
                if cc is not None and layers is not None:
                    layers = (cubicasa_walls(cc, layers[0].shape), layers[1], layers[2])
            structure = None
            if use_structure and structure_available():  # v142: the RT-DETR of Architect-Ant, for the walls, the doors and the windows
                job.update(text=f"The structure detector is reading plan {index + 1}", progress=low)
                structure = structure_detect(folder / plan)
                if structure and layers is not None:
                    layers = (structure_walls(structure, layers[0].shape, size, layers[0] if cc is not None else None), layers[1], layers[2])
            if layers is not None and drawn is not None and (cc is not None or structure):
                layers = (models_on_drawing(layers[0], drawn, folder / "deepy" / f"house_plan_{index + 1}_walls.png"), layers[1], layers[2])
                try:  # v176: kept for «Find the rooms by the walls»: the models' clean walls, not the drawing's (which takes the furniture)
                    import cv2
                    (folder / "masks").mkdir(exist_ok=True)
                    cv2.imwrite(str(folder / "masks" / f"{Path(plan).stem}_walls.png"), (layers[0] > 0).astype("uint8") * 255)
                except Exception:
                    traceback.print_exc()
            walls = (layers[0], layers[2]) if layers is not None else None
            detected = furniture_detect(folder / plan) if use_furniture and phase != "rooms" else None  # v141

            def interpret(raw: dict[str, Any] | None) -> dict[str, Any]:
                """Deepy's reading (boxes in thousandths) into the house in metres: rooms onto the walls, doors and windows onto their
                drawing, furniture turned with its back to its wall, open-plan sides found."""
                if raw is None:
                    return tidy_house(None)
                converted = house_from_boxes(raw, size, walls)
                house = tidy_house(converted)
                house = merge_cubicasa(house, cc, structure) if cc is not None or structure else snap_openings(house, layers)
                house = resolve_overlaps(house)
                if detected:
                    house = merge_furniture(house, detected)
                house = detect_joins(face_furniture(orient_items(drop_outside_items(house, layers=layers))), walls)
                house = open_sides(house, walls)  # v145
                house["storey"] = str(raw.get("storey") or "").strip().casefold()
                return house

            # v131: Deepy reads the plan with its faint grey lines made black (the walls, the text and the measurements as they are)
            seen = folder / plan
            if lines:
                try:
                    (folder / "deepy").mkdir(exist_ok=True)
                    seen = plan_for_reading(folder / plan, folder / "deepy" / f"house_plan_{index + 1}_lines.png")
                except Exception:
                    traceback.print_exc()
                    seen = folder / plan
            reply = ask(request, [str(seen)] + legend_media, 0, f"Deepy is reading plan {index + 1} of {count}")
            if reply is None:
                return None
            keep_reply(f"house_plan_{index + 1}.txt", reply)
            raw = parse_house(reply)
            if raw is not None and walls is not None:
                # v144: the rooms alone, put on the walls, tell how far off Deepy's coordinates of the whole plan are; the furniture
                # and the doors and windows it read there are carried the same way
                try:
                    probe = house_from_boxes(json.loads(json.dumps({**raw, "items": [], "openings": []})), size, walls)
                    if probe.get("fit") and any(probe["fit"].values()):
                        raw = fit_whole_reading(raw, probe["fit"], size)
                        print(f"[Previs 3D] Plan {index + 1}: Deepy's whole-plan positions carried onto the drawing (x {probe['fit'].get('x')}, y {probe['fit'].get('y')})")
                except Exception:  # as read
                    traceback.print_exc()
            if raw is not None and tiles:
                # v127: the furniture read again on enlarged parts of the plan, where Deepy can see chairs, stools and fixtures
                found = []
                (folder / "deepy").mkdir(exist_ok=True)
                with _Image.open(seen) as picture:
                    whole = picture.convert("RGB")
                for number, tile in enumerate(tiles, 1):
                    part = folder / "deepy" / f"house_plan_{index + 1}_part_{number}.png"
                    whole.crop(tile).save(part)
                    legend_note = " Pictures 2 and 3 are legends of plan symbols (not part of the home)." if len(legend_media) > 1 else (
                        " Picture 2 is a legend of plan symbols (not part of the home)." if legend_media else "")
                    answer = ask(ZOOM_PROMPT.replace("{legend}", legend_note), [str(part)] + legend_media, number,
                                 f"Deepy is looking closer at part {number} of {len(tiles)} of plan {index + 1}")
                    if answer is None:
                        return None
                    keep_reply(f"house_plan_{index + 1}_part_{number}.txt", answer)
                    data = parse_items(answer)
                    for entry in (data or {}).get("items") or []:
                        if isinstance(entry, dict) and isinstance(entry.get("box"), (list, tuple)) and len(entry["box"]) >= 4:
                            found.append((entry, tile))
                before = len(raw.get("items") or [])
                raw["items"] = merge_zoomed_items(raw.get("items") or [], found, whole.size)
                print(f"[Previs 3D] Plan {index + 1} looked at closer in {len(tiles)} parts: {before} -> {len(raw['items'])} pieces")
            house = interpret(raw)
            if phase == "rooms":  # v146: the first pass is the building alone (its stairs and columns stay: they are part of it)
                house["items"] = [item for item in house["items"] if item.get("shape") in PLAN_SPECIAL]
            if not house["rooms"]:
                raise RuntimeError(f"Deepy did not write the rooms of plan {index + 1}. Its answer is kept in the set's folder, under deepy/house_plan_{index + 1}.txt.")
            if check and house.get("plan_image"):
                # v121: a second look, as an architect checks a drawing: what was read, drawn over the plan, compared with the plan
                drawn = folder / "deepy" / f"house_plan_{index + 1}_check.png"
                try:
                    (folder / "deepy").mkdir(exist_ok=True)
                    draw_house_over_plan(seen, house, drawn)
                    reading = json.dumps(house_in_thousandths(house, raw), ensure_ascii=False)
                    legend_note = (" Pictures 3 and 4 are the legends of symbols." if len(legend_media) > 1 else " Picture 3 is the legend of symbols.") if legend_media else ""
                    second = ask(CHECK_PROMPT.replace("{reading}", reading).replace("{legend}", legend_note).replace("{language}", words) + user_notes,
                                 [str(seen), str(drawn)] + legend_media, passes - 1, f"Deepy is checking plan {index + 1} of {count}")
                except Exception:  # the first reading stands
                    traceback.print_exc()
                    second = ""
                if second is None:
                    return None
                if second:
                    keep_reply(f"house_plan_{index + 1}_checked.txt", second)
                    try:
                        checked = interpret(parse_house(second))
                    except Exception:  # (a reading with no size left, say) the first one stands
                        traceback.print_exc()
                        checked = tidy_house(None)
                    first_score, checked_score = reading_score(house, layers), reading_score(checked, layers)
                    print(f"[Previs 3D] Plan {index + 1}: first reading scores {first_score}, the checked one {checked_score}")
                    if checked_score < first_score - 0.2:  # v136 (v138: only when far worse; the user found v133's way, the second look
                        # winning, better): the first stands, with the pieces
                        # the second look added (where the first has none)
                        extra = [item for item in checked["items"] if not any(box_overlap(item, other) > 0.3 for other in house["items"])]
                        house = drop_outside_items({**house, "items": house["items"] + extra}, layers=layers)
                        print(f"[Previs 3D] Plan {index + 1}: the first reading is kept, with {len(extra)} pieces from the second look")
                    elif len(checked["rooms"]) >= max(1, int(0.7 * len(house["rooms"]))):
                        checked["storey"] = checked.get("storey") or house.get("storey", "")
                        if tiles:  # v127: the check sees the whole plan made small: what the enlarged parts found and it left out stays
                            checked["items"] = checked["items"] + [item for item in house["items"] if not any(
                                box_overlap(item, other) > 0.3 or (same_family(item.get("shape"), other.get("shape")) and math.hypot(
                                    item["x"] + item["width"] / 2 - other["x"] - other["width"] / 2,
                                    item["z"] + item["depth"] / 2 - other["z"] - other["depth"] / 2) <= 1.0) for other in checked["items"])]
                            checked = drop_outside_items(checked, layers=layers)
                        if phase == "rooms":
                            checked["items"] = [item for item in checked["items"] if item.get("shape") in PLAN_SPECIAL]
                        print(f"[Previs 3D] Plan {index + 1} checked: {len(house['rooms'])} -> {len(checked['rooms'])} rooms, "
                              f"{len(house['openings'])} -> {len(checked['openings'])} doors and windows, {len(house['items'])} -> {len(checked['items'])} pieces")
                        house = checked
                    else:
                        print(f"[Previs 3D] Plan {index + 1}: the check lost rooms; the first reading is kept")
            return house

        def storey_word(level: int) -> str:
            catalan = str(language or "en").startswith("ca")
            if level < 0:
                return ("soterrani" if catalan else "basement") if level == -1 else (f"soterrani {-level}" if catalan else f"basement {-level}")
            if level == 0:
                return "planta baixa" if catalan else "ground floor"
            return f"planta {level}" if catalan else f"floor {level}"

        shared_offset: dict[str, tuple[float, float]] = {}  # v174: the offset of the first storey of a designed house, for all of them

        def place_floor(scene: dict[str, Any], floor: dict[str, Any], taken: set[str]) -> tuple[dict[str, Any], list[str], int]:
            level, plan, house = floor["level"], floor["plan"], json.loads(json.dumps(floor["house"]))
            # a name another storey already has gets its storey after it ("Bath (ground floor)"): rooms are found by name
            for room in house["rooms"]:
                if room["room"].casefold() in taken:
                    room["room"] = f"{room['room']} ({storey_word(level)})"
                taken.add(room["room"].casefold())
            elevation = next((entry.get("elevation", 3.0 * level) for entry in scene.get("levels") or [] if entry.get("id") == level), 3.0 * level)
            rooms = house_rooms(house)
            names = {room["room"] for room in rooms}
            x0 = min(room["centre"][0] - room["spec"]["room"]["width"] / 2 for room in rooms)
            x1 = max(room["centre"][0] + room["spec"]["room"]["width"] / 2 for room in rooms)
            z0 = min(room["centre"][1] - room["spec"]["room"]["depth"] / 2 for room in rooms)
            z1 = max(room["centre"][1] + room["spec"]["room"]["depth"] / 2 for room in rooms)
            here = lambda item: (item.get("level") or 0) == level  # noqa: E731
            old = [item for item in scene["objects"] if item.get("room") in names and here(item)]
            others = [item for item in scene["objects"] if item.get("room") not in names and here(item) and not item.get("house_floor")
                      and item["type"] not in ("plane", "scan") and item.get("position")]
            if old:
                xs = [float(item["position"][0]) for item in old]
                zs = [float(item["position"][2]) for item in old]
                offset = ((min(xs) + max(xs)) / 2 - (x0 + x1) / 2, (min(zs) + max(zs)) / 2 - (z0 + z1) / 2)
            elif others:
                right = max(float(item["position"][0]) + float((item.get("size") or {}).get("w") or 0) / 2 for item in others)
                offset = (right + 1.5 - x0, -(z0 + z1) / 2)
            else:  # every storey centred on the same point: one above the other
                # v156: centred on the house itself, not on its terrace, pool or garden: the upper storey stands over the house, and the
                # ground floor's outdoor spaces stay out beside it
                indoor = [room for room in rooms if not (room["spec"].get("outdoor") or room["spec"].get("void")) and not OUTDOOR_NAME.search(room["room"])] or rooms
                ix0 = min(room["centre"][0] - room["spec"]["room"]["width"] / 2 for room in indoor)
                ix1 = max(room["centre"][0] + room["spec"]["room"]["width"] / 2 for room in indoor)
                iz0 = min(room["centre"][1] - room["spec"]["room"]["depth"] / 2 for room in indoor)
                iz1 = max(room["centre"][1] + room["spec"]["room"]["depth"] / 2 for room in indoor)
                offset = (-(ix0 + ix1) / 2, -(iz0 + iz1) / 2)
                if house.get("shared_origin"):  # v174: a designed house keeps how its storeys sit (the upper one set back, as in the photo)
                    offset = shared_offset.setdefault("offset", offset)
            objects = [item for item in scene["objects"] if not (item.get("room") in names and here(item))]
            # v162: the slab fills from the top of the walls below to this floor, whatever the storeys' heights
            tops = [float(item["position"][1]) + float((item.get("size") or {}).get("h") or 0) for item in objects
                    if (item.get("level") or 0) == level - 1 and item.get("type") == "box" and item.get("position")
                    and re.match(r"paret", str(item.get("name") or ""), re.I)]
            slab_height = min(1.5, max(0.0, elevation - max(tops))) if tops else SLAB
            cameras = list(scene["cameras"])
            (folder / "rooms").mkdir(exist_ok=True)
            count = 0
            for room in rooms:
                built = room_objects(room["spec"], not room["spec"]["items"])  # v111: with the plan's furniture, if it has any
                prefix = room_prefix(room["room"])
                cx, cz = room["centre"][0] + offset[0], room["centre"][1] + offset[1]
                lift = float(room["spec"].get("floor_level") or 0.0)  # v124: a room a few steps up or down
                for index, item in enumerate(item for item in built["objects"] if isinstance(item, dict)):
                    position = item.get("position") or [0, 0, 0]
                    part = bool(item.get("spec_wall") or item.get("plan_landing") or item.get("plan_column") or item.get("plan_stairs")
                                or item.get("type") in ("plane", "stairs"))
                    objects.append({**item, "id": f"{prefix}_{index}_{uuid.uuid4().hex[:4]}", "room": room["room"], "level": level,
                                    "position": [round(float(position[0]) + cx, 3), round(float(position[1]) + elevation + lift, 3), round(float(position[2]) + cz, 3)],
                                    **({"house_part": True} if part else {})})
                    count += 1
                # v162: an upper storey stands on its floor slab (the 0.3 m between the ceiling below and this floor): without it the house
                # showed a gap all round between the storeys
                spec_room = room["spec"]["room"]
                if level > 0 and not (room["spec"].get("outdoor") or room["spec"].get("void")) and slab_height > 0.02:
                    wall = WALL_THICKNESS
                    objects.append({"id": f"{prefix}_slab_{uuid.uuid4().hex[:4]}", "type": "box", "shape": "box", "name": f"Forjat ({room['room']})",
                                    "room": room["room"], "level": level, "house_part": True,
                                    "position": [round(cx, 3), round(elevation - slab_height, 3), round(cz, 3)], "rotation": [0, 0, 0], "scale": [1, 1, 1],
                                    "size": {"w": round(float(spec_room["width"]) + 2 * wall, 3), "h": round(slab_height, 3), "d": round(float(spec_room["depth"]) + 2 * wall, 3)}})
                depth = room["spec"]["room"]["depth"]
                camera_id = f"cam_{prefix}"
                if camera_id not in {camera.get("id") for camera in cameras}:
                    cameras.append({"id": camera_id, "name": room["room"], "position": [round(cx, 3), round(elevation + 1.5, 3), round(cz + depth / 2 - 0.3, 3)],
                                    "target": [round(cx, 3), round(elevation + 1.2, 3), round(cz - depth / 2, 3)], "lens": 24, "roll": 0})
                record = {"room": room["room"], "level": level, "walls_only": not room["spec"]["items"], "elevation": elevation + lift, "offset": [cx, cz], "pictures": [],
                          "plan": plan or "", "spec": room["spec"], "views": [], "house": True}
                (folder / "rooms" / f"{prefix}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            span = max(x1 - x0, z1 - z0, 4.0)
            middle = [round(offset[0] + (x0 + x1) / 2, 3), elevation, round(offset[1] + (z0 + z1) / 2, 3)]
            plan_id = "cam_house_plan" if level == 0 else f"cam_house_plan_{level}".replace("-", "m")
            cameras = [camera for camera in cameras if camera.get("id") != plan_id]
            cameras.append({"id": plan_id, "name": f"House plan ({storey_word(level)})", "position": [middle[0], round(elevation + span * 1.25 + 1.0, 3), round(middle[2] + 0.02, 3)],
                            "target": middle, "lens": 24, "roll": 0, "plate": plan or "", "plate_opacity": 0.35})
            sheets = [sheet for sheet in scene.get("plan_sheets") or [] if sheet.get("level") != level]
            image = house.get("plan_image") or {}
            if plan and image.get("metres_per_pixel"):  # v112: the plan itself on the floor, where its rooms are
                mpp = float(image["metres_per_pixel"])
                width, depth = image["width"] * mpp, image["height"] * mpp
                sheets.append({"level": level, "plan": plan, "x": round(offset[0] + width / 2, 3), "z": round(offset[1] + depth / 2, 3),
                               "width": round(width, 3), "depth": round(depth, 3), "elevation": elevation})
            floor["_placed"] = {"offset": [round(float(offset[0]), 4), round(float(offset[1]), 4)], "names": sorted(names)}  # v205
            return {**scene, "objects": objects, "cameras": cameras, "plan_sheets": sheets}, sorted(names), count

        def build(job: Job, floors: list[dict[str, Any]]) -> dict[str, Any]:
            job.update(text="Building the rooms", progress=0.92)
            scene = self.store.get(scene_id)
            levels = {entry.get("id"): entry for entry in scene.get("levels") or []}
            # a new storey gets its name and its elevation: on top of the ones below it (their ceiling height and a 0.3 m floor between),
            # or under the ground floor for a basement; storeys already in the set keep theirs
            height_of = {floor["level"]: float(floor["house"].get("height") or 2.6) for floor in floors}
            slab = SLAB
            for floor in sorted(floors, key=lambda entry: abs(entry["level"])):
                level = floor["level"]
                if level in levels:
                    continue
                if level > 0:
                    below = levels.get(level - 1, {"elevation": 3.0 * (level - 1)})
                    elevation = float(below.get("elevation", 3.0 * (level - 1))) + height_of.get(level - 1, 2.7) + slab
                elif level < 0:
                    above = levels.get(level + 1, {"elevation": 3.0 * (level + 1)})
                    elevation = float(above.get("elevation", 3.0 * (level + 1))) - height_of.get(level, 2.6) - slab
                else:
                    elevation = 0.0
                levels[level] = {"id": level, "name": storey_word(level).capitalize(), "elevation": round(elevation, 3)}
            scene = {**scene, "levels": [levels[key] for key in sorted(levels)]}
            taken: set[str] = set()
            all_names, count = [], 0
            # v125: what each storey's stairs need from the one above: the rise to its floor and where they arrive (its DN flights), in
            # this storey's metres (storeys are laid centred on one another)
            def middle(house):
                rooms = house.get("rooms") or []
                if not rooms:
                    return (0.0, 0.0)
                return ((min(r["x"] for r in rooms) + max(r["x"] + r["width"] for r in rooms)) / 2, (min(r["z"] for r in rooms) + max(r["z"] + r["depth"] for r in rooms)) / 2)
            by_level = {floor["level"]: floor for floor in floors}
            for floor in floors:
                above_level = next((value for value in sorted(levels) if value > floor["level"]), None)
                if above_level is None:
                    continue
                floor["house"]["_rise"] = float(levels[above_level]["elevation"]) - float(levels[floor["level"]]["elevation"])
                if above_level in by_level:
                    upper = by_level[above_level]["house"]
                    here, there = middle(floor["house"]), middle(upper)
                    floor["house"]["_arrivals"] = [(item["x"] + item["width"] / 2 - there[0] + here[0], item["z"] + item["depth"] / 2 - there[1] + here[1])
                                                   for item in upper.get("items") or [] if item.get("shape") == "stairs_down"]
            for floor in sorted(floors, key=lambda entry: (entry["level"] != 0, entry["level"])):  # the ground floor keeps the plain names
                scene, names, added = place_floor(scene, floor, taken)
                all_names += names
                count += added
            scene = {**scene, "objects": cut_stair_holes(scene["objects"])}  # v124
            ground = 0 if any(floor["level"] == 0 for floor in floors) else floors[0]["level"]
            camera = "cam_house_plan" if ground == 0 else f"cam_house_plan_{ground}".replace("-", "m")
            saved = self.store.save(scene_id, {**scene, "active_camera": camera}, author="deepy")
            try:  # v166: the narrow strips the plan left between two rooms (a wardrobe, a duct), solid: no hole in the façade
                if self.close_gaps(scene_id)["added"]:
                    saved = self.store.get(scene_id)
            except (OSError, ValueError, KeyError) as error:
                print(f"[Previs 3D] Could not close the gaps between rooms: {error}")
            keep_reply("house_built.json", json.dumps(floors, ensure_ascii=False, indent=1))
            layers = []  # v205: what was built, on Photoshop layers over each plan, to put right and bring back
            for floor in floors:
                try:
                    made = self._house_layers(scene_id, floor)
                except (OSError, ValueError, KeyError, TypeError) as error:
                    print(f"[Previs 3D] Could not write the Photoshop files of storey {floor.get('level')}: {error}")
                    made = None
                if made:
                    layers.append(made)
            return {"revision": saved["revision"], "house": True, "rooms": all_names, "count": count, "camera": camera,
                    "storeys": sorted({floor["level"] for floor in floors}), "layers": layers}

        def work(job: Job):
            if given is not None:
                return build(job, given)
            floors = []
            for index, entry in enumerate(plans):
                house = read(job, entry["plan"], index, len(plans))
                if house is None:
                    return None
                floors.append({"level": entry.get("level"), "plan": entry["plan"], "house": house})
            # storeys the user left to Deepy: what it read ("basement", "ground", "upper"...), else the next free one
            words = {"basement": -1, "cellar": -1, "lower": -1, "ground": 0, "main": 0, "first": 0, "upper": 1, "second": 1, "third": 2, "attic": 2}
            used = {floor["level"] for floor in floors if floor["level"] is not None}
            for floor in floors:
                if floor["level"] is not None:
                    continue
                guess = next((value for key, value in words.items() if key in floor["house"].get("storey", "")), None)
                if guess is None or guess in used:
                    guess = next(level for level in [0, 1, 2, 3, -1, -2] if level not in used)
                floor["level"] = guess
                used.add(guess)
            if look_only:
                return {"house_look": True, "floors": floors, "phase": phase or "all"}
            return build(job, floors)

        return self._start("build", scene_id, "House from plans", work)

    def furnish_house_from_plan(self, scene_id: str, floors_json: str, notes: str = "", language: str = "en", legend: bool = True,
                                lines: bool = True, use_furniture: bool = True) -> dict[str, Any]:
        """v146, the second pass (the user's idea: first the walls and the rooms, checked; then the furniture): the storeys as the user
        confirmed them in the review, and Deepy reading only the furniture, part by part on the enlarged plan (where it sees chairs and
        fixtures), with the detector if there is one. The rooms, doors and windows are not touched: the pieces go into them; what lands
        outside the building is left out if it is never outside (v144). Then the same review opens, with the furniture."""
        folder = self.store.folder(scene_id)
        try:
            raw = json.loads(floors_json or "[]")
        except ValueError as error:
            raise ValueError(f"The house table cannot be read: {error}") from error
        floors = []
        for entry in raw if isinstance(raw, list) else []:
            if isinstance(entry, dict):
                house = tidy_house(entry.get("house"))
                plan = str(entry.get("plan") or "")
                if house["rooms"] and plan and (folder / plan).is_file() and house.get("plan_image"):
                    floors.append({"level": int(entry.get("level") or 0), "plan": plan, "house": house})
        if not floors:
            raise ValueError("No storey has its plan and its rooms: read the plans again.")

        def keep_reply(name: str, text: str) -> None:
            try:
                (folder / "deepy").mkdir(exist_ok=True)
                (folder / "deepy" / name).write_text(text, encoding="utf-8")
            except OSError:
                pass

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            legend_words, legend_media = plan_legend(legend)
            legend_note = " Pictures 2 and 3 are legends of plan symbols (not part of the home)." if len(legend_media) > 1 else (
                " Picture 2 is a legend of plan symbols (not part of the home)." if legend_media else "")
            user_notes = f" The user's notes about the plan: {notes.strip()}" if notes.strip() else ""
            from PIL import Image
            out = []
            for number, floor in enumerate(floors, 1):
                house, plan = floor["house"], folder / floor["plan"]
                seen = plan
                if lines:
                    try:
                        (folder / "deepy").mkdir(exist_ok=True)
                        seen = plan_for_reading(plan, folder / "deepy" / f"house_furniture_{number}_lines.png")
                    except Exception:
                        traceback.print_exc()
                        seen = plan
                with Image.open(seen) as picture:
                    whole = picture.convert("RGB")
                size = whole.size
                tiles = plan_tiles(*size) or [(0, 0, size[0], size[1])]
                low, high = (number - 1) / len(floors), number / len(floors)
                found = []
                for part, tile in enumerate(tiles, 1):
                    path = folder / "deepy" / f"house_furniture_{number}_part_{part}.png"
                    whole.crop(tile).save(path)
                    job.update(text=f"Deepy is reading the furniture: part {part} of {len(tiles)} of plan {number}",
                               progress=low + (high - low) * (part - 1) / len(tiles))
                    with deepy_ask(client, ZOOM_PROMPT.replace("{legend}", legend_note + user_notes), media=[str(path)] + legend_media,
                                    workspace="temporary", title=unique_title("Previs 3D - furniture from a plan"),
                                    instructions=LOOK_ONCE + " Answer with the JSON alone.") as deepy_job:
                        job.handle = deepy_job
                        for _event in deepy_job.events():
                            pass
                        result = deepy_job.result()
                        job.handle = None
                    if result.status == "cancelled" or job.cancelled:
                        job.cancelled = True
                        return None
                    if result.status == "error":
                        raise RuntimeError(result.error or "Deepy stopped on an error.")
                    answer = str(result.reply or result.text or "")
                    keep_reply(f"house_furniture_{number}_part_{part}.txt", answer)
                    for entry in (parse_items(answer) or {}).get("items") or []:
                        if isinstance(entry, dict) and isinstance(entry.get("box"), (list, tuple)) and len(entry["box"]) >= 4:
                            found.append((entry, tile))
                raw_items = merge_zoomed_items([], found, size)
                mpp = float(house["plan_image"]["metres_per_pixel"])
                scale = mpp * float(house["plan_image"].get("width") or size[0]) / size[0]  # metres per pixel of this picture
                converted = []
                for item in raw_items:
                    l, t, r, b = (float(value) for value in item["box"][:4])
                    converted.append({"what": item.get("what") or item.get("shape") or "", "shape": item.get("shape") or "",
                                      "faces": item.get("faces") or "down",
                                      "x": l / 1000 * size[0] * scale, "z": t / 1000 * size[1] * scale,
                                      "width": (r - l) / 1000 * size[0] * scale, "depth": (b - t) / 1000 * size[1] * scale,
                                      **({"steps": item["steps"]} if item.get("steps") is not None else {})})
                # the building's own stairs and columns, as confirmed, stay; the new reading adds the furniture
                kept = [item for item in house.get("items") or [] if item.get("shape") in PLAN_SPECIAL]
                if kept:
                    converted = [item for item in converted if item.get("shape") not in STAIR_SHAPES]
                furnished = tidy_house({**house, "items": kept + converted})
                for key in ("plan_image", "joins"):
                    if house.get(key) is not None:
                        furnished[key] = house[key]
                if use_furniture:
                    detected = furniture_detect(plan)
                    if detected:
                        furnished = merge_furniture(furnished, detected)
                try:
                    layers = plan_layers(plan)
                except Exception:
                    traceback.print_exc()
                    layers = None
                furnished = face_furniture(orient_items(drop_outside_items(furnished, layers=layers)))
                print(f"[Previs 3D] Plan {number}: furniture read on {len(tiles)} parts: {len(furnished['items'])} pieces in the confirmed rooms")
                out.append({**floor, "house": furnished})
            return {"house_look": True, "floors": out, "phase": "furniture"}

        return self._start("build", scene_id, "Furniture from the plans", work)

    DESIGN_FROM_PICTURE = (
        "\n\nPicture 1 is the house to design after: a photo of it from outside{more}. Make the home like it: as many storeys as it "
        "has, each storey's outline as wide and as deep as the photo shows it, judged from things of known size (a door 2.1 m high, a "
        "storey about 3 m, a sun lounger 2 m long); an upper storey smaller than the one below it where the photo shows it so, standing "
        "where the photo shows it on the storey below (flush with its back, set back from the garden side, sticking out over a porch: in "
        "the same x and z, every storey in one frame of metres, so that the storeys lie over each other as in the photo); the big glass, "
        "the sliding doors and the windows on the walls where the photo shows them, as wide as they look; the terrace, the pool, the "
        "garden and what stands on them where the photo shows them (a pool is an item of shape \"pool\" on the terrace or the garden, "
        "a tree \"tree\", a shrub \"shrub\"). The rooms inside are yours to lay out, as a designer would, behind those walls and windows.")

    def design_house(self, scene_id: str, brief: str, language: str = "en", references: list[str] | None = None) -> dict[str, Any]:
        """v133: a home designed by Deepy from the user's words ("a modern house with three bedrooms, two bathrooms, a terrace, the
        kitchen with the dining room and a garage"): its rooms, doors, windows and furniture in metres for each storey, drawn as plans,
        and shown in the house review (to change anything) before it is built, as a house read from plans is."""
        brief = str(brief or "").strip()
        folder = self.store.folder(scene_id)
        references = [path for path in references or [] if (folder / path).is_file()]
        if not brief and not references:
            raise ValueError("Write the home you want, or add a photo of a house like it.")
        brief = brief or "A home like the one in the photo."
        words = {"ca": "Catalan", "es": "Spanish"}.get(str(language or "en")[:2], "English")

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            job.update(text="Deepy is designing the home", progress=0.05)
            request = DESIGN_PROMPT.replace("{language}", words) + f"\n\nThe home: {brief}"
            if references:  # v174: a house like the one in the photo (the user: «following this façade, can you build a house like it?»)
                more = f", and pictures 2 to {len(references)} more of it" if len(references) > 1 else ""
                request += self.DESIGN_FROM_PICTURE.replace("{more}", more)
                (folder / "deepy").mkdir(exist_ok=True)
                (folder / "deepy" / "house_design_request.txt").write_text(request, encoding="utf-8")
            with deepy_ask(client, request, media=[str(folder / path) for path in references] or None, workspace="temporary",
                            title=unique_title("Previs 3D - home design"), instructions="Answer with the JSON alone.") as deepy_job:
                job.handle = deepy_job
                for event in deepy_job.events():
                    if event.kind == "started":
                        job.update(text="Deepy is designing the home", progress=0.4)
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return None
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            reply = str(result.reply or result.text or "")
            (folder / "deepy").mkdir(exist_ok=True)
            (folder / "deepy" / "house_design.txt").write_text(reply, encoding="utf-8")
            job.update(text="Drawing the plans", progress=0.85)
            return {"house_look": True, "floors": self._designed_floors(scene_id, reply), "references": references}

        return self._start("build", scene_id, "Home from a description", work)

    def house_from_photos(self, scene_id: str, photos: list[dict[str, str]], notes: str = "", language: str = "en") -> dict[str, Any]:
        """v150 (the user's request): the floor plan of a real home from photos of it (20 or more). Deepy looks at each photo alone and
        says what it shows (the room, its rough size, what is on each wall, its doors and windows and where they lead, the furniture,
        what tells it apart); then, from all of that in words, draws one plan that agrees with every photo, in the design's JSON. The
        same plans and house review follow as for a designed home. photos: [{"photo": path in the set, "caption": the user's words}]."""
        folder = self.store.folder(scene_id)
        photos = [entry for entry in photos if entry.get("photo") and (folder / entry["photo"]).is_file()]
        if not photos:
            raise ValueError("Add the photos of the home.")
        words = {"ca": "Catalan", "es": "Spanish"}.get(str(language or "en")[:2], "English")

        def ask(job: Job, client: Any, text: str, media: list[str], title: str, instructions: str) -> str | None:
            with deepy_ask(client, text, media=media, workspace="temporary", title=unique_title(title), instructions=instructions) as deepy_job:
                job.handle = deepy_job
                for _event in deepy_job.events():
                    pass
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled" or job.cancelled:
                job.cancelled = True
                return None
            if result.status == "error":
                raise RuntimeError(result.error or "Deepy stopped on an error.")
            return str(result.reply or result.text or "")

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            (folder / "deepy").mkdir(exist_ok=True)
            seen = []
            for number, entry in enumerate(photos, 1):
                job.update(text=f"Deepy is looking at photo {number} of {len(photos)}", progress=0.8 * (number - 1) / len(photos))
                caption = str(entry.get("caption") or "").strip()
                user = f"The user says this photo shows: {caption}. " if caption else ""
                answer = ask(job, client, PHOTO_ROOM_PROMPT.replace("{user}", user), [str(folder / entry["photo"])],
                             "Previs 3D - a home from photos", LOOK_ONCE + " Answer with the JSON alone.")
                if answer is None:
                    return None
                (folder / "deepy" / f"house_photo_{number}.txt").write_text(answer, encoding="utf-8")
                data = None
                text = loose_json(answer)
                start = text.find("{")
                if start != -1:
                    try:
                        data, _ = json.JSONDecoder().raw_decode(text[start:])
                    except json.JSONDecodeError:
                        data = None
                said = json.dumps(data, ensure_ascii=False) if isinstance(data, dict) else answer.strip()[:1500]
                seen.append(f"Photo {number}" + (f" (the user says: {caption})" if caption else "") + f": {said}")
                print(f"[Previs 3D] Home from photos: photo {number}: {data.get('room') if isinstance(data, dict) else 'not read'}")
            # v151: a whole home with its furniture does not fit in one answer (Deepy stops at 8,192 tokens and the user's plan of 21
            # photos came back cut): first the layout alone, with the photos of each room; then each room's furniture, one short answer each
            job.update(text="Deepy is drawing the plan from what the photos show", progress=0.8)
            rules = DESIGN_PROMPT.split(":\n", 1)[1].split(" Furnish every room as a designer would", 1)[0]
            request = (PLAN_FROM_PHOTOS_INTRO.replace("{count}", str(len(photos))) + rules + f" Name the rooms in {words}."
                       + PLAN_FROM_PHOTOS_RULES + PLAN_LAYOUT_ONLY
                       + (f"\n\nThe user's notes about the home: {notes.strip()}" if notes.strip() else "")
                       + "\n\nWhat the photos show:\n" + "\n".join(seen))
            (folder / "deepy" / "house_from_photos_request.txt").write_text(request, encoding="utf-8")
            reply = ask(job, client, request, [], "Previs 3D - plan from photos", "Answer with the JSON alone. Do not call any tool.")
            if reply is None:
                return None
            (folder / "deepy" / "house_layout.txt").write_text(reply, encoding="utf-8")
            data = design_data(reply)
            if data is None:
                raise RuntimeError("Deepy did not write the plan. Try again; its answer is kept in the set's folder, under deepy/house_layout.txt.")
            storeys = data.get("floors") if isinstance(data.get("floors"), list) else [data]
            rooms = [(storey, room) for storey in storeys if isinstance(storey, dict) for room in storey.get("rooms") or []
                     if isinstance(room, dict) and room.get("room")]
            for number, (storey, room) in enumerate(rooms, 1):
                job.update(text=f"Deepy is furnishing room {number} of {len(rooms)}", progress=0.85 + 0.13 * (number - 1) / max(1, len(rooms)))
                try:
                    x0, z0 = float(room.get("x") or 0), float(room.get("z") or 0)
                    width, depth = float(room.get("width") or 0), float(room.get("depth") or 0)
                except (TypeError, ValueError):
                    continue
                if width <= 0 or depth <= 0 or room.get("outdoor"):
                    continue
                shown = []
                for value in room.get("photos") or []:
                    try:
                        index = int(value) - 1
                    except (TypeError, ValueError):
                        continue
                    if 0 <= index < len(seen):
                        shown.append(seen[index])
                if not shown:
                    continue  # no photo of it: left empty (the review can add pieces)
                doors = []
                for opening in storey.get("openings") or []:
                    try:
                        ox, oz = float(opening.get("x")) - x0, float(opening.get("z")) - z0
                    except (TypeError, ValueError, AttributeError):
                        continue
                    if -0.3 <= ox <= width + 0.3 and -0.3 <= oz <= depth + 0.3:
                        side = min((abs(oz), "top"), (abs(oz - depth), "bottom"), (abs(ox), "left"), (abs(ox - width), "right"))[1]
                        doors.append(f"{opening.get('kind', 'door')} on the {side} wall at x {ox:.1f}, z {oz:.1f}")
                ask_room = (ROOM_FURNITURE_PROMPT.replace("{room}", str(room["room"])).replace("{width}", f"{width:.1f}")
                            .replace("{depth}", f"{depth:.1f}").replace("{openings}", "; ".join(doors) or "none known")
                            .replace("{seen}", "\n".join(shown)).replace("{language}", words))
                answer = ask(job, client, ask_room, [], "Previs 3D - furnishing a room", "Answer with the JSON alone. Do not call any tool.")
                if answer is None:
                    return None
                (folder / "deepy" / f"house_room_{number}.txt").write_text(answer, encoding="utf-8")
                found = close_cut_json(answer) or {}
                items = storey.setdefault("items", [])
                for item in found.get("items") or []:
                    if not isinstance(item, dict):
                        continue
                    try:
                        item = {**item, "x": x0 + float(item.get("x") or 0), "z": z0 + float(item.get("z") or 0)}
                    except (TypeError, ValueError):
                        continue
                    items.append(item)
            whole = json.dumps({"floors": storeys}, ensure_ascii=False)
            (folder / "deepy" / "house_design.txt").write_text(whole, encoding="utf-8")
            job.update(text="Drawing the plans", progress=0.98)
            return {"house_look": True, "floors": self._designed_floors(scene_id, whole)}

        return self._start("build", scene_id, "Home from photos", work)

    def _designed_floors(self, scene_id: str, reply: str) -> list[dict[str, Any]]:
        """v133: Deepy's design (its JSON) as the storeys the house review shows: tidied, the walls it meant to share made to meet, its
        open spaces kept, each storey drawn as a plan in the set (one origin and scale for all, so that they lie over one another)."""
        folder = self.store.folder(scene_id)
        data = design_data(reply)
        if data is None:
            raise RuntimeError("Deepy did not write the design. Try again; its answer is kept in the set's folder, under deepy/house_design.txt.")
        storeys = data.get("floors") if isinstance(data.get("floors"), list) else [data]
        words = {"basement": -1, "cellar": -1, "lower": -1, "ground": 0, "main": 0, "first": 0, "upper": 1, "second": 1, "third": 2, "attic": 2}
        houses, used = [], set()
        for entry in storeys:
            if not isinstance(entry, dict):
                continue
            house = tidy_house(entry)
            if not house["rooms"]:
                continue
            house["shared_origin"] = True  # v174: the storeys of a design lie in one frame
            house["rooms"] = snap_touching(house["rooms"])
            names = {room["room"] for room in house["rooms"]}
            house["joins"] = [{"a": str(pair[0]), "b": str(pair[1]), "open": True} for pair in entry.get("open") or []
                              if isinstance(pair, (list, tuple)) and len(pair) == 2 and str(pair[0]) in names and str(pair[1]) in names]
            house = face_furniture(house)
            storey = str(entry.get("storey") or "").strip().casefold()
            level = next((value for key, value in words.items() if key in storey), None)
            if level is None or level in used:
                level = next(value for value in [0, 1, 2, 3, -1, -2] if value not in used)
            used.add(level)
            house["storey"] = storey
            houses.append((level, house))
        if not houses:
            raise RuntimeError("Deepy's design has no rooms. Try again, saying a little more.")
        every = [room for _, house in houses for room in house["rooms"]]
        ox, oz = min(room["x"] for room in every) - 1.0, min(room["z"] for room in every) - 1.0
        x1, z1 = max(room["x"] + room["width"] for room in every) + 1.0, max(room["z"] + room["depth"] for room in every) + 1.0
        per_metre = 60.0
        size = (int((x1 - ox) * per_metre), int((z1 - oz) * per_metre))
        floors = []
        for level, house in sorted(houses, key=lambda entry: entry[0]):
            # the plan's picture is in metres from its corner: the house moved there too
            for group in ("rooms", "openings", "items"):
                for thing in house.get(group) or []:
                    thing["x"], thing["z"] = round(thing["x"] - ox, 3), round(thing["z"] - oz, 3)
            work = folder / "deepy" / f"designed_plan_{level}.png"
            work.parent.mkdir(exist_ok=True)
            draw_designed_plan(house, work, per_metre, (0.0, 0.0), size)
            plan = self.store.keep_file(scene_id, work, "plates", f"designed_plan_{ {-2: 'basement_2', -1: 'basement', 0: 'ground'}.get(level, f'floor_{level}') }.png")
            house["plan_image"] = {"width": size[0], "height": size[1], "metres_per_pixel": round(1 / per_metre, 6)}
            floors.append({"level": level, "plan": plan, "house": house})
        return floors

    def room_at(self, scene_id: str, plan: str, house: dict[str, Any], x: float, z: float, index: int = -1) -> dict[str, Any]:
        """v136: the room the user clicked on the plan, grown from the click to its walls (and up to the other rooms, which stay as they
        are): one click per room puts it where it is drawn, whatever Deepy read. index: the room it replaces (-1: a new one)."""
        folder = self.store.folder(scene_id)
        path = (folder / str(plan)).resolve()
        if ".." in str(plan) or not path.is_file() or folder.resolve() not in path.parents:
            raise ValueError("That plan is not in this scene.")
        house = tidy_house(house)
        image = house.get("plan_image") or {}
        if not image.get("metres_per_pixel"):
            raise ValueError("This storey has no scale read from its plan.")
        layers = plan_layers(path)
        if layers is None:
            raise ValueError("The plan cannot be read.")
        mask, _, factor = layers
        per_metre = factor / float(image["metres_per_pixel"])
        inside = plan_inside(mask, int(1.0 * per_metre)) | (mask > 0).astype(mask.dtype)
        inside = (inside > 0).astype(mask.dtype) & (mask == 0).astype(mask.dtype)
        seed = 0.2 * per_metre
        cx, cz = float(x) * per_metre, float(z) * per_metre
        # only the rooms the user already placed this way stop it (Deepy's misplaced boxes would)
        boxes = [[room["x"] * per_metre, room["z"] * per_metre, (room["x"] + room["width"]) * per_metre, (room["z"] + room["depth"]) * per_metre]
                 for i, room in enumerate(house["rooms"]) if i != index and room.get("placed")]
        boxes.append([cx - seed, cz - seed, cx + seed, cz + seed])
        grown, flags = grow_rooms(mask, inside, boxes, int(0.45 * per_metre), fixed=set(range(len(boxes) - 1)))
        box = list(grown[-1] or [])
        if not box or (box[2] - box[0]) <= 2 * seed + 1 and (box[3] - box[1]) <= 2 * seed + 1:
            raise ValueError("No room there: click inside a room's floor, inside the house.")
        # in an open space it runs on into the next areas: as long as the room it replaces (its size from the plan's writing), from the
        # side that met a placed room, else from the wall nearest the click
        if 0 <= index < len(house["rooms"]):
            room = house["rooms"][index]
            sizes = (room["width"], room["depth"])
            if room.get("written"):  # the plan's own writing (10'-0" x 15'-0"), the way round that fits what was found
                a, b = room["written"]
                gw, gd = (box[2] - box[0]) / per_metre, (box[3] - box[1]) / per_metre
                fit = lambda w, d: abs(min(gw, 1.5 * w) - w) + abs(min(gd, 1.5 * d) - d)  # noqa: E731
                sizes = (a, b) if fit(a, b) <= fit(b, a) else (b, a)
            for axis, current in ((0, sizes[0] * per_metre), (1, sizes[1] * per_metre)):
                lo, hi = box[axis], box[axis + 2]
                if hi - lo <= 1.15 * current:
                    continue
                def met(edge):
                    return any(abs(edge - (other[axis + 2] if edge == lo else other[axis])) <= 3 for other in boxes[:-1])
                click = cx if axis == 0 else cz
                if met(lo) and not met(hi):
                    box[axis + 2] = lo + current
                elif met(hi) and not met(lo):
                    box[axis] = hi - current
                elif click - lo <= hi - click:
                    box[axis + 2] = lo + current
                else:
                    box[axis] = hi - current
        return {"room": {"x": round(box[0] / per_metre, 3), "z": round(box[1] / per_metre, 3),
                         "width": round((box[2] - box[0]) / per_metre, 3), "depth": round((box[3] - box[1]) / per_metre, 3)}}

    def trace_floors(self, scene_id: str, plans: list[dict[str, Any]]) -> dict[str, Any]:
        """v177 (the user: «let me trace the original plan, and you give the walls their standard size»): each plan as an empty storey
        to trace in the house review. Its scale is a first guess (the plan 12 m across its longer side) until the user sets it with the
        «Scale» tool from a wall whose length they know."""
        from PIL import Image
        folder = self.store.folder(scene_id)
        floors = []
        for entry in plans:
            with Image.open(folder / entry["plan"]) as image:
                width, height = image.size
            floors.append({"level": int(entry.get("level") or 0), "plan": entry["plan"],
                           "house": {"height": 2.6, "rooms": [], "openings": [], "items": [], "joins": [], "traced": [],
                                     "plan_image": {"width": width, "height": height, "metres_per_pixel": round(12.0 / max(width, height), 6)}}})
        return {"floors": floors}

    # v181 (the user's idea): the walls drawn by hand on a layer of their own over the plan, built as they are drawn -----------------------

    def drawn_walls_read(self, scene_id: str, source: str) -> dict[str, Any]:
        """A Photoshop file with the walls on a layer («Murs», «Parets», «Walls»...) over the plan, or that layer saved alone as a picture:
        the walls squared up, the gaps between them (windows in an outside wall, doors inside) and a first scale, for the user to check
        before anything is built (drawn_walls_build)."""
        import numpy as np
        from PIL import Image
        from . import drawnwalls, psdlayers
        folder = self.store.folder(scene_id)
        path = self.store.resolve(scene_id, source)
        stem = Path(source).stem
        plan_rel = ""
        plan_rgb = None
        layer_name = ""
        if path.suffix.lower() == ".psd":
            try:
                _size, layers = psdlayers.read_layers(path)
                walls = psdlayers.walls_layer(layers)
            except psdlayers.PsdError as error:
                raise ValueError(f"The Photoshop file could not be read: {error}.") from error
            layer_name = walls["name"]
            rgba = walls["rgba"]
            doors_layer = psdlayers.named_layer(layers, psdlayers.DOOR_LAYER_WORDS)
            windows_layer = psdlayers.named_layer(layers, psdlayers.WINDOW_LAYER_WORDS)
            terrace_layer = psdlayers.named_layer(layers, drawnwalls.TERRACE_WORDS)  # v192
            pool_layer = psdlayers.named_layer(layers, drawnwalls.POOL_WORDS)
            marks = [layer for layer in (doors_layer, windows_layer, terrace_layer, pool_layer) if layer is not None]
            under = [layer for layer in layers if layer is not walls and all(layer is not mark for mark in marks)]
            if under:  # the plan under the walls, as a picture: shown under them, and on the camera looking down
                plan_rel = f"plates/{stem}_plan.png"
                (folder / "plates").mkdir(exist_ok=True)
                plan_rgb = under[0]["rgba"][..., :3]
                Image.fromarray(plan_rgb).save(folder / plan_rel)
            names = [layer["name"] for layer in layers]
        else:
            with Image.open(path) as image:
                rgba = np.array(image.convert("RGBA"))
            names = []
            doors_layer = windows_layer = terrace_layer = pool_layer = None
        try:
            read = drawnwalls.read_drawing(rgba, plan_rgb)
            if doors_layer is not None or windows_layer is not None:  # v184: the user's layers «Portes», «Finestres» say last
                read["gaps"] = drawnwalls.marked_on_layers(read["gaps"], doors_layer and doors_layer["rgba"], windows_layer and windows_layer["rgba"])
            if terrace_layer is not None or pool_layer is not None:  # v192: the deck and the pool, painted or outlined
                from . import facadephoto
                masks = {}
                for key, layer in (("deck", terrace_layer), ("pool", pool_layer)):
                    found = facadephoto.regions(layer and layer["rgba"])
                    masks[key] = np.maximum.reduce(found) if found else None
                read["outdoor"] = drawnwalls.outdoor_boxes(masks["deck"], masks["pool"])
        except ValueError as error:
            raise ValueError(str(error)) from error
        layer_rel = f"plates/{stem}_walls.png"
        (folder / "plates").mkdir(exist_ok=True)
        Image.fromarray(rgba).save(folder / layer_rel)
        house = self._house_record_for(scene_id, read.get("size"))  # v205: the walls' file of a house built from its plans, put right
        if house:
            read = {**read, "metres_per_pixel": float(house["metres_per_pixel"]), "house_level": int(house.get("level") or 0),
                    "house_height": float(house.get("height") or 2.6)}
        return {**read, "source": source, "plan": plan_rel, "layer": layer_rel, "layer_name": layer_name, "layers": names,
                "storeys": self._drawn_storeys(scene_id)}

    def _drawn_storeys(self, scene_id: str) -> list[dict[str, Any]]:
        """v259: the storeys already built from drawn walls: their storey, the drawing's size and scale (the next one is put over them)."""
        found = []
        for path in sorted((self.store.folder(scene_id) / "drawn").glob("level_*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            read = record.get("read") or {}
            found.append({"level": int(record.get("level") or 0), "size": read.get("size"), "extent": read.get("extent"),
                          "metres_per_pixel": record.get("metres_per_pixel"), "from_house": bool(record.get("from_house")),
                          "centre": record.get("centre"), "plan": read.get("plan") or ""})
        return found

    def _house_record_for(self, scene_id: str, size: Any, level: int | None = None) -> dict[str, Any] | None:
        """v205: the storey of a house built from its plans whose plan is this size (its Photoshop file brought back), if just one is."""
        try:
            size = [int(value) for value in (size or [])[:2]]
        except (TypeError, ValueError):
            return None
        found = []
        for path in sorted((self.store.folder(scene_id) / "drawn").glob("level_*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if record.get("from_house") and list((record.get("read") or {}).get("size") or []) == size and (level is None or int(record.get("level") or 0) == level):
                found.append(record)
        return found[0] if len(found) == 1 else None

    def _house_layers(self, scene_id: str, floor: dict[str, Any]) -> dict[str, Any] | None:
        """v205 (the user: «the walls drawn on the plan and the furniture from the plan could be in a house from the plans too: if
        something comes out wrong, put the PSD's layers right»): a storey built from its plan, written back over that plan as two
        Photoshop files: its walls («Murs», «Portes», «Finestres») and its furniture (a layer for each kind), pixel for pixel on the
        drawing. Brought back through «Walls drawn on the plan» or «Furniture from the plan», they take the place of what was built here,
        in the same place: the storey's record says the scale and where the plan lies."""
        import cv2
        from PIL import Image
        from . import furnitureplan, psdlayers
        placed, house, plan = floor.get("_placed") or {}, floor.get("house") or {}, str(floor.get("plan") or "")
        image = house.get("plan_image") or {}
        if not placed or not plan or not image.get("metres_per_pixel"):
            return None
        folder = self.store.folder(scene_id)
        path = (folder / plan).resolve()
        if not path.is_file() or folder.resolve() not in path.parents:
            return None
        with Image.open(path) as picture:
            rgb = np.array(picture.convert("RGB"))
        height, width = rgb.shape[:2]
        mpp = float(image["metres_per_pixel"]) * float(image.get("width") or width) / width  # metres per pixel of the file itself
        level = int(floor.get("level") or 0)
        ox, oz = (float(value) for value in placed["offset"])
        names = set(placed.get("names") or [])
        scene = self.store.get(scene_id)
        elevation = next((float(entry.get("elevation") or 0) for entry in scene.get("levels") or [] if entry.get("id") == level), 0.0)
        storey_height = float(house.get("height") or 2.6)
        built = [item for item in scene["objects"] if (item.get("level") or 0) == level and item.get("position")
                 and (item.get("room") in names or item.get("gap_fill"))]

        def corners(item: dict[str, Any]) -> np.ndarray:
            """Its footprint on the plan, in the plan's pixels: turned as it is turned."""
            size = item.get("size") or {}
            scale = item.get("scale") or [1, 1, 1]
            w = float(size.get("w") or 0) * float(scale[0] if isinstance(scale, list) else 1)
            d = float(size.get("d") or 0) * float(scale[2] if isinstance(scale, list) else 1)
            turn = math.radians(float((item.get("rotation") or [0, 0, 0])[1] or 0))
            ux, uz = math.cos(turn), -math.sin(turn)  # its own x across the plan
            vx, vz = math.sin(turn), math.cos(turn)  # its own z
            x, z = float(item["position"][0]), float(item["position"][2])
            points = [(x + a * ux * w / 2 + b * vx * d / 2, z + a * uz * w / 2 + b * vz * d / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            return np.array([[(px - ox) / mpp, (pz - oz) / mpp] for px, pz in points], np.float32)

        walls = np.zeros((height, width), np.uint8)
        marks = {"door": np.zeros((height, width, 4), np.uint8), "window": np.zeros((height, width, 4), np.uint8)}
        mark_colour = {"door": (240, 140, 0, 255), "window": (30, 120, 255, 255)}
        pieces: dict[str, list[np.ndarray]] = {}
        stairs_or_fixed = ("plan_stairs", "plan_landing", "plan_column", "spec_wall")
        for item in built:
            shape, kind = str(item.get("shape") or ""), item.get("type")
            base = float(item["position"][1]) - elevation
            if kind == "wall" or item.get("gap_fill"):
                tall = float((item.get("size") or {}).get("h") or 0)
                if base < 0.3 and tall >= min(1.8, 0.7 * storey_height):  # a whole wall, not what stands under or over an opening
                    cv2.fillPoly(walls, [np.round(corners(item)).astype(np.int32)], 1)
                continue
            if shape in ("door", "window"):
                cv2.fillPoly(marks[shape], [np.round(corners(item)).astype(np.int32)], mark_colour[shape])
                continue
            if item.get("house_part") or any(item.get(key) for key in stairs_or_fixed) or kind in ("plane", "stairs", "scan") or shape in ("stairs", "stairs_down", "pool"):
                continue
            # a piece of furniture: its layer by its name, if the plugin knows the name, else by the shape it was built as
            name = re.sub(r"\s*\d+$", "", str(item.get("name") or "").strip())
            if shape in FURNITURE_WORD:  # v207: in Catalan, by what it was built as (Deepy names them in English: «office chair»)
                name = FURNITURE_WORD[shape]
            elif not furnitureplan.meaning(name):
                name = name or "moble"
            pieces.setdefault(furnitureplan.plural(name.casefold()), []).append(corners(item))
        if not walls.any():
            return None
        exports = folder / "exports"
        exports.mkdir(exist_ok=True)
        plan_layer = np.dstack([rgb, np.full((height, width), 255, np.uint8)])
        wall_layer = np.zeros((height, width, 4), np.uint8)
        wall_layer[walls > 0] = (200, 20, 50, 255)
        stem = f"casa_{storey_file_word(level)}"
        walls_rel = f"exports/{stem}_parets.psd"
        psdlayers.write_psd(folder / walls_rel, [("Plànol", plan_layer), ("Murs", wall_layer, 170), ("Portes", marks["door"], 220), ("Finestres", marks["window"], 220)])
        furniture_rel = ""
        if pieces:
            used: set[tuple[int, int, int]] = set()
            layers = [("Plànol", plan_layer)]
            for layer_name in sorted(pieces):
                colour = furnitureplan.colour_for(layer_name, used)
                drawn = np.zeros((height, width), np.uint8)
                for points in pieces[layer_name]:
                    centre = points.mean(axis=0)
                    inset = centre + (points - centre) * np.maximum(0.0, 1 - 2.0 / np.maximum(1.0, np.abs(points - centre).max()))
                    cv2.fillPoly(drawn, [np.round(inset).astype(np.int32)], 1)  # a pixel in from its edge: two side by side stay two
                painted = np.zeros((height, width, 4), np.uint8)
                painted[drawn > 0] = (*colour, 255)
                layers.append((layer_name, painted, 140))
            furniture_rel = f"exports/{stem}_mobles.psd"
            psdlayers.write_psd(folder / furniture_rel, layers)
        # the storey's record, as «Walls drawn on the plan» writes it: the furniture from its PSD goes on these walls, at this scale
        from . import drawnwalls
        boxes = drawnwalls.wall_boxes(walls * 255)
        record_path = folder / "drawn" / f"level_{level}.json"
        if record_path.exists():
            before = json.loads(record_path.read_text(encoding="utf-8"))
            if not before.get("from_house") and (before.get("read") or {}).get("walls"):
                return {"level": level, "walls": walls_rel, "furniture": furniture_rel, "record": False}  # walls drawn by the user: theirs
        record = {"level": level, "height": storey_height, "metres_per_pixel": mpp, "from_house": True, "house_rooms": sorted(names),
                  "offset": [round(ox + width / 2 * mpp, 4), round(oz + height / 2 * mpp, 4)],
                  "read": {"size": [width, height], "walls": [[round(float(v), 1) for v in box] for box in boxes], "gaps": [],
                           "extent": [0, 0, width, height], "plan": plan},
                  "house_psd": {"walls": walls_rel, "furniture": furniture_rel}}
        record_path.parent.mkdir(exist_ok=True)
        record_path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"level": level, "walls": walls_rel, "furniture": furniture_rel, "record": True}

    def house_layers(self, scene_id: str) -> list[dict[str, Any]]:
        """v205: the Photoshop files «A house from the plans» left for each storey, to download from the walls' and furniture's windows."""
        found = []
        for path in sorted((self.store.folder(scene_id) / "drawn").glob("level_*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            files = record.get("house_psd") or {}
            if files.get("walls") and (self.store.folder(scene_id) / files["walls"]).is_file():
                found.append({"level": int(record.get("level") or 0), "walls": files["walls"],
                              "furniture": files.get("furniture") if files.get("furniture") and (self.store.folder(scene_id) / files["furniture"]).is_file() else ""})
        return found

    def drawn_walls_propose(self, scene_id: str, plan: str) -> dict[str, Any]:
        """v182 (the user: «can't the AI do on its own what I outlined in red?»): the walls of a plan found by the plugin, written as a
        Photoshop file with the plan at the bottom and the walls on a layer «Murs» over it, to put right there (the eraser where it saw
        a wall that is not one, the brush where it missed one) and bring back; read at once too, to see what it found."""
        import numpy as np
        from PIL import Image
        from . import drawnwalls, psdlayers
        folder = self.store.folder(scene_id)
        path = self.store.resolve(scene_id, plan)
        with Image.open(path) as image:
            rgb = np.array(image.convert("RGB"))
        walls = drawnwalls.proposed_walls(rgb)
        if not walls.any():
            raise ValueError("No walls were found on this plan: draw them on a layer «Murs» in Photoshop.")
        layer = np.zeros((*walls.shape, 4), np.uint8)
        layer[walls > 0] = (200, 20, 50, 255)
        plan_layer = np.dstack([rgb, np.full(walls.shape, 255, np.uint8)])
        stem = Path(plan).stem
        target = f"exports/{stem}_murs.psd"
        (folder / "exports").mkdir(exist_ok=True)
        psdlayers.write_psd(folder / target, [("Plànol", plan_layer), ("Murs", layer, 170)])
        # v184: and what it took for doors and windows (the door's swing on the plan; a gap in an outside wall), each on its layer
        found = self.drawn_walls_read(scene_id, target)
        marks = {"door": np.zeros((*walls.shape, 4), np.uint8), "window": np.zeros((*walls.shape, 4), np.uint8)}
        colour = {"door": (240, 140, 0, 255), "window": (30, 120, 255, 255)}
        for gap in found["gaps"]:
            if gap.get("kind") in marks:
                x0, z0, x1, z1 = (int(v) for v in gap["box"])
                marks[gap["kind"]][z0:z1, x0:x1] = colour[gap["kind"]]
        deck, pool = drawnwalls.proposed_outdoor(rgb, walls > 0)  # v192: the deck and the pool, by their colour
        outdoor_layers = []
        for name, mask, colour in (("Terrassa", deck, (185, 138, 85, 255)), ("Piscina", pool, (74, 168, 216, 255))):
            if mask.any():
                painted = np.zeros((*walls.shape, 4), np.uint8)
                painted[mask] = colour
                outdoor_layers.append((name, painted, 150))
        psdlayers.write_psd(folder / target, [("Plànol", plan_layer), *outdoor_layers, ("Murs", layer, 170), ("Portes", marks["door"], 220), ("Finestres", marks["window"], 220)])
        return {**self.drawn_walls_read(scene_id, target), "psd": target}

    def open_in_wall(self, scene_id: str, object_id: str, point: list[float], kind: str = "window", width: float = 1.2,
                     height: float = 1.2, sill: float = 0.9) -> dict[str, Any]:
        """v192 (the user: «how could I, from the mesh, pick a thing and tell it: a window goes here?»): a window or a door where the
        user clicked on a wall: the wall (and the pieces of wall in line with it there) cut round it, and the window or door put in."""
        from . import facadephoto
        if kind not in ("window", "door"):
            raise ValueError("A window or a door.")
        scene = self.store.get(scene_id)
        wall = next((item for item in scene["objects"] if item["id"] == object_id), None)
        if wall is None or not wall.get("size"):
            raise ValueError("Pick a wall first.")
        turn = float((wall.get("rotation") or [0, 0, 0])[1]) % 180
        if min(turn, 180 - turn) > 1 and abs(turn - 90) > 1:
            raise ValueError("Only a wall that runs straight across or up and down can be cut here.")

        def spans(item: dict[str, Any]) -> dict[str, tuple[float, float]]:
            size = item.get("size") or {}
            scale = item.get("scale") or [1, 1, 1]
            w, h, d = float(size.get("w", 0)) * scale[0], float(size.get("h", 0)) * scale[1], float(size.get("d", 0)) * scale[2]
            if abs(float((item.get("rotation") or [0, 0, 0])[1]) % 180 - 90) < 1:
                w, d = d, w
            x, y, z = (float(v) for v in item["position"])
            return {"x": (x - w / 2, x + w / 2), "y": (y, y + h), "z": (z - d / 2, z + d / 2)}

        box = spans(wall)
        along = "x" if box["x"][1] - box["x"][0] >= box["z"][1] - box["z"][0] else "z"
        across = "z" if along == "x" else "x"
        index = {"x": 0, "y": 1, "z": 2}
        width = min(8.0, max(0.3, float(width or 1.2)))
        height = min(5.0, max(0.3, float(height or 1.2)))
        sill = 0.0 if kind == "door" else min(4.0, max(0.0, float(sill or 0)))
        middle = float(point[index[along]])
        line = (box[across][0] + box[across][1]) / 2
        thick = box[across][1] - box[across][0]
        # the wall's height there: from the lowest to the highest piece in its line round the point (the piece clicked may be the
        # bit under or over a window)
        level_of = wall.get("level")
        column = [spans(item) for item in scene["objects"] if item.get("type") == "wall" and item.get("size") and item.get("level") == level_of
                  and abs((spans(item)[across][0] + spans(item)[across][1]) / 2 - line) <= 0.05
                  and spans(item)[along][0] - 0.01 <= middle <= spans(item)[along][1] + 0.01]
        floor = min([entry["y"][0] for entry in column] + [box["y"][0]])
        ceiling = max([entry["y"][1] for entry in column] + [box["y"][1]])
        bottom = floor + sill
        top = min(ceiling - 0.05, bottom + height)
        if top - bottom < 0.2:
            raise ValueError("There is no room for it there: the wall is lower than that.")
        hole = (middle - width / 2, middle + width / 2, bottom, top)
        # the pieces of wall in the same line that the hole crosses (a wall is often in several pieces)
        cut = []
        for item in scene["objects"]:
            if item.get("type") != "wall" or not item.get("size") or item.get("locked"):
                continue
            other = spans(item)
            if other[along][1] - other[along][0] < other[across][1] - other[across][0] - 1e-6 and item is not wall:
                continue
            if abs((other[across][0] + other[across][1]) / 2 - line) > 0.05:
                continue
            if other[along][1] <= hole[0] + 0.01 or other[along][0] >= hole[1] - 0.01 or other["y"][1] <= hole[2] or other["y"][0] >= hole[3]:
                continue
            cut.append(item)
        if wall not in cut:
            cut.append(wall)
        gone = {item["id"] for item in cut}
        objects = [item for item in scene["objects"] if item["id"] not in gone]
        added = 0
        for item in cut:
            other = spans(item)
            a0, a1 = other[along]
            y0, y1 = other["y"]
            for lo, hi, b, t in facadephoto.wall_minus(a0, a1, y0, y1, [(max(hole[0], a0), min(hole[1], a1), max(hole[2], y0), min(hole[3], y1))]):
                position = list(item["position"])
                position[index[along]] = round((lo + hi) / 2, 3)
                position[1] = round(b, 3)
                rotated = abs(float((item.get("rotation") or [0, 0, 0])[1]) % 180 - 90) < 1
                length_key = ("d" if along == "x" else "w") if rotated else ("w" if along == "x" else "d")
                size = {**item["size"], length_key: round((hi - lo) / float((item.get("scale") or [1, 1, 1])[0 if length_key == "w" else 2]), 3),
                        "h": round((t - b) / float((item.get("scale") or [1, 1, 1])[1]), 3)}
                objects.append({**item, "id": f"{item['id'][:40]}_{added}_{uuid.uuid4().hex[:4]}", "position": position, "size": size})
                added += 1
        opening = {"id": f"{kind}_{uuid.uuid4().hex[:8]}", "type": "box", "shape": kind, "name": "Porta" if kind == "door" else "Finestra",
                   "position": [0, round(bottom, 3), 0], "rotation": [0, 0 if along == "x" else 90, 0], "scale": [1, 1, 1],
                   "size": {"w": round(hole[1] - hole[0], 3), "h": round(top - bottom, 3), "d": round(max(thick, 0.08), 3)}}
        opening["position"][index[along]] = round(middle, 3)
        opening["position"][index[across]] = round(line, 3)
        for key in ("level", "room", "house_part", "drawn_walls"):
            if key in wall:
                opening[key] = wall[key]
        objects.append(opening)
        saved = self.store.save(scene_id, {**scene, "objects": objects}, author="house")
        return {"revision": saved["revision"], "id": opening["id"], "pieces": added, "cut": len(cut)}

    def open_between(self, scene_id: str, first_id: str, second_id: str, kind: str = "window", height: float = 1.2,
                     sill: float = 0.9) -> dict[str, Any]:
        """v193 (the user: «if it goes between one wall and another, I should pick two walls in 3D and say: between this wall and this
        one goes a window»): the gap between the end of one wall and the next wall in its line (or the face of a wall across it, at a
        corner) filled: a window (with wall under and over it), a glass wall from the floor («Finestral»), a door, or a way through."""
        if kind not in ("window", "glazing", "door", "opening"):
            raise ValueError("A window, a glass wall, a door or a way through.")
        scene = self.store.get(scene_id)
        first = next((item for item in scene["objects"] if item["id"] == first_id), None)
        second = next((item for item in scene["objects"] if item["id"] == second_id), None)
        if first is None or second is None or first is second:
            raise ValueError("Pick two different walls.")

        def spans(item: dict[str, Any]) -> dict[str, tuple[float, float]]:
            size = item.get("size") or {}
            scale = item.get("scale") or [1, 1, 1]
            w, h, d = float(size.get("w", 0)) * scale[0], float(size.get("h", 0)) * scale[1], float(size.get("d", 0)) * scale[2]
            if abs(float((item.get("rotation") or [0, 0, 0])[1]) % 180 - 90) < 1:
                w, d = d, w
            x, y, z = (float(v) for v in item["position"])
            return {"x": (x - w / 2, x + w / 2), "y": (y, y + h), "z": (z - d / 2, z + d / 2)}

        a, b = spans(first), spans(second)
        along = "x" if a["x"][1] - a["x"][0] >= a["z"][1] - a["z"][0] else "z"
        across = "z" if along == "x" else "x"
        line = (a[across][0] + a[across][1]) / 2
        thick = a[across][1] - a[across][0]
        if not (b[across][0] - 0.05 <= line <= b[across][1] + 0.05):
            # the first is the short one across the gap: measure along the second instead
            a, b = b, a
            first, second = second, first
            along = "x" if a["x"][1] - a["x"][0] >= a["z"][1] - a["z"][0] else "z"
            across = "z" if along == "x" else "x"
            line = (a[across][0] + a[across][1]) / 2
            thick = a[across][1] - a[across][0]
            if not (b[across][0] - 0.05 <= line <= b[across][1] + 0.05):
                raise ValueError("These two walls are not in line, nor one across the other's end: pick the two walls at the sides of the gap.")
        if b[along][0] >= a[along][1] - 0.01:
            g0, g1 = a[along][1], b[along][0]
        elif b[along][1] <= a[along][0] + 0.01:
            g0, g1 = b[along][1], a[along][0]
        else:
            raise ValueError("The two walls touch or overlap: there is no gap between them.")
        if g1 - g0 < 0.2:
            raise ValueError("The gap between them is too narrow for that.")
        floor = min(a["y"][0], b["y"][0])
        ceiling = max(a["y"][1], b["y"][1])
        if kind in ("glazing", "door", "opening"):
            bottom = floor
        else:
            bottom = floor + min(max(0.0, float(sill or 0)), ceiling - floor - 0.3)
        if kind == "glazing":
            top = ceiling
        elif kind == "opening":
            top = min(ceiling, floor + max(0.3, float(height or 2.1)))
        else:
            top = min(ceiling - (0.0 if kind == "door" and float(height or 0) >= ceiling - floor else 0.05), bottom + max(0.3, float(height or 1.2)))
        index = {"x": 0, "y": 1, "z": 2}
        # what stood in the gap already (an old window, its sill and lintel) goes
        objects = []
        for item in scene["objects"]:
            if item is first or item is second or not item.get("size") or item.get("locked"):
                objects.append(item)
                continue
            other = spans(item)
            centre_along = (other[along][0] + other[along][1]) / 2
            centre_across = (other[across][0] + other[across][1]) / 2
            inside = g0 - 0.02 <= centre_along <= g1 + 0.02 and abs(centre_across - line) <= max(0.1, thick)
            standing = other[along][0] >= g0 - 0.05 and other[along][1] <= g1 + 0.05 and other["y"][1] > floor and other["y"][0] < ceiling
            if inside and standing and (item.get("type") == "wall" or item.get("shape") in ("door", "window")):
                continue
            objects.append(item)
        base = {key: first[key] for key in ("level", "room", "house_part", "drawn_walls", "color") if key in first}

        def put(b0: float, t0: float, **extra: Any) -> None:
            if t0 - b0 < 0.02:
                return
            position = [0.0, round(b0, 3), 0.0]
            position[index[along]] = round((g0 + g1) / 2, 3)
            position[index[across]] = round(line, 3)
            is_box = extra.get("type") == "box"
            turned = is_box and along == "z"
            length, deep = g1 - g0, max(thick, 0.08)
            size = {"w": round(length if (along == "x" or turned) else deep, 3), "h": round(t0 - b0, 3),
                    "d": round(deep if (along == "x" or turned) else length, 3)}
            objects.append({**(base if extra.get("type") == "wall" else {k: v for k, v in base.items() if k != "color"}), **extra,
                            "id": f"between_{uuid.uuid4().hex[:8]}", "position": position, "rotation": [0, 90 if turned else 0, 0],
                            "scale": [1, 1, 1], "size": size})
        if kind == "window":
            put(floor, bottom, type="wall", name="Paret (sota la finestra)")
        put(top, ceiling, type="wall", name="Paret (sobre la " + ("porta)" if kind == "door" else "finestra)" if kind in ("window", "glazing") else "obertura)"))
        if kind != "opening":
            put(bottom, top, type="box", shape="door" if kind == "door" else "window",
                name={"window": "Finestra", "glazing": "Finestral", "door": "Porta"}[kind])
        saved = self.store.save(scene_id, {**scene, "objects": objects}, author="house")
        return {"revision": saved["revision"], "width": round(g1 - g0, 2), "height": round(top - bottom, 2)}

    # v195: the furniture marked on the plan's Photoshop file (or proposed by Deepy and put right there) ---------------------------------

    def move_storey(self, scene_id: str, level: int, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0, scale: float = 1.0) -> dict[str, Any]:
        """v265 (the user: «how do I select the whole storey and scale it, or move it right, left or up?»): everything on a storey moved
        and scaled together: its walls, floors, doors, windows, furniture and people. The scale is across (not the height: the walls
        keep their height and the furniture its own), about the storey's drawing (or the middle of what is on it); up and down, the
        storey's own height too. Its walls' record follows, so its furniture put in later lands in its place."""
        scale = max(0.2, min(5.0, float(scale or 1.0)))
        scene = self.store.get(scene_id)
        on = [item for item in scene["objects"] if int(item.get("level") or 0) == int(level)]
        if not on:
            raise ValueError("There is nothing on this storey.")
        path = self.store.folder(scene_id) / "drawn" / f"level_{int(level)}.json"
        record = None
        if path.is_file():
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                record = None
        if record is not None:  # the drawing's middle, where it was put
            cx, cz = (float(value) for value in (record.get("offset") or [0.0, 0.0]))
        else:
            xs = [float(item["position"][0]) for item in on]
            zs = [float(item["position"][2]) for item in on]
            cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
        ids = {item["id"] for item in on}
        moved = []
        for item in scene["objects"]:
            if item["id"] not in ids:
                moved.append(item)
                continue
            x, y, z = (float(value) for value in item["position"])
            change = {**item, "position": [round(cx + (x - cx) * scale + dx, 4), round(y + dy, 4), round(cz + (z - cz) * scale + dz, 4)]}
            # walls, floors and openings stretch with the storey; furniture and people only move (a bed stays a bed's size)
            built = item.get("type") in ("wall", "plane") or item.get("shape") in ("door", "window") or any(
                item.get(key) is not None for key in ("drawn_walls", "spec_wall", "house_part", "plan_stairs", "plan_landing", "gap_fill"))
            if built and scale != 1.0 and isinstance(item.get("size"), dict):
                size = dict(item["size"])
                thin = {"w": float(size.get("w") or 0), "d": float(size.get("d") or 0)}
                for key in ("w", "d"):
                    if item.get("type") == "wall" and thin[key] <= 0.4:  # a wall keeps its thickness
                        continue
                    size[key] = round(thin[key] * scale, 4)
                change["size"] = size
            moved.append(change)
        levels = [dict(entry) for entry in scene.get("levels") or []]
        if dy:
            for entry in levels:
                if int(entry.get("id") or 0) == int(level):
                    entry["elevation"] = round(float(entry.get("elevation") or 0) + dy, 3)
        saved = self.store.save(scene_id, {**scene, "objects": moved, "levels": levels or scene.get("levels")}, author="storey")
        if record is not None:
            record["offset"] = [round(cx + dx, 4), round(cz + dz, 4)]
            record["metres_per_pixel"] = float(record.get("metres_per_pixel") or 0) * scale
            path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"revision": saved["revision"], "moved": len(ids), "level": int(level)}

    def _storey_record(self, scene_id: str, level: int) -> dict[str, Any]:
        record = self.store.folder(scene_id) / "drawn" / f"level_{int(level)}.json"
        if not record.exists():
            raise ValueError("First build this storey's walls with «Walls drawn on the plan (PSD)»: the furniture goes on them, at their scale.")
        return json.loads(record.read_text(encoding="utf-8"))

    def furniture_read(self, scene_id: str, source: str, level: int = 0) -> dict[str, Any]:
        """The pieces marked on the plan's PSD (a layer per piece named with what it is, or a layer «Mobles» with a name written in
        each rectangle), placed on the plan: where, how big, which way they face (their back to the nearest wall)."""
        import cv2
        from PIL import Image
        from . import drawnwalls, furnitureplan, psdlayers
        record = self._storey_record(scene_id, level)
        folder = self.store.folder(scene_id)
        path = self.store.resolve(scene_id, source)
        if path.suffix.lower() != ".psd":
            raise ValueError("Choose the plan's Photoshop file (.psd) with the furniture on its layers.")
        try:
            (width, height), layers = psdlayers.read_layers(path)
        except psdlayers.PsdError as error:
            raise ValueError(f"The Photoshop file could not be read: {error}.") from error
        size = (record.get("read") or {}).get("size") or [width, height]
        if [width, height] != list(size):
            raise ValueError(f"This file is {width}×{height} pixels and the plan the walls came from is {size[0]}×{size[1]}: use the same plan.")
        skip = {id(layers[0])}
        for words in (drawnwalls.TERRACE_WORDS, drawnwalls.POOL_WORDS, psdlayers.DOOR_LAYER_WORDS, psdlayers.WINDOW_LAYER_WORDS):
            found = psdlayers.named_layer(layers, words)
            if found is not None:
                skip.add(id(found))
        for layer in layers:  # a copy of the plan (named so exactly: «Plantes» is plants)
            if furnitureplan.plain(layer["name"]) in ("planol", "plano", "plan", "fons", "fondo", "background"):
                skip.add(id(layer))
        for layer in layers:  # the walls' layer, by its name only (a piece's layer is not the walls)
            if any(word in layer["name"].casefold() for word in ("mur", "paret", "wall", "pared")) and not furnitureplan.meaning(layer["name"]):
                skip.add(id(layer))
        pieces = furnitureplan.read_layers(layers, skip)
        walls = np.zeros((height, width), np.uint8)
        for x0, z0, x1, z1 in (record.get("read") or {}).get("walls") or []:
            cv2.rectangle(walls, (int(x0), int(z0)), (int(math.ceil(x1)) - 1, int(math.ceil(z1)) - 1), 1, -1)
        placed = furnitureplan.placements(pieces, walls)
        plan_rel = f"plates/{Path(source).stem}_furniture_plan.png"
        (folder / "plates").mkdir(exist_ok=True)
        Image.fromarray(layers[0]["rgba"][..., :3]).save(folder / plan_rel)
        unknown = [piece["name"] for piece in placed if not furnitureplan.meaning(piece["name"])]  # built as blocks with their name
        return {"size": [width, height], "pieces": placed, "plan": plan_rel, "source": source, "level": int(level), "unknown": unknown,
                "metres_per_pixel": float(record.get("metres_per_pixel") or 0)}

    def furniture_build(self, scene_id: str, pieces: list[dict[str, Any]], level: int = 0) -> dict[str, Any]:
        """The placed pieces put in the storey, at its walls' scale; built again, they replace the last ones of that storey."""
        from . import furnitureplan
        record = self._storey_record(scene_id, level)
        scale = float(record.get("metres_per_pixel") or 0)
        x0, z0, x1, z1 = (record.get("read") or {}).get("extent") or [0, 0, 0, 0]
        centre = tuple(record["centre"]) if record.get("centre") else ((x0 + x1) / 2, (z0 + z1) / 2)  # v260: where its walls were put (v259)
        made = furnitureplan.furniture_objects([piece for piece in pieces if piece.get("keep", True)], scale, centre,
                                               float(record.get("height") or 2.6))  # v206: what hangs from the ceiling
        ox, oz = (float(v) for v in (record.get("offset") or [0.0, 0.0]))  # v196: the storey moved to fit its photo
        scene = self.store.get(scene_id)
        elevation = next((float(entry.get("elevation") or 0) for entry in scene.get("levels") or [] if entry.get("id") == int(level)), 0.0)
        objects = [item for item in scene["objects"] if item.get("drawn_furniture") != int(level)]
        house_rooms = set(record.get("house_rooms") or []) if record.get("from_house") else set()
        if house_rooms:  # v205: the furniture the house was built with on this storey makes way for the file's
            fixed = ("plan_stairs", "plan_landing", "plan_column", "spec_wall", "gap_fill", "drawn_walls", "drawn_outdoor")
            objects = [item for item in objects if not ((item.get("level") or 0) == int(level) and item.get("room") in house_rooms
                       and not item.get("house_part") and not any(item.get(key) is not None and item.get(key) is not False for key in fixed)
                       and item.get("type") not in ("plane", "stairs", "scan", "wall") and item.get("shape") not in ("door", "window", "stairs", "stairs_down", "pool"))]
        for index, item in enumerate(made):
            position = item["position"]
            objects.append({**item, "id": f"furn{level}_{index}_{uuid.uuid4().hex[:4]}", "position": [round(position[0] + ox, 3), round(position[1] + elevation, 3), round(position[2] + oz, 3)],
                            "scale": [1, 1, 1], "level": int(level), "drawn_furniture": int(level)})
        saved = self.store.save(scene_id, {**scene, "objects": objects}, author="house")
        return {"revision": saved["revision"], "pieces": len(made), "level": int(level)}

    def furniture_propose(self, scene_id: str, plan: str, level: int = 0) -> dict[str, Any]:
        """The furniture on the plan proposed: first by the furniture detector trained on floor plans (v141's YOLOv8: tables, chairs,
        beds, sofas, toilets, sinks, bathtubs, cookers, fridges, wardrobes, TVs, desks, washing machines, cupboards), then by Deepy for
        what the detector does not know (a bicycle, a plant, a rug). v199: a layer for each kind on a Photoshop file over the plan, all
        the pieces of that kind on it, for the user to put right (rename, move, rub out, draw more) and bring back."""
        from PIL import Image
        from . import furnitureplan, psdlayers
        self._storey_record(scene_id, level)
        folder = self.store.folder(scene_id)
        path = self.store.resolve(scene_id, plan)
        with Image.open(path) as image:
            rgb = np.array(image.convert("RGB"))
        height, width = rgb.shape[:2]
        if not furniture_available() and self.plugin.deepy.unavailable_reason:
            raise ValueError("Neither the furniture detector nor Deepy is there: download the detector in «A house from its plans» (Download next to it), or set up Deepy.")
        names = {"table": "taula", "chair": "cadira", "bed": "llit", "sofa": "sofà", "toilet": "vàter", "sink": "lavabo", "bathtub": "banyera",
                 "stove": "fogons", "refrigerator": "nevera", "wardrobe": "armari", "tv": "tele", "desk": "escriptori",
                 "washingmachine": "rentadora", "cupboard": "moble de cuina"}

        def work(job: Job):
            pieces: list[tuple[str, tuple[float, float, float, float]]] = []
            detected = furniture_detect(path) if furniture_available() else None
            for found in sorted(detected or [], key=lambda entry: -entry["conf"]):
                kind = FURNITURE_CLASSES.get(found["label"])
                if not kind or found["conf"] < kind[2]:
                    continue
                x0, y0, x1, y1 = found["box"]
                name = names.get(found["label"], found["label"])
                if name == "sofà" and max(x1 - x0, y1 - y0) < 0.12 * max(width, height):  # a small sofa is an armchair
                    name = "butaca"
                if any(other == name and _overlap((x0, y0, x1, y1), box) > 0.5 for other, box in pieces):
                    continue  # the same thing twice (a sink inside a kitchen unit is not)
                pieces.append((name, (x0, y0, x1, y1)))
            # v201: the detector says «sink» for the washbasin and the kitchen sink alike: one in a kitchen unit is the kitchen's
            kitchen = [box for name, box in pieces if name in ("moble de cuina", "fogons")]
            pieces = [("pica de cuina" if name == "lavabo" and any(_overlap(box, unit) > 0.3 for unit in kitchen) else name, box) for name, box in pieces]
            job.update(text=f"The detector found {len(pieces)} pieces", progress=0.3)
            client = self.plugin.deepy
            said = ""
            if not client.unavailable_reason:  # Deepy adds what the detector does not know
                # v203 (the user: «could Deepy see the plans bigger?»): the plan in overlapping parts, each enlarged, one look each; a
                # small vision model shrinks a whole plan until a toilet is a few pixels
                parts_across = 3 if max(width, height) > 900 else 2
                tiles = []
                for row in range(parts_across):
                    for column in range(parts_across):
                        tw, th = width / parts_across, height / parts_across
                        x0 = max(0, int(column * tw - 0.12 * tw)); x1 = min(width, int((column + 1) * tw + 0.12 * tw))
                        y0 = max(0, int(row * th - 0.12 * th)); y1 = min(height, int((row + 1) * th + 0.12 * th))
                        tiles.append((x0, y0, x1, y1))
                (folder / "exports" / "tiles").mkdir(parents=True, exist_ok=True)
                replies = []
                partial: list[tuple[str, tuple[float, float, float, float]]] = []  # cut by a part's edge: kept aside
                for number, (x0, y0, x1, y1) in enumerate(tiles, 1):
                    crop = Image.fromarray(rgb[y0:y1, x0:x1])
                    grow = max(1.0, 1024 / max(crop.size))
                    crop = crop.resize((round(crop.size[0] * grow), round(crop.size[1] * grow)), Image.LANCZOS)
                    tile_path = folder / "exports" / "tiles" / f"part_{number}.png"
                    crop.save(tile_path)
                    request = ("This picture is one part of a floor plan, enlarged. List every piece of furniture and every fixture drawn in it, "
                               "inside the house and outside (beds, sofas, armchairs, tables, chairs, stools, desks, wardrobes, shelves, cabinets, "
                               "kitchen counters and islands, hob, kitchen sink, fridge, toilet, washbasin, bathtub, shower, TV, rugs, plants, "
                               "sun loungers) and any other object drawn (a bicycle, a barbecue, a washing machine, a car…). Not walls, doors, "
                               "windows, stairs, words or the floor. One entry per piece, also for each chair round a table; a piece cut by the "
                               "picture's edge too. For each, its name in Catalan (one or two words: llit, sofà, butaca, taula, cadira, tamboret, "
                               "escriptori, armari, prestatgeria, moble, taulell, illa de cuina, fogons, pica de cuina, nevera, vàter, lavabo, "
                               "banyera, dutxa, tele, moble tele, catifa, planta, gandula, tauleta de nit, tauleta; for anything else, its name) "
                               "and the box round it as numbers from 0 to 1000 across this picture's width and height, [left, top, right, bottom]. "
                               'Reply with JSON only: {"items": [{"name": "llit", "box": [x0, y0, x1, y1]}]}; {"items": []} if there is nothing. '
                               "If you cannot look at the picture, reply NO_VISION.")
                    job.update(text=f"Deepy is looking at part {number} of {len(tiles)}", progress=0.3 + 0.6 * (number - 1) / len(tiles))
                    with deepy_ask(client, request, media=[str(tile_path)], workspace="temporary", title=unique_title(f"Previs 3D - furniture, part {number}"),
                                    instructions=LOOK_ONCE + " Answer with the JSON alone. Do not generate or edit any media.") as deepy_job:
                        job.handle = deepy_job
                        for _event in deepy_job.events():
                            pass
                        result = deepy_job.result()
                        job.handle = None
                    if result.status == "cancelled":
                        job.cancelled = True
                        return None
                    reply = str(result.reply or result.text or "") if result.status != "error" else ""
                    replies.append(f"--- part {number} {x0},{y0}-{x1},{y1}\n{reply or result.error or ''}")
                    if "NO_VISION" in reply[:200]:
                        break
                    tw, th = x1 - x0, y1 - y0
                    for name_found, (a0, b0, a1, b1) in _furniture_entries(reply):
                        biggest = max(a0, a1, b0, b1)
                        scale_x, scale_y = (tw, th) if biggest <= 1.0 else (tw / 1000, th / 1000) if biggest <= 1000 else (1 / grow, 1 / grow)
                        box = (x0 + min(a0, a1) * scale_x, y0 + min(b0, b1) * scale_y, x0 + max(a0, a1) * scale_x, y0 + max(b0, b1) * scale_y)
                        # cut by an edge inside the plan: the next part sees it whole
                        edge = 0.015 * max(tw, th)
                        if (x0 > 0 and box[0] <= x0 + edge) or (y0 > 0 and box[1] <= y0 + edge) or \
                           (x1 < width and box[2] >= x1 - edge) or (y1 < height and box[3] >= y1 - edge):
                            partial.append((str(name_found).strip()[:40] or "moble", box))
                            continue
                        if any(_same_piece(name_found, box, other_name, other) for other_name, other in pieces):
                            continue  # the detector or an earlier part has it
                        pieces.append((str(name_found).strip()[:40] or "moble", box))
                # what was only ever seen cut (bigger than a part: a big rug): its bits of one kind that meet, joined, unless a whole
                # one of that kind is already there
                joined: list[tuple[str, list[float]]] = []
                for name_found, box in partial:
                    shape = furnitureplan.kind_of(name_found)[0]
                    for entry in joined:
                        other = entry[1]
                        near = 0.02 * max(width, height)
                        if furnitureplan.kind_of(entry[0])[0] == shape and box[0] <= other[2] + near and other[0] <= box[2] + near \
                                and box[1] <= other[3] + near and other[1] <= box[3] + near:
                            entry[1][:] = [min(box[0], other[0]), min(box[1], other[1]), max(box[2], other[2]), max(box[3], other[3])]
                            break
                    else:
                        joined.append((name_found, list(box)))
                for name_found, box in joined:
                    if not any(_same_piece(name_found, tuple(box), other_name, other) for other_name, other in pieces):
                        pieces.append((name_found, tuple(box)))
                said = "\n".join(replies)
                (folder / "exports").mkdir(exist_ok=True)
                (folder / "exports" / "furniture_deepy_reply.txt").write_text(said, encoding="utf-8")
            if not pieces:
                text = re.sub(r"\s+", " ", said).strip()[:220]
                raise RuntimeError("Nothing was found on the plan" + (f" (Deepy said: «{text}»; kept in exports/furniture_deepy_reply.txt)" if text else "")
                                   + ". Draw it yourself on the plan's PSD, a layer for each kind of thing.")
            # a layer for each kind, all its pieces on it (the user's way: «Llits» with all the beds)
            kinds: dict[str, np.ndarray] = {}
            used: set[tuple[int, int, int]] = set()
            colours: dict[str, tuple[int, int, int]] = {}
            for name, (x0, y0, x1, y1) in pieces:
                x0, x1 = sorted((max(0, int(round(x0))), min(width, int(round(x1)))))
                y0, y1 = sorted((max(0, int(round(y0))), min(height, int(round(y1)))))
                if x1 - x0 < 4 or y1 - y0 < 4:
                    continue
                layer_name = furnitureplan.plural(name.casefold())
                drawn = kinds.setdefault(layer_name, np.zeros((height, width, 4), np.uint8))
                if layer_name not in colours:  # v200: each kind its own colour
                    colours[layer_name] = furnitureplan.colour_for(name, used)
                drawn[y0 + 1:y1 - 1, x0 + 1:x1 - 1] = (*colours[layer_name], 255)  # a pixel apart: two pieces side by side stay two
            layers = [("Plànol", np.dstack([rgb, np.full((height, width), 255, np.uint8)]))] + [(name, drawn, 140) for name, drawn in sorted(kinds.items())]
            target = f"exports/{Path(plan).stem}_mobles.psd"
            (folder / "exports").mkdir(exist_ok=True)
            psdlayers.write_psd(folder / target, layers)
            return {**self.furniture_read(scene_id, target, level), "psd": target, "furniture": True,
                    "found_by": {"detector": detected is not None, "deepy": bool(said)}}
        return self._start("furniture", scene_id, "Furniture on the plan", work)

    def facade_photo_read(self, scene_id: str, source: str) -> dict[str, Any]:
        """v187: a photo of one side of the house marked in Photoshop: «Façana» (the whole face, its four corners), «Finestres» and
        «Portes». The openings measured on the face straightened, as shares of its width and height, for the user to check."""
        import cv2
        from PIL import Image
        from . import facadephoto, psdlayers
        folder = self.store.folder(scene_id)
        path = self.store.resolve(scene_id, source)
        if path.suffix.lower() != ".psd":
            raise ValueError("Choose the Photoshop file (.psd) of the photo, with the layers «Façana» and «Finestres».")
        try:
            (width, height), layers = psdlayers.read_layers(path)
        except psdlayers.PsdError as error:
            raise ValueError(f"The Photoshop file could not be read: {error}.") from error
        # v188: the face marked painted («Façana») or outlined («murs»), the openings and the wood outlined or painted; the glass and
        # the wood together are the recesses the frame stands out round (the house's volume)
        face_layer = psdlayers.named_layer(layers, facadephoto.WALL_WORDS)
        windows = psdlayers.named_layer(layers, psdlayers.WINDOW_LAYER_WORDS)
        doors = psdlayers.named_layer(layers, psdlayers.DOOR_LAYER_WORDS)
        wood = psdlayers.named_layer(layers, facadephoto.WOOD_WORDS)
        if face_layer is None:
            raise ValueError("There is no layer «Façana» (or «Murs»): mark on it the whole face of the house, corner to corner.")
        marking = [layer["rgba"] for layer in (face_layer, windows, doors, wood) if layer is not None]
        shape, _edge, _inner = facadephoto.cells(np.maximum.reduce(marking))
        if shape.sum() < 400:
            raise ValueError("Nothing is marked on the layer «Façana».")
        corners = facadephoto.front_of(shape)
        top = facadephoto.top_span(corners, facadephoto.front_of.top_edge) if corners is not None else None
        if corners is None:
            corners = facadephoto.corners_of(shape.astype(np.uint8))
        pane_masks = facadephoto.regions(windows and windows["rgba"])
        door_masks = facadephoto.regions(doors and doors["rgba"])
        wood_masks = facadephoto.regions(wood and wood["rgba"])
        openings = (facadephoto.shares_of(corners, pane_masks, "window") + facadephoto.shares_of(corners, door_masks, "door")
                    + facadephoto.shares_of(corners, wood_masks, "wood"))
        if wood_masks:  # the frame stands out round the glass and the wood: each group of them is a recess
            together = np.zeros(shape.shape, np.uint8)
            for mask in pane_masks + door_masks + wood_masks:
                together |= mask.astype(np.uint8)
            together = cv2.morphologyEx(together, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
            count, labels, stats, _ = cv2.connectedComponentsWithStats(together)
            recesses = [(labels == index).astype(np.uint8) for index in range(1, count) if stats[index, 4] > 0.01 * shape.sum()]
            openings += facadephoto.shares_of(corners, recesses, "recess")
        openings = [item for item in openings if item["u"][1] - item["u"][0] > 0.005]
        # v191: the top storey's side, where it shows to the right of the face: straightened on its own, with its marks
        side = None
        side_mask = facadephoto.side_of(shape, corners, top) if top else None
        if side_mask is not None:
            side_corners = facadephoto.side_corners(side_mask)
            if side_corners is not None:
                pick = lambda masks: [mask & side_mask for mask in masks if (mask & side_mask).sum() > 60]
                side_open = (facadephoto.shares_of(side_corners, pick(pane_masks), "window") + facadephoto.shares_of(side_corners, pick(door_masks), "door")
                             + facadephoto.shares_of(side_corners, pick(wood_masks), "wood"))
                marked = [mask.astype(np.uint8) for mask in pick(pane_masks) + pick(door_masks) + pick(wood_masks)]
                if marked and wood_masks:
                    together = cv2.morphologyEx(np.maximum.reduce(marked), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
                    side_open += facadephoto.shares_of(side_corners, [together], "recess")
                if side_open:
                    side = {"corners": side_corners.round(1).tolist(), "openings": side_open}
        marks = {id(layer) for layer in (face_layer, windows, doors, wood) if layer is not None}
        marks = {id(layer) for layer in (face_layer, windows, doors) if layer is not None}
        photo = next((layer for layer in layers if id(layer) not in marks), None)
        photo_rel = ""
        if photo is not None:
            photo_rel = f"plates/{Path(source).stem}_photo.jpg"
            (folder / "plates").mkdir(exist_ok=True)
            Image.fromarray(photo["rgba"][..., :3]).save(folder / photo_rel, quality=88)
        # v272: the face's own outline (it steps where a storey is narrower), to be shown as it is, not as a box
        contours, _ = cv2.findContours(shape.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        outline = cv2.approxPolyDP(max(contours, key=cv2.contourArea), 0.004 * max(width, height), True).reshape(-1, 2).tolist() if contours else []
        return {"size": [width, height], "corners": np.asarray(corners).round(1).tolist(), "openings": openings, "photo": photo_rel, "source": source,
                "outline": outline, "volume": any(item["kind"] == "recess" for item in openings),
                "top_storey": top if top and (top[0] > 0.03 or top[1] < 0.97) else None, "side": side}

    def facade_photo_propose(self, scene_id: str, photo: Path) -> dict[str, Any]:
        """v267 (the user: «the façade from a photo: a first detection could be got»): the photo of the side of the house, marked by Magic
        Mask before the user touches it: the house («Façana»), its windows («Finestres») and its doors («Portes»), each on its layer over
        the photo, in a Photoshop file: read at once (as if the user had painted it) and kept to download, put right and bring back."""
        from PIL import Image
        from . import psdlayers
        kept = self.store.keep_file(scene_id, photo, "plates", f"facade_{photo.stem}")
        folder = self.store.folder(scene_id)
        with Image.open(self.store.resolve(scene_id, kept)) as opened:
            picture = opened.convert("RGB")
        picture.thumbnail((2048, 2048))
        rgb = np.asarray(picture)

        def work(job: Job):
            import cv2
            try:
                from shared import magic_mask
                from shared.utils.download import process_files_def_if_needed
            except ImportError as error:
                raise RuntimeError("This needs WanGP's Magic Mask: update WanGP (version 24 or later).") from error
            palette = [(number, 0, 0) for number in range(1, 101)]
            found: dict[str, np.ndarray] = {}
            with self._gpu:
                job.update(text="Magic Mask looks for the house, its windows and its doors (the first time it downloads it)", progress=0.05)
                process_files_def_if_needed(magic_mask.query_download_def())
                for index, (layer, words) in enumerate((("Façana", ("house", "building")), ("Finestres", ("window",)), ("Portes", ("door",)))):
                    mask = np.zeros(rgb.shape[:2], bool)
                    for word in words:
                        if job.cancelled:
                            raise RuntimeError("Cancelled.")
                        labels = magic_mask.generate_keyword_masks(rgb[None], [word], colorize_objects=True, color_palette=palette)[0, :, :, 0]
                        mask |= np.asarray(labels) > 0
                    found[layer] = mask
                    job.update(text=f"Found: {layer}", progress=0.1 + 0.25 * (index + 1))
            # v268 (the user: «is there no model that understands in 3D what the photo shows?»): MoGe-2 reads the photo in 3D (metres):
            # the wall it faces is found as a plane; the façade is what lies on it or sits back from it (not Magic Mask's outline of «a
            # house», which took half of it), its size in metres, and how deep its glass and its porch are; recesses Magic Mask missed
            # become windows (or doors, standing on the ground)
            measured = None
            if self._has_model("moge2") is not False:
                try:
                    from . import facadedepth
                    job.update(text="MoGe-2 reads the façade in 3D", progress=0.6)
                    files = self._generate(job, {"model_type": "moge2", "prompt": "facade", "image_refs": [str(rgb_copy(self.store.resolve(scene_id, kept)))],
                                                 "video_prompt_type": "I"}, 0.6, 0.78)
                    plys = [path for path in files if path.suffix.lower() == ".ply"]
                    if not plys:
                        raise RuntimeError(f"no points ({', '.join(path.name for path in files)})")
                    main = plys[0]
                    points_file = next(iter(sorted(main.parent.glob(f"{main.stem}*points*.ply"))), main)
                    points, shades = facadedepth.read_ply(points_file)
                    camera = facadedepth.fit_camera(points, shades, rgb)
                    grid = facadedepth.point_grid(points, camera, rgb.shape[1], rgb.shape[0], 320)
                    normal, offset, on = facadedepth.front_plane(grid)
                    extent = facadedepth.facade_extent(grid, normal, offset, on)
                    face_full = cv2.resize(extent["mask"].astype(np.uint8), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
                    if face_full.sum() > 0.02 * face_full.size:
                        found["Façana"] = face_full
                        behind = cv2.resize(np.nan_to_num(extent["behind"], nan=-9).astype(np.float32), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
                        # the recesses: set back 8 cm to 2 m inside the face, big enough for a window
                        hollow = (face_full & (behind > 0.08) & (behind < 2.0)).astype(np.uint8)
                        hollow = cv2.morphologyEx(hollow, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
                        count, labels, stats, _ = cv2.connectedComponentsWithStats(hollow)
                        ys, _xs = np.nonzero(face_full)
                        bottom = ys.max() if ys.size else rgb.shape[0]
                        metres_per_pixel = extent["width_m"] / max(1, np.ptp(np.nonzero(face_full)[1]))
                        added = 0
                        for label in range(1, count):
                            x, y, w, h, area = stats[label]
                            if area * metres_per_pixel ** 2 < 0.25 or w * h > 0.85 * face_full.sum():  # v269: a glass wall is big
                                continue
                            if (found["Finestres"][y:y + h, x:x + w] | found["Portes"][y:y + h, x:x + w]).mean() > 0.3:
                                continue  # Magic Mask has it
                            kind = "Portes" if bottom - (y + h) < 0.05 * rgb.shape[0] else "Finestres"
                            found[kind][y:y + h, x:x + w] = True
                            added += 1
                        depths = [d for d in (facadedepth.sits_back(extent["behind"], (stats[i][0] / rgb.shape[1], stats[i][1] / rgb.shape[0],
                                  (stats[i][0] + stats[i][2]) / rgb.shape[1], (stats[i][1] + stats[i][3]) / rgb.shape[0])) for i in range(1, count)) if d and d < 0.8]
                        measured = {"width_m": round(extent["width_m"], 2), "height_m": round(extent["height_m"], 2), "fov": round(camera["fov"], 1),
                                    "top_storey": [round(value, 3) for value in extent["top_storey"]] if extent.get("top_storey") else None,
                                    "recess_m": round(float(np.median(depths)), 2) if depths else None, "added": added}
                        print(f"[Previs 3D] MoGe-2 façade: {measured}")
                except Exception as error:  # noqa: BLE001 - Magic Mask's reading stands without it
                    if job.cancelled:
                        raise
                    print(f"[Previs 3D] MoGe-2 could not read the façade in 3D ({error}): Magic Mask's outline is kept")
            if found["Façana"].sum() < 0.02 * found["Façana"].size:
                raise RuntimeError("Magic Mask found no house in the photo: mark it yourself in Photoshop (a layer «Façana»).")
            # v269 (the user: «it does not read it well; what do you read in the photo?»): the openings read as a person reads them. The
            # façade straightened (its four corners to a rectangle of its size in metres) is shown to Deepy, who says where each window,
            # door and glass wall is on it; those boxes, put back on the photo, take the place of Magic Mask's (which misses a glass wall
            # and takes a slatted panel for a window). Magic Mask's stay if Deepy is not there or says nothing.
            try:
                client = self.plugin.deepy
                if True:  # v270: the elevation drawing needs no Deepy; Deepy is asked only if it gives nothing
                    face_u8 = found["Façana"].astype(np.uint8)
                    contours, _ = cv2.findContours(face_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
                    quad = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True).reshape(-1, 2).astype(np.float32)
                    if len(quad) != 4:
                        quad = cv2.boxPoints(cv2.minAreaRect(hull)).astype(np.float32)
                    order = np.argsort(quad[:, 1])
                    top_two, bottom_two = quad[order[:2]], quad[order[2:]]
                    tl, tr = top_two[np.argsort(top_two[:, 0])]
                    bl, br = bottom_two[np.argsort(bottom_two[:, 0])]
                    ratio = (measured["width_m"] / max(0.5, measured["height_m"])) if measured else max(0.5, float(np.linalg.norm(tr - tl) / max(1.0, np.linalg.norm(bl - tl))))
                    rw = 1400
                    rh = max(200, int(rw / max(0.3, min(4.0, ratio))))
                    rect = np.float32([[0, 0], [rw, 0], [rw, rh], [0, rh]])
                    forward = cv2.getPerspectiveTransform(np.float32([tl, tr, br, bl]), rect)
                    straight = cv2.warpPerspective(rgb, forward, (rw, rh))
                    seen = folder / "exports" / f"{Path(kept).stem}_facana_recta.png"
                    seen.parent.mkdir(exist_ok=True)
                    Image.fromarray(straight).save(seen)
                    # v270 (the user's idea: «turn the real photo into a sketch and say what each thing is»): Qwen Image (Turbo first)
                    # redraws the straightened façade as a flat elevation drawing with each thing in its colour: the glass pure blue,
                    # the doors pure orange, the walls white. The colours are then read exactly: each blue or orange patch is an opening.
                    sketched = None
                    try:
                        config = self.config()
                        model = config.get("photo_model") or "qwen_image_21_turbo_7B"
                        aspect = min(QWEN_SIZES, key=lambda key: abs(math.log(rw / rh * int(QWEN_SIZES[key].split("x")[1]) / int(QWEN_SIZES[key].split("x")[0]))))
                        job.update(text="Qwen Image draws the façade as an elevation, each thing in its colour", progress=0.8)
                        made = next((path for path in self._generate(job, edit_settings(config, model, aspect, ELEVATION_PROMPT, [str(seen)]), 0.8, 0.86)
                                     if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                        if made is not None:
                            drawn = np.asarray(Image.open(made).convert("RGB").resize((rw, rh), Image.LANCZOS)).astype(np.int16)
                            red, green, blue = drawn[..., 0], drawn[..., 1], drawn[..., 2]
                            glass = (blue > 150) & (blue - red > 90) & (blue - green > 50)
                            door = (red > 170) & (green > 70) & (green < 190) & (blue < 90) & (red - green > 50)
                            sketched = []
                            for kind, mask in (("window", glass), ("door", door)):
                                mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
                                count_k, _labels_k, stats_k, _ = cv2.connectedComponentsWithStats(mask)
                                for label in range(1, count_k):
                                    x, y, w, h, area = stats_k[label]
                                    if area >= 0.002 * rw * rh:
                                        sketched.append({"kind": kind, "box": [x * 1000 / rw, y * 1000 / rh, (x + w) * 1000 / rw, (y + h) * 1000 / rh]})
                            Image.fromarray(drawn.astype(np.uint8)).save(seen.with_name(f"{Path(kept).stem}_facana_alcat.png"))
                            print(f"[Previs 3D] The façade's elevation by Qwen: {len(sketched)} openings")
                    except Exception as error:  # noqa: BLE001 - Deepy reads it then
                        if job.cancelled:
                            raise
                        print(f"[Previs 3D] The façade's elevation could not be drawn ({error})")
                    job.update(text="Deepy reads the windows and doors of the façade", progress=0.86)
                    request = ("This is one side of a house, straightened: its face fills the picture from corner to corner"
                               + (f", about {measured['width_m']:.1f} m wide and {measured['height_m']:.1f} m high" if measured else "") + ". "
                               "List every opening in this face: each window, each door, each glass wall or sliding glass door (one box for each "
                               "glazed opening, its frame included). Do not list wooden slat panels, cladding, plants, furniture seen through the "
                               "glass, or the roof. Answer with one JSON object and nothing else: {\"openings\": [{\"kind\": \"window\" or \"door\" "
                               "(a door, or glass reaching the floor that one walks through), \"box\": [left, top, right, bottom] from 0 to 1000 of "
                               "the picture's width and height}]}.")
                    answer = None
                    if sketched:  # the coloured elevation read exactly; Deepy checks it when it is there (it sees both pictures)
                        answer = sketched
                    elif not client.unavailable_reason:
                        with deepy_ask(client, request, media=[str(seen)], workspace="temporary", title=unique_title("Previs 3D - façade"),
                                       instructions=LOOK_ONCE + " Answer with the JSON object alone.") as deepy_job:
                            job.handle = deepy_job
                            result = deepy_job.result()
                            job.handle = None
                        answer = (any_json(str(result.reply or result.text or "")) or {}).get("openings") if result.status == "done" else None
                    if isinstance(answer, list) and answer:
                        back = cv2.getPerspectiveTransform(rect, np.float32([tl, tr, br, bl]))
                        windows_mask = np.zeros(rgb.shape[:2], np.uint8)
                        doors_mask = np.zeros(rgb.shape[:2], np.uint8)
                        for entry in answer:
                            try:
                                x0, y0, x1, y1 = (float(value) for value in entry.get("box"))
                            except (TypeError, ValueError, AttributeError):
                                continue
                            if max(x0, y0, x1, y1) <= 1.0:
                                x0, y0, x1, y1 = (value * 1000 for value in (x0, y0, x1, y1))
                            corners_r = np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) * np.float32([rw / 1000, rh / 1000])
                            on_photo = cv2.perspectiveTransform(corners_r[None], back)[0].astype(np.int32)
                            cv2.fillPoly(doors_mask if str(entry.get("kind")).lower().startswith("door") else windows_mask, [on_photo], 1)
                        if windows_mask.any() or doors_mask.any():
                            found["Finestres"], found["Portes"] = windows_mask > 0, doors_mask > 0
                            print(f"[Previs 3D] The façade read: {len(answer)} openings ({'the coloured elevation' if answer is sketched else 'Deepy'})")
            except Exception as error:  # noqa: BLE001 - Magic Mask's openings stand
                if job.cancelled:
                    raise
                print(f"[Previs 3D] Deepy could not read the façade ({error}): Magic Mask's openings are kept")
            # v267 (the user: «with DeepBump, as in v256»): the relief of the photo read by DeepBump (when downloaded), as a height: a
            # window or a door sits back in the wall; something Magic Mask took for one that does not (a poster, a painted sign, a
            # window's reflection on a car) goes to a layer of its own, «Dubtoses», for the user to look at
            height_map = None
            if self.deepbump_model() is not None:
                try:
                    job.update(text="DeepBump reads the relief of the façade", progress=0.8)
                    small = np.asarray(Image.fromarray(rgb).resize((max(64, rgb.shape[1] * 768 // max(rgb.shape[:2])),
                                                                    max(64, rgb.shape[0] * 768 // max(rgb.shape[:2]))), Image.LANCZOS))
                    normal = self._deepbump_normals(small)
                    nz = np.maximum(normal[2], 0.2)
                    p, q = -normal[0] / nz, normal[1] / nz  # its green points up: the rows go down
                    hh, ww = p.shape
                    u, v = np.fft.fftfreq(ww)[None, :], np.fft.fftfreq(hh)[:, None]
                    spread = (2 * np.pi) ** 2 * (u ** 2 + v ** 2)
                    spread[0, 0] = 1.0
                    depth = -((2j * np.pi * u) * np.fft.fft2(p) + (2j * np.pi * v) * np.fft.fft2(q)) / spread
                    depth[0, 0] = 0
                    height_map = cv2.resize(np.real(np.fft.ifft2(depth)).astype(np.float32), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LINEAR)
                except Exception as error:  # noqa: BLE001 - the detection stands without it
                    print(f"[Previs 3D] DeepBump could not read the façade's relief: {error}")
            doubtful = np.zeros(rgb.shape[:2], np.uint8)

            def sits_back(x: int, y: int, w: int, h: int) -> bool:
                if height_map is None:
                    return True
                ring = max(3, int(0.25 * min(w, h)))
                outer = height_map[max(0, y - ring):y + h + ring, max(0, x - ring):x + w + ring]
                inner = height_map[y:y + h, x:x + w]
                around = (outer.sum() - inner.sum()) / max(1, outer.size - inner.size)
                spread_here = float(np.std(outer)) or 1.0
                return (around - float(inner.mean())) / spread_here > -0.15  # not clearly standing out of the wall
            # each window and door on its own, a little cleaned (a frame's bars joined, specks out); the face holds them all
            colours = {"Façana": (230, 30, 60), "Finestres": (30, 120, 255), "Portes": (240, 140, 0)}
            layers = [("Foto", np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]))]
            least = 0.0006 * rgb.shape[0] * rgb.shape[1]
            face = found["Façana"] | found["Finestres"] | found["Portes"]
            for name in ("Façana", "Finestres", "Portes"):
                mask = (face if name == "Façana" else found[name] & face).astype(np.uint8)
                mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
                count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
                clean = np.zeros_like(mask)
                for label in range(1, count):
                    if stats[label, cv2.CC_STAT_AREA] >= least:
                        if name == "Façana":
                            clean[labels == label] = 1
                        else:  # an opening as its box: Photoshop-straight, as the user would paint it
                            x, y, w, h = stats[label, :4]
                            if sits_back(int(x), int(y), int(w), int(h)):
                                clean[y:y + h, x:x + w] = 1
                            else:
                                doubtful[y:y + h, x:x + w] = 1
                if name == "Portes":
                    clean &= 1 - (layers[-1][1][..., 3] > 0).astype(np.uint8)  # a door is not a window too
                drawn = np.zeros((*mask.shape, 4), np.uint8)
                drawn[clean > 0] = (*colours[name], 255)
                layers.append((name, drawn, 150))
            if doubtful.any():
                drawn = np.zeros((*doubtful.shape, 4), np.uint8)
                drawn[doubtful > 0] = (200, 200, 40, 255)
                layers.append(("Dubtoses", drawn, 150))
            target = f"exports/{Path(kept).stem}_facana.psd"
            (folder / "exports").mkdir(exist_ok=True)
            psdlayers.write_psd(folder / target, layers)
            count = cv2.connectedComponents(doubtful)[0] - 1 if doubtful.any() else 0
            read = self.facade_photo_read(scene_id, target)
            if measured and measured.get("top_storey"):  # v272: the top storey's span measured on the wall in metres
                t0, t1 = measured["top_storey"]
                read["top_storey"] = [t0, t1] if (t0 > 0.03 or t1 < 0.97) else None
            return {**read, "psd": target, "facade_photo": True, "relief": height_map is not None, "doubtful": int(count), "measured": measured}

        return self._start("facade", scene_id, "Façade marked on the photo", work)

    def facade_photo_apply(self, scene_id: str, side: str, openings: list[dict[str, Any]], depth: float = 0.3,
                           top_storey: list[float] | None = None, side_face: dict[str, Any] | None = None,
                           only_top: bool = False) -> dict[str, Any]:
        """v187: one side of the house built from the plans («Parets dibuixades»), built again with the openings of its photo: on each
        storey, its wall on that side taken away (with the windows, doors, lintels and sills the plan put in it) and put back round the
        photo's openings, with a window (from the floor: a «Finestral») or a door in each."""
        from . import facadephoto
        if side not in facadephoto.SIDES:
            raise ValueError("Say which side of the house the photo shows.")
        how = facadephoto.SIDES[side]
        along, across, outward = how["axis"], how["face"], how["outward"]
        scene = self.store.get(scene_id)
        built = [item for item in scene["objects"] if isinstance(item.get("drawn_walls"), int)]
        walls = [item for item in built if item.get("type") == "wall"]
        if not walls:
            raise ValueError("First build the walls with «Walls drawn on the plan (PSD)».")

        def extent(item: dict[str, Any]) -> dict[str, float]:  # half sizes along x and z, the turn taken into account
            size = item.get("size") or {}
            w, d = float(size.get("w", 0)), float(size.get("d", 0))
            if abs(abs(float((item.get("rotation") or [0, 0, 0])[1])) % 180 - 90) < 1:
                w, d = d, w
            return {"x": w / 2, "z": d / 2}

        def at(item: dict[str, Any], axis: str) -> float:
            return float(item["position"][0 if axis == "x" else 2])

        storeys = sorted({item["drawn_walls"] for item in walls})
        fitted = None
        if top_storey and len(storeys) > 1:
            # v189: the photo's face is the bottom storey's; the top storey is as wide as the top edge of the outline: it is made that
            # wide (its plan's shape kept, the scale taken from the photo), its face on this side kept in line with the one below
            first, last = storeys[0], storeys[-1]
            base = [item for item in walls if item["drawn_walls"] == first]
            b_low = min(at(item, along) - extent(item)[along] for item in base)
            b_high = max(at(item, along) + extent(item)[along] for item in base)
            b_outer = (max if outward > 0 else min)(at(item, across) + outward * extent(item)[across] for item in base)
            mine_top = [item for item in scene["objects"] if item.get("drawn_walls") == last and not item.get("drawn_slab")]
            top_walls = [item for item in mine_top if item.get("type") == "wall"]
            t_low = min(at(item, along) - extent(item)[along] for item in top_walls)
            t_high = max(at(item, along) + extent(item)[along] for item in top_walls)
            t_outer = (max if outward > 0 else min)(at(item, across) + outward * extent(item)[across] for item in top_walls)
            u0, u1 = sorted(float(v) for v in top_storey[:2])
            if how["left_is_low"]:
                want_low, want_high = b_low + u0 * (b_high - b_low), b_low + u1 * (b_high - b_low)
            else:
                want_low, want_high = b_high - u1 * (b_high - b_low), b_high - u0 * (b_high - b_low)
            factor = (want_high - want_low) / max(0.01, t_high - t_low)
            if 0.4 <= factor <= 2.5 and (abs(factor - 1) > 0.02 or abs(want_low - t_low) > 0.05):
                pivot = {along: t_low, across: t_outer}
                goal = {along: want_low, across: b_outer}
                for item in mine_top:
                    position = list(item["position"])
                    for axis, index in (("x", 0), ("z", 2)):
                        position[index] = round(goal[axis] + (position[index] - pivot[axis]) * factor, 3)
                    size = dict(item.get("size") or {})
                    for key in ("w", "d"):
                        if key in size:
                            size[key] = round(float(size[key]) * factor, 3)
                    item["position"], item["size"] = position, size
                    if item.get("type") == "wall":  # walls keep their thickness: only their length follows the scale
                        half = extent(item)
                        thin = "d" if half["z"] < half["x"] else "w"
                        if abs(abs(float((item.get("rotation") or [0, 0, 0])[1])) % 180 - 90) < 1:
                            thin = "w" if thin == "d" else "d"
                        size[thin] = round(float(size[thin]) / factor, 3)
                fitted = {"level": last, "factor": round(factor, 3), "width": round(want_high - want_low, 2)}
                # v196: written down for the storey: what is put on it later from its plan (furniture, a terrace) follows the same fit
                record_path = self.store.folder(scene_id) / "drawn" / f"level_{last}.json"
                if record_path.exists():
                    record = json.loads(record_path.read_text(encoding="utf-8"))
                    old_offset = record.get("offset") or [0.0, 0.0]
                    shift = {"x": float(old_offset[0]), "z": float(old_offset[1])}
                    new_offset = {axis: goal[axis] - pivot[axis] * factor + shift[axis] * factor for axis in ("x", "z")}
                    record["metres_per_pixel"] = float(record.get("metres_per_pixel") or 0) * factor
                    record["offset"] = [round(new_offset["x"], 4), round(new_offset["z"], 4)]
                    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        reference = storeys[-1] if only_top else storeys[0]  # v191: a side seen of the top storey alone measures on that storey
        low = min(at(item, along) - extent(item)[along] for item in walls if item["drawn_walls"] == reference)
        high = max(at(item, along) + extent(item)[along] for item in walls if item["drawn_walls"] == reference)
        ground = min(float(item["position"][1]) for item in walls if not only_top or item["drawn_walls"] == storeys[-1])
        top = max(float(item["position"][1]) + float(item["size"]["h"]) for item in walls)
        span = high - low

        def placed(opening: dict[str, Any]) -> tuple[float, float, float, float, str]:
            u0, u1 = opening["u"]
            v0, v1 = opening["v"]
            a0, a1 = (low + u0 * span, low + u1 * span) if how["left_is_low"] else (high - u1 * span, high - u0 * span)
            return a0, a1, top - v1 * (top - ground), top - v0 * (top - ground), opening.get("kind", "window")

        holes_all = [placed(opening) for opening in openings if opening.get("kind") in ("window", "door")]
        # v188: the recesses (the frame stands out round them by depth) and the wood panels in them
        recesses_all = [placed(opening)[:4] for opening in openings if opening.get("kind") == "recess"]
        woods_all = [placed(opening)[:4] for opening in openings if opening.get("kind") == "wood"]
        depth = min(1.0, max(0.05, float(depth or 0.3)))
        infill = 0.12
        objects = list(scene["objects"])
        done = []
        for level in sorted({item["drawn_walls"] for item in walls}):
            if only_top and level != storeys[-1]:
                continue
            mine = [item for item in objects if item.get("drawn_walls") == level and item.get("type") != "plane" and not item.get("drawn_slab")]
            level_walls = [item for item in mine if item.get("type") == "wall"]
            if not level_walls:
                continue
            outer = (max if outward > 0 else min)(at(item, across) + outward * extent(item)[across] for item in level_walls)

            def on_face(item: dict[str, Any]) -> bool:
                half = extent(item)
                if abs(at(item, across) + outward * half[across] - outer) > 0.04:
                    return False
                return half[along] >= half[across] or item.get("shape") in ("door", "window")  # along this side, not a wall running off it
            face = [item for item in mine if on_face(item)]
            face_walls = [item for item in face if item.get("type") == "wall"]
            if not face_walls:
                continue
            thick = float(np.median([extent(item)[across] * 2 for item in face_walls]))
            # v188: and whatever stands in that wall's thickness, though thinner than it (a door or a lintel the plan made over a
            # narrower gap): left behind it would stand inside the new glass
            reach = max(thick, 0.3)  # a room is deeper than this: no wall inside the house stands so near the outside, parallel to it
            face += [item for item in mine if item not in face and 0 <= outward * (outer - at(item, across)) <= reach
                     and (extent(item)[along] >= extent(item)[across] or item.get("shape") in ("door", "window"))]
            # v190 (the user: «there is wood here too and you did not put it»): the face runs to the house's outside corners, the side
            # walls' thickness included; a panel at the corner was cut to nothing at the side wall's inner face
            a0 = min(at(item, along) - extent(item)[along] for item in level_walls)
            a1 = max(at(item, along) + extent(item)[along] for item in level_walls)
            y0 = min(float(item["position"][1]) for item in level_walls)
            y1 = max(float(item["position"][1]) + float(item["size"]["h"]) for item in face_walls)
            def clipped(h0: float, h1: float, b: float, t: float) -> tuple[float, float, float, float] | None:
                h0, h1, b, t = max(h0, a0), min(h1, a1), max(b, y0), min(t, y1)
                if h1 - h0 < 0.2 or t - b < 0.2:
                    return None
                if b - y0 < 0.25:  # down to the floor (a sliding glass door, a door)
                    b = y0
                if y1 - t < 0.12:
                    t = y1
                return h0, h1, b, t
            holes = [(*box, kind) for *raw, kind in holes_all if (box := clipped(*raw))]
            recesses = [box for raw in recesses_all if (box := clipped(*raw))]
            woods = [box for raw in woods_all if (box := clipped(*raw))]

            def within(hole: tuple, room: tuple) -> bool:
                return hole[0] >= room[0] - 0.15 and hole[1] <= room[1] + 0.15 and hole[2] >= room[2] - 0.15 and hole[3] <= room[3] + 0.15
            if recesses:  # the frame as deep as the recess and its infill: no crack between them
                thick = max(thick, depth + infill)
            middle = outer - outward * thick / 2
            back = outer - outward * (depth + infill / 2)
            # v189 (the user: «it made a little grey column»): a wall inside the house running out to this side (between two rooms)
            # stops at the glass set back in a recess, not at the outside: its end would stand out in the recess like a column
            stop = back - outward * infill / 2
            for item in mine:
                if item.get("type") != "wall" or item in face:
                    continue
                half = extent(item)
                if half[across] <= half[along]:
                    continue
                centre_along = at(item, along)
                if not any(room[0] - 0.05 <= centre_along <= room[1] + 0.05 for room in recesses):
                    continue
                near_end = at(item, across) + outward * half[across]
                if outward * (near_end - stop) <= 0.005:
                    continue
                far_end = at(item, across) - outward * half[across]
                length = abs(stop - far_end)
                if length < 0.05:
                    continue
                position = list(item["position"])
                position[0 if across == "x" else 2] = round((stop + far_end) / 2, 3)
                size = dict(item["size"])
                turned = abs(abs(float((item.get("rotation") or [0, 0, 0])[1])) % 180 - 90) < 1
                key = ("w" if across == "x" else "d") if not turned else ("d" if across == "x" else "w")
                size[key] = round(length, 3)
                item["position"], item["size"] = position, size
            gone = {item["id"] for item in face}
            objects = [item for item in objects if item["id"] not in gone]
            tag = f"photo{level}"

            def put(a_lo: float, a_hi: float, b: float, t: float, plane: float | None = None, depth_of: float | None = None, **extra: Any) -> None:
                length = a_hi - a_lo
                centre = (a_lo + a_hi) / 2
                across_at = middle if plane is None else plane
                deep = thick if depth_of is None else depth_of
                position = [centre, round(b, 3), across_at] if along == "x" else [across_at, round(b, 3), centre]
                turned = extra.get("type") == "box" and along == "z"
                size = {"w": round(length if (along == "x" or turned) else deep, 3), "h": round(t - b, 3),
                        "d": round(deep if (along == "x" or turned) else length, 3)}
                objects.append({"rotation": [0, 90 if turned else 0, 0], **extra, "id": f"{tag}_{len(objects)}_{uuid.uuid4().hex[:4]}",
                                "position": [round(position[0], 3), position[1], round(position[2], 3)], "size": size, "scale": [1, 1, 1],
                                "level": level, "house_part": True, "drawn_walls": level})
            inset = [hole for hole in holes if any(within(hole, room) for room in recesses)]
            straight = [hole for hole in holes if hole not in inset]
            render = "#c9c2b5" if recesses else ""
            for lo, hi, b, t in facadephoto.wall_minus(a0, a1, y0, y1, [hole[:4] for hole in straight] + recesses):
                put(lo, hi, b, t, type="wall", name="Paret (façana)", **({"color": render} if render else {}))
            for room in recesses:  # set back in it: the glass, the wood, and wall where there is neither
                mine_holes = [hole for hole in inset if within(hole, room)]
                # v189: the glass to the recess's sides, the wood to the glass and the sides, when drawn a little short of them
                mine_holes = [(*box, hole[4]) for box, hole in zip(facadephoto.snapped([h[:4] for h in mine_holes], [room[0], room[1]], levels=[room[2], room[3]]), mine_holes)]
                edges = [room[0], room[1]] + [v for hole in mine_holes for v in hole[:2]]
                woods = facadephoto.snapped(woods, edges, levels=[room[2], room[3]])
                for piece in facadephoto.wall_minus(*room, [hole[:4] for hole in mine_holes]):
                    planks = [(max(w[0], piece[0]), min(w[1], piece[1]), max(w[2], piece[2]), min(w[3], piece[3])) for w in woods]
                    planks = [w for w in planks if w[1] - w[0] > 0.05 and w[3] - w[2] > 0.05]
                    for lo, hi, b, t in planks:
                        put(lo, hi, b, t, plane=back, depth_of=infill, type="wall", name="Fusta", color="#a8784c")
                    for lo, hi, b, t in facadephoto.wall_minus(*piece, planks):
                        put(lo, hi, b, t, plane=back, depth_of=infill, type="wall", name="Paret (entrada)", **({"color": render} if render else {}))
                for lo, hi, b, t, kind in mine_holes:
                    name = "Porta" if kind == "door" else ("Finestral" if b <= y0 + 0.01 else "Finestra")
                    put(lo, hi, b, t, plane=back, depth_of=infill, type="box", shape=kind, name=name)
            for lo, hi, b, t, kind in straight:
                name = "Porta" if kind == "door" else ("Finestral" if b <= y0 + 0.01 else "Finestra")
                put(lo, hi, b, t, type="box", shape=kind, name=name)
            done.append({"level": level, "openings": len(holes), "recesses": len(recesses), "wood": len(woods), "length": round(a1 - a0, 2)})
        if not done:
            raise ValueError("No wall of the house stands on that side.")
        objects = self._drawn_slabs(objects)  # v189: the slab under a storey made smaller follows it
        saved = self.store.save(scene_id, {**scene, "objects": objects}, author="house")
        result = {"revision": saved["revision"], "levels": done, "width": round(span, 2), "height": round(top - ground, 2), "fitted": fitted}
        if side_face and side_face.get("openings") and not only_top:  # v191: and the top storey's side that shows to the right
            try:
                beside = self.facade_photo_apply(scene_id, facadephoto.RIGHT_OF[side], side_face["openings"], depth, only_top=True)
                result.update(revision=beside["revision"], side=beside["levels"])
            except ValueError:
                result["side"] = []
        return result

    @staticmethod
    def _drawn_slabs(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """v188 (the house built from drawn walls showed a gap between its storeys): under each storey's floor, a slab from the top of
        the walls of the storey below up to it, the floor's shape. Made again whenever a storey is built, in whichever order."""
        objects = [item for item in objects if not item.get("drawn_slab")]
        built = {item["drawn_walls"] for item in objects if isinstance(item.get("drawn_walls"), int)}
        for level in sorted(built):
            if level - 1 not in built:
                continue
            below = [item for item in objects if item.get("drawn_walls") == level - 1 and item.get("type") == "wall"]
            floors = [item for item in objects if item.get("drawn_walls") == level and item.get("type") == "plane"]
            if not below or not floors:
                continue
            under_top = max(float(item["position"][1]) + float(item["size"]["h"]) for item in below)
            for floor in floors:
                gap = float(floor["position"][1]) - under_top
                if gap < 0.02:
                    continue
                objects.append({**floor, "id": f"{floor['id']}_slab", "type": "box", "name": "Forjat", "drawn_slab": True,
                                "position": [floor["position"][0], round(under_top, 3), floor["position"][2]],
                                "size": {**floor["size"], "h": round(gap, 3)}})
        # v190: and each storey's own ceiling over its floor's shape: where the one above is smaller (or there is none), the house is
        # not left open to the sky; as thick as the floor above stands over the walls, or 0.3 m on top
        for level in sorted(built):
            walls = [item for item in objects if item.get("drawn_walls") == level and item.get("type") == "wall"]
            floors = [item for item in objects if item.get("drawn_walls") == level and item.get("type") == "plane"]
            if not walls or not floors:
                continue
            wall_top = max(float(item["position"][1]) + float(item["size"]["h"]) for item in walls)
            above = [item for item in objects if item.get("drawn_walls") == level + 1 and item.get("type") == "plane"]
            thick = (float(above[0]["position"][1]) - wall_top) if above else 0.3
            if thick < 0.02:
                thick = 0.3
            for floor in floors:
                objects.append({**floor, "id": f"{floor['id']}_roof", "type": "box", "name": "Coberta" if not above else "Forjat",
                                "drawn_slab": True, "position": [floor["position"][0], round(wall_top, 3), floor["position"][2]],
                                "size": {**floor["size"], "h": round(thick, 3)}})
        return objects

    def drawn_walls_build(self, scene_id: str, read: dict[str, Any], metres_per_pixel: float, level: int = 0, height: float = 2.6,
                          outdoor_only: bool = False) -> dict[str, Any]:
        """The walls read from the drawing, checked by the user (which gap is a door, a window, a way through or nothing; the scale),
        built on their storey: the walls of full height, a lintel and a door in each door, a wall under and over each window and the
        window, the floor they close in, and a camera looking straight down with the plan on it. Built again, they replace the last."""
        from . import drawnwalls

        def storey_word(number: int) -> str:
            return {0: "planta baixa", 1: "primera planta", 2: "segona planta", 3: "tercera planta", -1: "soterrani"}.get(number, f"planta {number}")
        scale = float(metres_per_pixel or 0)
        if not (0.001 <= scale <= 0.2):
            raise ValueError("Give the scale: the house's width in metres.")
        height = min(6.0, max(2.0, float(height or 2.6)))
        level = int(level or 0)
        walls = [[float(v) for v in box[:4]] for box in read.get("walls") or [] if len(box) >= 4]
        if not walls:
            raise ValueError("There are no walls to build.")
        gaps = [gap for gap in read.get("gaps") or [] if isinstance(gap, dict) and len(gap.get("box") or []) == 4]
        size = tuple(int(v) for v in (read.get("size") or [0, 0])[:2])
        x0, z0, x1, z1 = (read.get("extent") or [0, 0, size[0], size[1]])[:4]
        centre = ((x0 + x1) / 2, (z0 + z1) / 2)
        if outdoor_only:  # v192: the deck and the pool alone, the storey's walls (and what the user did to them) left as they are
            saved_record = self.store.folder(scene_id) / "drawn" / f"level_{level}.json"
            if saved_record.exists():  # where those walls were put: the same scale and centre
                before = json.loads(saved_record.read_text(encoding="utf-8"))
                scale = float(before.get("metres_per_pixel") or scale)
                bx0, bz0, bx1, bz1 = (before.get("read") or {}).get("extent") or [x0, z0, x1, z1]
                centre = ((bx0 + bx1) / 2, (bz0 + bz1) / 2)
                shift_x, shift_z = (float(v) for v in (before.get("offset") or [0.0, 0.0]))
            else:
                shift_x = shift_z = 0.0
            made = drawnwalls.outdoor_objects(read.get("outdoor") or {}, scale, centre)
            if not made:
                raise ValueError("There is no terrace or pool on the file: layers «Terrassa» and «Piscina».")
            scene = self.store.get(scene_id)
            elevation = next((float(entry.get("elevation") or 0) for entry in scene.get("levels") or [] if entry.get("id") == level), 0.0)
            objects = [item for item in scene["objects"] if not (item.get("drawn_outdoor") and item.get("drawn_walls") == level)]
            for index, item in enumerate(made):
                position = item["position"]
                objects.append({**item, "id": f"out{level}_{index}_{uuid.uuid4().hex[:4]}", "position": [round(position[0] + shift_x, 3), round(position[1] + elevation, 3), round(position[2] + shift_z, 3)],
                                "scale": [1, 1, 1], "level": level, "house_part": True, "drawn_walls": level})
            saved = self.store.save(scene_id, {**scene, "objects": objects}, author="house")
            return {"revision": saved["revision"], "walls": 0, "doors": 0, "windows": 0, "level": level, "camera": "",
                    "terrace": sum(1 for item in made if item["name"] == "Terrassa"), "pool": sum(1 for item in made if item["name"] == "Piscina"),
                    "width": round((x1 - x0) * scale, 2), "depth": round((z1 - z0) * scale, 2)}
        # v259 (the user: «it lets me make one storey only: one, then the other, and the two together»): a storey drawn on a plan of the
        # same size as one already built (the plans of one house, framed alike) goes over it where the drawing puts it: the same centre
        # for both, so a storey set back or smaller stays in its place, not centred on the one below
        others = [entry for entry in self._drawn_storeys(scene_id) if entry["level"] != level and not entry["from_house"]
                  and list(entry.get("size") or []) == list(size) and entry.get("extent")]
        if others:
            reference = min(others, key=lambda entry: abs(entry["level"] - level))
            rx0, rz0, rx1, rz1 = reference["extent"][:4]
            centre = tuple(reference["centre"]) if reference.get("centre") else ((rx0 + rx1) / 2, (rz0 + rz1) / 2)
        made = drawnwalls.wall_objects(walls, gaps, scale, height, centre) + drawnwalls.floor_objects(walls, gaps, scale, centre, size)
        made += drawnwalls.outdoor_objects(read.get("outdoor") or {}, scale, centre)  # v192: the deck and the pool
        # v205: the walls' file of a house built from its plans, put right: on the plan where the house was, in place of its walls
        house = self._house_record_for(scene_id, list(size), level)
        house_rooms: set[str] = set()
        shift = (0.0, 0.0)
        if house:
            scale = float(house["metres_per_pixel"])
            made = drawnwalls.wall_objects(walls, gaps, scale, height, centre) + drawnwalls.floor_objects(walls, gaps, scale, centre, size)
            made += drawnwalls.outdoor_objects(read.get("outdoor") or {}, scale, centre)
            hx, hz = (float(value) for value in house.get("offset") or [0.0, 0.0])
            shift = ((centre[0] - size[0] / 2) * scale + hx, (centre[1] - size[1] / 2) * scale + hz)
            house_rooms = set(house.get("house_rooms") or [])
            for item in made:
                item["position"] = [round(item["position"][0] + shift[0], 3), item["position"][1], round(item["position"][2] + shift[1], 3)]
        scene = self.store.get(scene_id)
        levels = {entry.get("id"): entry for entry in scene.get("levels") or []}
        if level not in levels:  # a new storey: on top of the one below (its ceiling and a slab), or the ground
            below = levels.get(level - 1)
            elevation = (float(below.get("elevation") or 0) + 2.7 + SLAB) if below and level > 0 else 3.0 * level
            levels[level] = {"id": level, "name": storey_word(level).capitalize(), "elevation": round(elevation, 3)}
        elevation = float(levels[level].get("elevation") or 0.0)
        tag = f"drawn{level}"
        objects = [item for item in scene["objects"] if item.get("drawn_walls") != level]
        if house_rooms:  # v205: the house's own walls, floors, doors and windows on this storey go; its furniture and stairs stay
            stays = ("plan_stairs", "plan_landing", "plan_column")
            objects = [item for item in objects if not ((item.get("level") or 0) == level and (item.get("room") in house_rooms or item.get("gap_fill"))
                       and (item.get("house_part") or item.get("shape") in ("door", "window")) and not any(item.get(key) for key in stays))]
        for index, item in enumerate(made):
            position = item["position"]
            objects.append({**item, "id": f"{tag}_{index}_{uuid.uuid4().hex[:4]}", "position": [position[0], round(position[1] + elevation, 3), position[2]],
                            "scale": [1, 1, 1], "level": level, "house_part": True, "drawn_walls": level})
        objects = self._drawn_slabs(objects)  # v188: the storeys joined: a slab under each upper one, down to the walls below
        width_m, depth_m = (x1 - x0) * scale, (z1 - z0) * scale
        cameras = [camera for camera in scene.get("cameras") or [] if camera.get("id") != f"cam_{tag}"]
        plan = str(read.get("plan") or "")
        if plan:  # looking straight down at the storey with the plan on it, to see the walls sit on the drawing
            span = max(width_m, depth_m, 2.0)
            cameras.append({"id": f"cam_{tag}", "name": f"{storey_word(level).capitalize()} (parets dibuixades)",
                            "position": [round(shift[0], 3), round(elevation + span * 1.6 + 1.0, 3), round(shift[1] + 0.02, 3)],
                            "target": [round(shift[0], 3), round(elevation, 3), round(shift[1], 3)],
                            "lens": 24, "roll": 0, "plate": plan, "plate_opacity": 0.5})
        saved = self.store.save(scene_id, {**scene, "objects": objects, "cameras": cameras, "levels": [levels[key] for key in sorted(levels)]},
                                author="house")
        record = {"level": level, "height": height, "metres_per_pixel": scale, "centre": [round(float(value), 2) for value in centre], "read": {key: read.get(key) for key in
                  ("size", "walls", "gaps", "extent", "source", "plan", "layer", "layer_name", "outdoor")}}
        if house:  # v205: still the house's storey (its place, its files), now with these walls
            record.update({"from_house": True, "house_rooms": sorted(house_rooms), "offset": [round(shift[0], 4), round(shift[1], 4)],
                           "house_psd": house.get("house_psd") or {}})
        (self.store.folder(scene_id) / "drawn").mkdir(exist_ok=True)
        (self.store.folder(scene_id) / "drawn" / f"level_{level}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        kinds = [gap.get("kind") for gap in gaps]
        return {"revision": saved["revision"], "walls": sum(1 for item in made if item.get("type") == "wall"), "doors": kinds.count("door"),
                "windows": kinds.count("window"), "width": round(width_m, 2), "depth": round(depth_m, 2), "level": level,
                "camera": f"cam_{tag}" if plan else ""}

    def rooms_from_walls(self, scene_id: str, plan: str, house: dict[str, Any]) -> dict[str, Any]:
        """v175 (the user: «why does Deepy find plans so hard?»): the rooms of a storey found by the plugin itself, from the walls drawn
        on the plan, each in its exact shape; Deepy's reading only names them (the room of its reading that lies most over each space).
        The doorways are closed for a moment so that one room does not run into the next; each space is cut into rectangles (an L is
        two, one space). Rooms outside (a terrace, a pool) and rooms the user drew by hand stay as they are."""
        import cv2
        import numpy as np
        from .scanplan import _rectangles
        folder = self.store.folder(scene_id)
        path = (folder / str(plan)).resolve()
        if ".." in str(plan) or not path.is_file() or folder.resolve() not in path.parents:
            raise ValueError("That plan is not in this scene.")
        traced = [line for line in (house.get("traced") or []) if isinstance(line, (list, tuple)) and len(line) == 4]
        house = tidy_house(house)
        image = house.get("plan_image") or {}
        if not image.get("metres_per_pixel"):
            raise ValueError("This storey has no scale read from its plan.")
        layers = plan_layers(path)
        if layers is None:
            raise ValueError("The plan cannot be read.")
        walls, _, factor = layers
        per_metre = factor / float(image["metres_per_pixel"])  # mask pixels per metre
        if traced:  # v177: the walls the user traced over the plan, as they are: nothing read, nothing filtered
            walls = np.zeros(walls.shape, np.uint8)
            thick = max(2, int(round(0.15 * per_metre)))
            for x0, z0, x1, z1 in traced:
                cv2.line(walls, (int(round(float(x0) * per_metre)), int(round(float(z0) * per_metre))),
                         (int(round(float(x1) * per_metre)), int(round(float(z1) * per_metre))), 1, thick)
        # v176: the walls CubiCasa and the structure detector found, kept where the plan draws them (saved when the plan was read):
        # clean walls with no furniture; else the drawing's own, filtered below
        from_models = bool(traced)  # traced walls are clean too: not filtered as a drawing is
        saved = folder / "masks" / f"{Path(str(plan)).stem}_walls.png"
        if saved.is_file() and not traced:
            models = cv2.imread(str(saved), cv2.IMREAD_GRAYSCALE)
            if models is not None and models.shape == walls.shape and float((models > 0).mean()) > 0.01:
                walls, from_models = (models > 0).astype(np.uint8), True
        # walls only: bands at least 8 cm thick that run straight for 60 cm or more (a bath, a bed or a wardrobe drawn in grey is a blob,
        # a furniture line is thin): on an illustrated plan the mask takes the fittings for walls, and a bathroom vanished under them
        # in the picture's own pixels, not in metres: the scale of a plan with no sizes on it is only a guess, and a guess too small
        # once took the inside walls away with the furniture
        if not from_models:
            k = 3
            solid = cv2.morphologyEx(walls, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
            run = max(12, int(max(walls.shape) / 22))
            walls = cv2.morphologyEx(solid, cv2.MORPH_OPEN, np.ones((1, run), np.uint8)) | cv2.morphologyEx(solid, cv2.MORPH_OPEN, np.ones((run, 1), np.uint8))
        limits_path = folder / "masks" / f"{Path(str(plan)).stem}_limits.png"  # v212: edges of rooms with no wall (the structure file)
        limits = cv2.imread(str(limits_path), cv2.IMREAD_GRAYSCALE) if limits_path.is_file() and not traced else None
        limits = (limits > 0).astype(np.uint8) if limits is not None and limits.shape == walls.shape else None
        if limits is not None:
            inside = (plan_inside(walls, int(1.0 * per_metre)) > 0) & (walls == 0)
            walls = walls | limits
        else:
            inside = None
        inside = ((plan_inside(walls, int(1.0 * per_metre)) > 0) & (walls == 0)) if inside is None else (inside & (walls == 0))
        # the doorways closed (up to 1.1 m): the walls thickened by half a door, the spaces found, then grown back to their walls
        door = max(2, int(0.55 * per_metre))
        thick = cv2.dilate(walls, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * door + 1, 2 * door + 1)))
        cores = (inside & (thick == 0)).astype(np.uint8)
        count, labels = cv2.connectedComponents(cores, connectivity=4)
        least = 1.2 * per_metre * per_metre  # a space smaller than 1.2 m² is a duct or a gap
        sizes = np.bincount(labels.ravel(), minlength=count)
        keep_ids = [index for index in range(1, count) if sizes[index] >= least * 0.3]
        grown = np.where(np.isin(labels, keep_ids), labels, 0).astype(np.float32)
        free = inside.astype(bool)
        kernel = np.ones((3, 3), np.uint8)
        for _ in range(door + 2):
            spread = cv2.dilate(grown, kernel)
            grown = np.where((grown == 0) & free, spread, grown)
        # a second look for the small rooms left out (a bathroom full of fittings): what no room took, with narrower doors closed
        small_door = max(2, int(0.3 * per_metre))
        thin = cv2.dilate(walls, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * small_door + 1, 2 * small_door + 1)))
        rest = (free & (grown == 0) & (thin == 0)).astype(np.uint8)
        more, more_labels, more_stats, _ = cv2.connectedComponentsWithStats(rest, connectivity=4)
        next_id = float(count + 1)
        for index in range(1, more):
            # a room, not a window's recess or a scrap by a wall: 1.5 m² at least once grown, 60 cm across at least before
            if more_stats[index, cv2.CC_STAT_AREA] >= 0.6 * per_metre * per_metre and \
                    min(more_stats[index, cv2.CC_STAT_WIDTH], more_stats[index, cv2.CC_STAT_HEIGHT]) >= 0.6 * per_metre:
                grown[more_labels == index] = next_id
                keep_ids.append(int(next_id))
                next_id += 1
        for _ in range(small_door + 2):
            spread = cv2.dilate(grown, kernel)
            grown = np.where((grown == 0) & free, spread, grown)
        # the rooms that stay: outside ones and the ones drawn by hand
        kept = [room for room in house["rooms"] if room.get("outdoor") or room.get("drawn") or OUTDOOR_NAME.search(room["room"])]
        read = [room for room in house["rooms"] if room not in kept]
        cell = max(1, int(round(per_metre * 0.05)))  # 5 cm cells for the rectangles
        found, used_names, joins = [], set(), []

        def rect_mask(room: dict[str, Any]) -> tuple[slice, slice]:
            return (slice(max(0, int(room["z"] * per_metre)), max(0, int((room["z"] + room["depth"]) * per_metre))),
                    slice(max(0, int(room["x"] * per_metre)), max(0, int((room["x"] + room["width"]) * per_metre))))

        # v257 (the user: «the walls in red are right, why does it make the plan wrong?»): a space with no wall between two rooms (the
        # stairs open onto the landing, a kitchen onto the living room) was one room, named after the bigger: the landing became
        # «Stairs (2)». A space that holds two or more rooms of Deepy's reading (each mostly inside it) is cut between them: each of its
        # points goes to the room it lies in, or the nearest; the parts are named so, and stay open to each other.
        spaces: list[tuple[np.ndarray, dict[str, Any] | None]] = []
        for label in keep_ids:
            region = grown == label
            held = []
            for room in read:
                rows, cols = rect_mask(room)
                own = float(max(1, (rows.stop - rows.start) * (cols.stop - cols.start)))
                if room["width"] * room["depth"] >= 1.5 and float(region[rows, cols].sum()) / own > 0.5:
                    held.append(room)
            if len(held) < 2:
                spaces.append((region, None))
                continue
            ys, xs = np.nonzero(region)
            distance = np.stack([np.hypot(np.clip(xs / per_metre, room["x"], room["x"] + room["width"]) - xs / per_metre,
                                          np.clip(ys / per_metre, room["z"], room["z"] + room["depth"]) - ys / per_metre) for room in held])
            nearest = distance.argmin(axis=0)
            pieces = []
            for index, room in enumerate(held):
                piece = np.zeros_like(region)
                piece[ys[nearest == index], xs[nearest == index]] = True
                spaces.append((piece, room))
                pieces.append(room["room"])
            for i, a in enumerate(pieces):
                for b in pieces[i + 1:]:
                    joins.append({"a": a, "b": b, "open": True, "split": True})
        for region, forced in spaces:
            area = float(region.sum()) / (per_metre * per_metre)
            ys, xs = np.nonzero(region)
            if area < 1.5 or not len(xs) or min(xs.max() - xs.min(), ys.max() - ys.min()) < 0.9 * per_metre:
                continue  # too small or too thin to be a room
            # a space mostly under a room drawn by hand is that room
            def overlap(room):
                x0, z0 = int(room["x"] * per_metre), int(room["z"] * per_metre)
                x1, z1 = int((room["x"] + room["width"]) * per_metre), int((room["z"] + room["depth"]) * per_metre)
                return float(region[max(0, z0):max(0, z1), max(0, x0):max(0, x1)].sum()) / max(1.0, float(region.sum()))
            if any(overlap(room) > 0.5 for room in kept):
                continue
            small = cv2.resize(region.astype(np.uint8), (max(1, region.shape[1] // cell), max(1, region.shape[0] // cell)), interpolation=cv2.INTER_AREA) > 0
            rects = _rectangles(small, max(2, int(0.5 * per_metre / cell)))
            covered = sum((r1 - r0 + 1) * (c1 - c0 + 1) for r0, c0, r1, c1 in rects)
            cells_per_metre = per_metre / cell
            rects = [rect for rect in rects if (rect[2] - rect[0] + 1) * (rect[3] - rect[1] + 1) >= 0.08 * covered
                     and min(rect[2] - rect[0] + 1, rect[3] - rect[1] + 1) >= 0.7 * cells_per_metre
                     and (rect[2] - rect[0] + 1) * (rect[3] - rect[1] + 1) >= 0.5 * cells_per_metre ** 2] or rects[:1]  # no scraps through a window
            if not rects:
                continue
            # its name: the room Deepy read that lies most over it (or the one it was cut for)
            best = forced if forced is not None else max(read, key=overlap, default=None)
            name = best["room"] if best is not None and (forced is not None or overlap(best) > 0.15) else f"Habitació {len(found) + 1}"
            base, n = name, 2
            while name.casefold() in used_names:
                name, n = f"{base} {n}", n + 1
            used_names.add(name.casefold())
            parts = []
            for index, (r0, c0, r1, c1) in enumerate(sorted(rects, key=lambda r: -(r[2] - r[0] + 1) * (r[3] - r[1] + 1))):
                part = {"room": name if not index else f"{name} ({index + 1})", "x": round(float(c0 * cell / per_metre), 3), "z": round(float(r0 * cell / per_metre), 3),
                        "width": round(float((c1 - c0 + 1) * cell / per_metre), 3), "depth": round(float((r1 - r0 + 1) * cell / per_metre), 3),
                        "placed": True, "from_walls": True}
                if best is not None and (forced is not None or overlap(best) > 0.15):
                    part.update({key: best[key] for key in ("ground", "floor_level", "ceiling", "void") if key in best})
                parts.append(part)
            for i, a in enumerate(parts):
                for b in parts[i + 1:]:
                    touch_x = abs(a["x"] + a["width"] - b["x"]) < 0.08 or abs(b["x"] + b["width"] - a["x"]) < 0.08
                    touch_z = abs(a["z"] + a["depth"] - b["z"]) < 0.08 or abs(b["z"] + b["depth"] - a["z"]) < 0.08
                    over_z = min(a["z"] + a["depth"], b["z"] + b["depth"]) - max(a["z"], b["z"])
                    over_x = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
                    if (touch_x and over_z > 0.05) or (touch_z and over_x > 0.05):
                        joins.append({"a": a["room"], "b": b["room"], "open": True})
            found += parts
        if not found:
            raise ValueError("No closed rooms found between the plan's walls: draw them with «Draw the room».")
        if limits is not None:  # v212: rooms that meet along a limit (and no wall) are one open space
            band = max(2, int(0.25 * per_metre))
            for i, a in enumerate(found):
                for b in found[i + 1:]:
                    x0, x1 = max(a["x"], b["x"]) - 0.25, min(a["x"] + a["width"], b["x"] + b["width"]) + 0.25
                    z0, z1 = max(a["z"], b["z"]) - 0.25, min(a["z"] + a["depth"], b["z"] + b["depth"]) + 0.25
                    if x1 - x0 < 0.4 and z1 - z0 < 0.4 or x1 <= x0 or z1 <= z0:
                        continue
                    strip = (slice(max(0, int(z0 * per_metre)), int(z1 * per_metre) + 1), slice(max(0, int(x0 * per_metre)), int(x1 * per_metre) + 1))
                    on_limit, on_wall = int(limits[strip].sum()), int((walls[strip] & (1 - limits[strip])).sum())
                    if on_limit > band and on_limit > on_wall:
                        joins.append({"a": a["room"], "b": b["room"], "open": True})
        rooms = snap_touching(found + kept, reach=0.3)
        missing = [room["room"] for room in read if not any(room["room"] == part["room"] for part in found)]
        names = {room["room"] for room in rooms}
        old_joins = [join for join in house.get("joins") or [] if join.get("a") in names and join.get("b") in names]
        house = {**house, "rooms": rooms, "joins": old_joins + joins, **({"traced": traced} if traced else {})}
        return {"house": house, "from_models": from_models, "traced": bool(traced), "found": len({part["room"].split(" (")[0] for part in found}), "unnamed": [part["room"] for part in found if part["room"].startswith("Habitació ") and "(" not in part["room"]],
                "missing": missing}

    # v212 (the user: «the plan with the PSD I would do before the office is built: I want it to find the whole structure right»): the
    # storey's structure as the plugin reads it, on Photoshop layers over the plan, to put right before the house is built ----------------

    def _plan_of(self, scene_id: str, plan: str) -> Path:
        folder = self.store.folder(scene_id)
        path = (folder / str(plan)).resolve()
        if ".." in str(plan) or not path.is_file() or folder.resolve() not in path.parents:
            raise ValueError("That plan is not in this scene.")
        return path

    def house_structure_psd(self, scene_id: str, plan: str, house: dict[str, Any]) -> dict[str, Any]:
        """The walls the plugin finds on the plan (CubiCasa's and the structure detector's where they were read, else the drawing's,
        a dark plan made black on white first), the doors, windows and glass partitions of the storey's reading, and an empty layer
        «Límits» for the edges of rooms with no wall between them (an open office's zones), as a Photoshop file the size of the plan."""
        import cv2
        from PIL import Image
        from . import psdlayers
        path = self._plan_of(scene_id, plan)
        folder = self.store.folder(scene_id)
        house = tidy_house(house)
        with Image.open(path) as picture:
            rgb = np.array(picture.convert("RGB"))
        height, width = rgb.shape[:2]
        layers = plan_layers(path)
        if layers is None:
            raise ValueError("The plan cannot be read.")
        walls = layers[0]
        saved = folder / "masks" / f"{path.stem}_walls.png"
        if saved.is_file():
            models = cv2.imread(str(saved), cv2.IMREAD_GRAYSCALE)
            if models is not None and models.shape == walls.shape and float((models > 0).mean()) > 0.01:
                walls = (models > 0).astype(np.uint8)
        walls = cv2.resize(walls.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST)
        limits = folder / "masks" / f"{path.stem}_limits.png"
        limit = cv2.imread(str(limits), cv2.IMREAD_GRAYSCALE) if limits.is_file() else None
        limit = cv2.resize((limit > 0).astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST) if limit is not None else np.zeros((height, width), np.uint8)
        image = house.get("plan_image") or {}
        mpp = float(image.get("metres_per_pixel") or 0) * float(image.get("width") or width) / width if image.get("metres_per_pixel") else 0.0
        marks = {name: np.zeros((height, width, 4), np.uint8) for name in ("door", "window", "glass")}
        colours = {"door": (240, 140, 0, 255), "window": (30, 120, 255, 255), "glass": (0, 200, 215, 255)}
        thick = max(4, int(round(0.15 / mpp))) if mpp else 6
        for opening in house.get("openings") or [] if mpp else []:
            kind = "glass" if opening.get("glass") else "window" if opening.get("kind") == "window" else "door"
            cx, cz = float(opening["x"]) / mpp, float(opening["z"]) / mpp
            half = max(3.0, float(opening.get("width") or 0.8) / mpp / 2)
            # along the wall it stands on: the way the walls run more round it
            x0, x1 = int(max(0, cx - half)), int(min(width, cx + half))
            z0, z1 = int(max(0, cz - half)), int(min(height, cz + half))
            band = max(2, thick)
            along_x = walls[max(0, int(cz) - band):int(cz) + band, x0:x1].sum()
            along_z = walls[z0:z1, max(0, int(cx) - band):int(cx) + band].sum()
            if along_x >= along_z:
                cv2.rectangle(marks[kind], (int(cx - half), int(cz - thick / 2)), (int(cx + half), int(cz + thick / 2)), colours[kind], -1)
            else:
                cv2.rectangle(marks[kind], (int(cx - thick / 2), int(cz - half)), (int(cx + thick / 2), int(cz + half)), colours[kind], -1)
        wall_layer = np.zeros((height, width, 4), np.uint8)
        wall_layer[walls > 0] = (200, 20, 50, 255)
        limit_layer = np.zeros((height, width, 4), np.uint8)
        limit_layer[limit > 0] = (40, 200, 90, 255)
        (folder / "exports").mkdir(exist_ok=True)
        rel = f"exports/estructura_{path.stem}.psd"
        psdlayers.write_psd(folder / rel, [("Plànol", np.dstack([rgb, np.full((height, width), 255, np.uint8)])), ("Murs", wall_layer, 170),
                                           ("Límits", limit_layer, 200), ("Portes", marks["door"], 220), ("Finestres", marks["window"], 220),
                                           ("Mampares", marks["glass"], 220)])
        return {"path": rel}

    def house_structure_read(self, scene_id: str, plan: str, house: dict[str, Any], psd: Path) -> dict[str, Any]:
        """The structure file brought back: «Murs» become the plan's walls for this storey (as CubiCasa's were), «Límits» the edges of
        rooms with no wall, «Portes», «Finestres» and «Mampares» the openings (each mark one, its long side its width); then the rooms
        are found between the walls and the limits, named from Deepy's reading. What a layer has not is kept as it was read."""
        import cv2
        from . import psdlayers
        path = self._plan_of(scene_id, plan)
        folder = self.store.folder(scene_id)
        house = tidy_house(house)
        (width, height), read = psdlayers.read_layers(psd)
        from .furnitureplan import plain
        by_name = {}
        for layer in read:
            key = plain(str(layer["name"])).strip()
            by_name.setdefault(key, layer)

        def layer(*names):
            for name in names:
                if name in by_name:
                    found = by_name[name]["rgba"][..., 3] > 40
                    return found if found.any() else None
            return None
        walls = layer("murs", "mur", "parets", "walls", "muros")
        if walls is None:
            raise ValueError("The file has no «Murs» layer with walls drawn on it.")
        base = plan_layers(path)
        if base is None:
            raise ValueError("The plan cannot be read.")
        shape = base[0].shape
        (folder / "masks").mkdir(exist_ok=True)
        cv2.imwrite(str(folder / "masks" / f"{path.stem}_walls.png"),
                    cv2.resize(walls.astype(np.uint8) * 255, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST))
        limits = layer("limits", "limit", "limites", "obert", "oberts", "open")
        limits_path = folder / "masks" / f"{path.stem}_limits.png"
        if limits is not None:
            cv2.imwrite(str(limits_path), cv2.resize(limits.astype(np.uint8) * 255, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST))
        else:
            limits_path.unlink(missing_ok=True)
        image = house.get("plan_image") or {}
        if not image.get("metres_per_pixel"):
            raise ValueError("This storey has no scale read from its plan.")
        mpp = float(image["metres_per_pixel"]) * float(image.get("width") or width) / width
        openings, counted = [], {}
        for kind, names in (("door", ("portes", "porta", "doors", "puertas")), ("window", ("finestres", "finestra", "windows", "ventanas")),
                            ("glass", ("mampares", "mampara", "vidres", "glass", "mamparas"))):
            marks = layer(*names)
            if marks is None:
                continue
            count, _, stats, centres = cv2.connectedComponentsWithStats(marks.astype(np.uint8), connectivity=8)
            for index in range(1, count):
                w, h = stats[index, cv2.CC_STAT_WIDTH], stats[index, cv2.CC_STAT_HEIGHT]
                if w * h < 9:
                    continue
                cx, cz = centres[index]
                entry = {"kind": kind, "x": round(float(cx) * mpp, 3), "z": round(float(cz) * mpp, 3), "width": round(max(0.3, max(w, h) * mpp), 3)}
                openings.append(entry)
            counted[kind] = sum(1 for entry in openings if entry["kind"] == kind)
        kinds = {"door": ("door", "passage"), "window": ("window",), "glass": ("window",)}
        drawn_kinds = set(counted)
        kept = [opening for opening in house.get("openings") or []
                if not any(opening.get("kind") in kinds[kind] and (kind == "glass") == bool(opening.get("glass")) for kind in drawn_kinds)]
        house = {**house, "openings": kept + openings, "traced": []}
        result = self.rooms_from_walls(scene_id, plan, house)
        result["openings"] = counted
        return result

    def snap_house(self, scene_id: str, plan: str, house: dict[str, Any]) -> dict[str, Any]:
        """v113: a storey's table fitted to its plan's walls again, after the user moved things: each side of each room onto the nearest
        wall drawn (within a little), and the furniture against walls turned with its back to them."""
        folder = self.store.folder(scene_id)
        path = (folder / str(plan)).resolve()
        if ".." in str(plan) or not path.is_file() or folder.resolve() not in path.parents:
            raise ValueError("That plan is not in this scene.")
        house = tidy_house(house)
        image = house.get("plan_image") or {}
        if not image.get("metres_per_pixel"):
            raise ValueError("This storey has no scale read from its plan.")
        layers = plan_layers(path)
        if layers is None:
            raise ValueError("The plan cannot be read.")
        walls = (layers[0], layers[2])
        mask, factor = walls
        k = factor / float(image["metres_per_pixel"])  # mask pixels per metre
        reach = int(max(4, 0.4 * k))  # 40 cm either way: what was put right by hand stays near where it was put
        for room in house["rooms"]:
            box = [room["x"] * k, room["z"] * k, (room["x"] + room["width"]) * k, (room["z"] + room["depth"]) * k]
            moved, flags = snap_box(mask, box, reach)
            if any(flags):
                room.update({"x": round(moved[0] / k, 3), "z": round(moved[1] / k, 3),
                             "width": round((moved[2] - moved[0]) / k, 3), "depth": round((moved[3] - moved[1]) / k, 3)})
        return {"house": open_sides(detect_joins(face_furniture(orient_items(snap_openings(house, layers))), walls), walls)}  # v145

    GAP_MOST = 0.9  # v166: a strip between two rooms narrower than this is wall (a wardrobe, a duct, a thick wall), not a space

    def close_gaps(self, scene_id: str) -> dict[str, Any]:
        """v166: between two inside rooms of a storey that face each other across a narrow strip (the plan's wardrobe between two
        bedrooms, read as nothing), a solid wall from one room's wall to the other's, as high as the rooms: the façade had a hole there.
        Made again each time (the old ones go); one the user gave a material of their own keeps it."""
        folder = self.store.folder(scene_id)
        scene = self.store.get(scene_id)
        old = {item["id"]: item for item in scene["objects"] if item.get("gap_fill")}
        kept_looks = {item.get("name"): {key: item[key] for key in ("surface_texture", "surface_tile", "color", "texture") if item.get(key)}
                      for item in old.values() if item.get("surface_texture") and not str(item["surface_texture"]).startswith("looks/facade_")}
        levels = sorted({int(item.get("level") or 0) for item in scene["objects"]})
        t = WALL_THICKNESS
        added = []
        for level in levels:
            rooms = [room for room in self._storey_rooms(scene_id, level) if not room["outdoor"]]
            boxes = {room["room"]: (room["centre"][0] - room["width"] / 2, room["centre"][1] - room["depth"] / 2,
                                    room["centre"][0] + room["width"] / 2, room["centre"][1] + room["depth"] / 2) for room in rooms}
            for i, a in enumerate(rooms):
                for b in rooms[i + 1:]:
                    ax0, az0, ax1, az1 = boxes[a["room"]]
                    bx0, bz0, bx1, bz1 = boxes[b["room"]]
                    fill = None
                    # the near room's far edge, the other's near edge, and across which axis they face
                    for edge_a, edge_b, axis in ((ax1, bx0, "x"), (bx1, ax0, "x"), (az1, bz0, "z"), (bz1, az0, "z")):
                        gap = edge_b - edge_a
                        if not (2 * t + 0.03 < gap < self.GAP_MOST + 2 * t):
                            continue
                        if axis == "x":
                            lo, hi = max(az0, bz0), min(az1, bz1)
                            if hi - lo < 0.5:
                                continue
                            fill = (edge_a + t, lo - t, edge_b - t, hi + t)
                        else:
                            lo, hi = max(ax0, bx0), min(ax1, bx1)
                            if hi - lo < 0.5:
                                continue
                            fill = (lo - t, edge_a + t, hi + t, edge_b - t)
                        break
                    if fill is None:
                        continue
                    x0, z0, x1, z1 = fill
                    # not where another room is (a corridor between the two is a room, not a gap)
                    if any(other not in (a["room"], b["room"]) and min(x1, box[2]) - max(x0, box[0]) > 0.05 and min(z1, box[3]) - max(z0, box[1]) > 0.05
                           for other, box in boxes.items()):
                        continue
                    try:
                        record = json.loads((folder / "rooms" / f"{room_prefix(a['room'])}.json").read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        record = {}
                    elevation = float(record.get("elevation") or 0.0) - float(((record.get("spec") or {}).get("floor_level")) or 0.0)
                    name = f"Mur entre {a['room']} i {b['room']}"
                    added.append({"id": f"gap_{uuid.uuid4().hex[:8]}", "type": "box", "shape": "box", "name": name, "room": a["room"],
                                  "level": level, "house_part": True, "gap_fill": True,
                                  "position": [round((x0 + x1) / 2, 4), round(elevation, 4), round((z0 + z1) / 2, 4)], "rotation": [0, 0, 0],
                                  "scale": [1, 1, 1], "size": {"w": round(x1 - x0, 4), "h": round(max(a["height"], b["height"]), 4), "d": round(z1 - z0, 4)},
                                  **kept_looks.get(name, {})})
        if added or old:
            self.store.patch_objects(scene_id, added, remove=list(old), author="house")
        return {"added": len(added)}

    def fill_slabs(self, scene_id: str) -> dict[str, Any]:
        """v162: the slab between storeys for a house built before it had one: under every inside room of an upper storey, from the top of
        the walls below to its floor. Nothing else changes; a slab already there is left."""
        scene = self.store.get(scene_id)
        folder = self.store.folder(scene_id)
        objects = scene["objects"]
        added = []
        for path in sorted((folder / "rooms").glob("*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            level = int(record.get("level") or 0)
            spec = record.get("spec") or {}
            size = spec.get("room") or {}
            name = str(record.get("room") or "")
            if level <= 0 or spec.get("outdoor") or spec.get("void") or not size.get("width") or outdoor_record(record):
                continue
            if any(str(item.get("name") or "").startswith("Forjat") and item.get("room") == name for item in objects):
                continue
            elevation = float(record.get("elevation") or 0.0) - float(spec.get("floor_level") or 0.0)
            tops = [float(item["position"][1]) + float((item.get("size") or {}).get("h") or 0) for item in objects
                    if (item.get("level") or 0) == level - 1 and item.get("type") == "box" and item.get("position")
                    and re.match(r"paret", str(item.get("name") or ""), re.I)]
            height = min(1.5, max(0.0, elevation - max(tops))) if tops else SLAB
            if height <= 0.02:
                continue
            cx, cz = (float(value) for value in (record.get("offset") or [0, 0])[:2])
            added.append({"id": f"{room_prefix(name)}_slab_{uuid.uuid4().hex[:4]}", "type": "box", "shape": "box", "name": f"Forjat ({name})",
                          "room": name, "level": level, "house_part": True, "position": [round(cx, 3), round(elevation - height, 3), round(cz, 3)],
                          "rotation": [0, 0, 0], "scale": [1, 1, 1],
                          "size": {"w": round(float(size["width"]) + 2 * WALL_THICKNESS, 3), "h": round(height, 3),
                                   "d": round(float(size.get("depth") or size["width"]) + 2 * WALL_THICKNESS, 3)}})
        if added:
            self.store.patch_objects(scene_id, added, author="house")
        gaps = self.close_gaps(scene_id)["added"]  # v166: and the narrow strips between rooms, solid
        return {"added": len(added), "gaps": gaps}

    # A room of the house completed from its real photos (v116) ---------------------------------------------------------------------------

    FURNISH_PROMPT = (
        "Picture 1 is a photo of a room. List every piece of furniture, fixture and object you can see in it, as JSON alone, like this:\n"
        '{"things": [{"what": "black leather three-seat sofa", "shape": "sofa", "box": [120, 400, 620, 760], "look": "black leather, chrome feet"}, ...]}\n'
        "shape is one of: chair, armchair, sofa, stool, bench, table, desk, bed, nightstand, wardrobe, cabinet, shelf, counter, fridge, toilet, "
        "sink, bathtub, shower, tv, lamp, plant, rug, pouf, picture (a painting, a poster or a mirror on a wall), and outdoors pool (a "
        "swimming pool or a pond), tree, shrub, lounger (a sun lounger), or other for anything else (a bicycle, a barbecue, a parasol, a "
        "piano), then with \"size\": [width, depth, height] in metres. box is where it is in the "
        "photo: [left, top, right, bottom] in thousandths of the photo's width and height (0 to 1000), around the whole of it. look is its "
        "colour and material in a few words. Each thing once; what you are not sure is there, leave out; walls, floor, ceiling, doors and "
        "windows are not things. Reply with the JSON object alone.")
    TYPICAL_SIZES = {"chair": (0.5, 0.55), "armchair": (0.85, 0.85), "sofa": (2.0, 0.9), "stool": (0.4, 0.4), "bench": (1.2, 0.45),
                     "table": (1.4, 0.9), "desk": (1.2, 0.6), "bed": (1.6, 2.05), "nightstand": (0.5, 0.4), "wardrobe": (1.5, 0.6),
                     "cabinet": (1.2, 0.45), "shelf": (0.9, 0.35), "counter": (2.0, 0.6), "fridge": (0.7, 0.7), "toilet": (0.4, 0.65),
                     "sink": (0.6, 0.45), "bathtub": (1.7, 0.75), "shower": (0.9, 0.9), "tv": (1.2, 0.08), "lamp": (0.4, 0.4), "plant": (0.5, 0.5),
                     "rug": (2.0, 1.4), "pouf": (0.5, 0.5), "picture": (0.8, 0.04),
                     "pool": (8.0, 4.0), "tree": (3.0, 3.0), "shrub": (0.8, 0.8), "lounger": (0.7, 1.9)}
    PHOTO_FEATURES = ("pool", "tree", "shrub")  # v159: what a photo of a garden or a terrace shows that is built as a garden feature

    def furnish_room(self, scene_id: str, room: str, pictures: list[str], notes: str = "", with_rooms: list[str] | None = None) -> dict[str, Any]:
        """The user's idea: once the house is built from its plans, each room in turn gets its real photos. Deepy lists what each photo
        shows (alone, one photo at a time, without being told what the room has: told, it fits that instead of looking); the plugin
        matches it to the room's pieces of the same kind (each gets its description and where it is in a photo, for its close-up, its
        picture alone, its colours) and proposes the ones the room lacks. The user chooses what to keep (furnish_apply)."""
        scene = self.store.get(scene_id)
        folder = self.store.folder(scene_id)
        record_path = folder / "rooms" / f"{room_prefix(room)}.json"
        if not record_path.is_file():
            raise ValueError("This room was not made from a plan or photos: it has no record to add photos to.")
        pictures = [path for path in pictures if path and (folder / path).is_file()]
        if not pictures:
            raise ValueError("Add photos of the room first.")
        record = json.loads(record_path.read_text(encoding="utf-8"))
        record["extra_pictures"] = list(dict.fromkeys([*(record.get("extra_pictures") or []), *pictures]))[-24:]
        record_path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        # v161: outside, the terrace and its pool are one place: the photos count for all of them, and their pieces are all matched
        group = outdoor_group(folder, room)
        # v170: the other rooms the same photos show (the dining room in a photo of an open kitchen): their pieces count too
        for other in with_rooms or []:
            try:
                entry = json.loads((folder / "rooms" / f"{room_prefix(other)}.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if all(str(have.get("room") or "") != other for have in group):
                group.append(entry)
        names = {str(entry.get("room") or "") for entry in group} | {room}
        for entry in group[1:]:
            path = folder / "rooms" / f"{room_prefix(entry.get('room') or '')}.json"
            entry["extra_pictures"] = list(dict.fromkeys([*(entry.get("extra_pictures") or []), *pictures]))[-24:]
            try:
                path.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
            except OSError:
                pass
        # v157: every piece of the room counts, also one with no kind or a kind guessed from its size (a scan's lumps): it may be what
        # the photo shows under another name
        pieces = [item for item in scene["objects"] if item.get("room") in names and (item.get("type") in ("box", "asset") or item.get("plan_feature"))
                  and item.get("shape") not in ("door", "window", "stairs", "stairs_down") and not item.get("spec_wall")
                  and not house_part(item) and not (item.get("plan_feature") == "tree" and item.get("type") == "cylinder")]
        for item in pieces:  # v159: a garden feature of the plan (its pool, a tree) is what it is
            if not item.get("shape") and item.get("plan_feature"):
                item["shape"] = item["plan_feature"]
        # v159: a pool that is a space of its own (a room «Piscina», water underfoot) is there already: the photos' pool is that one
        pool_room = None
        for path in (folder / "rooms").glob("*.json"):
            try:
                other = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            spec = other.get("spec") or {}
            if int(other.get("level") or 0) == int(record.get("level") or 0) and (
                    re.search(r"piscin|pool|bassa|estany", str(other.get("room") or ""), re.I) or spec.get("ground") == "water"):
                pool_room = str(other.get("room") or "")

        def look(job: Job, index: int) -> list[dict[str, Any]]:
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            request = self.FURNISH_PROMPT + (f"\n\nThe user's notes: {notes.strip()}" if notes.strip() else "")
            job.update(text=f"Deepy is looking at photo {index + 1} of {len(pictures)}", progress=0.05 + 0.85 * index / len(pictures))
            with deepy_ask(client, request, media=[str(folder / pictures[index])], workspace="temporary", title=unique_title("Previs 3D - room photo"),
                            instructions=LOOK_ONCE + " Answer with the JSON alone.") as deepy_job:
                job.handle = deepy_job
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return []
            reply = str(result.reply or result.text or "")
            try:
                (folder / "deepy").mkdir(exist_ok=True)
                (folder / "deepy" / f"furnish_{room_prefix(room)}_{index + 1}.txt").write_text(reply, encoding="utf-8")
            except OSError:
                pass
            text = loose_json(reply)
            decoder, start, found = json.JSONDecoder(), text.find("{"), None
            while start != -1 and found is None:
                try:
                    value, _ = decoder.raw_decode(text[start:])
                    found = value if isinstance(value, dict) and isinstance(value.get("things"), list) else None
                except json.JSONDecodeError:
                    pass
                start = text.find("{", start + 1)
            things = []
            for thing in (found or {}).get("things") or []:
                if not isinstance(thing, dict):
                    continue
                shape = str(thing.get("shape") or "").strip().casefold()
                box = thing.get("box")
                try:
                    box = [max(0.0, min(1000.0, float(value))) for value in box[:4]]
                except (TypeError, ValueError, IndexError):
                    continue
                if shape not in SHAPES and shape not in self.PHOTO_FEATURES:
                    shape = "other"  # v160: a bicycle, a barbecue: a thing of its own, not forced into the nearest kind
                if box[2] - box[0] < 5 or box[3] - box[1] < 5:
                    continue
                try:
                    size = [min(12.0, max(0.05, float(value))) for value in (thing.get("size") or [])[:3]]
                except (TypeError, ValueError):
                    size = []
                things.append({"what": str(thing.get("what") or shape)[:80], "shape": shape, "look": str(thing.get("look") or "")[:120],
                               "size": size if len(size) == 3 else None,
                               "picture": pictures[index], "box": [round(value / 1000, 4) for value in box],
                               "area": (box[2] - box[0]) * (box[3] - box[1])})
            return things

        def work(job: Job):
            seen = []
            for index in range(len(pictures)):
                seen.append(look(job, index))
                if job.cancelled:
                    return None
            # each kind: as many as the photo that shows most of them (the same sofa in three photos is one sofa)
            slots = []
            for kind in sorted({thing["shape"] for things in seen for thing in things}):
                best_photo = max(seen, key=lambda things: sum(1 for thing in things if thing["shape"] == kind))
                if kind == "pool" and pool_room:
                    continue  # v159: the pool is its own space already
                slots += sorted([thing for thing in best_photo if thing["shape"] == kind], key=lambda thing: thing["box"][0])
            # v157: what the photos show is matched to the pieces the room already has, the closest first: the same kind, then the same
            # family (a cabinet or a wardrobe), then any piece of about its size (a scan's lump guessed as a chair that is the pouf). Only
            # what is left over is new: the pieces there are never doubled, nor moved
            def area_of(item):
                size = item.get("size") or {}
                try:
                    return max(0.01, float(size.get("w") or 0.5) * float(size.get("d") or 0.5))
                except (TypeError, ValueError):
                    return 0.25

            # v160: a seat is a seat: the two loungers of the photos are the terrace's two chairs of the plan, whatever their size
            seats = ("chair", "stool", "armchair", "sofa", "pouf", "bench", "lounger")
            words = lambda text: {word for word in re.findall(r"[a-zà-ü]{4,}", str(text or "").casefold())} - {"with", "against", "wall", "white", "black", "dark", "light", "grey", "wooden", "metal"}  # noqa: E731
            pairs = []
            for slot_index, slot in enumerate(slots):
                typical = tuple(slot["size"][:2]) if slot.get("size") else self.TYPICAL_SIZES.get(slot["shape"], (0.6, 0.6))
                for piece_index, piece in enumerate(pieces):
                    shape = piece.get("shape")
                    named = bool(words(slot["what"]) & words(f"{piece.get('name')} {piece.get('description')}"))  # seen before, by its name
                    size_cost = abs(math.log(area_of(piece) / max(0.01, typical[0] * typical[1])))
                    if named:
                        kind_cost, size_cost = 0.0, 0.0
                    elif slot["shape"] == "other":
                        if shape:  # a bicycle is not the bench that is there
                            continue
                        kind_cost = 2.0
                    else:
                        kind_cost = (0.0 if shape == slot["shape"] else 1.0 if same_family(shape, slot["shape"])
                                     else 1.5 if shape in seats and slot["shape"] in seats else 2.0 if not shape else 3.0)
                        if kind_cost == 1.5:
                            size_cost = min(size_cost, 0.5)
                    if kind_cost >= 2.0 and size_cost > math.log(3.0):  # another kind and another size: not this one
                        continue
                    pairs.append((kind_cost + size_cost, slot_index, piece_index))
            pairs.sort()
            slot_piece, used = {}, set()
            for _, slot_index, piece_index in pairs:
                if slot_index not in slot_piece and piece_index not in used:
                    slot_piece[slot_index] = piece_index
                    used.add(piece_index)
            proposals = []
            for slot_index, slot in enumerate(slots):
                description = f"{slot['what']}, {slot['look']}".strip(", ")
                if slot_index in slot_piece:
                    item = pieces[slot_piece[slot_index]]
                    proposals.append({"action": "update", "object": item["id"], "name": item.get("name") or slot["shape"], "shape": slot["shape"],
                                      "was": item.get("shape") or "", "description": description, "picture": slot["picture"], "box": slot["box"],
                                      "size": slot.get("size"), "what": slot["what"][:40], "keep": True})
                else:
                    # new, but not ticked when the room has pieces the photos did not account for: it may be one of them under another name
                    # v168: unticked only when a piece the photos did not match could be this one (the same kind or family, a seat for
                    # a seat, or a piece with no kind): a plant is new however many counters the photos leave out
                    could_be = any(index not in used and (pieces[index].get("shape") == slot["shape"]
                                                          or same_family(pieces[index].get("shape"), slot["shape"])
                                                          or (pieces[index].get("shape") in seats and slot["shape"] in seats)
                                                          or not pieces[index].get("shape"))
                                   for index in range(len(pieces)))
                    proposals.append({"action": "add", "name": slot["what"][:40], "shape": slot["shape"], "description": description,
                                      "picture": slot["picture"], "box": slot["box"], "size": slot.get("size"), "keep": not could_be})
            # v170: a photo of several rooms: a new piece goes to the room of the piece nearest it in the same photo (the chair by the
            # dining table to the dining room, not to the kitchen the photos were given for)
            room_of = {item["id"]: str(item.get("room") or room) for item in pieces}
            for proposal in proposals:
                if proposal["action"] != "add":
                    continue
                near = [other for other in proposals if other["action"] == "update" and other.get("picture") == proposal.get("picture")]
                if near:
                    middle = lambda box: ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)  # noqa: E731
                    here = middle(proposal["box"])
                    best = min(near, key=lambda other: math.dist(here, middle(other["box"])))
                    if room_of.get(best["object"], room) != room:
                        proposal["place_in"] = room_of[best["object"]]
            return {"furnish": True, "room": room, "proposals": proposals, "pictures": pictures, "pool_room": pool_room or "",
                    "unseen": [{"object": item["id"], "name": item.get("name")} for item in pieces
                               if not any(p.get("object") == item["id"] for p in proposals)]}

        return self._start("furnish", scene_id, f"Furnish {room} from photos", work)

    def furnish_apply(self, scene_id: str, room: str, proposals: list[dict[str, Any]]) -> dict[str, Any]:
        """The changes the user kept: descriptions and photo marks for the pieces there, and new pieces of clay for the ones the room
        lacked (in the middle of the room, side by side, to be put in place by hand; each already marked on its photo)."""
        # v170: new pieces meant for another room the same photos show: placed in that room
        elsewhere: dict[str, list[dict[str, Any]]] = {}
        for proposal in list(proposals or []):
            if isinstance(proposal, dict) and proposal.get("action") == "add" and proposal.get("place_in") and proposal["place_in"] != room \
                    and (self.store.folder(scene_id) / "rooms" / f"{room_prefix(proposal['place_in'])}.json").is_file():
                elsewhere.setdefault(str(proposal["place_in"]), []).append({**proposal, "place_in": ""})
        if elsewhere:
            proposals = [proposal for proposal in proposals or [] if not (isinstance(proposal, dict) and proposal.get("action") == "add"
                                                                          and proposal.get("place_in") in elsewhere)]
            done = self.furnish_apply(scene_id, room, proposals)
            for other, more in elsewhere.items():
                extra = self.furnish_apply(scene_id, other, more)
                for key in ("updated", "added"):
                    if isinstance(done.get(key), int) and isinstance(extra.get(key), int):
                        done[key] += extra[key]
            return done
        scene = self.store.get(scene_id)
        folder = self.store.folder(scene_id)
        record = json.loads((folder / "rooms" / f"{room_prefix(room)}.json").read_text(encoding="utf-8"))
        # v161: what the photos of the pool lack goes on the terrace round it, not into the water: the largest dry outdoor space
        if pool_record(record):
            dry = [entry for entry in outdoor_group(folder, room)[1:] if not pool_record(entry)]
            area = lambda entry: float(((entry.get("spec") or {}).get("room") or {}).get("width") or 0) * float(((entry.get("spec") or {}).get("room") or {}).get("depth") or 0)  # noqa: E731
            if dry:
                record = max(dry, key=area)
                room = str(record.get("room") or room)
        offset = record.get("offset") or [0.0, 0.0]
        elevation = float(record.get("elevation") or 0.0)
        level = int(record.get("level") or 0)
        changes, added, marks = [], [], []
        # v158: the other spaces of the storey that lie inside this one (the pool in the terrace, a planter, a patio's island) are not free
        # floor: a new chair does not go into the water
        others_inside = []
        own = (record.get("spec") or {}).get("room") or {}
        for path in (folder / "rooms").glob("*.json"):
            if path.name == f"{room_prefix(room)}.json":
                continue
            try:
                other = json.loads(path.read_text(encoding="utf-8"))
                size = (other.get("spec") or {}).get("room") or {}
                if int(other.get("level") or 0) != level or not size.get("width"):
                    continue
                cx, cz = float((other.get("offset") or [0, 0])[0]) - offset[0], float((other.get("offset") or [0, 0])[1]) - offset[1]
                w0, d0 = float(size["width"]), float(size.get("depth") or 0)
                half_w, half_d = float(own.get("width") or 3) / 2, float(own.get("depth") or 3) / 2
                if abs(cx) < half_w + w0 / 2 and abs(cz) < half_d + d0 / 2 and (w0 < 2 * half_w or d0 < 2 * half_d):
                    others_inside.append((cx, cz, w0, d0, 0.0))
            except (OSError, ValueError, TypeError):
                continue
        for proposal in proposals or []:
            if not isinstance(proposal, dict) or (proposal.get("shape") not in SHAPES and proposal.get("shape") not in self.PHOTO_FEATURES
                                                  and proposal.get("shape") != "other"):
                continue
            given = proposal.get("size") if isinstance(proposal.get("size"), list) and len(proposal["size"]) == 3 else None
            description = str(proposal.get("description") or "")[:300]
            if proposal.get("action") == "update" and proposal.get("object"):
                change = {"id": proposal["object"], "description": description}
                piece = next((entry for entry in scene["objects"] if entry["id"] == proposal["object"]), None)
                if piece is not None and piece.get("type") == "box" and not piece.get("plan_feature") \
                        and (proposal["shape"] in SHAPES or proposal["shape"] == "other") and piece.get("shape") != proposal["shape"]:
                    # v157: a lump of the scan that is a sofa, as the photo shows: its kind, not its place. v160: and its size when it is
                    # another kind (the chair that is a lounger is a lounger's size), where it stands
                    new_shape = "" if proposal["shape"] == "other" else proposal["shape"]
                    change["shape"] = new_shape
                    old_size = piece.get("size") or {}
                    try:
                        old_area = max(0.01, float(old_size.get("w") or 0.5) * float(old_size.get("d") or 0.5))
                    except (TypeError, ValueError):
                        old_area = 0.25
                    new_w, new_d = tuple(given[:2]) if given else self.TYPICAL_SIZES.get(new_shape, (0.6, 0.6))
                    # a measured lump (a scan's sofa) keeps its size; a chair that is a lounger takes a lounger's
                    if (proposal["shape"] == "other" and given) or (piece.get("shape") and not same_family(piece.get("shape"), new_shape)
                                                                    and abs(math.log(old_area / max(0.01, new_w * new_d))) > math.log(2.0)):
                        if given:
                            w, d, h = given
                        else:
                            w, d = self.TYPICAL_SIZES.get(new_shape, (0.6, 0.6))
                            h = PLAN_HEIGHTS.get(new_shape, 0.8)
                        change["size"] = {"w": round(float(w), 3), "h": round(float(h), 3), "d": round(float(d), 3)}
                    if proposal.get("what") and (proposal["shape"] == "other" or not same_family(piece.get("shape"), new_shape)):
                        change["name"] = str(proposal["what"])[:40]  # the chair that is a lounger is called what it is
                changes.append(change)
                marks.append((proposal["object"], proposal.get("picture"), proposal.get("box")))
            elif proposal.get("action") == "add":
                w, d = self.TYPICAL_SIZES.get(proposal["shape"], (0.6, 0.6))
                h = PLAN_HEIGHTS.get(proposal["shape"], 0.8) if proposal["shape"] != "picture" else 0.6
                if given:  # v160: the size Deepy judged for a thing of its own (a bicycle 1.7 x 0.5 x 1.0)
                    w, d, h = (round(float(value), 3) for value in given)
                new_id = f"{room_prefix(room)}_n{len(added)}_{uuid.uuid4().hex[:4]}"
                # v157: in a free spot of the room, against a wall if there is room there, not in a row in its middle over what is there
                room_size = (record.get("spec") or {}).get("room") or {}
                spot = free_spot(float(room_size.get("width") or 3), float(room_size.get("depth") or 3), w, d,
                                 [(float(entry["position"][0]) - offset[0], float(entry["position"][2]) - offset[1],
                                   float((entry.get("size") or {}).get("w") or 0.5), float((entry.get("size") or {}).get("d") or 0.5),
                                   float((entry.get("rotation") or [0, 0, 0])[1] or 0))
                                  for entry in scene["objects"] + added if (entry.get("level") or 0) == level
                                  and entry.get("type") in ("box", "asset", "sphere", "cylinder") and entry.get("position") and not house_part(entry)] + others_inside)
                shift, depth_at, turn = spot
                if proposal["shape"] in self.PHOTO_FEATURES:
                    # v159: a pool, a tree, a shrub seen in a photo of the garden: built as the plan's garden features, where there is room
                    name = str(proposal.get("name") or proposal["shape"])[:40]
                    base = {"room": room, "level": level, "description": description, "rotation": [0, turn, 0], "scale": [1, 1, 1],
                            "new_from_photo": True, "plan_feature": proposal["shape"]}
                    x, z = round(offset[0] + shift, 3), round(offset[1] + depth_at, 3)
                    if proposal["shape"] == "tree":
                        added.append({**base, "id": new_id + "_t", "type": "cylinder", "name": f"{name} (tronc)", "position": [x, elevation, z],
                                      "size": {"w": 0.3, "h": 1.65, "d": 0.3}, "color": FEATURE_COLOURS["trunk"]})
                        added.append({**base, "id": new_id, "type": "sphere", "name": name, "position": [x, round(elevation + 1.35, 3), z],
                                      "size": {"w": w, "h": 2.55, "d": d}, "color": FEATURE_COLOURS["crown"]})
                    elif proposal["shape"] == "shrub":
                        added.append({**base, "id": new_id, "type": "sphere", "name": name, "position": [x, elevation, z],
                                      "size": {"w": w, "h": 0.7, "d": d}, "color": FEATURE_COLOURS["shrub"]})
                    else:
                        added.append({**base, "id": new_id, "type": "box", "name": name, "position": [x, elevation, z],
                                      "size": {"w": w, "h": 0.04, "d": d}, "color": FEATURE_COLOURS["pool"]})
                    continue
                # a row of its own in the room's description, as if it had been read with the room: its mark on the photo is kept there,
                # and «Sizes» builds it again with the room
                spec = record.setdefault("spec", {})
                rows = spec.setdefault("items", [])
                room_size = spec.get("room") or {}
                rows.append({"what": str(proposal.get("name") or proposal["shape"])[:40], "shape": proposal["shape"], "w": w, "d": d, "h": h,
                             "wall": "none", "faces": "front", "x": round(float(room_size.get("width") or 3) / 2 + shift, 3),
                             "z": round(float(room_size.get("depth") or 3) / 2 + depth_at, 3), "from_photo": True})
                added.append({"id": new_id, "type": "box", "name": str(proposal.get("name") or proposal["shape"])[:40],
                              "shape": "" if proposal["shape"] == "other" else proposal["shape"],
                              "spec_item": len(rows) - 1,
                              "room": room, "level": level, "description": description, "size": {"w": w, "h": h, "d": d},
                              "position": [round(offset[0] + shift, 3), round(elevation + (1.3 if proposal["shape"] in ("picture", "tv") else 0.0), 3), round(offset[1] + depth_at, 3)],
                              "rotation": [0, turn, 0], "scale": [1, 1, 1], "new_from_photo": True})
                marks.append((new_id, proposal.get("picture"), proposal.get("box")))
        if added:
            (folder / "rooms" / f"{room_prefix(room)}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        if changes or added:
            self.store.patch_objects(scene_id, changes + added, author="review")
        marked = 0
        for object_id, picture, box in marks:
            try:
                self.set_look(scene_id, object_id, str(picture), [float(value) * 1000 for value in box], room=room)  # shares -> thousandths
                marked += 1
            except Exception:  # the piece keeps its description; it can be marked on its photo by hand
                traceback.print_exc()
        return {"updated": len(changes), "added": len(added), "marked": marked, "ids": [item["id"] for item in added]}

    # A room made again at another size --------------------------------------------------------------------------------------------------

    def _room_record(self, scene_id: str, room: str) -> dict[str, Any] | None:
        prefix = re.sub(r"[^a-z0-9]+", "_", str(room or "").casefold()).strip("_")[:20] or "room"
        path = self.store.folder(scene_id) / "rooms" / f"{prefix}.json"
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return record if isinstance(record, dict) and isinstance(record.get("spec"), dict) else None

    def room_size(self, scene_id: str, room: str) -> dict[str, Any]:
        """The size a room made from a description has now: {"width", "depth", "height"}, or {} for a room made by hand."""
        record = self._room_record(scene_id, room)
        if record is None:
            return {}
        size = record["spec"].get("room") or {}
        return {key: size.get(key) for key in ("width", "depth", "height")}

    def _synced_spec(self, scene_id: str, room: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        """A room's table brought up to date with the set (v163, from resize_room): each piece, door and window where the user has left
        it, as a distance from the same corner as before. Returns (record, spec, spec's room size)."""
        record = self._room_record(scene_id, room)
        if record is None:
            raise ValueError("This room was not made from photos or a description: change its walls by hand.")
        spec = json.loads(json.dumps(record["spec"]))
        size = spec.get("room") or {}

        def value(raw, default):
            try:
                return float(str(raw).replace(",", "."))
            except (TypeError, ValueError):
                return default
        old_width, old_depth = value(size.get("width"), 4.0), value(size.get("depth"), 4.0)
        offset, elevation = record.get("offset") or [0.0, 0.0], float(record.get("elevation") or 0.0)
        left_end = {"back": "left", "front": "right", "left": "front", "right": "back"}
        length = {"back": old_width, "front": old_width, "left": old_depth, "right": old_depth}

        def along_left(wall: str, x: float, z: float) -> float:  # distance from the wall's left end, seen from inside
            return {"back": x + old_width / 2, "front": old_width / 2 - x, "left": old_depth / 2 - z, "right": z + old_depth / 2}[wall]

        scene = self.store.get(scene_id)
        # Where the room stands now: its floor (the room may have been moved since it was made).
        floor = next((item for item in scene["objects"] if item.get("room") == room and item.get("type") == "plane"), None)
        if floor:
            offset, elevation = [floor["position"][0], floor["position"][2]], floor["position"][1]
        items, openings = spec.get("items") or [], spec.get("openings") or []
        for item in scene["objects"]:
            if item.get("room") != room:
                continue
            x, y, z = item["position"][0] - offset[0], item["position"][1] - elevation, item["position"][2] - offset[1]
            if 0 <= item.get("spec_item", -1) < len(items) and isinstance(items[item["spec_item"]], dict):
                raw = items[item["spec_item"]]
                size_now = item.get("size") or {}
                raw.update({key: round(float(size_now[key]), 3) for key in ("w", "h", "d") if key in size_now})
                raw["bottom"] = round(max(0.0, y), 3)
                wall = str(raw.get("wall") or "").strip().casefold()
                if wall in length:
                    a = along_left(wall, x, z)
                    raw["along"] = round(a if raw.get("corner") in (None, "", left_end[wall]) else length[wall] - a, 3)
                else:
                    raw["x"], raw["z"] = round(x + old_width / 2, 3), round(z + old_depth / 2, 3)
            elif 0 <= item.get("spec_opening", -1) < len(openings) and isinstance(openings[item["spec_opening"]], dict):
                raw = openings[item["spec_opening"]]
                wall = str(raw.get("wall") or "").strip().casefold()
                span = float((item.get("size") or {}).get("w") or raw.get("width") or 0.9)
                if wall in length:
                    start = along_left(wall, x, z) - span / 2
                    raw["start"] = round(start if raw.get("corner") in (None, "", left_end[wall]) else length[wall] - start - span, 3)
                    raw.pop("from", None)
                raw["width"] = round(span, 3)
                if str(raw.get("kind") or "").startswith("win"):
                    raw["sill"] = round(max(0.0, y), 3)
        return record, spec, size

    WORDS_PROMPT = (
        "You are changing a house that is already built in 3D, as the user asks. The user's request: «{request}».\n"
        "{pictures}"
        "These are the rooms of this storey. Each room has four walls, seen from inside: back, front, left and right; a wall's length is "
        "in metres, and a door or window on it is placed by \"start\", the distance in metres from the wall's left end (seen from inside "
        "the room, facing that wall) to the near side of the opening. For each wall it says what is beyond it.\n{rooms}\n"
        "Say what to change, as JSON alone:\n"
        '{{"edits": [{{"room": "Living room", "action": "add", "opening": {{"kind": "door", "wall": "front", "start": 0.4, "width": 2.4, '
        '"style": "sliding"}}}}, {{"room": "Living room", "action": "remove", "index": 1}}, {{"room": "Kitchen", "action": "change", "index": 0, '
        '"opening": {{"width": 1.8}}}}], "note": "what you changed, in a short sentence in {language}"}}\n'
        "\"action\": add (a new opening), change (opening number \"index\" of that room: give only what changes) or remove. An opening: "
        "\"kind\" door, window or passage (an opening with nothing in it); \"wall\"; \"start\"; \"width\"; \"sill\" (a window's height "
        "above the floor: 0 for glass down to the floor); \"top\" (its height above the floor: the wall's height for glass up to the "
        "ceiling); \"style\": sliding (a sliding door, as wide as it is drawn), folding, double or garage. A wall of glass with a sliding "
        "door in it is a window with sill 0 and top the wall's height along the wall, and a sliding door beside it (they must not "
        "overlap). Change only what the request is about, on the walls it is about: find them by what is beyond them (\"the wall to the "
        "terrace\") and in the pictures. Keep everything else as it is: never take away or change an opening the request does not ask "
        "about. You can only add, change or take away doors, windows and openings: if the request asks for something else (to move or join "
        "walls, fill a hole between rooms, change a material or a colour), reply {{\"edits\": [], \"cannot\": \"what you cannot do and "
        "why, in a short sentence in {language}\"}}, with only the edits it also asks for that you can make. Reply with the JSON alone.")

    PHOTO_CHECK_PROMPT = (
        "A house was built in 3D from its plans; plans miss things (how one storey sits on another, a window the plan drew wrong). Check "
        "it against a real photo of the house. Picture 1 is the photo; the user says of it: «{caption}». {plans}\n"
        "The house as it is built, storey by storey. On each plan, back is its top side, front its bottom side, left and right its sides. "
        "Each room has four walls, seen from inside: back, front, left and right; a wall's length is in metres, and an opening on it is "
        "placed by \"start\", the distance in metres from the wall's left end seen from inside the room. For each wall it says what is "
        "beyond it.\n{storeys}\n"
        "Say, as JSON alone, what the photo shows that differs from what is built:\n"
        '{{"where": "outside", "room": "", "side": "front", "storeys": [{{"level": 1, "on": "facade", "edge": "set back", "metres": 1.5}}, '
        '{{"level": 1, "on": "photo left", "edge": "flush", "metres": 0}}], "edits": [{{"room": "Living room", "action": "add", "opening": '
        '{{"kind": "window", "wall": "front", "start": 0.3, "width": 4.2, "sill": 0, "top": 2.6}}}}], "notes": "a short sentence in {language}"}}\n'
        "\"where\": outside (the photo shows the house from outside) or inside (a room: say which in \"room\", one of the names above; "
        "if it shows more than one, as an open kitchen and dining room, all of them in \"rooms\"). "
        "\"side\": for an outside photo, which side of the plans the façade in it is (back, front, left or right). \"storeys\": only from "
        "an outside photo, for each storey above another one: how its outside wall stands to the storey below's, on the façade facing "
        "the camera (\"on\": \"facade\") and at the house's corners at the left and right of the photo (\"on\": \"photo left\" or "
        "\"photo right\", as you see them in the photo): \"flush\" (the same plane), \"set back\" (the upper storey's wall further in "
        "than the one below it, by \"metres\") or \"sticks out\" (the upper storey's wall further out, overhanging, by \"metres\"); judge "
        "the metres from things of known size (a door is 2.1 m high, a storey about 3 m). If the ground floor is recessed under the upper "
        "storey, the upper storey sticks out. \"edits\": the doors, windows and openings to add, change (by their number, giving only "
        "what changes) or take away so that the house is as in the photo: \"action\" add, change (\"index\") or remove (\"index\"); an "
        "opening: \"kind\" door, window or passage, \"wall\", \"start\", \"width\", \"sill\" (0 for glass to the floor), \"top\", "
        "\"style\" sliding, folding, double or garage. Only what the photo clearly shows to be different; nothing for walls the photo does "
        "not show. Reply with the JSON alone.")

    def _storeys_text(self, scene_id: str) -> tuple[dict[int, list[dict[str, Any]]], str]:
        """v167: every storey's rooms as Deepy reads them (their walls, what is beyond each, their openings), with the storey's outline."""
        scene = self.store.get(scene_id)
        levels = sorted({int(item.get("level") or 0) for item in scene["objects"]})
        by_level, lines = {}, []
        for level in levels:
            rooms = self._storey_rooms(scene_id, level)
            if not rooms:
                continue
            by_level[level] = rooms
            inside = [room for room in rooms if not room["outdoor"]] or rooms
            x0 = min(room["centre"][0] - room["width"] / 2 for room in inside)
            x1 = max(room["centre"][0] + room["width"] / 2 for room in inside)
            z0 = min(room["centre"][1] - room["depth"] / 2 for room in inside)
            z1 = max(room["centre"][1] + room["depth"] / 2 for room in inside)
            lines.append(f"Storey {level}: the house's inside is {x1 - x0:.2f} m wide (left to right) and {z1 - z0:.2f} m deep (back to front).")
            for room in rooms:
                lines.append(f"- {room['room']}{' (outdoors)' if room['outdoor'] else ''}: {room['width']:.2f} x {room['depth']:.2f} m.")
                for wall in ("back", "front", "left", "right"):
                    lines.append(f"  {wall} wall, {room['lengths'][wall]:.2f} m long; beyond it: {room['beyond'][wall]}")
                for index, opening in enumerate(room["openings"]):
                    if opening.get("open_join"):
                        continue  # the open sides between spaces of one room: not doors or windows
                    lines.append(f"  opening {index}: {json.dumps({key: value for key, value in opening.items() if key in ('wall', 'kind', 'start', 'width', 'sill', 'top', 'style')}, ensure_ascii=False)}")
        return by_level, "\n".join(lines)

    @staticmethod
    def _storey_box(rooms: list[dict[str, Any]]) -> tuple[float, float, float, float]:
        inside = [room for room in rooms if not room["outdoor"]] or rooms
        return (min(room["centre"][0] - room["width"] / 2 for room in inside), min(room["centre"][1] - room["depth"] / 2 for room in inside),
                max(room["centre"][0] + room["width"] / 2 for room in inside), max(room["centre"][1] + room["depth"] / 2 for room in inside))

    def photo_check(self, scene_id: str, photos: list[dict[str, str]], language: str = "en") -> dict[str, Any]:
        """v167: the house built from its plans, checked against real photos of it, inside and out (the user: «all the mistakes or
        imprecisions it can have from a plan, a real picture can put right, so that the mesh is as true to reality as it can be»).
        Each photo is shown to Deepy with what the user says it is, the storeys' plans and the house as built; from the outside
        photos come how each storey sits on the one below (the plan cannot say), from all of them the doors, windows and openings
        that differ. The user checks the list; photo_check_apply moves the storeys and makes the rooms again."""
        folder = self.store.folder(scene_id)
        photos = [entry for entry in photos or [] if (folder / str(entry.get("picture") or "")).is_file()]
        if not photos:
            raise ValueError("Add a photo of the house.")

        def work(job: Job):
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            by_level, storeys = self._storeys_text(scene_id)
            if not by_level:
                raise RuntimeError("This set has no house made from plans or photos to check.")
            plans = []
            for path in sorted((folder / "rooms").glob("*.json")):
                try:
                    record = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                plan = str(record.get("plan") or "")
                if plan and (folder / plan).is_file() and (int(record.get("level") or 0), plan) not in plans:
                    plans.append((int(record.get("level") or 0), plan))
            plans = sorted(set(plans))[:3]
            names = {"ca": "Catalan", "es": "Spanish", "en": "English", "fr": "French"}
            all_rooms = {room["room"].casefold(): room for rooms in by_level.values() for room in rooms}
            relations, edits, notes, furnish = [], [], [], {}
            (folder / "deepy").mkdir(exist_ok=True)
            for number, entry in enumerate(photos):
                if job.cancelled:
                    return None
                job.update(text=f"Deepy is checking photo {number + 1} of {len(photos)}", progress=0.05 + 0.9 * number / len(photos))
                told = " ".join(f"Picture {index + 2} is the plan of storey {level}." for index, (level, _) in enumerate(plans))
                prompt = self.PHOTO_CHECK_PROMPT.format(caption=(entry.get("caption") or "nothing").replace("«", '"').replace("»", '"'),
                                                        plans=told, storeys=storeys, language=names.get(language, "English"))
                (folder / "deepy" / f"check_request_{number + 1}.txt").write_text(prompt, encoding="utf-8")
                media = [str(folder / entry["picture"])] + [str(folder / plan) for _, plan in plans]
                with deepy_ask(client, prompt, media=media, workspace="temporary", title=unique_title("Previs 3D - check with photos"),
                                instructions=LOOK_ONCE + " Answer with the JSON alone.") as deepy_job:
                    job.handle = deepy_job
                    result = deepy_job.result()
                    job.handle = None
                if result.status == "cancelled":
                    job.cancelled = True
                    return None
                reply = str(result.reply or result.text or "")
                (folder / "deepy" / f"check_reply_{number + 1}.txt").write_text(reply, encoding="utf-8")
                found = first_json_with(reply, "edits") or first_json_with(reply, "storeys") or close_cut_json(reply)
                if not isinstance(found, dict):
                    notes.append({"photo": number, "text": "Deepy did not answer about this photo."})
                    continue
                if found.get("notes"):
                    notes.append({"photo": number, "text": str(found["notes"])[:300]})
                # v168: which room this photo is of, for the furniture afterwards: the room Deepy says, else the one the user named; an
                # outside photo shows the terrace or garden (its loungers, its plants, the bicycle by the wall)
                where = str(found.get("where") or "").casefold()
                # v170: a photo can show several rooms (an open kitchen and dining room): all the ones the user names and Deepy sees
                # v172: the user's caption first: when it names rooms, the photo is of those (Deepy once took «Dormitori 3» for the main
                # bedroom and changed its window); Deepy's guess only when the caption names none of the plan's rooms
                seen = list(match_rooms(entry.get("caption") or "", all_rooms))
                guessed = []
                for name in [found.get("room"), *(found.get("rooms") or [])] if where == "inside" else []:
                    room = all_rooms.get(str(name or "").strip().casefold())
                    if room is not None and room not in guessed:
                        guessed.append(room)
                if seen and guessed and not set(room["room"] for room in guessed) & set(room["room"] for room in seen):
                    notes.append({"photo": number, "text": f"Deepy took this photo for {', '.join(room['room'] for room in guessed)}; "
                                                          f"it is kept as {', '.join(room['room'] for room in seen)}, as you named it."})
                if not seen:
                    seen = guessed
                allowed = {room["room"] for room in seen} if where == "inside" and seen else None
                if not seen and where == "outside":
                    outdoors = [room for room in by_level.get(min(by_level), []) if room["outdoor"]]
                    if outdoors:
                        seen = [max(outdoors, key=lambda room: room["width"] * room["depth"])]
                if seen:
                    key = tuple(sorted(room["room"] for room in seen))
                    furnish.setdefault(key, []).append(entry["picture"])
                if where == "outside":
                    facing = str(found.get("side") or "").casefold()
                    # v172: the sides as the photo shows them, turned into the plan's: seen from outside the front (the plan's bottom), the
                    # photo's left is the plan's left; from the back it is the plan's right; from the left side, the back; from the right, the front
                    turn = {"front": {"photo left": "left", "photo right": "right"}, "back": {"photo left": "right", "photo right": "left"},
                            "left": {"photo left": "back", "photo right": "front"}, "right": {"photo left": "front", "photo right": "back"}}
                    for raw in found.get("storeys") or []:
                        try:
                            level, metres = int(raw.get("level")), abs(float(raw.get("metres") or 0))
                        except (TypeError, ValueError, AttributeError):
                            continue
                        said_on = str(raw.get("on") or "").casefold().replace("_", " ").strip()
                        side = facing if said_on in ("facade", "façade") else turn.get(facing, {}).get(said_on, "")
                        edge = str(raw.get("edge") or "").casefold()
                        if level in by_level and level - 1 in by_level and side in ("back", "front", "left", "right") and \
                                edge in ("flush", "set back", "sticks out") and metres <= 8:
                            relations.append({"level": level, "on": side, "edge": edge, "metres": 0.0 if edge == "flush" else metres, "photo": number})
                for raw in found.get("edits") or []:
                    edit = parse_edit(raw, all_rooms)
                    if edit and allowed is not None and edit["room"] not in allowed:
                        continue  # a photo of one room changes that room only
                    if edit:
                        edit["photo"] = number
                        edits.append(edit)
            # how each storey must move so that it sits on the one below as the photos show: storey by storey upwards
            shifts, moved = [], {}
            for level in sorted(by_level):
                own = [relation for relation in relations if relation["level"] == level]
                if not own or level - 1 not in by_level:
                    continue
                below = self._storey_box(by_level[level - 1])
                bdx, bdz = moved.get(level - 1, (0.0, 0.0))
                below = (below[0] + bdx, below[1] + bdz, below[2] + bdx, below[3] + bdz)
                here = self._storey_box(by_level[level])
                dxs, dzs = [], []
                for relation in own:
                    inward = relation["metres"] if relation["edge"] == "set back" else -relation["metres"]
                    if relation["on"] == "front":
                        dzs.append(below[3] - inward - here[3])
                    elif relation["on"] == "back":
                        dzs.append(below[1] + inward - here[1])
                    elif relation["on"] == "right":
                        dxs.append(below[2] - inward - here[2])
                    else:
                        dxs.append(below[0] + inward - here[0])
                dx = sum(dxs) / len(dxs) if dxs else 0.0
                dz = sum(dzs) / len(dzs) if dzs else 0.0
                # v172: common sense: a storey moved so that it hangs off the one below (more than 0.6 m past its edge where nothing
                # says it sticks out) is not proposed; a move of more than a metre comes unticked
                shifted = (here[0] + dx, here[1] + dz, here[2] + dx, here[3] + dz)
                out = {"left": below[0] - shifted[0], "back": below[1] - shifted[1], "right": shifted[2] - below[2], "front": shifted[3] - below[3]}
                sticks = {relation["on"] for relation in own if relation["edge"] == "sticks out"}
                hanging = [side for side, past in out.items() if past > 0.6 and side not in sticks]
                why = [{key: relation[key] for key in ("on", "edge", "metres", "photo")} for relation in own]
                if hanging and (abs(dx) > 0.08 or abs(dz) > 0.08):
                    notes.append({"photo": own[0]["photo"], "text": f"Storey {level} was not moved: as the photo was read it would hang "
                                                                    f"{max(out[side] for side in hanging):.1f} m off the storey below ({', '.join(hanging)})."})
                    moved[level] = (0.0, 0.0)
                    continue
                moved[level] = (dx, dz)
                if abs(dx) > 0.08 or abs(dz) > 0.08:
                    big = max(abs(dx), abs(dz)) > 1.0
                    shifts.append({"level": level, "dx": round(dx, 3), "dz": round(dz, 3), "keep": not big, "big": big, "why": why})
            return {"photo_check": True, "shifts": shifts, "edits": edits, "notes": notes,
                    "furnish": [{"room": key[0], "with": list(key[1:]), "pictures": pictures} for key, pictures in furnish.items()],
                    "photos": [{"picture": entry["picture"], "caption": entry.get("caption") or ""} for entry in photos]}

        return self._start("words", scene_id, "Check the house with photos", work)

    def shift_storey(self, scene_id: str, level: int, dx: float, dz: float) -> int:
        """v167: a whole storey moved across (its rooms, everything on it, its plan on the floor, its rooms' cameras)."""
        folder = self.store.folder(scene_id)
        scene = self.store.get(scene_id)
        changes = [{"id": item["id"], "position": [round(float(item["position"][0]) + dx, 4), float(item["position"][1]),
                                                   round(float(item["position"][2]) + dz, 4)]}
                   for item in scene["objects"] if int(item.get("level") or 0) == level and item.get("position")]
        prefixes = set()
        for path in (folder / "rooms").glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if int(record.get("level") or 0) != level:
                continue
            offset = record.get("offset") or [0.0, 0.0]
            record["offset"] = [round(float(offset[0]) + dx, 4), round(float(offset[1]) + dz, 4)]
            path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            prefixes.add(f"cam_{room_prefix(str(record.get('room') or ''))}")
        cameras = []
        for camera in scene["cameras"]:
            if any(camera["id"] == prefix or camera["id"].startswith(prefix + "_") for prefix in prefixes):
                camera = {**camera, "position": [camera["position"][0] + dx, camera["position"][1], camera["position"][2] + dz],
                          "target": [camera["target"][0] + dx, camera["target"][1], camera["target"][2] + dz]}
            cameras.append(camera)
        sheets = [{**sheet, "x": round(float(sheet.get("x") or 0) + dx, 3), "z": round(float(sheet.get("z") or 0) + dz, 3)}
                  if int(sheet.get("level") or 0) == level else sheet for sheet in scene.get("plan_sheets") or []]
        self.store.patch_objects(scene_id, changes, author="house")
        scene = self.store.get(scene_id)
        self.store.save(scene_id, {**scene, "cameras": cameras, "plan_sheets": sheets}, author="house")
        return len(changes)

    def furnish_rooms(self, scene_id: str, groups: list[dict[str, Any]], after: list[str] | None = None) -> dict[str, Any]:
        """v168: the furniture of every room that has real photos, one room after the other, as «Photos» does for one room: the pieces
        read from the plan take the kind and look the photos show, and what the plan lacks (a plant, a bicycle) is proposed. Waits for
        the jobs in «after» first (the rooms being made again). The user then checks each room in turn."""
        groups = [group for group in groups or [] if isinstance(group, dict) and group.get("room") and group.get("pictures")]

        def work(job: Job):
            for job_id in after or []:
                while True:
                    state = self.job(job_id)
                    if state["status"] not in ("queued", "running") or job.cancelled:
                        break
                    job.update(text="Waiting for the rooms to be made again", progress=0.02)
                    time.sleep(0.3)
            results = []
            for number, group in enumerate(groups):
                if job.cancelled:
                    return None
                job.update(text=f"Furnishing {group['room']} from its photos ({number + 1} of {len(groups)})",
                           progress=0.05 + 0.9 * number / max(1, len(groups)))
                try:
                    child = self.furnish_room(scene_id, str(group["room"]), [str(path) for path in group["pictures"]],
                                              with_rooms=[str(name) for name in group.get("with") or []])
                except ValueError as error:
                    results.append({"room": group["room"], "error": str(error)})
                    continue
                while True:
                    state = self.job(child["id"])
                    if state["status"] not in ("queued", "running"):
                        break
                    if job.cancelled:
                        return None
                    time.sleep(0.3)
                if state["status"] == "done" and isinstance(state.get("result"), dict):
                    results.append(state["result"])
                else:
                    results.append({"room": group["room"], "error": state.get("error") or state["status"]})
            return {"furnish_many": True, "results": results}

        return self._start("furnish", scene_id, "Furniture from the photos", work)

    def photo_check_apply(self, scene_id: str, shifts: list[dict[str, Any]], edits: list[dict[str, Any]],
                          furnish: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """v167: the checked corrections: the storeys moved first, then the rooms made again with the doors and windows the photos show."""
        moved = 0
        for shift in shifts or []:
            if isinstance(shift, dict) and shift.get("keep", True):
                try:
                    self.shift_storey(scene_id, int(shift["level"]), float(shift.get("dx") or 0), float(shift.get("dz") or 0))
                    moved += 1
                except (KeyError, TypeError, ValueError):
                    continue
        kept = [edit for edit in edits or [] if isinstance(edit, dict) and edit.get("keep", True)]
        if moved:
            try:
                self.fill_slabs(scene_id)  # the slabs and the strips between rooms where the storeys now are
            except (OSError, ValueError, KeyError) as error:
                print(f"[Previs 3D] After moving the storeys: {error}")
        done = self.words_apply(scene_id, kept) if kept else {"jobs": [], "rooms": []}
        if furnish:  # v168: then the furniture from the same photos, once the rooms are made again
            done = {**done, "jobs": [*done["jobs"], self.furnish_rooms(scene_id, furnish, after=[job["id"] for job in done["jobs"]])]}
        return {**done, "moved": moved}

    def wall_of(self, scene_id: str, object_id: str) -> dict[str, Any] | None:
        """v165: the wall a selected object is (a piece of a room's wall, or the façade's skin on it): its room, its storey, which of the
        room's walls (back, front, left or right) and that wall's room on the other side. None for anything else."""
        scene = self.store.get(scene_id)
        item = next((entry for entry in scene["objects"] if entry["id"] == object_id), None)
        if item is None or not item.get("position") or not (item.get("type") == "wall" or item.get("facade")
                                                            or re.match(r"paret", str(item.get("name") or ""), re.I)):
            return None
        level = int(item.get("level") or 0)
        x, z = float(item["position"][0]), float(item["position"][2])
        size = item.get("size") or {}
        along_x = float(size.get("w") or 0) >= float(size.get("d") or 0)
        if round(abs(float((item.get("rotation") or [0, 0, 0])[1] or 0))) % 180 == 90:
            along_x = not along_x
        best = None
        for room in self._storey_rooms(scene_id, level):
            cx, cz, w, d = room["centre"][0], room["centre"][1], room["width"], room["depth"]
            sides = {"back": abs(z - (cz - d / 2)), "front": abs(z - (cz + d / 2))} if along_x else {"left": abs(x - (cx - w / 2)), "right": abs(x - (cx + w / 2))}
            inside = (cx - w / 2 - 0.3 <= x <= cx + w / 2 + 0.3) if along_x else (cz - d / 2 - 0.3 <= z <= cz + d / 2 + 0.3)
            for wall, gap in sides.items():
                # its own room first: the same wall seen from the room on the other side is the second choice
                score = gap + (0.0 if room["room"] == item.get("room") else 0.25)
                if inside and gap < 0.35 and (best is None or score < best[0]):
                    best = (score, room, wall)
        if best is None:
            return None
        _, room, wall = best
        return {"room": room["room"], "level": level, "wall": wall, "beyond": room["beyond"][wall], "length": room["lengths"][wall],
                "openings": [index for index, opening in enumerate(room["openings"]) if opening.get("wall") == wall]}

    def words_edit(self, scene_id: str, level: int, request: str, pictures: list[str], language: str = "en", object_id: str = "") -> dict[str, Any]:
        """v163: change the built house with words and pictures (the user: «on the terrace there is a glass wall with a sliding door:
        change the wall as you see it in this picture»). Deepy is shown the pictures (the user's references, and the view of the set) and
        the rooms of the storey (their walls, what is beyond each, their doors and windows) and says which openings to add, change or
        take away; the user checks the list, and the rooms are made again with it."""
        request = str(request or "").strip()
        if not request:
            raise ValueError("Write what to change.")
        folder = self.store.folder(scene_id)
        target = self.wall_of(scene_id, object_id) if object_id else None  # v165: «this wall», the one selected
        if target:
            level = target["level"]

        def work(job: Job):
            rooms = self._storey_rooms(scene_id, level)
            if not rooms:
                raise RuntimeError("This storey has no rooms made from a plan, photos or a description: there is nothing to change with words.")
            client = self.plugin.deepy
            if client.unavailable_reason:
                raise RuntimeError(client.unavailable_reason)
            lines = []
            for entry in rooms:
                lines.append(f"- {entry['room']}{' (outdoors)' if entry['outdoor'] else ''}: {entry['width']:.2f} x {entry['depth']:.2f} m, "
                             f"{entry['height']:.2f} m high.")
                for wall in ("back", "front", "left", "right"):
                    lines.append(f"  {wall} wall, {entry['lengths'][wall]:.2f} m long; beyond it: {entry['beyond'][wall]}")
                for index, opening in enumerate(entry["openings"]):
                    lines.append(f"  opening {index}: {json.dumps(opening, ensure_ascii=False)}")
            names = {"ca": "Catalan", "es": "Spanish", "en": "English", "fr": "French"}
            media = [str(folder / path) for path in pictures if (folder / path).is_file()]
            told = (f"Pictures 1 to {len(media) - 1} are the user's references, of what the house should look like; the last picture is the "
                    "view of the 3D house now, as the user sees it.\n" if len(media) > 1 else
                    "The picture is the user's reference, or the view of the 3D house now.\n" if media else "")
            prompt = self.WORDS_PROMPT.format(request=request.replace("«", '"').replace("»", '"'), pictures=told, rooms="\n".join(lines),
                                              language=names.get(language, "English"))
            if target:
                prompt += (f"\nThe user has chosen the wall they mean: the {target['wall']} wall of {target['room']} ({target['length']:.2f} m "
                           f"long; beyond it: {target['beyond']}). \"This wall\", \"the wall\" or \"here\" in the request is that one: "
                           "change that wall, unless the request plainly names another.")
            keep_reply = lambda name, text: (folder / "deepy").mkdir(exist_ok=True) or (folder / "deepy" / name).write_text(text, encoding="utf-8")  # noqa: E731
            keep_reply("words_request.txt", prompt)
            job.update(text="Deepy is looking at what to change", progress=0.2)
            with deepy_ask(client, prompt, media=media, workspace="temporary", title=unique_title("Previs 3D - change with words"),
                            instructions=LOOK_ONCE + " Answer with the JSON alone.") as deepy_job:
                job.handle = deepy_job
                result = deepy_job.result()
                job.handle = None
            if result.status == "cancelled":
                job.cancelled = True
                return None
            reply = str(result.reply or result.text or "")
            keep_reply("words_reply.txt", reply)
            found, text, start = None, loose_json(reply), None
            decoder = json.JSONDecoder()
            start = text.find("{")
            while start != -1 and found is None:
                try:
                    value, _ = decoder.raw_decode(text[start:])
                    found = value if isinstance(value, dict) and isinstance(value.get("edits"), list) else None
                except json.JSONDecodeError:
                    pass
                start = text.find("{", start + 1)
            if found is None:
                found = close_cut_json(reply)
            if not isinstance(found, dict) or not isinstance(found.get("edits"), list):
                raise RuntimeError("Deepy did not say what to change. Try again with other words.")
            by_name = {entry["room"].casefold(): entry for entry in rooms}
            edits = []
            for raw in found["edits"]:
                if not isinstance(raw, dict):
                    continue
                entry = by_name.get(str(raw.get("room") or "").strip().casefold())
                action = str(raw.get("action") or "").strip().casefold()
                if entry is None or action not in ("add", "change", "remove"):
                    continue
                edit = {"room": entry["room"], "action": action, "keep": True}
                if action in ("change", "remove"):
                    try:
                        edit["index"] = int(raw.get("index"))
                    except (TypeError, ValueError):
                        continue
                    if not 0 <= edit["index"] < len(entry["openings"]):
                        continue
                    edit["was"] = entry["openings"][edit["index"]]
                if action in ("add", "change"):
                    opening = clean_opening(raw.get("opening"), entry, partial=action == "change")
                    if not opening:
                        continue
                    edit["opening"] = opening
                edits.append(edit)
            return {"words_edit": True, "level": level, "edits": edits, "note": str(found.get("note") or "")[:300], "request": request,
                    "target": target, "cannot": str(found.get("cannot") or "")[:300]}

        return self._start("words", scene_id, "Change with words", work)

    def _storey_rooms(self, scene_id: str, level: int) -> list[dict[str, Any]]:
        """v163: the rooms of a storey that have a table (made from a plan, photos or a description): their size, walls, what is beyond
        each wall (another room, outside), and their openings as they are in the set now."""
        folder = self.store.folder(scene_id)
        scene = self.store.get(scene_id)
        rooms = []
        for path in sorted((folder / "rooms").glob("*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(record, dict) or int(record.get("level") or 0) != int(level) or not isinstance(record.get("spec"), dict):
                continue
            name = str(record.get("room") or "")
            try:
                _, spec, size = self._synced_spec(scene_id, name)
            except ValueError:
                continue
            floor = next((item for item in scene["objects"] if item.get("room") == name and item.get("type") == "plane"), None)
            cx, cz = ([floor["position"][0], floor["position"][2]] if floor else (record.get("offset") or [0.0, 0.0]))[:2]
            width, depth = float(size.get("width") or 4), float(size.get("depth") or 4)
            rooms.append({"room": name, "outdoor": outdoor_record(record), "width": width, "depth": depth,
                          "height": float(size.get("height") or 2.6), "centre": (float(cx), float(cz)),
                          "lengths": {"back": width, "front": width, "left": depth, "right": depth},
                          "openings": [opening for opening in spec.get("openings") or [] if isinstance(opening, dict)]})
        for entry in rooms:  # what is beyond each wall: the room on the other side, else outside
            cx, cz, w, d = entry["centre"][0], entry["centre"][1], entry["width"], entry["depth"]
            beyond, covers = {}, {}
            for wall, (axis, edge) in {"back": ("z", cz - d / 2), "front": ("z", cz + d / 2), "left": ("x", cx - w / 2), "right": ("x", cx + w / 2)}.items():
                found = []
                for other in rooms:
                    if other is entry:
                        continue
                    ox, oz, ow, od = other["centre"][0], other["centre"][1], other["width"], other["depth"]
                    if axis == "z":
                        near = min(abs(edge - (oz + od / 2)), abs(edge - (oz - od / 2))) < 0.5 and (oz - edge) * (1 if wall == "front" else -1) > 0
                        overlap = min(cx + w / 2, ox + ow / 2) - max(cx - w / 2, ox - ow / 2)
                    else:
                        near = min(abs(edge - (ox + ow / 2)), abs(edge - (ox - ow / 2))) < 0.5 and (ox - edge) * (1 if wall == "right" else -1) > 0
                        overlap = min(cz + d / 2, oz + od / 2) - max(cz - d / 2, oz - od / 2)
                    if near and overlap > 0.3:
                        found.append(other["room"] + (" (outdoors)" if other["outdoor"] else ""))
                        span = (max(cx - w / 2, ox - ow / 2), min(cx + w / 2, ox + ow / 2)) if axis == "z" else (max(cz - d / 2, oz - od / 2), min(cz + d / 2, oz + od / 2))
                        covers.setdefault(wall, []).append((span[0], span[1], other["outdoor"]))
                beyond[wall] = ", ".join(found) if found else "outside"
            entry["beyond"] = beyond
            entry["covers"] = covers  # v164: the stretches of each wall that another room is behind (along x or z)
        return rooms

    def words_apply(self, scene_id: str, edits: list[dict[str, Any]]) -> dict[str, Any]:
        """v163: the changes the user kept, made: each room's table changed, then the room made again (as «Sizes» does)."""
        by_room: dict[str, list[dict[str, Any]]] = {}
        for edit in edits or []:
            if isinstance(edit, dict) and edit.get("keep", True) and edit.get("room"):
                by_room.setdefault(str(edit["room"]), []).append(edit)
        # v163: a wall between two rooms is built on both sides (the living room's and the terrace's): what opens in one opens in the
        # other, at the same place, or the glass stands behind the neighbour's wall
        mirrored: dict[str, list[dict[str, Any]]] = {}
        levels = {}
        for room in list(by_room):
            record = self._room_record(scene_id, room)
            if record is not None:
                levels.setdefault(int(record.get("level") or 0), []).append(room)
        for level, names in levels.items():
            rooms = {entry["room"]: entry for entry in self._storey_rooms(scene_id, level)}
            for room in names:
                entry = rooms.get(room)
                if entry is None:
                    continue
                for edit in by_room[room]:
                    opening = {**(edit.get("was") or {}), **(edit.get("opening") or {})}
                    wall = opening.get("wall")
                    if wall not in ("back", "front", "left", "right"):
                        continue
                    for other in rooms.values():
                        if other is entry or other["room"] not in [name.replace(" (outdoors)", "") for name in entry["beyond"][wall].split(", ")]:
                            continue
                        twin = mirror_opening(opening, entry, other)
                        if edit["action"] == "remove" or edit["action"] == "change":
                            # the neighbour's own one at the same place goes (a change puts it back where it is now)
                            match = next((index for index, own in enumerate(other["openings"]) if own.get("wall") == {"back": "front", "front": "back", "left": "right", "right": "left"}[wall]
                                          and (("house_opening" in own and own.get("house_opening") == (edit.get("was") or {}).get("house_opening"))
                                               or (twin and abs(float(own.get("start") or 0) - float(twin.get("start") or 0)) < 0.3))), None)
                            if match is not None:
                                mirrored.setdefault(other["room"], []).append({"room": other["room"], "action": "remove", "index": match})
                        if edit["action"] in ("add", "change") and twin:
                            mirrored.setdefault(other["room"], []).append({"room": other["room"], "action": "add", "opening": twin})
        for room, more in mirrored.items():
            by_room.setdefault(room, []).extend(more)
        plans = []
        for room, changes in by_room.items():
            record, spec, size = self._synced_spec(scene_id, room)
            entry = {"room": room, "lengths": {"back": float(size.get("width") or 4), "front": float(size.get("width") or 4),
                                               "left": float(size.get("depth") or 4), "right": float(size.get("depth") or 4)},
                     "height": float(size.get("height") or 2.6)}
            openings = [opening for opening in spec.get("openings") or []]
            removed = set()
            for edit in changes:
                index = edit.get("index")
                if edit["action"] == "remove" and isinstance(index, int) and 0 <= index < len(openings):
                    removed.add(index)
                elif edit["action"] == "change" and isinstance(index, int) and 0 <= index < len(openings):
                    merged = clean_opening({**openings[index], **(edit.get("opening") or {})}, entry)
                    if merged:
                        openings[index] = {**openings[index], **merged}
                        openings[index].pop("from", None)
                elif edit["action"] == "add":
                    opening = clean_opening(edit.get("opening"), entry)
                    if opening:
                        openings.append(opening)
            spec["openings"] = [opening for index, opening in enumerate(openings) if index not in removed]
            plans.append((room, record, spec))

        def work(job: Job):
            # one room after the other: two rooms made again at once each saved the set over the other's
            for number, (room, record, spec) in enumerate(plans):
                job.update(text=f"Making {room} again ({number + 1} of {len(plans)})", progress=0.05 + 0.9 * number / max(1, len(plans)))
                child = self.build_room_from_photos(scene_id, list(record.get("pictures") or []), record.get("room") or room,
                                                    int(record.get("level") or 0), bool(record.get("walls_only")), plan=record.get("plan") or None,
                                                    spec_json=json.dumps(spec), stored_views_json=record.get("views") or [])
                while True:
                    state = self.job(child["id"])
                    if state["status"] not in ("queued", "running"):
                        break
                    if job.cancelled:
                        return None
                    time.sleep(0.3)
                if state["status"] != "done":
                    raise RuntimeError(f"{room}: {state.get('error') or state['status']}")
            return {"words_done": True, "rooms": [room for room, _, _ in plans], "revision": self.store.get(scene_id)["revision"]}

        jobs = [self._start("build", scene_id, "Change with words", work)]
        return {"jobs": jobs, "rooms": list(by_room)}

    def resize_room(self, scene_id: str, room: str, width: float, depth: float, height: float) -> dict[str, Any]:
        """Makes a room again at another size. First its table is brought up to date with the set: each piece, door and window where the
        user has left it (moved or resized by hand), as a distance from the same corner as before. So when a wall moves, what stands
        along it keeps its distance from its corner, and the room's cameras stay where they were matched to the photos."""
        record, spec, size = self._synced_spec(scene_id, room)
        spec["room"] = {**size, "width": round(float(width), 3), "depth": round(float(depth), 3), "height": round(float(height), 3)}
        job = self.build_room_from_photos(scene_id, list(record.get("pictures") or []), record.get("room") or room, int(record.get("level") or 0),
                                          bool(record.get("walls_only")), plan=record.get("plan") or None, spec_json=json.dumps(spec),
                                          stored_views_json=record.get("views") or [])
        return job

    # The AnyAngle LoRA ------------------------------------------------------------------------------------------------------------------

    def _lora_folder(self) -> Path | None:
        try:
            return Path(self.plugin.deepy.web_session().get_lora_dir(self.config()["anyangle_model"]))
        except Exception:  # before the web UI has started
            return None

    def anyangle_lora(self) -> Path | None:
        folder = self._lora_folder()
        path = folder / ANYANGLE_LORA["file"] if folder else None
        return path if path and path.is_file() else None

    def install_anyangle(self, scene_id: str) -> dict[str, Any]:
        def work(job: Job):
            import hashlib
            import urllib.request
            folder = self._lora_folder()
            if folder is None:
                raise RuntimeError("WanGP has not started its web interface yet.")
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / ANYANGLE_LORA["file"]
            if target.is_file():
                return {"path": str(target)}
            temporary = target.with_suffix(".download")
            digest = hashlib.sha256()
            try:
                with urllib.request.urlopen(ANYANGLE_LORA["url"], timeout=120) as response, temporary.open("wb") as output:
                    total, done = int(response.headers.get("Content-Length") or 0), 0
                    while chunk := response.read(1 << 20):
                        if job.cancelled:
                            raise RuntimeError("Cancelled.")
                        output.write(chunk)
                        digest.update(chunk)
                        done += len(chunk)
                        job.update(text=f"Downloading the AnyAngle LoRA: {done >> 20} MB", progress=done / total if total else None)
                if digest.hexdigest() != ANYANGLE_LORA["sha256"]:
                    raise RuntimeError("The downloaded AnyAngle LoRA does not match its checksum.")
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
            return {"path": str(target)}

        return self._start("lora", scene_id, "AnyAngle LoRA", work)

    def _edit_lora_folder(self) -> Path | None:
        """v280: WanGP's LoRA folder for Qwen Image Edit (2511): loras/qwen, not the Qwen Image 2.1 one (loras/qwen21)."""
        try:
            return Path(self.plugin.deepy.web_session().get_lora_dir(EDIT_2511))
        except Exception:  # before the web UI has started
            return None

    def realism_lora_state(self) -> dict[str, Any]:
        folder = self._edit_lora_folder()
        path = folder / REALISM_LORA["file"] if folder else None
        return {"file": REALISM_LORA["file"], "installed": bool(path and path.is_file()), "folder": str(folder or "")}

    def install_realism_lora(self, scene_id: str) -> dict[str, Any]:
        """v280 (the user: «can't you make a download button that puts it in the right folder?»): Anything2Real 2601 downloaded into
        loras/qwen, and set as the realism LoRA of the 2511."""
        def work(job: Job):
            import urllib.request
            folder = self._edit_lora_folder()
            if folder is None:
                raise RuntimeError("WanGP has not started its web interface yet.")
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / REALISM_LORA["file"]
            if not target.is_file():
                temporary = target.with_suffix(".download")
                errors = []
                for url in REALISM_LORA["urls"]:
                    try:
                        with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as output:
                            total, done = int(response.headers.get("Content-Length") or 0), 0
                            while chunk := response.read(1 << 20):
                                if job.cancelled:
                                    raise RuntimeError("Cancelled.")
                                output.write(chunk)
                                done += len(chunk)
                                job.update(text=f"Downloading Anything2Real: {done >> 20} of {total >> 20 or '?'} MB",
                                           progress=done / total if total else None)
                        if total and done != total or done < (100 << 20):
                            raise RuntimeError(f"the download stopped at {done >> 20} MB")
                        temporary.replace(target)
                        break
                    except Exception as error:  # the next copy
                        if job.cancelled:
                            temporary.unlink(missing_ok=True)
                            raise
                        errors.append(f"{url.split('/')[3]}: {error}")
                    finally:
                        temporary.unlink(missing_ok=True)
                if not target.is_file():
                    raise RuntimeError("Anything2Real could not be downloaded (" + "; ".join(errors) + ").")
            self.save_config(realism_lora=target.name)
            print(f"[Previs 3D] Realism LoRA ready: {target}")
            return {"path": str(target), "config": self.config()}

        return self._start("lora", scene_id, "Anything2Real LoRA", work)

    def pose_lora(self) -> Path | None:
        """v235: the VNCCS PoseStudio LoRA in Qwen Image 2.1's LoRA folder (any version the user put there; the newest name first)."""
        folder = self._lora_folder()
        if folder is None or not folder.is_dir():
            return None
        found = sorted((path for path in folder.glob(f"{POSE_LORA['prefix']}*.safetensors") if path.is_file()), key=lambda path: path.name, reverse=True)
        return found[0] if found else None

    # v255 (the user: «put DeepBump as an option, to see the difference»): DeepBump (Hugo Tini, GPL-3) is not part of the plugin: the user
    # downloads its model with a button (from its author's repository), and it runs apart, in ONNX Runtime
    DEEPBUMP_URLS = ("https://github.com/HugoTini/DeepBump/raw/master/deepbump256.onnx",
                     "https://huggingface.co/shiertier/deepbump/resolve/main/deepbump256.onnx")

    def deepbump_model(self) -> Path | None:
        path = self.root / "models" / "deepbump256.onnx"
        return path if path.is_file() and path.stat().st_size > 1 << 20 else None

    def install_deepbump(self, scene_id: str) -> dict[str, Any]:
        def work(job: Job):
            import importlib
            import subprocess
            import sys
            import urllib.request
            try:
                importlib.import_module("onnxruntime")
            except ImportError:
                job.update(text="Installing ONNX Runtime (to run DeepBump)", progress=0.02)
                done = subprocess.run([sys.executable, "-m", "pip", "install", "onnxruntime"], capture_output=True, text=True)
                if done.returncode != 0:
                    raise RuntimeError(f"ONNX Runtime could not be installed: {done.stderr[-400:]}")
                importlib.invalidate_caches()
            if self.deepbump_model() is not None:
                return {"path": str(self.deepbump_model())}
            target = self.root / "models" / "deepbump256.onnx"
            target.parent.mkdir(parents=True, exist_ok=True)
            errors = []
            for url in self.DEEPBUMP_URLS:
                temporary = target.with_suffix(".download")
                try:
                    with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as output:
                        total, done_bytes = int(response.headers.get("Content-Length") or 0), 0
                        while chunk := response.read(1 << 20):
                            if job.cancelled:
                                raise RuntimeError("Cancelled.")
                            output.write(chunk)
                            done_bytes += len(chunk)
                            job.update(text=f"Downloading DeepBump: {done_bytes >> 20} MB", progress=done_bytes / total if total else None)
                    if done_bytes < 1 << 20:
                        raise RuntimeError("too small")
                    temporary.replace(target)
                    return {"path": str(target)}
                except Exception as error:  # noqa: BLE001 - the next place
                    if job.cancelled:
                        raise
                    errors.append(f"{url}: {error}")
                finally:
                    temporary.unlink(missing_ok=True)
            raise RuntimeError(f"DeepBump could not be downloaded ({'; '.join(errors)}). Download deepbump256.onnx by hand from "
                               f"https://github.com/HugoTini/DeepBump and put it in {target.parent}.")

        return self._start("weights", scene_id, "DeepBump", work)

    def _deepbump_normals(self, rgb: "np.ndarray") -> "np.ndarray":
        """DeepBump's normals of a picture (3 × height × width, unit length, z towards the viewer): in grey, in tiles of 256 overlapping
        by half, blended with soft edges; the picture wraps round."""
        import numpy as np
        model = self.deepbump_model()
        if model is None:
            raise ValueError("DeepBump is not downloaded: Models → Relief of the textures.")
        import onnxruntime
        with self._lock:
            session = self.__dict__.get("_deepbump")
            if session is None:
                session = self.__dict__["_deepbump"] = onnxruntime.InferenceSession(str(model), providers=["CPUExecutionProvider"])
        grey = np.asarray(rgb, dtype=np.float32).mean(axis=2) / 255.0
        height, width = grey.shape
        tile, step = 256, 128
        padded_h, padded_w = max(tile, -(-height // step) * step) + tile, max(tile, -(-width // step) * step) + tile
        canvas = np.pad(grey, ((step, padded_h - height - step), (step, padded_w - width - step)), mode="wrap")
        window = np.outer(np.hanning(tile), np.hanning(tile)).astype(np.float32) + 1e-3
        total = np.zeros((3, *canvas.shape), dtype=np.float32)
        weight = np.zeros(canvas.shape, dtype=np.float32)
        name = session.get_inputs()[0].name
        for top in range(0, canvas.shape[0] - tile + 1, step):
            for left in range(0, canvas.shape[1] - tile + 1, step):
                piece = canvas[top:top + tile, left:left + tile][None, None].astype(np.float32)
                out = np.asarray(session.run(None, {name: piece})[0][0], dtype=np.float32)[:3]
                total[:, top:top + tile, left:left + tile] += out * window
                weight[top:top + tile, left:left + tile] += window
        normal = (total / weight)[:, step:step + height, step:step + width]
        normal = normal - 0.5  # DeepBump gives each direction as colours round 0.5 (its own normalize)
        normal /= np.maximum(1e-6, np.linalg.norm(normal, axis=0, keepdims=True))
        normal[2] = np.abs(normal[2])
        return normal

    def relief(self, scene_id: str, path: str) -> Path:
        """A texture's normal map by DeepBump (kept next to it): the picture in grey, in tiles of 256 overlapping by half, each through
        the network, blended with soft edges; the picture wraps round, as the texture repeats."""
        import numpy as np
        from PIL import Image
        source = self.store.resolve(scene_id, path)
        if not source.is_file():
            raise KeyError(path)
        target = source.with_name(f"{source.stem}_deepbump.png")
        if target.is_file() and target.stat().st_mtime >= source.stat().st_mtime:
            return target
        with Image.open(source) as opened:
            picture = opened.convert("RGB")
        picture.thumbnail((512, 512))
        normal = self._deepbump_normals(np.asarray(picture))
        Image.fromarray(np.clip((normal.transpose(1, 2, 0) * 0.5 + 0.5) * 255, 0, 255).astype(np.uint8)).save(target)
        return target

    def install_pose_lora(self, scene_id: str) -> dict[str, Any]:
        def work(job: Job):
            import urllib.error
            import urllib.request
            folder = self._lora_folder()
            if folder is None:
                raise RuntimeError("WanGP has not started its web interface yet.")
            folder.mkdir(parents=True, exist_ok=True)
            if self.pose_lora() is not None:
                return {"path": str(self.pose_lora())}
            errors = []
            for name in POSE_LORA["files"]:
                target = folder / name
                temporary = target.with_suffix(".download")
                try:
                    with urllib.request.urlopen(POSE_LORA["url"].format(file=name), timeout=120) as response, temporary.open("wb") as output:
                        total, done = int(response.headers.get("Content-Length") or 0), 0
                        while chunk := response.read(1 << 20):
                            if job.cancelled:
                                raise RuntimeError("Cancelled.")
                            output.write(chunk)
                            done += len(chunk)
                            job.update(text=f"Downloading the PoseStudio LoRA: {done >> 20} MB", progress=done / total if total else None)
                    if done < 10 << 20:
                        raise RuntimeError("too small")
                    temporary.replace(target)
                    return {"path": str(target)}
                except urllib.error.HTTPError as error:
                    errors.append(f"{name}: {error.code}")
                except RuntimeError as error:
                    if job.cancelled:
                        raise
                    errors.append(f"{name}: {error}")
                finally:
                    temporary.unlink(missing_ok=True)
            raise RuntimeError(f"The PoseStudio LoRA could not be downloaded ({'; '.join(errors)}). Download it by hand from {POSE_LORA['page']} "
                               f"(the .safetensors file) and put it in {folder}.")

        return self._start("lora", scene_id, "PoseStudio LoRA", work)

    def _photo_figures(self, scene_id: str, frame: dict[str, Any]) -> list[dict[str, Any]]:
        """The figures in a frame that have a real photo of their person."""
        folder = self.store.folder(scene_id)
        objects = (frame.get("snapshot") or {}).get("objects") or []
        seen = {entry["id"]: entry for entry in frame.get("figures") or [] if entry.get("visible", True)}
        return [{**item, "screen_x": float(seen[item["id"]].get("x", 0.5))} for item in objects
                if item.get("type") == "figure" and item.get("photo") and item["id"] in seen and (folder / str(item["photo"])).is_file()]

    def _studio_ready(self, scene_id: str, frame: dict[str, Any]) -> bool:
        """v238: whether the people step will draw the people of this frame from their photos (then no other pass draws them)."""
        return bool(frame.get("mask") and frame.get("clay")) and bool(self._photo_figures(scene_id, frame))

    def _people_pose_studio(self, job: Job, scene_id: str, frame: dict[str, Any], picture: Path, low: float, high: float) -> Path | None:
        """v235 (the user: «it kept neither the clothes nor where the face looks»): each person with a photo drawn again from that photo, in
        its figure's exact pose, by Qwen Image 2.1 with the VNCCS PoseStudio LoRA: <image1> the figure alone (its clay, on a plain grey),
        <image2> the photo. The person is cut out of that picture and put where the figure stands; then one light pass blends them in (the
        same light and shadows as the place), only around them. None when the LoRA is missing or no figure has a photo."""
        # v239: as the user's AnyAngle Studio does (Qwen Image 2.1, normal or Turbo, + the AnyAngle LoRA, «Change the camera angle from
        # <image2> to <image1>»), when that LoRA is here; else the PoseStudio LoRA; else P-H3-Image with AnyAngle Studio's H3 prompt
        anyangle, lora = self.anyangle_lora(), self.pose_lora()
        # «auto»: PoseStudio first (it takes the figure's pose; AnyAngle only turns the photo, so the photo's pose stays), then AnyAngle
        method = "posestudio" if lora is not None else "anyangle" if anyangle is not None else "h3"
        wanted = str(self.config().get("people_method") or "auto")
        if wanted == "h3" or (wanted == "anyangle" and anyangle is not None) or (wanted == "posestudio" and lora is not None):
            method = wanted
        figures = self._photo_figures(scene_id, frame) if frame.get("mask") and frame.get("clay") else []
        if not figures or getattr(job, "people_done", False):
            return None
        job.people_done = True
        import cv2
        from PIL import Image, ImageFilter
        folder = self.store.folder(scene_id)
        with Image.open(picture) as opened:
            base = opened.convert("RGB")
        width, height = base.size
        with Image.open(self.store.resolve(scene_id, frame["clay"])) as opened:
            clay = np.asarray(opened.convert("RGB").resize((width, height), Image.BILINEAR))
        # the people's silhouettes (the frame's people mask), one piece each: each figure takes the piece nearest to where it is across
        with Image.open(self.store.resolve(scene_id, frame["mask"])) as opened:
            people_mask = np.asarray(opened.convert("L").resize((width, height), Image.NEAREST)) > 127
        count, pieces, stats, centres = cv2.connectedComponentsWithStats(people_mask.astype(np.uint8), 8)
        big = [n for n in range(1, count) if stats[n, cv2.CC_STAT_AREA] >= 0.0015 * width * height]
        config = self.config()
        model = config["anyangle_model"] if str(config.get("anyangle_model") or "").startswith("qwen_image_21") else "qwen_image_21_7B"
        turbo = "turbo" in model
        share = (high - low) / (len(figures) + 2)
        placed = []
        for item in figures:
            if not big:
                break
            piece = min(big, key=lambda n: abs(centres[n][0] - item["screen_x"] * width))
            big.remove(piece)
            mask = pieces == piece
            # the parts of the same person cut off by something in front (feet under a chair): smaller pieces right under or over it
            left, right = stats[piece, cv2.CC_STAT_LEFT], stats[piece, cv2.CC_STAT_LEFT] + stats[piece, cv2.CC_STAT_WIDTH]
            for other in range(1, count):
                if other != piece and other not in big and stats[other, cv2.CC_STAT_AREA] >= 0.0001 * width * height \
                        and left - 0.1 * (right - left) <= centres[other][0] <= right + 0.1 * (right - left):
                    mask |= pieces == other
            placed.append((item, mask))
        if not placed:
            return None
        # v240: the people the first passes drew where the figures are are taken away first (an empty place behind them): pasted over,
        # they showed beside the new ones («a double picture»)
        job.update(text="Taking away the people drawn so far, to put them in again from their photos")
        gone = np.zeros((height, width), np.uint8)
        for _, mask in placed:
            gone |= mask.astype(np.uint8)
        gone = cv2.dilate(gone * 255, np.ones((max(9, width // 22),) * 2, np.uint8))  # v245: wider (a thin trace of the old one stayed)
        gone_path = folder / "frames" / f"{frame['id']}_people_gone_mask.png"
        Image.fromarray(gone).filter(ImageFilter.GaussianBlur(4)).save(gone_path)
        plate_settings = {"model_type": model, "prompt": "Remove the person. Fill the place with what is behind them, continuing the floor, the walls and "
                          "everything around exactly, with the same light. No person.",
                          "image_mode": 2, "video_prompt_type": "VAG", "image_guide": str(picture), "image_mask": str(gone_path), "image_refs": None,
                          "resolution": f"{width}x{height}", "denoising_strength": 1.0, "masking_strength": 1.0,
                          "num_inference_steps": 8 if turbo else 30, "guidance_scale": 1.0 if turbo else 4.0, "sample_solver": "qwen21_turbo" if turbo else "default"}
        try:
            plate = next((path for path in self._generate(job, plate_settings, low, low + share) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        except RuntimeError as error:
            if job.cancelled:
                raise
            print(f"[Previs 3D] The people drawn before could not be taken away: {error}")
            plate = None
        if plate is not None:
            self.store.keep_file(scene_id, plate, "frames", f"{frame['id']}_empty_place{plate.suffix}")
            with Image.open(plate) as opened:
                base = opened.convert("RGB").resize((width, height), Image.LANCZOS)
        result = np.asarray(base).copy()
        touched = np.zeros((height, width), bool)
        low += share
        for number, (item, mask) in enumerate(placed):
            ys, xs = np.nonzero(mask)
            cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
            # v239: a tall frame round the person (as AnyAngle Studio's guide is: 870x1536), not a square where they were small
            ch = int((ys.max() - ys.min()) * 1.2) + 8
            cw = int(max((xs.max() - xs.min()) * 1.3, ch * 0.5625)) + 8
            x0, y0 = int(round(cx - cw / 2)), int(round(cy - ch / 2))
            alone = np.full((ch, cw, 3), POSE_BACKGROUND, np.uint8)  # the figure alone, on grey (outside the frame: grey too)
            sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(width, x0 + cw), min(height, y0 + ch)
            region = mask[sy0:sy1, sx0:sx1]
            patch = alone[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
            own = method if not item.get("model") else "render"
            # v290 (the user: «sitting with her feet in the pool, but the realistic picture makes her stand as in her photo»): AnyAngle only
            # turns the photo to the camera, so the photo's pose stays: a figure not standing (sitting, lying, kneeling, crouching) is
            # drawn by PoseStudio when it is here, else by P-H3-Image, which takes the pose from the mannequin
            sitting = str(item.get("pose") or "stand") in ("sit", "lying", "kneel", "crouch")
            if own == "anyangle" and sitting:
                if wanted == "auto" and self._has_model(P_H3_MODEL) is not False:
                    own = "posestudio" if lora is not None else "h3"
                    print(f"[Previs 3D] {item.get('name') or 'A person'} is not standing ({item.get('pose')}): drawn by "
                          f"{'PoseStudio' if own == 'posestudio' else 'P-H3-Image'}, which takes the mannequin's pose (AnyAngle keeps the photo's)")
                else:
                    print(f"[Previs 3D] {item.get('name') or 'A person'} is {item.get('pose')}, but AnyAngle keeps the photo's pose: choose «auto», "
                          f"PoseStudio or P-H3 in Models → people, for this pose")
            if own == "posestudio":  # in grey, as the PoseStudio mannequin is (its shading kept: the pose reads from it, nothing of its colour)
                shade = clay[sy0:sy1, sx0:sx1].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
                shade = np.clip(70 + (shade - shade[region].min()) / max(float(np.ptp(shade[region])), 1.0) * 150, 0, 255).astype(np.uint8)
                patch[region] = np.repeat(shade[..., None], 3, axis=2)[region]
            else:  # in its own colours, as AnyAngle Studio gives its render: the clothes and the face in it tie it to the photo
                patch[region] = clay[sy0:sy1, sx0:sx1][region]
            area = (4 if own == "h3" else 1) * 1024 * 1024
            scale = (area / (cw * ch)) ** 0.5
            gw, gh = max(256, int(cw * scale) // 16 * 16), max(256, int(ch * scale) // 16 * 16)
            mannequin = folder / "frames" / f"{frame['id']}_pose_{object_key(item['id'])}.png"
            Image.fromarray(alone).resize((gw, gh), Image.LANCZOS).save(mannequin)
            name = item.get("name") or "the person"
            job.update(text=f"Drawing {name} from their photo in the figure's pose ({ {'anyangle': 'AnyAngle LoRA', 'posestudio': 'PoseStudio LoRA', 'h3': 'P-H3-Image', 'render': 'its 3D character made real'}[own] })")
            refs = [str(mannequin)] if own == "render" else [str(mannequin), str(rgb_copy(folder / str(item["photo"])))]
            qwen = {"model_type": model, "image_mode": 1, "video_prompt_type": "KI", "image_refs": refs, "resolution": f"{gw}x{gh}",
                    "loras_multipliers": "1", "num_inference_steps": 8 if turbo else 30, "guidance_scale": 1.0 if turbo else 4.0,
                    "sample_solver": "qwen21_turbo" if turbo else "default"}
            if own == "render":
                settings = {**qwen, "prompt": RENDER_PROMPT, "loras_multipliers": ""}
            elif own == "anyangle":  # exactly what the user's AnyAngle Studio does: <image1> the render, <image2> the photo
                settings = {**qwen, "prompt": ANYANGLE_PROMPT, "activated_loras": [anyangle.name]}
            elif own == "posestudio":
                settings = {**qwen, "prompt": POSE_PROMPT, "activated_loras": [lora.name], "guidance_scale": 1.0,
                            "num_inference_steps": 8 if turbo else 25}
            else:
                settings = {"model_type": P_H3_MODEL, "prompt": POSE_H3_PROMPT, "image_mode": 1, "video_prompt_type": "KI", "image_refs": refs,
                            "resolution": f"{gw}x{gh}", "num_inference_steps": 8, "guidance_scale": 1.0, "sample_solver": "euler"}
            made = next((path for path in self._generate(job, settings, low + share * number, low + share * (number + 1))
                         if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
            if made is None:
                continue
            self.store.keep_file(scene_id, made, "frames", f"{frame['id']}_person_{own}{made.suffix}")
            with Image.open(made) as opened:
                person = np.asarray(opened.convert("RGB").resize((cw, ch), Image.LANCZOS))
            # the person cut out: Magic Mask's «person» when it can, else where the picture is far from the grey; never far from the figure
            far = None
            try:
                from shared import magic_mask
                with self._gpu:
                    found = magic_mask.generate_keyword_masks(person[None], ["person"], colorize_objects=True, color_palette=[(255, 0, 0)] * 8)[0, :, :, 0]
                far = (found > 0).astype(np.uint8) if (found > 0).mean() > 0.01 else None
            except Exception as error:  # outside WanGP, or an older one
                print(f"[Previs 3D] Magic Mask could not cut the person out ({str(error)[:80]}); cutting by the grey background")
            if far is None:
                far = np.abs(person.astype(np.int16) - np.array(POSE_BACKGROUND, np.int16)).max(axis=2) > 26
                far = cv2.morphologyEx(far.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
            count, parts, stats, _ = cv2.connectedComponentsWithStats(far, 8)
            if count > 1:  # the person and the parts of them apart from the rest (feet under a chair), not specks
                largest = int(stats[1:, cv2.CC_STAT_AREA].max())
                far = np.isin(parts, [n for n in range(1, count) if stats[n, cv2.CC_STAT_AREA] >= 0.01 * largest]).astype(np.uint8)
            far = cv2.morphologyEx(far, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
            # v240: the model frames the person its own way: they are moved and scaled so that they stand where the figure stands and are
            # as tall (feet on the figure's feet). Pasted as made, they came out beside it.
            fy, fx = np.nonzero(far)
            if len(fy):
                inside = np.zeros((ch, cw), np.uint8)
                inside[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = region
                ry, rx = np.nonzero(inside)
                scale = (ry.max() - ry.min() + 1) / max(fy.max() - fy.min() + 1, 1)
                along = np.float32([[scale, 0, (rx.min() + rx.max()) / 2 - (fx.min() + fx.max()) / 2 * scale],
                                    [0, scale, ry.max() - fy.max() * scale]])
                person = cv2.warpAffine(person, along, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                far = cv2.warpAffine(far, along, (cw, ch), flags=cv2.INTER_NEAREST)
            near_figure = np.zeros((ch, cw), np.uint8)
            near_figure[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = region
            near_figure = cv2.dilate(near_figure, np.ones((max(3, ch // 5),) * 2, np.uint8))
            matte = (far & near_figure).astype(np.float32)
            matte = cv2.GaussianBlur(matte, (0, 0), max(1.0, ch / 400))[..., None]
            target = result[sy0:sy1, sx0:sx1].astype(np.float32)
            piece = person[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0].astype(np.float32)
            weight = matte[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
            result[sy0:sy1, sx0:sx1] = (piece * weight + target * (1 - weight)).astype(np.uint8)
            touched[sy0:sy1, sx0:sx1] |= (weight[..., 0] > 0.05)
        if not touched.any():
            return None
        pasted = folder / "frames" / f"{frame['id']}_people_pasted.png"
        Image.fromarray(result).save(pasted)
        self.store.keep_file(scene_id, pasted, "frames", f"{frame['id']}_people_pasted.png")
        # one light pass around them: the same light, shadows on the floor, the old figure's edges gone
        job.update(text="Blending the people into the place")
        around = cv2.dilate(touched.astype(np.uint8) * 255, np.ones((max(5, width // 60),) * 2, np.uint8))
        around_path = folder / "frames" / f"{frame['id']}_people_around.png"
        Image.fromarray(around).filter(ImageFilter.GaussianBlur(3)).save(around_path)
        blend = {"model_type": model, "prompt": "Keep every person exactly as they are: the same face, hair, clothes and pose. Make them part of "
                 "this photo: the same light, colours and grain as the place around them, and their shadows on the floor.",
                 "image_mode": 2, "video_prompt_type": "VAG", "image_guide": str(pasted), "image_mask": str(around_path), "image_refs": None,
                 "resolution": f"{width}x{height}", "denoising_strength": 0.35, "masking_strength": 1.0,
                 "num_inference_steps": 8 if turbo else 30, "guidance_scale": 1.0 if turbo else 4.0, "sample_solver": "qwen21_turbo" if turbo else "default"}
        try:
            blended = next((path for path in self._generate(job, blend, high - share, high) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        except RuntimeError as error:
            if job.cancelled:
                raise
            print(f"[Previs 3D] The blending pass did not run, the people are kept as pasted: {error}")
            blended = None
        return blended or pasted

    # NVIDIA Difix (non-commercial): cleans a scan's capture before the realistic pass ------------------------------------------------

    def install_difix(self, scene_id: str) -> dict[str, Any]:
        def work(job: Job):
            folder = self.root / "models" / "difix"
            if not difix_module.installed(folder):
                difix_module.install(folder, lambda text, progress: job.update(text=text, progress=progress), lambda: job.cancelled)
            return {"path": str(folder)}

        return self._start("difix", scene_id, "Difix (NVIDIA)", work)

    def download_plan_model(self, scene_id: str, key: str) -> dict[str, Any]:
        """v143: one of the models the plan reading uses (CubiCasa5K, the RT-DETR, the furniture YOLO), downloaded into its folder."""
        if key not in weights_module.PLAN_MODELS:
            raise ValueError(f"No model called {key!r}.")

        label = weights_module.PLAN_MODELS[key]["label"]
        with self._lock:  # a second press while it downloads: the same job
            running = [job for job in self._jobs.values() if job.kind == "weights" and job.label == label and job.finished is None]
        if running:
            return running[0].describe()

        def work(job: Job):
            path = weights_module.download(self.models, key, lambda text, progress: job.update(text=text, progress=progress), lambda: job.cancelled)
            {"cubicasa": _cubicasa_model, "structure": _structure_model, "furniture": _furniture_model}[key].clear()
            return {"key": key, "path": str(path), "label": weights_module.PLAN_MODELS[key]["label"]}

        return self._start("weights", scene_id, weights_module.PLAN_MODELS[key]["label"], work)

    # Standing a scan on the floor --------------------------------------------------------------------------------------------------

    def _placement(self, scene_id: str, scan: dict[str, Any]) -> dict[str, Any] | None:
        from .align import align_scan
        try:
            cameras = self.store.resolve(scene_id, scan["cameras_file"]) if scan.get("cameras_file") else None
            return align_scan(self.store.resolve(scene_id, scan["src"]), cameras, bool(scan.get("metric")))
        except Exception:  # a scan that cannot be levelled is still shown, where the model put it
            traceback.print_exc()
            return None

    def _after_alignment(self, scene_id: str, placement: dict[str, Any], move_camera: bool) -> None:
        """The clay floor would hide the scan's floor: it goes. The set's camera, if it is still the one every set starts with, moves to
        where the scan's first photo was taken, so the first look through it shows the place."""
        scene = self.store.get(scene_id)
        changes: dict[str, Any] = {"lighting": {**scene["lighting"], "ground": False}}
        view = placement.get("first_view")
        cameras = scene["cameras"]
        untouched = len(cameras) == 1 and cameras[0]["position"] == [0.0, 1.6, 7.0] and cameras[0]["target"] == [0.0, 1.2, 0.0]
        if move_camera and view and untouched:
            aspect = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1.0, "4:3": 4 / 3, "3:4": 3 / 4, "21:9": 21 / 9}.get(scene["aspect"], 16 / 9)
            film_height = 36.0 / max(aspect, 1.0)  # three.js' film height for a 36 mm gauge
            fov = view.get("fov_y") or 0
            lens = film_height / (2 * math.tan(math.radians(fov) / 2)) if 5 < fov < 170 else 28.0
            changes["cameras"] = [{**cameras[0], "position": view["position"], "target": view["target"], "lens": round(min(200.0, max(8.0, lens)), 1),
                                   "notes": f"Where {view['source'] or 'the first photo'} of the scan was taken."}]
        self.store.save(scene_id, {**scene, **changes}, author="scan")

    def align(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """Level an existing scan again (one made before scans were levelled, or moved by hand since)."""
        scan = next((item for item in self.store.get(scene_id)["objects"] if item["id"] == object_id and item["type"] == "scan"), None)
        if scan is None:
            raise KeyError(f"No scan {object_id!r}.")
        placement = self._placement(scene_id, scan)
        if placement is None:
            raise ValueError("Could not find the floor of this scan.")
        self.store.patch_objects(scene_id, [{"id": object_id, **{key: placement[key] for key in ("position", "rotation", "scale")}}], author="scan")
        self._after_alignment(scene_id, placement, move_camera=False)
        return {"object": object_id, "scale_estimated": placement["scale_estimated"], "camera_height": placement.get("camera_height"),
                "first_view": placement.get("first_view")}

    # The photo or video frame a scan was made from, by the name its cameras file gives it ("photo 3", "frame 120") ----------------------

    def scan_view(self, scene_id: str, object_id: str, source: str) -> Path:
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id and entry["type"] == "scan"), None)
        if item is None:
            raise KeyError(f"No scan {object_id!r}.")
        source = str(source or "").strip()
        photo = re.fullmatch(r"photo (\d+)", source)
        if photo:
            entry = next((entry for entry in item.get("sources") or [] if entry["name"] == source), None)
            if entry is None:
                raise KeyError(f"The scan has no {source}.")
            return self.store.resolve(scene_id, entry["path"])
        frame = re.fullmatch(r"frame (\d+)", source)
        if not frame or not item.get("video"):
            raise KeyError(f"The scan has no {source or 'such view'}.")
        index = int(frame.group(1))
        target = self.store.resolve(scene_id, f"scans/views/{object_id}_frame{index:06d}.jpg")
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            extract_frame(self.store.resolve(scene_id, item["video"]), index, target)
        return target

    # A clay frame becomes a realistic picture -----------------------------------------------------------------------------------------------

    def _edit_chain(self, job: Job, scene_id: str, frame_id: str, model: str, aspect: str, passes: list[tuple[str, list[str | None]]],
                    start: float, end: float, figures: dict[str, Path] | None = None, check: Path | None = None) -> Path:
        """Edits in a row with one model: each pass's first picture is the previous pass's result (None in its list). Every picture but the
        last is kept with the frame (its first phases), to compare.

        figures: {"clay", "mask", "paste"} for the last pass when it gives people their faces. With "paste", the clay mannequins are put back
        on the previous picture first (a restore may have painted them out), so each person is drawn exactly where and how its mannequin is.
        With Qwen Image 2.1, the pass repaints only inside the figures' mask: the room around them cannot change.

        check: the picture the first pass must keep the framing of (the capture). Image editors now and then ignore it and redraw the place
        from the framing of the reference photos; such a picture hardly matches it (see framing_match), so the pass is made again with
        another seed, up to three times, and the best one is kept."""
        config = self.config()
        picture: Path | None = None
        share = (end - start) / len(passes)
        for index, (text, refs, *more) in enumerate(passes):
            refs = list(refs)
            extra = more[0] if more else {}
            last_people = figures is not None and index == len(passes) - 1 and (len(passes) > 1 or bool(figures.get("alone")))  # v215
            if refs[0] is None:
                if picture is None:
                    raise RuntimeError("Nothing to edit.")
                kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_pass{picture.suffix}")
                current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                refs[0] = str(picture)
                job.update(text="Giving each person their face" if index == len(passes) - 1 and len(passes) > 1 else "Editing the picture")
            settings = edit_settings(config, model, aspect, text, refs)
            if extra.get("denoise", 1.0) < 1.0 and model != "h3":
                # Starting from the picture itself with part of the noise (image to image): its layout cannot change, only its look.
                # Qwen Image 2.1 does it as an inpainting of the whole picture with a denoising strength.
                whole = full_mask(Path(refs[0]))
                settings.update({"image_mode": 2, "video_prompt_type": "VAGI" if len(refs) > 1 else "VAG", "image_guide": refs[0], "image_mask": str(whole),
                                 "image_refs": refs[1:] or None, "denoising_strength": float(extra["denoise"]), "masking_strength": 1.0})
            if last_people:
                base = Path(refs[0])
                if figures.get("paste"):
                    base = posed_composite(base, figures["clay"], figures["mask"])
                    kept = self.store.keep_file(scene_id, base, "frames", f"{frame_id}_posed{base.suffix}")
                    current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                    self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                if model == "h3":
                    settings["image_refs"] = [str(base), *refs[1:]]
                else:  # inpainting: <image1> the picture to edit (masked), <image2> the same with its mannequins, then the people
                    settings.update({"image_mode": 2, "video_prompt_type": "VAGI", "image_guide": str(base),
                                     "image_mask": str(grown_mask(figures["mask"], base)), "image_refs": [str(base), *refs[1:]],
                                     # the mask holds for all but the last steps; those, almost noiseless, smooth the seams over the whole
                                     # picture without moving anything
                                     "denoising_strength": 1.0, "masking_strength": 0.85})
            attempts = 3 if check is not None and index == 0 else 1
            best: tuple[float, Path] | None = None
            for attempt in range(attempts):
                if attempt:
                    job.update(text=f"The picture did not keep the capture's framing: trying again ({attempt + 1}/{attempts})")
                low = start + index * share + share * attempt / attempts
                made = next((path for path in self._generate(job, settings, low, low + share / attempts)
                             if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                if made is None:
                    raise RuntimeError("The image model made no picture.")
                if attempts == 1:
                    best = (1.0, made)
                    break
                match = framing_match(check, made)
                print(f"[Previs 3D] Framing of pass {index + 1}, try {attempt + 1}: {match:.2f} (needs {FRAMING_MATCH})")
                if best is None or match > best[0]:
                    best = (match, made)
                if match >= FRAMING_MATCH:
                    break
            if attempts > 1 and best[0] < FRAMING_MATCH and model != "h3":
                # Three tries redrew the place from another viewpoint (the references pull it: the close-ups, the photos). Start from
                # the picture itself with part of the noise instead (image to image): its layout cannot move, only its look changes.
                job.update(text="The model kept changing the framing: painting over the capture itself instead")
                locked = dict(settings)
                locked.update({"image_mode": 2, "video_prompt_type": "VAGI" if len(refs) > 1 else "VAG", "image_guide": refs[0],
                               "image_mask": str(full_mask(Path(refs[0]))), "image_refs": refs[1:] or None,
                               "denoising_strength": LOCKED_DENOISE, "masking_strength": 1.0})
                made = next((path for path in self._generate(job, locked, start + (index + 1) * share - share / 4, start + (index + 1) * share)
                             if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                if made is not None:
                    print(f"[Previs 3D] Framing kept by painting over the capture: {framing_match(check, made):.2f}")
                    best = (framing_match(check, made), made)
            picture = best[1]
        return picture

    def _object_closeups(self, scene_id: str, frame: dict[str, Any], model: str, first: int, room: int) -> tuple[dict[str, Path], list[str]]:
        """The close-ups of the things in view (largest first, as many as there is room for among the pictures, at most six) and the
        prompt's lines about them: what the frame shows, each thing once, and what each close-up is. first: the number of the first close-up."""
        folder = self.store.folder(scene_id)
        objects = (frame.get("snapshot") or {}).get("objects") or []
        clay = self.store.resolve(scene_id, frame["clay"])
        from PIL import Image
        with Image.open(clay) as image:
            size = (480, max(8, round(480 * image.height / image.width)))
        seen = frame_objects(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], objects, size)
        things = [entry for entry in seen if object_kind(entry["item"]) == "thing"]
        tag = (lambda n: f"<image{n}>") if model.startswith("qwen") else (lambda n: f"<Picture {n}>")
        records: dict[str, Any] = {}
        look_of = lambda item: self._look_of(scene_id, item, records)
        crops: dict[str, Path] = {}
        lines: list[str] = []
        for entry in things:
            if len(crops) >= min(6, max(0, room)) or entry["share"] < 0.006:
                continue
            item = entry["item"]
            alone = self._alone_of(scene_id, item["id"])  # the object drawn alone (v46) is clearer than the close-up
            crop = alone or look_crop(folder, look_of(item), folder / "frames" / f"{frame['id']}_look_{len(crops) + 1}.jpg")
            if crop is not None:
                crops[item["id"]] = crop
                words = object_words(item)
                shown = "shown alone" if alone else "a close-up from a photo of this room"
                lines.append(f"{words[:1].upper()}{words[1:]}, {where_in_frame(entry['box'])}, looks exactly like the one in {tag(first + len(crops) - 1)}, {shown}: the same shape, material, colour, pattern and details.")
        if things:
            listing = "; ".join(f"{object_words(entry['item'])} {where_in_frame(entry['box'])}" for entry in things[:14])
            lines.insert(0, f"This frame shows exactly these things of the room, each once, at the spot where <Picture 2> has them: {listing}. Nothing else: no other furniture, screen, painting or photo, and nothing repeated. The walls that are bare in <Picture 2> stay bare.".replace("<Picture 2>", tag(2)))
        if crops:
            lines.append("The close-ups say only how each thing looks, never where it goes or what else is in the room.")
        print(f"[Previs 3D] Object by object: in view {[entry['item'].get('name') for entry in things]}, close-ups for {[next(e['item'].get('name') for e in things if e['item']['id'] == key) for key in crops]}")
        return crops, lines

    def _repaint(self, job: Job, scene_id: str, frame_id: str, picture: Path, mask, text: list[str], refs: list[str], model: str,
                 aspect: str, low: float, high: float, keep_as: str, grow: float = 0.012, denoise: float = 1.0, source: Path | None = None) -> Path:
        """One masked Qwen Image 2.1 pass: the picture repainted only inside a boolean mask (any size). The picture before it is kept
        among the frame's steps as keep_as."""
        if model in ("h3", P_H3_MODEL):
            return self._repaint_h3(job, scene_id, frame_id, picture, mask, text, refs, model, low, high, keep_as, source)
        target = mask_file(mask, picture, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep_as}_mask.png"), grow)
        settings = edit_settings(self.config(), model, aspect, "\n".join(text), refs)
        # masking_strength 1.0 (v58): outside the mask the picture is held to the original on every step. With 0.85 the last steps ran
        # free over the whole picture, and over ten passes in a row the whole picture drifted and gathered things.
        # source (v65): the picture with the masked area cleared or textured first (prefill); outside the mask it is the same picture
        # v66: the picture to edit is <image1> as the guide (WanGP puts it first); the references are <image2> on. Up to v65 the picture
        # went in the references too, so every number in the prompt pointed one picture off ("alone in <image3>" was the colour guide).
        settings.update({"image_mode": 2, "video_prompt_type": "VAGI" if len(refs) > 1 else "VAG", "image_guide": str(source or picture), "image_mask": str(target),
                         "image_refs": refs[1:] or None, "denoising_strength": max(0.3, min(1.0, denoise)), "masking_strength": 1.0})
        kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_{keep_as}{picture.suffix}")
        current = next(entry for entry in self.store.frames(scene_id) if entry["id"] == frame_id)
        self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
        made = next((path for path in self._generate(job, settings, low, high) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        if made is None:
            return picture
        return paste_inside(picture, made, mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep_as}_pasted.png"))

    @staticmethod
    def _front_corners(frame: dict[str, Any], item: dict[str, Any] | None):
        """v100: a function (picture size, area) -> the corners of the thing's front in this frame, from the capture's camera and the
        thing as it stood then; None without a camera."""
        if not item:
            return None
        camera = frame.get("camera_data") or next((entry for entry in (frame.get("snapshot") or {}).get("cameras") or []
                                                   if entry.get("id") == frame.get("camera")), None)
        if not isinstance(camera, dict) or not camera.get("position") or not camera.get("target"):
            return None
        return lambda size, area: face_quad(item, camera, size, area)

    def _repaint_h3(self, job: Job, scene_id: str, frame_id: str, picture: Path, mask, text: list[str], refs: list[str], model: str,
                    low: float, high: float, keep_as: str, source: Path | None = None) -> Path:
        """One thing repainted by MiniMax H3 (v89; the user's choice after H3 made the most real pictures). H3 takes no mask: the area
        around the thing is cut out (with room around it), H3 redraws that piece with the thing's picture alone as <Picture 2>, and the
        piece goes back pasted only inside the thing's exact outline (paste_inside): outside it the picture stays pixel for pixel."""
        import numpy as np
        from PIL import Image
        base_path = source or picture
        with Image.open(base_path) as image:
            base = image.convert("RGB")
        width, height = base.size
        shape = np.asarray(Image.fromarray(np.asarray(mask, np.uint8) * 255).resize((width, height), Image.NEAREST)) > 0
        ys, xs = np.nonzero(shape)
        if not len(xs):
            return picture
        left, top, right, bottom = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        pad_x, pad_y = max(48, int((right - left) * 0.3)), max(48, int((bottom - top) * 0.3))
        left, top = max(0, left - pad_x), max(0, top - pad_y)
        right, bottom = min(width, right + pad_x), min(height, bottom + pad_y)
        piece = base.crop((left, top, right, bottom))
        scale = 2048 / max(piece.size)
        size = (max(256, int(piece.size[0] * scale) // 16 * 16), max(256, int(piece.size[1] * scale) // 16 * 16))
        cut = picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep_as}_piece.png")
        piece.resize(size, Image.LANCZOS).save(cut)
        alone = refs[2] if len(refs) > 2 else None
        what = (text[1] if len(text) > 1 else text[0]).strip()
        # the Qwen wording of the line (its mask) left out: H3 is told about the piece, not a mask
        what = re.sub(r"^\s*Inside the mask:\s*", "", what, flags=re.IGNORECASE)
        what = " ".join(part for part in re.split(r"(?<=\.)\s+", what) if "mask" not in part.lower()).strip().rstrip(".") or "the thing in the middle"
        prefilled = source is not None and any("already shows it in place" in line for line in text)
        prompt = (f"The image is <Picture 1> with only this in it made new: {what}"
                  + (". It is exactly the one shown alone in <Picture 2>: the same shape, proportions, material, colour and details" if alone else "")
                  + ". Its place, size and outline stay those it has in <Picture 1>; everything else in <Picture 1> stays exactly as it is, with "
                    "the same framing, perspective and light, as one real photograph."
                  # v100: H3 takes no mask and keeps what <Picture 1> shows: the picture alone is already on it, in its perspective
                  + (" In <Picture 1> it is already there in place, in its true perspective: keep exactly what it shows there (its doors, "
                     "lines, handles and colours) and only make it look real, with the light, shadows and texture of a photograph." if prefilled else ""))
        p_h3 = model == P_H3_MODEL
        settings = {"model_type": P_H3_MODEL if p_h3 else self.config()["realistic_model"], "prompt": prompt, "image_mode": 1,
                    "video_prompt_type": "KI", "image_refs": [str(cut), *([alone] if alone else [])], "resolution": f"{size[0]}x{size[1]}",
                    "num_inference_steps": 8 if p_h3 else 6, "guidance_scale": 1.0}
        kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_{keep_as}{picture.suffix}")
        current = next(entry for entry in self.store.frames(scene_id) if entry["id"] == frame_id)
        self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
        made = next((path for path in self._generate(job, settings, low, high) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        if made is None:
            return picture
        with Image.open(made) as image:
            redrawn = image.convert("RGB").resize((right - left, bottom - top), Image.LANCZOS)
        whole = base.copy()
        whole.paste(redrawn, (left, top))
        joined = picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep_as}_h3.png")
        whole.save(joined)
        return paste_inside(picture, joined, mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep_as}_pasted.png"))

    def _look_of(self, scene_id: str, item: dict[str, Any], records: dict[str, Any] | None = None) -> Any:
        """The "look" ({"picture", "box"}) of an object of a room made from photos: where it is in one of the room's photos."""
        records = {} if records is None else records
        prefix = room_prefix(item.get("room") or "")
        if prefix not in records:
            try:
                records[prefix] = json.loads(self._photos_record(self.store.folder(scene_id), item).read_text(encoding="utf-8")).get("spec") or {}
            except (OSError, ValueError, AttributeError):
                records[prefix] = {}
        spec = records[prefix]
        for key, field in (("items", "spec_item"), ("openings", "spec_opening")):
            index = item.get(field, -1)
            rows = spec.get(key) or []
            if isinstance(index, int) and 0 <= index < len(rows) and isinstance(rows[index], dict):
                return rows[index].get("look")
        found = (spec.get("object_looks") or {}).get(item.get("id"))  # v162: a thing outside the room's table
        if found is not None or not item.get("id"):
            return found
        # v213: a piece marked in another room's photos (one from the plan's PSD, with no room of its own: set_look's «room»)
        for path in sorted((self.store.folder(scene_id) / "rooms").glob("*.json")):
            if path.stem in records:
                other = records[path.stem]
            else:
                try:
                    other = records[path.stem] = json.loads(path.read_text(encoding="utf-8")).get("spec") or {}
                except (OSError, ValueError):
                    other = records[path.stem] = {}
            found = (other.get("object_looks") or {}).get(item["id"])
            if found is not None:
                return found
        return None

    ALONE_PROMPT = ("The {name} from <image1>, alone and whole, with the same shape, proportions and details: complete the parts that are "
                    "hidden or cut off. {view}, centred, on a plain light grey seamless background, soft even light, no other objects, no "
                    "people, no text.")
    # v99 (the user: the built-in wardrobe came out drawn from its side): the picture alone is a straight front view, so that it can be
    # fitted to the thing wherever the camera sees it from. A thing that is mostly its front (a wardrobe, a cabinet, a door) is drawn as a
    # flat front elevation; one whose top matters (a bed, a table) straight from the front too, only a little from above.
    ALONE_FRONT = ("Seen straight from the front as a flat front elevation: the camera square to its front at its middle height, no "
                   "perspective, its front a straight rectangle with vertical sides and level top and bottom, filling most of the picture")
    ALONE_VIEW = ("Seen straight from the front, the camera square to its front and a little above it, its front level and centred, no turn "
                  "to either side")
    ALONE_MESH = "Seen from the front and a little above"  # for a mesh (the clay from the photo): some depth shows, as before v99
    FRONT_SHAPES = {"wardrobe", "cabinet", "shelf", "counter", "fridge", "tv", "door", "window", "picture", "nightstand"}

    def alone_prompt(self, item: dict[str, Any], name: str) -> str:
        shape = str(item.get("shape") or "")
        words = f"{item.get('name') or ''} {name}".lower()
        front = shape in self.FRONT_SHAPES or is_built_in(item) or bool(re.search(
            r"\b(wardrobe|closet|cabinet|cupboard|dresser|chest of drawers|sideboard|credenza|bookcase|shelf|shelves|fridge|door|armari|calaixera|aparador|prestatgeria|nevera|porta)\b", words))
        return self.ALONE_PROMPT.format(name=name, view=self.ALONE_FRONT if front else self.ALONE_VIEW)

    def _alone_of(self, scene_id: str, object_id: str) -> Path | None:
        """The picture of an object alone and whole (v46): the one drawn or uploaded in the review (looks/alone_<id>.*), or else the
        one "Clay from the photo" drew before making its mesh (the object's "image")."""
        folder = self.store.folder(scene_id)
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        current = (item or {}).get("look_image")  # v92: the one the object says it has comes first
        if isinstance(current, str) and current and (folder / current).is_file():
            return folder / current
        for path in sorted(object_files(folder, "alone", object_id), key=lambda path: path.stat().st_mtime, reverse=True):
            return path
        image = (item or {}).get("image")
        if isinstance(image, str) and image and (folder / image).is_file() and Path(image).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            return folder / image
        return None

    def _set_alone(self, scene_id: str, object_id: str, picture: Path) -> str:
        """Keep a picture as the object's "alone" picture. v93: the older ones are kept (the last four), not deleted at once: an undo, or
        a copy of the set the browser still had, could bring back the old name, and the set then had no file to show (the user's bedside
        table, looks/alone_dormitori_21_59ed_79f594.png)."""
        folder = self.store.folder(scene_id)
        (folder / "looks").mkdir(parents=True, exist_ok=True)
        for path in sorted(object_files(folder, "alone", object_id), key=lambda path: path.stat().st_mtime, reverse=True)[4:]:
            path.unlink(missing_ok=True)
        target = folder / "looks" / f"alone_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is not None and object_kind(item) in ("wall", "floor"):
            # v66: a wall's or the floor's picture (its wood, its tiles) is kept as it is, and the set takes its average colour: stretched
            # over the whole wall from the front it would look nothing like it
            from PIL import Image
            with Image.open(picture) as image:
                rgb = image.convert("RGB")
                rgb.save(target)
                red, green, blue = rgb.resize((1, 1), Image.BOX).getpixel((0, 0))
            path = target.relative_to(folder).as_posix()
            self.store.patch_objects(scene_id, [{"id": object_id, "color": f"#{red:02x}{green:02x}{blue:02x}"}], author="review")
            return path
        trim_to_object(picture, target)
        path = target.relative_to(folder).as_posix()
        # the set paints it on the object's clay, from the front, when it shows the photos' colours (v47)
        change: dict[str, Any] = {"id": object_id, "look_image": path}  # v75: no colour of its own is set (the user wants none)
        self.store.patch_objects(scene_id, [change], author="review")
        return path

    def draw_alone(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """The object drawn alone and whole from its close-up in the room's photos, as "Clay from the photo" does before the mesh, but
        without Deepy (the review already knows where it is in the photos) and without the mesh: a picture the review and the realistic
        pass can show the model as "this is how it looks"."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        crop = look_crop(folder, self._look_of(scene_id, item), folder / "looks" / f"crop_{object_key(object_id)}.jpg")
        if crop is None:
            raise ValueError("This object has no close-up in the room's photos: upload a picture of it instead.")
        words = object_words(item)
        name = words[4:] if words.startswith("the ") else words

        def work(job: Job) -> dict[str, Any]:
            config = self.config()
            job.update(text=f"Drawing {item['name']} alone", progress=0.05)
            settings = edit_settings(config, config.get("photo_model") or "qwen_image_21_turbo_7B", "1:1", self.alone_prompt(item, name), [str(crop)])
            picture = next(path for path in self._generate(job, settings, 0.05, 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            return {"object": object_id, "alone": self._set_alone(scene_id, object_id, picture)}

        return self._start("look", scene_id, f"Alone: {item['name']}", work)

    def _photos_record(self, folder: Path, item: dict[str, Any]) -> Path:
        """v248 (the user: «I want to give a car a photo and it says it is not part of a room made from photos»): where an object's
        photos and its mark on them are kept. A room made from photos keeps them in its own record; anything else (a car, a tree, a
        building Deepy laid out, a thing added by hand) in a small record of its own room (or of the set), apart from the rooms."""
        own = folder / "rooms" / f"{room_prefix(item.get('room') or '')}.json"
        if own.is_file():
            return own
        return folder / "looks" / f"photos_{room_prefix(item.get('room') or 'set')}.json"

    def set_look(self, scene_id: str, object_id: str, picture: str, box: list[float], points: list | None = None,
                 found: str | None = None, color: list | None = None, room: str | None = None) -> dict[str, Any]:
        """Where an object is in the room's photos, chosen by hand in the review (Deepy's guess can point at the wrong thing: the
        bed's close-up was a bedside table). Its close-up, and the object drawn alone from it, come from here from now on.
        v56: a box; or its outline, drawn freehand (points, [[x, y], ...] as shares of the photo) or found by SAM 3 (found: the
        finds' picture from find_in_photo, color: the one find chosen). An outline is kept as a mask beside the box."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        path = self._photos_record(folder, item)
        borrowed = False
        if path.parent.name != "rooms" and room and (folder / "rooms" / f"{room_prefix(room)}.json").is_file():  # v207: a piece the photos show that came another way (the plan's PSD, by hand): marked in the
            # room whose photos these are, by its id
            path, borrowed = folder / "rooms" / f"{room_prefix(room)}.json", True
        record = self._read_photos_record(path)
        if picture not in room_pictures(record):
            if path.parent.name == "rooms" or not (folder / picture).is_file():
                raise ValueError("That photo is not one of the room's photos.")
            record["extra_pictures"] = [*(record.get("extra_pictures") or []), picture][-24:]  # a photo of the set's own
        mask_path = None
        if points or found:
            import numpy as np
            from PIL import Image
            with Image.open(folder / picture) as image:
                size = image.size
            if found:
                if not str(found).startswith("looks/find_") or ".." in str(found):
                    raise ValueError("That is not one of SAM 3's finds.")
                with Image.open(folder / found) as image:
                    finds = np.asarray(image.convert("RGB").resize(size, Image.NEAREST), np.int16)
                if color and len(color) >= 3:
                    outline = np.abs(finds - np.array([int(value) for value in color[:3]], np.int16)).max(axis=2) <= 8
                else:
                    outline = finds.max(axis=2) > 0
            else:
                outline = zone_mask({"points": points}, size)
            if outline.sum() < 50:
                raise ValueError("The outline is too small: draw around the whole object.")
            ys, xs = np.nonzero(outline)
            box = [xs.min() / size[0] * 1000, ys.min() / size[1] * 1000, (xs.max() + 1) / size[0] * 1000, (ys.max() + 1) / size[1] * 1000]
            (folder / "looks").mkdir(parents=True, exist_ok=True)
            for old in object_files(folder, "mask", object_id):
                old.unlink(missing_ok=True)
            target = folder / "looks" / f"mask_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
            Image.fromarray(outline.astype(np.uint8) * 255).save(target)
            mask_path = target.relative_to(folder).as_posix()
        try:
            left, top, right, bottom = (max(0, min(1000, round(float(value)))) for value in box[:4])
        except (TypeError, ValueError):
            raise ValueError("The box is not four numbers.") from None
        left, right = sorted((left, right))
        top, bottom = sorted((top, bottom))
        if right - left < 10 or bottom - top < 10:
            raise ValueError("Draw a larger box around the object.")
        spec = record.get("spec") or {}
        for key, field in (("items", "spec_item"), ("openings", "spec_opening")):
            index = item.get(field, -1) if not borrowed else -1  # v207: another room's row numbers mean nothing here
            rows = spec.get(key) or []
            if isinstance(index, int) and 0 <= index < len(rows) and isinstance(rows[index], dict):
                rows[index]["look"] = {"picture": picture, "box": [left, top, right, bottom], **({"mask": mask_path} if mask_path else {})}
                self._write_photos_record(path, record)
                # the old picture of it alone came from the old place, which was wrong: forget it, so that nothing is made from it again
                # (v93: the object forgets it; the file stays, in case an undo brings the old name back)
                self.store.patch_objects(scene_id, [{"id": object_id, "image": "", "look_image": ""}], author="review")
                crop = look_crop(folder, rows[index]["look"], folder / "looks" / f"crop_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.jpg")
                return {"object": object_id, "look": crop.relative_to(folder).as_posix() if crop else None, "spot": rows[index]["look"]}
        # v162: a thing that is not in the room's table (a tree, a thing added by hand): its mark is kept by its id
        looks = spec.setdefault("object_looks", {})
        looks[object_id] = {"picture": picture, "box": [left, top, right, bottom], **({"mask": mask_path} if mask_path else {})}
        record["spec"] = spec
        self._write_photos_record(path, record)
        self.store.patch_objects(scene_id, [{"id": object_id, "image": "", "look_image": ""}], author="review")
        crop = look_crop(folder, looks[object_id], folder / "looks" / f"crop_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.jpg")
        return {"object": object_id, "look": crop.relative_to(folder).as_posix() if crop else None, "spot": looks[object_id]}

    PERSON_WORDS = {"person", "man", "woman", "child", "dog", "cat"}

    def place_in_photo(self, scene_id: str, picture: str, text: str) -> dict[str, Any]:
        """v288 (the user: «a woman sitting at the edge of the pool with her feet in it: with one flat picture it asks me to say where or
        click»): the place a sentence names (the pool, the tree, the lawn), found by SAM 3 in a camera's background photo, and the spot the
        sentence means there, as shares of the photo: by its edge nearest the camera, inside it (its middle), on it (its top) or in front
        of it; and its middle, to face it. The set turns those into points on the scan from the photo's own camera."""
        from .samwords import from_dictionary
        folder = self.store.folder(scene_id)
        if ".." in picture or not (folder / picture).is_file():
            raise ValueError("That photo is not in this scene.")
        sentence = str(text or "").strip()[:400]
        plain = re.sub(r"[^\w'·\- ]+", " ", sentence.lower())
        words = plain.replace("'", " ").split()
        place = None
        for size in (3, 2, 1):  # the longest name first: «tauleta de nit» before «tauleta»
            for start in range(len(words) - size + 1):
                english = from_dictionary(" ".join(words[start:start + size]))
                if english and english not in self.PERSON_WORDS:
                    place = english
                    break
            if place:
                break
        how = ("inside" if re.search(r"(?<!\w)(dins|dintre|dentro|inside|in the water|a l aigua|en el agua)(?!\w)", plain) else
               "edge" if re.search(r"(?<!\w)(vora|vorera|voreta|borde|orilla|edge|al costat|junto|next to|beside|by the|banda|lado|side)(?!\w)", plain) else
               "on" if re.search(r"(?<!\w)(sobre|damunt|a sobre|encima|on top|on the)(?!\w)", plain) else "front")
        # v289 (the user: «it puts her where it likes: I should click the spot, or it should understand on which side of the pool»): the side
        side = ("right" if re.search(r"(?<!\w)(dreta|derecha|right)(?!\w)", plain) else
                "left" if re.search(r"(?<!\w)(esquerra|izquierda|left)(?!\w)", plain) else
                "far" if re.search(r"(?<!\w)(fons|del fons|darrere|altra banda|l altra banda|otro lado|al fondo|detras|far|behind|lluny)(?!\w)", plain) else
                "near")
        if place is None:
            raise ValueError("Say where (a pool, a tree, a table, the lawn…), or click where.")

        def work(job: Job) -> dict[str, Any]:
            import numpy as np
            from PIL import Image
            job.update(text=f"Finding “{place}” in the photo with SAM 3", progress=0.1)
            try:
                from shared.magic_mask import generate_image_mask
            except ImportError as error:
                raise RuntimeError("This WanGP has no SAM 3 (Magic Mask): update WanGP.") from error
            with Image.open(folder / picture) as image:
                photo = image.convert("RGB")
            with self._gpu:
                _, finds, _ = generate_image_mask(photo, place, colorize_objects=True, max_colored_objects=12)
            pixels = np.asarray(finds.convert("RGB").resize(photo.size, Image.NEAREST))
            colours, counts = np.unique(pixels.reshape(-1, 3), axis=0, return_counts=True)
            chosen = [(count, colour) for colour, count in zip(colours, counts) if colour.any()]
            if not chosen:
                raise RuntimeError(f"SAM 3 found no “{place}” in this photo: click where.")
            mask = (pixels == max(chosen, key=lambda entry: entry[0])[1]).all(axis=2)
            ys, xs = np.nonzero(mask)
            height, width = mask.shape
            centre = [float(xs.mean() / width), float(ys.mean() / height)]
            column, row = int(round(xs.mean())), int(round(ys.mean()))
            rows = np.nonzero(mask[:, max(0, column - 2): column + 3].any(axis=1))[0]
            cols = np.nonzero(mask[max(0, row - 2): row + 3, :].any(axis=0))[0]
            bottom, top = (int(rows.max()), int(rows.min())) if len(rows) else (int(ys.max()), int(ys.min()))
            right, left = (int(cols.max()), int(cols.min())) if len(cols) else (int(xs.max()), int(xs.min()))
            # its border on the side said (near: the one nearest the camera, the bottom of the photo; far: the top), just outside it
            out = {"near": (column, bottom + 0.012 * height), "far": (column, top - 0.012 * height),
                   "left": (left - 0.012 * width, row), "right": (right + 0.012 * width, row)}[side]
            border = {"near": (column, bottom), "far": (column, top), "left": (left, row), "right": (right, row)}[side]
            if how == "inside":  # in it, towards the side said (its middle when none)
                spot = list(centre) if side == "near" and not re.search(r"(?<!\w)(prop|aprop|near)(?!\w)", plain) else \
                    [float((xs.mean() + (border[0] - xs.mean()) * 0.6) / width), float((ys.mean() + (border[1] - ys.mean()) * 0.6) / height)]
            elif how == "on":
                spot = [centre[0], float((top + (bottom - top) * 0.3) / height)]
            elif how == "edge":  # just out of it, on the side said (the pool's border, not its water)
                spot = [float(out[0] / width), float(out[1] / height)]
            else:  # in front of it, on the side said
                spot = [float((border[0] + (out[0] - border[0]) * 3.3) / width), float((border[1] + (out[1] - border[1]) * 3.3) / height)]
            spot = [min(0.999, max(0.0, spot[0])), min(0.999, max(0.0, spot[1]))]
            print(f"[Previs 3D] A person «{sentence[:60]}»: {place}, {how}, {side} side, at {spot[0]:.3f}, {spot[1]:.3f} of the photo")
            return {"place": place, "how": how, "side": side, "spot": spot, "centre": centre}

        return self._start("look", scene_id, f"Where: {place}", work)

    def find_in_photo(self, scene_id: str, picture: str, text: str) -> dict[str, Any]:
        """SAM 3 (WanGP's Magic Mask) finds things in one of the scene's photos by name ("bed", "lamp"), each one in a colour of its own:
        the review shows them and the user picks one as the thing's outline. SAM 3 understands English names."""
        folder = self.store.folder(scene_id)
        if ".." in picture or not (folder / picture).is_file():
            raise ValueError("That photo is not in this scene.")
        written = str(text or "").strip()[:120]
        if not written:
            raise ValueError("Write the name of the thing to find (for example: bed, or llit).")

        def work(job: Job) -> dict[str, Any]:
            import numpy as np
            from PIL import Image
            words = ", ".join(self._sam_words(job, written)) or written  # v283: in English for SAM 3, whatever language it was written in
            job.update(text=f"Finding “{words}” with SAM 3 (the first time it downloads it)", progress=0.1)
            try:
                from shared.magic_mask import generate_image_mask
            except ImportError as error:
                raise RuntimeError("This WanGP has no SAM 3 (Magic Mask): update WanGP to find things by name.") from error
            with Image.open(folder / picture) as image:
                photo = image.convert("RGB")
            _, finds, _ = generate_image_mask(photo, words, colorize_objects=True, max_colored_objects=12)
            pixels = np.asarray(finds.convert("RGB").resize(photo.size, Image.NEAREST))
            colours, counts = np.unique(pixels.reshape(-1, 3), axis=0, return_counts=True)
            found = []
            for colour, count in zip(colours, counts):
                if not colour.any() or count < pixels.shape[0] * pixels.shape[1] * 0.0005:
                    continue
                ys, xs = np.nonzero((pixels == colour).all(axis=2))
                found.append({"color": [int(value) for value in colour], "share": round(float(count) / (pixels.shape[0] * pixels.shape[1]), 4),
                              "box": [round(xs.min() / photo.width * 1000), round(ys.min() / photo.height * 1000),
                                      round((xs.max() + 1) / photo.width * 1000), round((ys.max() + 1) / photo.height * 1000)]})
            found.sort(key=lambda entry: -entry["share"])
            (folder / "looks").mkdir(parents=True, exist_ok=True)
            for old in sorted((folder / "looks").glob("find_*.png"))[:-6]:  # only the last few finds are kept
                old.unlink(missing_ok=True)
            target = folder / "looks" / f"find_{uuid.uuid4().hex[:8]}.png"
            Image.fromarray(pixels).save(target)
            print(f"[Previs 3D] SAM 3 found {len(found)} × “{words}” in {picture}")
            return {"picture": picture, "text": words, "written": written, "finds": target.relative_to(folder).as_posix(), "found": found}

        return self._start("look", scene_id, f"SAM 3: {written}", work)

    def _read_photos_record(self, path: Path) -> dict[str, Any]:
        """A room's record, or an object's own photos record (v248): empty if there is none yet; a room that cannot be read refuses."""
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            if path.parent.name == "rooms":
                raise ValueError("This object is not part of a room made from photos.") from None
            return {"photos_only": True}
        except (OSError, ValueError):
            raise ValueError("This object's photos could not be read.") from None
        return record if isinstance(record, dict) else {"photos_only": True}

    def _write_photos_record(self, path: Path, record: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    def object_photos(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """The room's photos an object can be marked on (v52), and where it is marked now ({"picture", "box"} in thousandths, or None).
        v248: an object outside the rooms made from photos has its own photos (the ones added for it, and the cameras' plates)."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        try:
            record = self._read_photos_record(self._photos_record(folder, item))
        except ValueError:
            record = {}
        if record.get("photos_only"):
            plates = [camera.get("plate") for camera in self.store.get(scene_id).get("cameras", []) if camera.get("plate")]
            record = {**record, "extra_pictures": [*(record.get("extra_pictures") or []), *[plate for plate in plates if plate not in (record.get("extra_pictures") or [])]]}
        photos = [path for path in room_pictures(record) if (folder / path).is_file()]
        spot = self._look_of(scene_id, item)
        return {"photos": photos, "hidden": [path for path in record.get("hidden_pictures") or [] if (folder / path).is_file()],
                "spot": spot if isinstance(spot, dict) and spot.get("picture") in photos else None,
                "alone": (lambda path: path.relative_to(folder).as_posix() if path else None)(self._alone_of(scene_id, object_id))}

    def hide_room_photo(self, scene_id: str, object_id: str, picture: str, hidden: bool = True) -> dict[str, Any]:
        """Put one of a room's photos aside (v57): it shows things that are not so (the window on the wrong wall of photos made
        with AI), so it is no longer offered to mark things on, nor used for close-ups. Nothing is deleted; it can be brought back."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        path = self._photos_record(folder, item)
        record = self._read_photos_record(path)
        if picture not in room_pictures(record, hidden=True) and not (record.get("photos_only") and (folder / picture).is_file()):
            raise ValueError("That photo is not one of the room's photos.")
        aside = [entry for entry in record.get("hidden_pictures") or [] if entry != picture]
        record["hidden_pictures"] = aside + ([picture] if hidden else [])
        self._write_photos_record(path, record)
        return {"photos": room_pictures(record), "hidden": record["hidden_pictures"]}

    def add_room_photo(self, scene_id: str, object_id: str, picture: Path, filename: str = "") -> dict[str, Any]:
        """A photo of the user's own added to the object's room (v53), to mark the thing on where the room's photos do not show it well.
        Kept apart ("extra_pictures"): the photos the room was made from, and what was read from them, do not change."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        path = self._photos_record(folder, item)
        record = self._read_photos_record(path)  # v248: an object outside the rooms keeps its photos in a record of its own
        kept = self.store.keep_file(scene_id, picture, "plates", filename or picture.name)
        record["extra_pictures"] = [*(record.get("extra_pictures") or []), kept][-24:]
        self._write_photos_record(path, record)
        return {"photo": kept}

    def _scan_world(self, scene_id: str, item: dict[str, Any]) -> Any:
        """v152: a scan's triangles where the set shows them (metres, y up)."""
        from . import scanplan
        from .align import glb_triangles
        path = self.store.folder(scene_id) / str(item.get("src") or "")
        if not path.is_file() or path.suffix.lower() != ".glb":
            raise ValueError(f"{item.get('name') or 'This object'} is not a scanned mesh (a Grog3D scan).")
        return scanplan.stage_transform(glb_triangles(path), item)

    def straighten_scan(self, scene_id: str, object_id: str, ceiling: float = 2.6) -> dict[str, Any]:
        """v152: a Grog3D scan (whose size is only relative) made real: scaled so that its floor-to-ceiling height is ceiling metres,
        turned so that its walls run along the set's axes, and its floor put on its storey's floor. Then the scans of the rooms can be
        moved until they meet, and the plan made from them."""
        from . import scanplan
        scene = self.store.get(scene_id)
        item = next((entry for entry in scene["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        ceiling = max(2.0, min(6.0, float(ceiling or 2.6)))
        centres, normals, areas = scanplan.faces(self._scan_world(scene_id, item))
        heights = scanplan.floor_and_ceiling(centres, normals, areas)
        if heights is None:
            raise ValueError("The floor and the ceiling of this scan cannot be found: is it a room scanned with its ceiling?")
        factor = ceiling / (heights[1] - heights[0])
        size = item.get("size") or {}
        turned = {**item, "size": {key: round(float(size.get(key) or 1) * factor, 4) for key in ("w", "h", "d")},
                  "rotation": [float(item["rotation"][0]), round(float(item["rotation"][1]) + float(scanplan.wall_angle(normals, areas)), 3), float(item["rotation"][2])]}
        # where its floor is now, to stand it on the storey's floor
        centres, normals, areas = scanplan.faces(self._scan_world(scene_id, turned))
        floor = (scanplan.floor_and_ceiling(centres, normals, areas) or (float(item["position"][1]), 0))[0]
        level = int(item.get("level") or 0)
        elevation = next((float(entry.get("elevation") or 0) for entry in scene.get("levels") or [] if int(entry.get("id", 0)) == level), 3.0 * level)
        position = [float(item["position"][0]), round(float(item["position"][1]) + elevation - floor, 4), float(item["position"][2])]
        change = {"id": object_id, "size": turned["size"], "rotation": turned["rotation"], "position": position, "scan_ceiling": round(ceiling, 2)}
        self.store.patch_objects(scene_id, [change], author="review")
        print(f"[Previs 3D] Scan {item.get('name')}: scaled ×{factor:.3f} to a {ceiling:.2f} m ceiling, turned {turned['rotation'][1] - float(item['rotation'][1]):.1f}°")
        return {"object": object_id, "factor": round(float(factor), 4), "turn": round(float(turned["rotation"][1]) - float(item["rotation"][1]), 2)}

    def scans_plan(self, scene_id: str, level: int = 0, ceiling: float = 2.6, language: str = "en") -> dict[str, Any]:
        """v152 (the user's idea): the plan of a storey from the Grog3D scans of its rooms, as they stand in the set (put to scale and
        straightened, and moved until they meet): the spaces, their walls, doors and windows, and the furniture, seen from above;
        then the house review, as for a plan, to name things and put them right before the house is built."""
        from . import scanplan
        scene = self.store.get(scene_id)
        scans = [entry for entry in scene["objects"] if entry.get("type") == "asset" and (entry.get("scan_mesh") or str(entry.get("src") or "").startswith("scans/"))
                 and int(entry.get("level") or 0) == int(level)
                 and str(entry.get("src") or "").lower().endswith(".glb") and not entry.get("hidden")]
        if not scans:
            raise ValueError("There is no Grog3D scan on this storey. Scan each room with Grog3D (Scan a place) first.")
        unscaled = [entry.get("name") or entry["id"] for entry in scans if not entry.get("scan_ceiling")]
        elevation = next((float(entry.get("elevation") or 0) for entry in scene.get("levels") or [] if int(entry.get("id", 0)) == int(level)), 3.0 * int(level))
        folder = self.store.folder(scene_id)

        def work(job: Job):
            import cv2
            import numpy as np
            job.update(text="Reading the scans", progress=0.1)
            parts = [self._scan_world(scene_id, entry) for entry in scans]
            triangles = np.concatenate(parts)
            height = max(2.0, min(6.0, float(ceiling or 2.6)))
            job.update(text="Seeing the scans from above", progress=0.4)
            made = scanplan.plan_from_scans(triangles, elevation, elevation + height, language)
            house = made["house"]
            # each space named after the scan it lies in (the user names the scans: "Kitchen and living room", "Bedroom")
            origin = made["origin"]
            for room in house["rooms"]:
                cx, cz = origin[0] + room["x"] + room["width"] / 2, origin[1] + room["z"] + room["depth"] / 2
                best = None
                for entry, part in zip(scans, parts):
                    flat = part.reshape(-1, 3)
                    low, high = flat.min(axis=0), flat.max(axis=0)
                    if low[0] <= cx <= high[0] and low[2] <= cz <= high[2]:
                        span = (high[0] - low[0]) * (high[2] - low[2])
                        if best is None or span < best[0]:
                            best = (span, entry)
                if best is not None and best[1].get("name"):
                    room["room"] = str(best[1]["name"])[:40]
            seen = {}
            for room in house["rooms"]:  # unique names
                seen[room["room"]] = seen.get(room["room"], 0) + 1
            count = {}
            for room in house["rooms"]:
                if seen[room["room"]] > 1:
                    count[room["room"]] = count.get(room["room"], 0) + 1
                    old = room["room"]
                    room["room"] = f"{old} {count[old]}"
            house = tidy_house(json.loads(json.dumps(house, default=float)))
            house["joins"] = [{"a": a["room"], "b": b["room"], "open": True} for i, a in enumerate(house["rooms"]) for b in house["rooms"][i + 1:]
                              if any(abs(a[k1] + a[k2] - b[k1]) < 0.1 or abs(b[k1] + b[k2] - a[k1]) < 0.1 for k1, k2 in (("x", "width"), ("z", "depth")))
                              and min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]) > -0.05
                              and min(a["z"] + a["depth"], b["z"] + b["depth"]) - max(a["z"], b["z"]) > -0.05]
            house["plan_image"] = made["house"]["plan_image"]
            (folder / "plates").mkdir(exist_ok=True)
            picture = folder / "plates" / f"scan_plan_{int(level)}_{uuid.uuid4().hex[:6]}.png"
            cv2.imwrite(str(picture), made["picture"])
            print(f"[Previs 3D] Plan from {len(scans)} scans: {len(house['rooms'])} spaces, {len(house['openings'])} doors and windows, {len(house['items'])} pieces")
            return {"house_look": True, "phase": "all", "unscaled": unscaled,
                    "floors": [{"level": int(level), "plan": picture.relative_to(folder).as_posix(), "house": house}]}

        return self._start("build", scene_id, "Plan from the scans", work)

    FACADE_PROMPT = (
        "Picture 1 is a photo of a house from outside. Say what its outside walls are made of, storey by storey, as JSON alone:\n"
        '{{"materials": [{{"storey": "ground", "material": "smooth grey render", "colour": "#a9a49b", "box": [80, 610, 300, 700], '
        '"tile": 1.0}}, {{"storey": "upper", "material": "vertical oak slats", "colour": "#a27a52", "box": [445, 200, 530, 370], "tile": 0.8}}]}}\n'
        "\"storey\": ground (the ground floor), upper (the floors above it) or all (one material all over). One entry for the main "
        "material of each storey (the one that covers most of its walls). \"box\": [left, top, right, bottom] in thousandths of the picture's "
        "width and height, round a patch of that material alone, as large as you can, square to the wall: no window, door, frame, plant, "
        "shadow edge, sky or ground in it. \"tile\": how many metres of wall that patch covers across (a door is about 0.9 m wide, a "
        "storey about 3 m high). \"colour\": its average colour. \"material\": in {language}, a few words.{notes} Reply with the JSON alone.")

    def facade_read(self, scene_id: str, picture: str, use_deepy: bool = True, notes: str = "", language: str = "en") -> dict[str, Any]:
        """v164: the materials of a house's outside walls from a photo of it (the user: «then apply the colours and textures to the house
        outside so that it looks real»). Deepy says each storey's main material and marks a patch of it on the photo; the user checks and
        moves the patches in the review, then they go on the façade (facade_apply). Without Deepy, one patch to mark by hand."""
        folder = self.store.folder(scene_id)
        levels = sorted({int(level.get("id") or 0) for level in self.store.get(scene_id).get("levels") or []} or {0})

        def work(job: Job):
            materials = []
            if use_deepy:
                client = self.plugin.deepy
                if client.unavailable_reason:
                    raise RuntimeError(client.unavailable_reason)
                names = {"ca": "Catalan", "es": "Spanish", "en": "English", "fr": "French"}
                prompt = self.FACADE_PROMPT.format(language=names.get(language, "English"),
                                                   notes=f" The user's notes: {notes.strip()}" if notes.strip() else "")
                job.update(text="Deepy is looking at the façade", progress=0.2)
                with deepy_ask(client, prompt, media=[str(folder / picture)], workspace="temporary", title=unique_title("Previs 3D - facade"),
                                instructions=LOOK_ONCE + " Answer with the JSON alone.") as deepy_job:
                    job.handle = deepy_job
                    result = deepy_job.result()
                    job.handle = None
                if result.status == "cancelled":
                    job.cancelled = True
                    return None
                reply = str(result.reply or result.text or "")
                (folder / "deepy").mkdir(exist_ok=True)
                (folder / "deepy" / "facade_reply.txt").write_text(reply, encoding="utf-8")
                text, found = loose_json(reply), None
                decoder, start = json.JSONDecoder(), loose_json(reply).find("{")
                while start != -1 and found is None:
                    try:
                        value, _ = decoder.raw_decode(text[start:])
                        found = value if isinstance(value, dict) and isinstance(value.get("materials"), list) else None
                    except json.JSONDecodeError:
                        pass
                    start = text.find("{", start + 1)
                for raw in (found or {}).get("materials") or []:
                    if not isinstance(raw, dict):
                        continue
                    try:
                        box = [min(1000.0, max(0.0, float(value))) for value in (raw.get("box") or [])[:4]]
                        tile = min(6.0, max(0.1, float(raw.get("tile") or 1.0)))
                    except (TypeError, ValueError):
                        continue
                    if len(box) != 4 or box[2] - box[0] < 5 or box[3] - box[1] < 5:
                        continue
                    storey = str(raw.get("storey") or "all").strip().casefold()
                    colour = str(raw.get("colour") or raw.get("color") or "").strip().casefold()
                    materials.append({"storey": storey if storey in ("ground", "upper", "all") else "all", "material": str(raw.get("material") or "")[:60],
                                      "box": [round(value / 1000, 4) for value in box], "tile": round(tile, 2),
                                      "colour": colour if re.fullmatch(r"#[0-9a-f]{6}", colour) else "", "keep": True})
            if not materials:
                materials = [{"storey": "all", "material": "", "box": [0.4, 0.4, 0.6, 0.6], "tile": 1.0, "colour": "", "keep": True}]
            return {"facade": True, "picture": picture, "materials": materials, "levels": levels}

        return self._start("facade", scene_id, "Façade materials", work)

    def facade_apply(self, scene_id: str, picture: str, materials: list[dict[str, Any]]) -> dict[str, Any]:
        """v164: each material on the outside of its storeys' walls: a thin skin just outside every outside wall of every inside room
        (its texture, repeated, or its colour), so the rooms keep their walls clean inside. The slab between two storeys takes the
        material of the storey below. A façade put on before is replaced."""
        from PIL import Image, ImageOps
        folder = self.store.folder(scene_id)
        scene = self.store.get(scene_id)
        levels = sorted({int(level.get("id") or 0) for level in scene.get("levels") or []} | {int(item.get("level") or 0) for item in scene["objects"]})
        source = folder / str(picture)
        if not source.is_file() or ".." in str(picture):
            raise ValueError("The photo of the façade is not there any more: add it again.")
        with Image.open(source) as image:
            photo = ImageOps.exif_transpose(image).convert("RGB")
        (folder / "looks").mkdir(exist_ok=True)
        for old in (folder / "looks").glob("facade_*.png"):
            old.unlink(missing_ok=True)
        by_level: dict[int, dict[str, Any]] = {}
        for index, raw in enumerate(materials or []):
            if not isinstance(raw, dict) or raw.get("keep") is False:
                continue
            try:
                box = [min(1.0, max(0.0, float(value))) for value in raw["box"][:4]]
                tile = min(6.0, max(0.1, float(raw.get("tile") or 1.0)))
            except (KeyError, TypeError, ValueError):
                continue
            left, top, right, bottom = int(box[0] * photo.width), int(box[1] * photo.height), int(box[2] * photo.width), int(box[3] * photo.height)
            if right - left < 4 or bottom - top < 4:
                continue
            patch = photo.crop((left, top, right, bottom))
            # mirrored four ways into one tile: it repeats with no seam (the patch covers «tile» metres across; the mirrored tile twice that)
            seamless = Image.new("RGB", (patch.width * 2, patch.height * 2))
            seamless.paste(patch, (0, 0))
            seamless.paste(ImageOps.mirror(patch), (patch.width, 0))
            seamless.paste(ImageOps.flip(patch), (0, patch.height))
            seamless.paste(ImageOps.flip(ImageOps.mirror(patch)), (patch.width, patch.height))
            seamless.thumbnail((1024, 1024))
            red, green, blue = patch.resize((1, 1), Image.BOX).getpixel((0, 0))
            colour = str(raw.get("colour") or "") if raw.get("colour_only") and re.fullmatch(r"#[0-9a-f]{6}", str(raw.get("colour") or "")) else f"#{red:02x}{green:02x}{blue:02x}"
            path = ""
            if not raw.get("colour_only"):
                target = folder / "looks" / f"facade_{index}_{uuid.uuid4().hex[:6]}.png"
                seamless.save(target)
                path = target.relative_to(folder).as_posix()
            look = {"surface_texture": path, "surface_tile": round(tile * 2, 3), "color": colour}
            storey = str(raw.get("storey") or "all")
            for level in levels:
                if storey == "all" or (storey == "ground" and level <= 0) or (storey == "upper" and level >= 1) or storey == str(level):
                    by_level[level] = look
        if not by_level:
            raise ValueError("No material to put on: tick one and mark its patch on the photo.")
        remove = [item["id"] for item in scene["objects"] if item.get("facade")]
        added = []
        t = WALL_THICKNESS
        skin = 0.012
        for level, look in by_level.items():
            for room in self._storey_rooms(scene_id, level):
                if room["outdoor"]:
                    continue
                cx, cz, w, d = room["centre"][0], room["centre"][1], room["width"], room["depth"]
                lines = {"back": ("z", cz - d / 2 - t / 2, -1), "front": ("z", cz + d / 2 + t / 2, 1),
                         "left": ("x", cx - w / 2 - t / 2, -1), "right": ("x", cx + w / 2 + t / 2, 1)}
                for wall, (axis, line, outward) in lines.items():
                    # v164: the stretches with an inside room behind them are not façade; the rest of the wall is (a room wider than its
                    # neighbour shows the end of its wall outside)
                    inside = sorted((low, high) for low, high, outdoor in room["covers"].get(wall, []) if not outdoor)
                    for item in scene["objects"]:
                        if item.get("room") != room["room"] or item.get("type") != "wall" or item.get("facade") or not item.get("position"):
                            continue
                        size = item.get("size") or {}
                        x, y, z = (float(value) for value in item["position"][:3])
                        sw, sh, sd = float(size.get("w") or 0), float(size.get("h") or 0), float(size.get("d") or 0)
                        if round(abs(float((item.get("rotation") or [0, 0, 0])[1] or 0))) % 180 == 90:
                            sw, sd = sd, sw
                        if axis == "z" and (abs(z - line) > 0.05 or sw < sd):
                            continue
                        if axis == "x" and (abs(x - line) > 0.05 or sd < sw):
                            continue
                        # the segment's stretch along the wall, a little longer at its ends to go round the corners, less what is inside
                        low, high = ((x - sw / 2 - skin, x + sw / 2 + skin) if axis == "z" else (z - sd / 2 - t - skin, z + sd / 2 + t + skin))
                        pieces = [(low, high)]
                        for cover_low, cover_high in inside:
                            pieces = [part for a, b in pieces for part in ((a, min(b, cover_low)), (max(a, cover_high), b)) if part[1] - part[0] > 0.15]
                        for a, b in pieces:
                            if axis == "z":
                                position, dims = [(a + b) / 2, y, z + outward * (sd / 2 + skin / 2)], {"w": b - a, "h": sh, "d": skin}
                            else:
                                position, dims = [x + outward * (sw / 2 + skin / 2), y, (a + b) / 2], {"w": skin, "h": sh, "d": b - a}
                            added.append({"id": f"facade_{uuid.uuid4().hex[:8]}", "type": "box", "shape": "box", "name": f"Façana ({room['room']})",
                                          "room": room["room"], "level": level, "house_part": True, "facade": True, "locked": True,
                                          "position": [round(value, 4) for value in position], "rotation": [0, 0, 0], "scale": [1, 1, 1],
                                          "size": {key: round(value, 4) for key, value in dims.items()}, **look})
            for item in scene["objects"]:  # v166: the walls that close the strips between rooms, unless they have a material of their own
                if item.get("gap_fill") and (item.get("level") or 0) == level and (not item.get("surface_texture") or str(item["surface_texture"]).startswith("looks/facade_")):
                    added.append({**item, **look})
            below = by_level.get(level - 1)
            if below:  # the slab's edge between this storey and the one below: the material below
                slabs = [{"id": item["id"], **below} for item in scene["objects"] if (item.get("level") or 0) == level
                         and str(item.get("name") or "").startswith("Forjat")]
                for change in slabs:
                    added.append({**next(item for item in scene["objects"] if item["id"] == change["id"]), **change})
        self.store.patch_objects(scene_id, added, remove=remove, author="facade")
        return {"skins": sum(1 for item in added if item.get("facade")), "storeys": sorted(by_level)}

    def set_texture(self, scene_id: str, object_id: str, picture: Path) -> dict[str, Any]:
        """A picture as an object's material texture (v73): repeated all over its clay in the set (all the faces of a pouf, the whole
        wall), so the captures and Texture + realism show the real material; the set's colour becomes its average colour. A wall or the
        floor also keeps it as its picture for the review."""
        from PIL import Image
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        (folder / "looks").mkdir(parents=True, exist_ok=True)
        for old in object_files(folder, "texture", object_id):
            old.unlink(missing_ok=True)
        target = folder / "looks" / f"texture_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
        with Image.open(picture) as image:
            rgb = image.convert("RGB")
        rgb.thumbnail((1024, 1024))
        rgb.save(target)
        red, green, blue = rgb.resize((1, 1), Image.BOX).getpixel((0, 0))
        path = target.relative_to(folder).as_posix()
        # a new texture starts at a size that suits it: a wall's wood or a floor's planks repeat every 1.5 m, a thing's leather every 0.5 m
        tile = 1.5 if object_kind(item) in ("wall", "floor") else 0.5
        self.store.patch_objects(scene_id, [{"id": object_id, "surface_texture": path, "surface_tile": tile, "color": f"#{red:02x}{green:02x}{blue:02x}"}], author="review")
        return {"object": object_id, "texture": path, "color": f"#{red:02x}{green:02x}{blue:02x}"}

    def face_picture(self, scene_id: str, object_id: str, picture: str, box: list[float] | None = None, points: list | None = None,
                     ratio: float = 0.0) -> dict[str, Any]:
        """The picture on a flat thing's face (v90: a painting's canvas, a screen, a door's leaf, a wardrobe's front), from any photo. With
        exactly four corners marked (Lines), the piece is straightened out of its perspective into a rectangle of the face's proportions
        (ratio = width / height), so the drawing fits the shape; else the box (or the outline's box) as it is. Kept under textures/; the
        set's object takes it as its "texture" (the client sets it, so nothing of the user's pending is lost)."""
        import cv2
        import numpy as np
        folder = self.store.folder(scene_id)
        source = (folder / str(picture)).resolve()
        if ".." in str(picture) or not source.is_file() or folder.resolve() not in source.parents:
            raise ValueError("That photo is not in this scene.")
        image = read_picture(source, colour=True)
        if image is None:
            raise ValueError("That photo cannot be read.")
        height, width = image.shape[:2]
        if points and len(points) == 4:
            made = straighten_quad(image, points, ratio)
        else:
            if points and len(points) >= 3:
                xs, ys = [float(x) for x, _ in points], [float(y) for _, y in points]
                box = [min(xs) * 1000, min(ys) * 1000, max(xs) * 1000, max(ys) * 1000]
            if not box or len(box) < 4:
                raise ValueError("Mark the picture in the photo: its four corners with Lines, or a box.")
            x0, y0, x1, y1 = (max(0.0, min(1.0, float(value) / 1000)) for value in box[:4])
            made = image[int(min(y0, y1) * height):int(max(y0, y1) * height), int(min(x0, x1) * width):int(max(x0, x1) * width)]
            if made.size == 0:
                raise ValueError("Mark a larger piece of the photo.")
        (folder / "textures").mkdir(parents=True, exist_ok=True)
        target = folder / "textures" / f"face_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
        cv2.imwrite(str(target), made)
        return {"object": object_id, "texture": target.relative_to(folder).as_posix(), "straightened": bool(points and len(points) == 4)}

    def alone_pictures(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """v104: the object's pictures alone kept (the last four, newest first) and the one in use, to go back to an earlier one (the
        user: the straightened wardrobe fitted its area worse with the Qwen than the one drawn from the side)."""
        folder = self.store.folder(scene_id)
        current = self._alone_of(scene_id, object_id)
        kept = sorted(object_files(folder, "alone", object_id), key=lambda path: path.stat().st_mtime, reverse=True)
        return {"pictures": [path.relative_to(folder).as_posix() for path in kept],
                "current": current.relative_to(folder).as_posix() if current else None}

    def choose_alone(self, scene_id: str, object_id: str, picture: str) -> dict[str, Any]:
        """v104: one of its kept pictures alone made the one in use again."""
        folder = self.store.folder(scene_id)
        chosen = next((path for path in object_files(folder, "alone", object_id) if path.relative_to(folder).as_posix() == picture), None)
        if chosen is None:
            raise ValueError("That picture is not one of this object's pictures alone.")
        os.utime(chosen)  # the newest, so that it is the one found from now on
        self.store.patch_objects(scene_id, [{"id": object_id, "look_image": picture}], author="review")
        return {"object": object_id, "alone": picture}

    def straighten_alone(self, scene_id: str, object_id: str, points: list | None, ratio: float = 0.0) -> dict[str, Any]:
        """v99: the object's picture alone, drawn from its side, made a straight front: its front's four corners marked with Lines are
        straightened into a rectangle of the front's proportions (ratio = width / height, from its size in the set), with a light grey
        margin around, and kept as its new picture alone (the old one stays among the last four)."""
        import cv2
        if not points or len(points) != 4:
            raise ValueError("Mark the four corners of its front with Lines.")
        source = self._alone_of(scene_id, object_id)
        if source is None:
            raise ValueError("This object has no picture alone yet: draw it alone or upload one first.")
        image = read_picture(source, colour=True)
        if image is None:
            raise ValueError("Its picture alone cannot be read.")
        front = straighten_quad(image, points, ratio, 1200)
        margin = max(24, int(max(front.shape[:2]) * 0.06))
        framed = cv2.copyMakeBorder(front, margin, margin, margin, margin, cv2.BORDER_CONSTANT, value=(200, 200, 200))
        target = self.store.folder(scene_id) / "looks" / f"straight_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(target), framed)
        try:
            return {"object": object_id, "alone": self._set_alone(scene_id, object_id, target)}
        finally:
            target.unlink(missing_ok=True)

    def face_upload(self, scene_id: str, object_id: str, picture: Path) -> dict[str, Any]:
        """A picture of the user's own for a flat thing's face (v90), as it is."""
        from PIL import Image
        folder = self.store.folder(scene_id)
        (folder / "textures").mkdir(parents=True, exist_ok=True)
        target = folder / "textures" / f"face_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
        with Image.open(picture) as image:
            rgb = image.convert("RGB")
        rgb.thumbnail((2048, 2048))
        rgb.save(target)
        return {"object": object_id, "texture": target.relative_to(folder).as_posix()}

    def crop_picture(self, scene_id: str, object_id: str, picture: str, box: list[float] | None = None, points: list | None = None,
                     found: str | None = None, color: list | None = None, as_texture: bool = False) -> dict[str, Any]:
        """A piece of any photo as an object's picture (v69, the user's idea: "take a texture from a photo"): a box, an outline (lines or
        freehand) or a SAM 3 find, on any of the scene's photos or one of the user's own. A thing keeps only what is inside the outline,
        on light grey; a wall or the floor keeps the piece as it is (its wood, its tiles), and the set takes its average colour."""
        import numpy as np
        from PIL import Image
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        source = (folder / str(picture)).resolve()
        if ".." in str(picture) or not source.is_file() or folder.resolve() not in source.parents:
            raise ValueError("That photo is not in this scene.")
        with Image.open(source) as image:
            photo = image.convert("RGB")
        size = photo.size
        outline = None
        if found:
            if not str(found).startswith("looks/find_") or ".." in str(found):
                raise ValueError("That is not one of SAM 3's finds.")
            with Image.open(folder / found) as image:
                finds = np.asarray(image.convert("RGB").resize(size, Image.NEAREST), np.int16)
            outline = (np.abs(finds - np.array([int(value) for value in color[:3]], np.int16)).max(axis=2) <= 8) if color and len(color) >= 3 else finds.max(axis=2) > 0
        elif points:
            outline = zone_mask({"points": points}, size)
        elif box and len(box) >= 4:
            left, top, right, bottom = (max(0.0, min(1.0, float(value) / 1000)) for value in box[:4])
            outline = np.zeros((size[1], size[0]), bool)
            outline[int(min(top, bottom) * size[1]):int(max(top, bottom) * size[1]), int(min(left, right) * size[0]):int(max(left, right) * size[0])] = True
        if outline is None or outline.sum() < 50:
            raise ValueError("Mark a larger piece of the photo.")
        ys, xs = np.nonzero(outline)
        area = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
        pixels = np.asarray(photo).copy()
        if as_texture or object_kind(item) in ("wall", "floor"):
            pixels[~outline] = pixels[outline].mean(axis=0).astype(np.uint8)  # a texture: no grey around it
        else:
            pixels[~outline] = 200
        crop = Image.fromarray(pixels).crop(area)
        crop.thumbnail((1024, 1024))
        temporary = folder / "looks" / f"cut_{object_key(object_id)}_{uuid.uuid4().hex[:6]}.png"
        temporary.parent.mkdir(parents=True, exist_ok=True)
        crop.save(temporary)
        try:
            if as_texture:
                return self.set_texture(scene_id, object_id, temporary)
            path = self._set_alone(scene_id, object_id, temporary)
            if object_kind(item) in ("wall", "floor"):
                self.set_texture(scene_id, object_id, temporary)  # v73: the wall in the set wears it too
        finally:
            temporary.unlink(missing_ok=True)
        return {"object": object_id, "alone": path}

    def object_meshes(self, scene_id: str, object_id: str) -> dict[str, Any]:
        """Every mesh made for an object (v76), newest first, and whether each one has a texture of its own: a mesh made again can come
        out without one (the user's bed lost its SUPRA-Tex texture when it was marked again), and the one before is still in the set."""
        item = next((entry for entry in self.store.get(scene_id)["objects"] if entry["id"] == object_id), None)
        if item is None:
            raise KeyError(f"No object {object_id!r}.")
        folder = self.store.folder(scene_id)
        slug = lambda text: re.sub(r"[^a-z0-9]+", "_", str(text or "").casefold()).strip("_")[:40]
        prefixes = {slug(item.get("name")), slug(item.get("prompt"))}
        src = str(item.get("src") or "")
        if src.startswith("assets/"):
            prefixes.add(re.sub(r"_[0-9a-f]{6}$", "", Path(src).stem))
        prefixes.discard("")
        meshes = []
        for path in (folder / "assets").glob("*.glb") if (folder / "assets").is_dir() else []:
            stem = re.sub(r"_[0-9a-f]{6}$", "", path.stem)
            relative = path.relative_to(folder).as_posix()
            if stem in prefixes or relative == src:
                meshes.append({"path": relative, "time": path.stat().st_mtime, "textured": glb_textured(path), "current": relative == src})
        meshes.sort(key=lambda entry: -entry["time"])
        return {"meshes": meshes[:20]}

    def upload_alone(self, scene_id: str, object_id: str, picture: Path) -> dict[str, Any]:
        """A picture of the user's own of how an object should look."""
        if not any(entry["id"] == object_id for entry in self.store.get(scene_id)["objects"]):
            raise KeyError(f"No object {object_id!r}.")
        return {"object": object_id, "alone": self._set_alone(scene_id, object_id, picture)}

    def frame_review(self, scene_id: str, frame_id: str, version: int = -1) -> dict[str, Any]:
        """What the review needs to go through a realistic picture object by object: every object in view (things first, then walls and
        floor), where it is, its close-up from the room's photos, and whether the automatic check finds it off."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        realistic = frame.get("realistic") or []
        if not realistic:
            raise ValueError("This frame has no realistic picture yet.")
        if not frame.get("ids") or not frame.get("ids_legend"):
            raise ValueError("This frame was captured before v44: capture it again to review it object by object.")
        version = version if 0 <= version < len(realistic) else len(realistic) - 1
        picture = self.store.resolve(scene_id, realistic[version])
        clay = self.store.resolve(scene_id, frame["clay"])
        objects = (frame.get("snapshot") or {}).get("objects") or []
        ids = self.store.resolve(scene_id, frame["ids"])
        from PIL import Image
        with Image.open(picture) as image:
            size = (480, max(8, round(480 * image.height / image.width)))
        seen = frame_objects(ids, frame["ids_legend"], objects, size)
        try:
            found = check_by_object(picture, rgb_copy(clay), ids, frame["ids_legend"], objects)
            off = {item["id"]: value for item, value in found["things"]}
        except Exception as error:  # the review works without the check
            print(f"[Previs 3D] Object-by-object check failed: {error}")
            off = {}
        folder = self.store.folder(scene_id)
        records: dict[str, Any] = {}
        listed = []
        now = {thing["id"]: thing for thing in self.store.get(scene_id)["objects"]}  # v72: the description as it is now, not at capture
        for entry in seen:
            item = {**entry["item"], "description": (now.get(entry["item"]["id"]) or entry["item"]).get("description") or ""}
            kind = object_kind(item)
            crop = None
            if kind == "thing":
                made = look_crop(folder, self._look_of(scene_id, item, records), folder / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
                crop = made.relative_to(folder).as_posix() if made else None
            alone = self._alone_of(scene_id, item["id"])  # v65: walls and the floor too (a picture of their finish)
            spot = self._look_of(scene_id, item, records) if kind == "thing" else None
            listed.append({"id": item["id"], "name": item.get("name") or item["id"], "kind": kind, "shape": item.get("shape") or "",
                           "alone": alone.relative_to(folder).as_posix() if alone else None,
                           "spot": spot if isinstance(spot, dict) and spot.get("picture") else None,
                           "words": object_words(item), "description": str(item.get("description") or ""), "share": round(entry["share"], 4),
                           "box": [round(float(value), 4) for value in entry["box"]], "color": next(e["color"] for e in frame["ids_legend"] if e["id"] == item["id"]),
                           "look": crop, "off": off.get(item["id"])})
        photos: list[str] = []
        for entry in seen:
            try:
                record = json.loads((folder / "rooms" / f"{room_prefix(entry['item'].get('room') or '')}.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            photos += [path for path in room_pictures(record) if path not in photos and (folder / path).is_file()]
        order = {"thing": 0, "wall": 1, "floor": 2}
        listed.sort(key=lambda entry: (entry["off"] is None, order[entry["kind"]], -entry["share"]))
        return {"version": version, "picture": realistic[version], "ids": frame["ids"], "objects": listed, "photos": photos}

    def repaint_objects(self, scene_id: str, frame_id: str, version: int, items: list[dict[str, Any]], model: str = "",
                        as_map: bool = False) -> dict[str, Any]:
        """The review's repaint: each chosen object (or drawn area) repainted alone, in turn, inside its mask, from what the user wrote and,
        if asked, its close-up. The result is a new version of the frame, with the pictures in between as its steps.
        items: [{"object": id} or {"box": [x0, y0, x1, y1] as shares of the frame}, "text", "crop": bool}]
        as_map (v64): "each picture in its region", all the things at once, with the reference map kept as the first step."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        realistic = frame.get("realistic") or []
        if not realistic or not frame.get("ids"):
            raise ValueError("Nothing to repaint: this frame has no realistic picture or was captured before v44.")
        chosen = model or str(self.config().get("repaint_model") or "")
        # v89: MiniMax H3 too (H3-Image or P-H3-Image), cutting the piece out and pasting it back inside the outline
        model = chosen if chosen in ("h3", P_H3_MODEL) or (chosen in EDIT_MODELS and chosen.startswith("qwen")) else "qwen_image_21_turbo_7B"
        if not model:
            raise ValueError("Repainting one object needs Qwen Image 2.1.")
        version = version if 0 <= version < len(realistic) else len(realistic) - 1
        work_items = [item for item in items if isinstance(item, dict) and (item.get("object") or isinstance(item.get("box"), list) or isinstance(item.get("points"), list))][:MAP_MAX_ITEMS if as_map else 12]
        if not work_items:
            raise ValueError("Choose at least one object or draw an area to repaint.")
        objects = {item.get("id"): item for item in (frame.get("snapshot") or {}).get("objects") or []}
        index_of = {entry["id"]: index for index, entry in enumerate(frame["ids_legend"])}

        def work(job: Job) -> dict[str, Any]:
            import numpy as np
            from PIL import Image
            picture = self.store.resolve(scene_id, realistic[version])
            guide = rgb_copy(self.store.resolve(scene_id, frame["clay"]))
            folder = self.store.folder(scene_id)
            with Image.open(picture) as image:
                width, height = 960, max(8, round(960 * image.height / image.width))
            labels = object_labels(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], (width, height))
            people = None
            if frame.get("mask"):
                with Image.open(self.store.resolve(scene_id, frame["mask"])) as image:
                    people = np.asarray(image.convert("L").resize((width, height), Image.BILINEAR)) > 60
            mark = len(frame.get("structures", []))
            aspect = frame.get("aspect") or "16:9"
            texts = []

            def likeness(item: dict[str, Any], reference: Any, crop_flag: Any) -> list[str]:
                """What the thing should look like, added to refs as <image3>: "alone" (the object drawn alone, or the user's own
                picture), "crop" (the close-up from the room's photos) or "none"; before v46 a "crop" true/false."""
                reference = str(reference or ("crop" if crop_flag else "none"))
                alone = self._alone_of(scene_id, item["id"]) if reference == "alone" else None
                if alone is not None and object_kind(item) in ("wall", "floor"):
                    refs.append(str(alone))  # v69: a piece of a photo as its texture
                    return ["Its surface is the material shown in <image3> (its colour, pattern and texture), laid over the whole masked area "
                            "in the perspective of the room, at a real scale, bare."]
                if alone is not None:
                    refs.append(str(alone))
                    return ["It is exactly the one shown alone in <image3>: the same shape, proportions, material, colour and details, seen "
                            "from this camera (only how it looks: where it goes and its size come from the mask)."]
                crop = look_crop(folder, self._look_of(scene_id, item), folder / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg") if reference == "crop" else None
                if crop is not None:
                    refs.append(str(crop))
                    return ["It looks like the one in <image3>, a close-up from a photo of this room (only how it looks: where it goes and its size come from the mask)."]
                return []

            if as_map:
                # v64: the reference map, number by number, kept for Compare before anything is painted
                job.update(text="Drawing the reference map")
                entries = []
                for entry in work_items:
                    item = objects.get(entry.get("object")) if entry.get("object") else None
                    if item is None or entry["object"] not in index_of:
                        continue
                    reference = str(entry.get("ref") or "none")
                    shown = self._alone_of(scene_id, item["id"]) if reference == "alone" else None
                    if reference == "crop":
                        shown = look_crop(folder, self._look_of(scene_id, item), folder / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
                    entries.append((int(entry.get("number") or len(entries) + 1), labels == index_of[item["id"]], item.get("name") or item["id"], shown))
                if entries:
                    try:
                        sketch = sketch_guide(rgb_copy(self.store.resolve(scene_id, frame["clay"])), self.store.resolve(scene_id, frame["ids"]),
                                              frame["ids_legend"], folder / "frames" / f"{frame_id}_mapsketch.png")
                        made = reference_map(sketch, labels, entries, folder / "frames" / f"{frame_id}_refmap_work.png")
                        kept = self.store.keep_file(scene_id, made, "frames", f"{frame_id}_refmap.png")
                        current = next(entry for entry in self.store.frames(scene_id) if entry["id"] == frame_id)
                        self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                    except Exception as error:  # the map is only to look at: the painting goes on without it
                        print(f"[Previs 3D] Reference map failed: {error}")
            share = 1.0 / len(work_items)
            for number, entry in enumerate(work_items):
                said = str(entry.get("text") or "").strip()[:600]
                refs = [str(picture), str(guide)]
                if entry.get("object"):
                    item = objects.get(entry["object"])
                    if item is None or entry["object"] not in index_of:
                        continue
                    mask = labels == index_of[entry["object"]]
                    words = object_words(item)
                    what = said or words
                    job.update(text=f"Repainting {words} alone")
                    text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                            f"Inside the mask: {what.rstrip('.')}. It fills the masked area exactly, in the perspective of the room, with real materials and the light of the rest of the photo.",
                            "<image2> is a colour guide of the room from the same camera: the masked area is where it shows that thing. Where these words and the guide's colours disagree, the words win."]
                    text += likeness(item, entry.get("ref"), entry.get("crop"))
                    text.append("Nothing else inside the mask. Photorealistic, no text, no watermark.")
                    grow = 0.012
                else:
                    # A drawn area (a box, lines or a freehand outline): something to take away, or the place an object fills
                    mask = zone_mask(entry, (width, height))
                    item = objects.get(entry.get("fill")) if entry.get("fill") else None
                    job.update(text="Repainting a drawn area")
                    if item is not None:
                        words = object_words(item)
                        what = said or f"{words}, filling the whole masked area"
                        text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                                f"Inside the mask: {what.rstrip('.')}. It fills the masked area exactly, edge to edge, in the perspective of the room, with real materials and the light of the rest of the photo.",
                                "<image2> is a colour guide of the room from the same camera.", *likeness(item, entry.get("ref"), False),
                                "Nothing else inside the mask. Photorealistic, no text, no watermark."]
                    else:
                        what = said or "nothing but the bare wall and, at its foot, the floor, continuing the wall and the floor around the area with the same colour, material and light: no painting, photo, screen, shelf or furniture"
                        text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                                f"Inside the mask: {what.rstrip('.')}.",
                                "<image2> is a colour guide of the room from the same camera. Photorealistic, no text, no watermark."]
                    grow = 0.004
                if people is not None:
                    mask = mask & ~people
                if mask.sum() < 30:
                    continue
                # v65: the area cleared before the repaint, so that the model does not copy back what is there now
                source, denoise, keep = None, 1.0, f"before_edit{number + 1}"
                colour = str(entry.get("color") or "")
                kind = object_kind(item) if item is not None else ""
                if not colour and kind in ("wall", "floor") and str(entry.get("ref") or "") == "alone":
                    # v69: its texture's average colour, kept in the set when the piece was cut
                    current = next((thing for thing in self.store.get(scene_id)["objects"] if thing["id"] == item["id"]), {})
                    colour = str(current.get("color") or "")
                try:
                    h3 = model in ("h3", P_H3_MODEL)
                    if item is not None and kind == "thing" and (is_flat(item) or (h3 and is_built_in(item))) and len(refs) > 2:
                        # v100: for H3 (no mask: it keeps what it is shown) a built-in wardrobe's straight picture goes on its front first, at
                        # the corners the set gives. v103: only for H3: the Qwen fits the wardrobe to its area better by itself (the user)
                        source = prefill(picture, mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep}_prefill.png"), paste=Path(refs[2]),
                                         corners_from=self._front_corners(frame, item) if h3 else None)
                        text.insert(-1, "Inside the mask <image1> already shows it in place, flat on its surface like a print, from <image3>: keep that "
                                        "picture exactly (what it shows, its composition and colours) and only make it real: the light of the room, "
                                        "its frame or edges, glass where it has some. Nothing that was there before stays.")
                        denoise = 0.6
                    elif item is not None and kind in ("wall", "floor") and re.fullmatch(r"#?[0-9a-fA-F]{6}", colour):
                        source = prefill(picture, mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep}_prefill.png"), colour=colour)
                        refs[1] = str(prefill(Path(refs[1]), mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep}_guide.png"), colour=colour))
                        text.insert(-1, f"Inside the mask <image1> already shows the colour it has ({colour_words(colour)}): keep that colour, bare, "
                                        "with only the real texture and the light of the room; nothing on it, none of what was there before.")
                        denoise = 0.7
                    elif item is None:
                        source = prefill(picture, mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep}_prefill.png"))
                        denoise = 0.85
                except Exception as error:  # the repaint works without it, as before
                    print(f"[Previs 3D] Prefill failed: {error}")
                    source = None
                if source is not None:
                    refs[0] = str(source)
                texts.append(text[1])
                picture = self._repaint(job, scene_id, frame_id, picture, mask, text, refs, model, aspect, number * share, (number + 1) * share,
                                        keep, grow, denoise, source)
            if not texts:
                raise ValueError("None of the chosen objects is in view.")
            updated = self.store.add_realistic(scene_id, frame_id, picture, "Review:\n" + "\n".join(texts), steps_from=mark)
            return {"frame": frame_id, "picture": updated["realistic"][-1]}

        return self._start("realistic", scene_id, f"Review: {frame.get('label') or frame.get('camera_name') or 'frame'}", work)

    def _repair_by_object(self, job: Job, scene_id: str, frame_id: str, frame: dict[str, Any], picture: Path, guide: Path,
                          crops: dict[str, Path], model: str, aspect: str, start: float, end: float) -> Path:
        """The realistic picture checked against the colour guide, thing by thing (check_by_object), and each thing found wrong repainted
        alone with Qwen Image 2.1 inside its own mask, from its close-up: at most three things, then the walls that grew something."""
        import numpy as np
        from PIL import Image
        objects = (frame.get("snapshot") or {}).get("objects") or []
        ids = self.store.resolve(scene_id, frame["ids"])
        found = check_by_object(picture, guide, ids, frame["ids_legend"], objects)
        labels, (width, height) = found["labels"], found["size"]
        index_of = {entry["id"]: index for index, entry in enumerate(frame["ids_legend"])}
        people = None
        if frame.get("mask"):
            with Image.open(self.store.resolve(scene_id, frame["mask"])) as image:
                people = np.asarray(image.convert("L").resize((width, height), Image.BILINEAR)) > 60
        work = [("thing", item, off) for item, off in found["things"][:3]]
        if found["walls"] is not None:
            work.append(("walls", None, 0.0))
        print(f"[Previs 3D] Object-by-object check: {[(item.get('name'), off) for item, off in found['things']] or 'every thing in place'}; "
              f"walls {'with something on them' if found['walls'] is not None else 'as in the guide'}")
        if not work:
            job.update(text="Object-by-object check: everything is in place")
            return picture
        share = (end - start) / len(work)
        for number, (kind, item, off) in enumerate(work):
            if kind == "thing":
                mask = labels == index_of.get(item["id"], -1)
                words = object_words(item)
                crop = crops.get(item["id"])
                job.update(text=f"Repainting {words} alone (it was off by {off:g})")
                text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                        f"Inside the mask there is {words}, filling the masked area exactly, in the perspective of the room, with real materials and the light of the rest of the photo.",
                        "<image2> is a colour guide of the room from the same camera: the masked area is where it shows that thing, in that colour."]
                description = str(item.get("description") or "").strip()
                if description:
                    text.insert(2, f"It is {description.rstrip('.')}.")
                refs = [str(picture), str(guide)]
                if crop is not None:
                    refs.append(str(crop))
                    text.append("It looks exactly like the one in <image3>, a close-up from a photo of this room.")
                text.append("Nothing else inside the mask: no painting, photo, screen or other furniture. Photorealistic, no text, no watermark.")
                grow = 0.012
            else:
                mask = found["walls"]
                job.update(text="Clearing the walls of what the photos put there")
                text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                        "Inside the mask there is only the bare wall and, at its foot, the floor, continuing the wall and the floor around the mask with the same colour, material and light: no painting, photo, screen, shelf or furniture.",
                        "<image2> is a colour guide of the room from the same camera: it shows the bare wall there. Photorealistic, no text, no watermark."]
                refs = [str(picture), str(guide)]
                grow = 0.008
            if people is not None:
                mask = mask & ~people
            if mask.sum() < 30:
                continue
            low = start + number * share
            picture = self._repaint(job, scene_id, frame_id, picture, mask, text, refs, model, aspect, low, low + share, f"before_fix{number + 1}", grow)
        return picture

    def _ideogram_edit(self, job: Job, scene_id: str, frame_id: str, frame: dict[str, Any], source: Path, aspect: str, snapback: bool,
                       start: float, end: float) -> Path:
        """Ideogram 4.6 (v59, the user's idea): one edit of the structure photo (image 1, every thing already in place) with each
        thing's picture alone (or its close-up) as image 2, 3... The instruction is Ideogram's own edit caption, written by the plugin
        from what the set knows: one "object_reference:object_modify" per thing, naming its image and where it is; the walls and floor
        in the colours of the room's photos; the layout, camera and every position kept from image 1. Snapback copies back the
        pixels the edit left alone. Ideogram's edit captions take positions in words, not boxes."""
        from PIL import Image
        objects = (frame.get("snapshot") or {}).get("objects") or []
        folder = self.store.folder(scene_id)
        with Image.open(source) as image:
            size = (480, max(8, round(480 * image.height / image.width)))
        seen = frame_objects(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], objects, size)
        records: dict[str, Any] = {}
        refs = [str(source)]
        changes, walls = [], []
        for entry in seen:
            item = entry["item"]
            kind = object_kind(item)
            if kind in ("wall", "floor"):
                if item.get("color"):
                    walls.append((item.get("name") or kind, colour_words(item["color"])))
                continue
            if entry["share"] < OBJECT_MIN_SHARE or len(refs) >= IDEOGRAM_MAX_REFS + 1:
                continue
            alone = self._alone_of(scene_id, item["id"])
            picture = alone or look_crop(folder, self._look_of(scene_id, item, records), folder / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
            words = object_words(item)
            where = cardinal(entry["box"])
            description = str(item.get("description") or "").strip().rstrip(".")
            if picture is None:
                if item.get("color"):
                    changes.append({"type": "object_reference:object_modify",
                                    "desc": f"Make {words} in the {where} of image 1 a real {words.removeprefix('the ')}{f', {description}' if description else ''}, "
                                            f"{colour_words(item['color'])}, in exactly the same place, size and perspective as in image 1."})
                continue
            small = folder / "frames" / f"{frame_id}_ideo_{len(refs)}.jpg"
            with Image.open(picture) as image:
                fitted = image.convert("RGB")
            fitted.thumbnail((IDEOGRAM_REF_SIDE, IDEOGRAM_REF_SIDE))
            fitted.save(small, quality=92)
            refs.append(str(small))
            changes.append({"type": "object_reference:object_modify",
                            "desc": f"Replace {words} in the {where} of image 1 with the one from image {len(refs)}: its exact shape, material, colour and "
                                    f"details{f' ({description})' if description else ''}, in exactly the same place, size and perspective as {words} in image 1."})
        if walls:
            changes.append({"type": "spot_change", "desc": "Give the room's surfaces their real finish, as plain bare surfaces with nothing added on them: "
                            + "; ".join(f"the {name} {colour}" for name, colour in walls) + "."})
        caption = {"instruction_caption": {
            "high_level_instruction": "Image 1 turned into a real photograph of the same room, from exactly the same camera, with every piece of furniture and "
                                      "every picture made exactly like its reference image.",
            "content_change_instructions": changes,
            "content_that_stay_the_same": [
                {"type": "layout_reference", "desc": "The layout, camera position, lens, perspective and framing of image 1, and the place, size and outline "
                                                     "of every wall, window, door and piece of furniture in image 1."},
                {"type": "background_reference", "desc": "The room's architecture from image 1: its walls, corners, ceiling, floor and window openings."}],
            "style_change_instructions": [
                {"type": "style_transfer", "desc": "From a flat rendered look with even grey light to a natural interior photograph with soft daylight from the "
                                                   "window, real textures and gentle contact shadows."}],
            "style_that_stay_the_same": []}}
        text = json.dumps(caption, ensure_ascii=False)
        print(f"[Previs 3D] Ideogram 4.6: {len(refs) - 1} references, {len(changes)} changes")
        job.update(text="Ideogram 4.6: painting every thing from its picture")
        settings = {"model_type": "ideogram4_6", "prompt": text, "image_mode": 1, "video_prompt_type": "KI", "image_refs": refs,
                    "resolution": QWEN_SIZES.get(aspect, "1920x1088"), "num_inference_steps": 12, "guidance_scale": 1.0, "prompt_enhancer": "",
                    "custom_settings": {"ideogram_mu": 1.25, "ideogram_std": 2.25, "ideogram_alpha": 0.25, "ideogram_snapback": "1" if snapback else "0"}}
        try:
            made = next((path for path in self._generate(job, settings, start, end) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        except RuntimeError as error:
            if "Unknown model type" in str(error):
                raise RuntimeError("This WanGP has no Ideogram 4.6 yet (it came in December 2026): update WanGP from Pinokio, then restart it.") from None
            raise
        if made is None:
            raise RuntimeError("Ideogram 4.6 made no picture: is it installed in WanGP?")
        return made

    def _inpaint_objects(self, job: Job, scene_id: str, frame_id: str, frame: dict[str, Any], picture: Path, guide: Path, model: str,
                         aspect: str, prompt: str, start: float, end: float, zones: list[dict[str, Any]] | None = None,
                         absent: list[str] | None = None) -> Path:
        """Object by object (v55): the structure photo (every thing already in place) repainted one region at a time, inside the masks the
        set gives (the capture's object-id map), so nothing outside a mask can change: first the bare walls and floor in the guide's
        colours, then each thing in view, the largest first, from its picture alone or its close-up in the room's photos. Things without
        either, and small ones, keep what the structure photo drew. Each step is kept for Compare."""
        import numpy as np
        from PIL import Image
        objects = (frame.get("snapshot") or {}).get("objects") or []
        by_id = {item.get("id"): item for item in objects}
        folder = self.store.folder(scene_id)
        with Image.open(picture) as image:
            width, height = 960, max(8, round(960 * image.height / image.width))
        labels = object_labels(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], (width, height))
        people = None
        if frame.get("mask"):
            with Image.open(self.store.resolve(scene_id, frame["mask"])) as image:
                people = np.asarray(image.convert("L").resize((width, height), Image.BILINEAR)) > 60
        records: dict[str, Any] = {}
        room_mask = np.zeros((height, width), bool)
        things = []
        for index, entry in enumerate(frame["ids_legend"]):
            item = by_id.get(entry["id"])
            if item is None:
                continue
            mask = labels == index
            share = float(mask.mean())
            if not share:
                continue
            kind = object_kind(item)
            if kind in ("wall", "floor"):
                room_mask |= mask
                continue
            if share < OBJECT_MIN_SHARE:
                continue
            alone = self._alone_of(scene_id, item["id"])
            crop = None if alone else look_crop(folder, self._look_of(scene_id, item, records), folder / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
            things.append((share, item, mask, alone, crop))
        # v57: whatever is no thing of the set (beyond the room's walls, a gap the set leaves) is painted with the walls and floor, so
        # nothing the structure photo made up there survives (a window beside the wardrobe, a screen outside the room). Thin edges
        # between two things are left out: the things are painted over them anyway.
        covered = labels >= 0
        loose = ~covered
        loose = ~erode(~erode(loose, 3), 3)  # opened: only areas, not hairlines
        room_mask |= loose
        # The user's areas, drawn on the capture before painting: "nothing here" takes the area from every thing and gives it to the
        # walls; "the wardrobe fills it" gives it to that thing (made it if it was too small to paint)
        for zone in zones or []:
            area = zone_mask(zone, (width, height))
            if not area.any():
                continue
            filled = by_id.get(zone.get("fill")) if zone.get("fill") else None
            if filled is None:
                room_mask |= area
                things = [(share, item, mask & ~area, alone, crop) for share, item, mask, alone, crop in things]
                continue
            room_mask &= ~area
            for position, (share, item, mask, alone, crop) in enumerate(things):
                if item["id"] == filled["id"]:
                    things[position] = (share, item, mask | area, alone, crop)
                    break
            else:
                alone = self._alone_of(scene_id, filled["id"])
                crop = None if alone else look_crop(folder, self._look_of(scene_id, filled, records), folder / "frames" / f"{frame_id}_look_{room_prefix(filled['id'])}.jpg")
                things.append((float(area.mean()), filled, area, alone, crop))
            things = [(share, item, mask & ~area if item["id"] != filled["id"] else mask, alone, crop) for share, item, mask, alone, crop in things]
        things.sort(key=lambda entry: -entry[0])
        things = things[:OBJECT_MAX_PASSES]
        work = ([("room", None, room_mask, None, None)] if room_mask.mean() > 0.02 else []) + [("thing", item, mask, alone, crop) for _, item, mask, alone, crop in things]
        print(f"[Previs 3D] Object by object: {'walls and floor, then ' if work and work[0][0] == 'room' else ''}"
              f"{[(item.get('name'), 'alone' if alone else 'close-up' if crop else 'guide only') for _, item, _, alone, crop in work if item]}")
        if not work:
            return picture
        share = (end - start) / len(work)
        for number, (kind, item, mask, alone, crop) in enumerate(work):
            if people is not None:
                mask = mask & ~people
            if mask.sum() < 30:
                continue
            refs = [str(picture), str(guide)]
            if kind == "room":
                job.update(text="Painting the walls and the floor")
                text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                        f"Inside the mask are the walls, the floor and the ceiling of {prompt.rstrip('.') or 'this room'}: bare, with nothing on them or against "
                        "them (no painting, photo, screen, shelf or furniture), real materials and the light of the room.",
                        "<image2> is a colour guide of the room from the same camera: give each wall and the floor the colour and finish it shows there "
                        "(dark brown is dark wood panelling, white is white paint, light brown is a wooden floor).",
                        "Where the guide shows no wall (beyond the edge of the room), continue the nearest wall and floor; never a window, door or opening that the guide does not show.",
                        f"Photorealistic, no text, no watermark.{absent_line(absent or [])}"]
                grow, keep_as, denoise = 0.003, "before_room", ROOM_DENOISE
            else:
                words = object_words(item)
                current = next((thing for thing in self.store.get(scene_id)["objects"] if thing["id"] == item["id"]), item)
                description = str(current.get("description") or item.get("description") or "").strip().rstrip(".")  # v72: as it is now
                job.update(text=f"Painting {item.get('name') or words}")
                text = ["Edit <image1> only inside its masked area. Everything outside the mask stays exactly as it is.",
                        f"Inside the mask there is {words}{f', {description}' if description else ''}, filling the masked area exactly, in the "
                        "perspective of the room, with real materials and the light of the rest of the photo.",
                        "<image2> is a colour guide of the room from the same camera: the masked area is where it shows that thing."]
                if alone is not None:
                    refs.append(str(alone))
                    text.append("It is exactly the one shown alone in <image3>: the same shape, proportions, material, colour and details, seen "
                                "from this camera (only how it looks: where it goes and its size come from the mask).")
                elif crop is not None:
                    refs.append(str(crop))
                    text.append("It looks like the one in <image3>, a close-up from a photo of this room (only how it looks: where it goes and its size come from the mask).")
                text.append(f"Nothing else inside the mask. Photorealistic, no text, no watermark.{absent_line(absent or [])}")
                grow, keep_as, denoise = 0.008, f"before_obj{number + (0 if work[0][0] == 'room' else 1)}_{object_key(item['id'])}", 1.0
            source = None
            h3 = model in ("h3", P_H3_MODEL)
            if kind == "thing" and (is_flat(item) or (h3 and is_built_in(item))) and len(refs) > 2:
                # v65: a flat thing's picture put on it first, like a texture, so the model does not copy back what the structure drew
                # (v100, only for H3 since v103: a built-in wardrobe too, at its front's corners from the set)
                try:
                    source = prefill(picture, mask, picture.with_name(f"{frame_id}_w{uuid.uuid4().hex[:6]}_{keep_as}_prefill.png"), paste=Path(refs[2]),
                                     corners_from=self._front_corners(frame, item) if h3 else None)
                    refs[0] = str(source)
                    text.insert(-1, "Inside the mask <image1> already shows it in place, flat on its surface like a print, from <image3>: keep that "
                                    "picture exactly and only make it real: the light of the room, its frame or edges, glass where it has some.")
                    denoise = 0.6
                except Exception as error:
                    print(f"[Previs 3D] Prefill failed: {error}")
                    source = None
            low = start + number * share
            picture = self._repaint(job, scene_id, frame_id, picture, mask, text, refs, model, aspect, low, low + share, keep_as, grow, denoise, source)
        return picture

    def _texture_realism(self, job: Job, scene_id: str, frame_id: str, frame: dict[str, Any], structure: dict[str, Any], prompt: str,
                         aspect: str, mark: int, people: dict[str, Any] | None = None, faces: list[Path] | None = None) -> dict[str, Any]:
        """Texture + realism (v66, the user's idea: "as when a realistic texture is put on a 3D picture"). The set's capture with every
        thing in its own picture and colour (frame["textured"], or the capture itself when it was taken with the photos' colours) is the
        picture; one Qwen Image 2.1 pass starts from it with only part of the noise (structure["change"]) and makes it a photo. With
        little noise nothing can move, appear or go: the model only has room for materials, light and shadows. The pictures alone of the
        largest things in view go with it, so their details (the painting's image) come out sharp."""
        import numpy as np
        from PIL import Image
        textured = self.store.resolve(scene_id, frame.get("textured") or frame["clay"])
        source = rgb_copy(textured)
        kept = self.store.keep_file(scene_id, source, "frames", f"{frame_id}_textured{source.suffix}")
        current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
        self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
        # v87, phase 0: the capture prepared (shadows, a real photo's colour, grain), now in a chain, or the one prepared before step by step
        options = structure.get("prepare") or {}
        if structure.get("chain") and any(options.get(key) for key in ("shadows", "grain", "colour")):
            job.update(text="Preparing the capture")
            source = self._prepare_picture(scene_id, frame, source, options)
            kept = self.store.keep_file(scene_id, source, "frames", f"{frame_id}_prepared{source.suffix}")
            current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
            self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
        elif not structure.get("chain") and structure.get("use_prepared", True) and frame.get("prepared") and self.store.resolve(scene_id, frame["prepared"]).is_file():
            source = rgb_copy(self.store.resolve(scene_id, frame["prepared"]))
        refs: list[str] = []
        lines: list[str] = []
        if frame.get("ids") and frame.get("ids_legend"):
            by_id = {item.get("id"): item for item in (frame.get("snapshot") or {}).get("objects") or []}
            labels = object_labels(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], (320, 180))
            found = []
            for index, entry in enumerate(frame["ids_legend"]):
                item = by_id.get(entry["id"])
                share = float((labels == index).mean())
                if item is None or object_kind(item) != "thing" or share < OBJECT_MIN_SHARE:
                    continue
                alone = self._alone_of(scene_id, item["id"]) or look_crop(self.store.folder(scene_id), self._look_of(scene_id, item),
                                                                          self.store.folder(scene_id) / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
                if alone is not None:
                    found.append((is_flat(item), share, item, alone))
            # v67: only flat things (the paintings, the window): their image is what the pass would blur; more pictures pull the framing
            found = sorted((entry for entry in found if entry[0]), key=lambda entry: -entry[1])
            for _, _, item, alone in found[:TEXTURE_MAX_REFS]:
                refs.append(str(alone))
                ys, xs = np.nonzero(labels == next(i for i, entry in enumerate(frame["ids_legend"]) if entry["id"] == item["id"]))
                spot = where_in_frame([xs.min() / labels.shape[1], ys.min() / labels.shape[0], xs.max() / labels.shape[1], ys.max() / labels.shape[0]])
                lines.append(f"The image on {object_words(item)} ({spot}) is the one in <image{len(refs) + 1}>, sharp "
                             "and real; it stays where it is in <image1>, at that size.")
        # v86: the sample: AnyAngle redraws the chosen real photo of the room from this camera (the textured capture is its guide). Not the
        # result: its look (the room's real light from this side, its real materials) is what the pass takes, in place of a style photo.
        sample = None
        photo = str(structure.get("sample_photo") or "")
        if photo:
            folder = self.store.folder(scene_id)
            photo_path = (folder / photo).resolve()
            if ".." in photo or not photo_path.is_file() or folder.resolve() not in photo_path.parents:
                raise ValueError("That photo is not in this scene.")
            config = self.config()
            turbo = "turbo" in config["anyangle_model"]
            job.update(text="AnyAngle: the real photo seen from this camera")
            settings = {"model_type": config["anyangle_model"], "prompt": ANYANGLE_PROMPT, "image_mode": 1, "video_prompt_type": "KI",
                        "image_refs": [str(source), str(rgb_copy(photo_path))], "resolution": QWEN_SIZES.get(aspect, "1920x1088"),
                        "activated_loras": [ANYANGLE_LORA["file"]], "loras_multipliers": f"{structure.get('sample_strength', 1.0):g}",
                        "num_inference_steps": 8 if turbo else 40, "guidance_scale": 1.0 if turbo else 4.0,
                        "sample_solver": "qwen21_turbo" if turbo else "default"}
            sample = next((path for path in self._generate(job, settings, 0.0, 0.5) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
            if sample is not None:
                kept_sample = self.store.keep_file(scene_id, sample, "frames", f"{frame_id}_anyangle{sample.suffix}")
                current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept_sample])
                structure = {**structure, "style": kept_sample}  # the sample is the look of the pass
        # v83: the look of one photo (the room's own, or any): its light, colour and grain, never its content
        style = str(structure.get("style") or "")
        if style:
            folder = self.store.folder(scene_id)
            style_path = (folder / style).resolve()
            if ".." not in style and style_path.is_file() and folder.resolve() in style_path.parents:
                look = Image.open(style_path).convert("RGB")
                look.thumbnail((1024, 1024))
                styled = folder / "frames" / f"{frame_id}_style_{uuid.uuid4().hex[:6]}.png"
                look.save(styled)
                refs.append(str(styled))
                lines.append((f"<image{len(refs) + 1}> is a real photograph of this same room from this same camera: take from it how real it looks, "
                              "its light and shadows, its colours and its materials; but the content, the places and the sizes of things come only "
                              "from <image1>, which wins wherever the two disagree.") if sample is not None else
                             f"<image{len(refs) + 1}> is a style reference only: take from it only its photographic look, the quality and colour of "
                             "its light, its colour grading and contrast, its grain and how real its materials look. Never take its content, its "
                             "things or its framing: what is in the picture and where it is come only from <image1>.")
        simple = structure.get("simple", True)
        # v72: what the user said each thing is (kept from the review or the inspector); not with the minimal text (v81)
        if not simple and frame.get("ids") and frame.get("ids_legend"):
            now = {thing["id"]: thing for thing in self.store.get(scene_id)["objects"]}
            told = []
            for entry in frame["ids_legend"]:
                thing = now.get(entry["id"])
                description = str((thing or {}).get("description") or "").strip().rstrip(".")
                if thing and description:
                    told.append(f"{object_words(thing)}: {description}")
            if told:
                lines.append("What things are: " + "; ".join(told[:14]) + ".")
        room = (prompt or structure.get("prompt") or "this room").rstrip(".")
        description = re.sub(r"\s+", " ", str(structure.get("description") or "")).strip()
        if description:  # v84: the capture described in detail (by Deepy, corrected by the user)
            head = CAPTURE_PROMPT.format(description=description.rstrip(".") + ".")
        else:
            head = TEXTURE_PROMPT_SIMPLE if simple else TEXTURE_PROMPT.format(room=room)
        mood = self._english(job, structure.get("mood") or "")  # v102: in English, by Deepy if needed
        text = "\n".join([without_daylight(head, mood), *lines]) + absent_line(structure.get("absent") or []) + mood_line(mood)
        if structure["model"] in ("h3", P_H3_MODEL):
            return self._texture_realism_h3(job, scene_id, frame_id, frame, structure, source, aspect, mark, description, sample)
        model = structure["model"] if structure["model"] in EDIT_MODELS and structure["model"].startswith("qwen") else "qwen_image_21_turbo_7B"
        if model == EDIT_2511:
            refs = refs[:2]  # the 2511 edit takes few pictures: the capture, and one more at most
        settings = edit_settings(self.config(), model, aspect, text, [str(source), *refs], realism=True)
        if structure["change"] < 0.99 and model != EDIT_2511:
            # starting from the render with part of the noise: below about 0.8 the render's look stays
            settings.update({"image_mode": 2, "video_prompt_type": "VAGI" if refs else "VAG", "image_guide": str(source),
                             "image_mask": str(full_mask(source)), "image_refs": refs or None,
                             "denoising_strength": structure["change"], "masking_strength": 1.0})
        # 1.0 (v67): a plain edit, the render as <image1>: the model redraws it as a photo, the way it turns any picture into another style
        print(f"[Previs 3D] Texture + realism: change {structure['change']:.2f}, {len(refs)} pictures, minimal text {simple}, style {style or 'none'}")
        job.update(text="Making the textured capture a photo")
        picture = next((path for path in self._generate(job, settings, 0.5 if sample is not None else 0.0, 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        if picture is None:
            raise RuntimeError("The image model made no picture.")
        label = f"Texture + realism (change {structure['change']:.2f}{', AnyAngle sample' if sample is not None else ''}):\n{text}"
        if structure.get("chain") and structure.get("finish_change", 0) > 0:
            # v87, the last phase of a chain: the finish ("make it more real") with its own LoRAs, the realism result kept as a step
            kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_before_polish{picture.suffix}")
            current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
            self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
            job.update(text="The finish: more real")
            finish_model = model if model.startswith("qwen_image_21") else "qwen_image_21_turbo_7B"
            finishing = rgb_copy(picture)
            finish_text = POLISH_PROMPT_SIMPLE + mood_line(mood)
            settings = edit_settings(self.config(), finish_model, aspect, finish_text, [str(finishing)], realism="polish_loras")
            settings.update({"image_mode": 2, "video_prompt_type": "VAG", "image_guide": str(finishing), "image_mask": str(full_mask(finishing)),
                             "image_refs": None, "denoising_strength": structure["finish_change"], "masking_strength": 1.0})
            finished = next((path for path in self._generate(job, settings, 0.85, 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
            if finished is not None:
                picture = finished
                label += f"\n\nFinish (change {structure['finish_change']:.2f}):\n{finish_text}"
        studio = self._people_pose_studio(job, scene_id, frame, picture, 0.9, 1.0)  # v235: PoseStudio, when its LoRA is there
        if studio is not None:
            picture = studio
            label += "\n\nThe people from their photos, in their figures' poses."
        elif people and faces and str(people.get("prompt") or "").strip():
            # v215 (the user: «it does not use the person's photo»): Texture + realism took no reference pictures, so a person's real
            # photo was never used. Now, as in a restore, a last pass gives each person in the picture the face, hair and clothes of their
            # photo, the mannequins put back first where they stand, and (Qwen Image 2.1) only the people repainted.
            kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_before_people{picture.suffix}")
            current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
            self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
            people_model = structure["model"] if structure["model"] in EDIT_MODELS else "h3"
            figures = {"clay": self.store.resolve(scene_id, frame["clay"]), "mask": self.store.resolve(scene_id, frame["mask"]), "paste": True, "alone": True} \
                if frame.get("mask") else None
            text = str(people["prompt"]).strip()
            picture = self._edit_chain(job, scene_id, frame_id, people_model, aspect, [(text, [str(picture), *(str(path) for path in faces)])], 0.9, 1.0, figures)
            label += f"\n\nThe people from their photos ({people_model}):\n{text}"
        updated = self.store.add_realistic(scene_id, frame_id, picture, label, steps_from=mark)
        return {"frame": frame_id, "picture": updated["realistic"][-1]}

    def _texture_realism_h3(self, job: Job, scene_id: str, frame_id: str, frame: dict[str, Any], structure: dict[str, Any], source: Path,
                            aspect: str, mark: int, description: str, sample: Path | None) -> dict[str, Any]:
        """Texture + realism with MiniMax H3 (v88): H3-Image (up to 16 pictures, about 16 megapixels) or P-H3-Image (photorealism, up to
        8 pictures, about 8 megapixels). <Picture 1> is the textured capture; then the pictures alone of the things in view (as in its
        example of an empty room composed with its furniture), and the AnyAngle sample or the style photo last. The text is H3's kind: one
        detailed English description of the whole picture, the capture's own description in it when there is one."""
        p_h3 = structure["model"] == P_H3_MODEL
        limit = 8 if p_h3 else 16
        refs: list[str] = [str(source)]
        lines: list[str] = []
        look = str(structure.get("style") or "")
        keep_one = 1 if look else 0
        if frame.get("ids") and frame.get("ids_legend"):
            import numpy as np
            by_id = {item.get("id"): item for item in (frame.get("snapshot") or {}).get("objects") or []}
            labels = object_labels(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], (320, 180))
            found = []
            for index, entry in enumerate(frame["ids_legend"]):
                item = by_id.get(entry["id"])
                share = float((labels == index).mean())
                if item is None or object_kind(item) != "thing" or share < OBJECT_MIN_SHARE:
                    continue
                alone = self._alone_of(scene_id, item["id"]) or look_crop(self.store.folder(scene_id), self._look_of(scene_id, item),
                                                                          self.store.folder(scene_id) / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
                if alone is not None:
                    found.append((is_flat(item), share, item, alone, index))
            found.sort(key=lambda entry: (not entry[0], -entry[1]))
            for _, _, item, alone, index in found[:max(0, limit - 1 - keep_one)]:
                refs.append(str(alone))
                ys, xs = np.nonzero(labels == index)
                spot = where_in_frame([xs.min() / labels.shape[1], ys.min() / labels.shape[0], xs.max() / labels.shape[1], ys.max() / labels.shape[0]])
                lines.append(f"The {object_words(item).replace('the ', '', 1)} {spot} is exactly the one in <Picture {len(refs)}>, at the place and size it has in <Picture 1>.")
        if look:
            folder = self.store.folder(scene_id)
            look_path = (folder / look).resolve()
            if ".." not in look and look_path.is_file() and folder.resolve() in look_path.parents:
                refs.append(str(look_path))
                lines.append(f"<Picture {len(refs)}> is a real photograph of this same room from this same camera: the light, the colours and the materials look "
                             f"like it; what is in the picture and where it is come only from <Picture 1>." if sample is not None else
                             f"The photographic look (light, colour grading, contrast, grain) is that of <Picture {len(refs)}>, none of its content.")
        mood = self._english(job, structure.get("mood") or "")  # v102: in English, by Deepy if needed
        head = without_daylight(H3_TEXTURE_PROMPT, mood) + (f" {description.rstrip('.')}." if description else "")
        text = " ".join([head, *lines]) + absent_line(structure.get("absent") or []) + mood_line(mood)
        model_type = P_H3_MODEL if p_h3 else self.config()["realistic_model"]
        settings = {"model_type": model_type, "prompt": text, "image_mode": 1, "video_prompt_type": "KI", "image_refs": refs[:limit],
                    "resolution": (P_H3_SIZES if p_h3 else H3_IMAGE_SIZES).get(aspect, "3840x2160" if p_h3 else "5472x3072"),
                    "num_inference_steps": 8 if p_h3 else 6, "guidance_scale": 1.0}
        print(f"[Previs 3D] Texture + realism with {model_type}: {len(refs)} pictures")
        job.update(text="Making the textured capture a photo (H3)")
        picture = next((path for path in self._generate(job, settings, 0.5 if sample is not None else 0.0, 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        if picture is None:
            raise RuntimeError("The image model made no picture.")
        studio = self._people_pose_studio(job, scene_id, frame, picture, 0.9, 1.0)  # v235: the people from their photos (PoseStudio)
        if studio is not None:
            picture = studio
        updated = self.store.add_realistic(scene_id, frame_id, picture, f"Texture + realism ({'P-H3-Image' if p_h3 else 'H3-Image'}):\n{text}", steps_from=mark)
        return {"frame": frame_id, "picture": updated["realistic"][-1]}

    def _prepare_picture(self, scene_id: str, frame: dict[str, Any], source: Path, options: dict[str, Any]) -> Path:
        """Phase 0 on a picture of this frame (v87): prepare_capture with the frame's depth map and the chosen real photo's colour."""
        folder = self.store.folder(scene_id)
        colour = None
        if options.get("colour"):
            path = (folder / str(options["colour"])).resolve()
            if ".." not in str(options["colour"]) and path.is_file() and folder.resolve() in path.parents:
                colour = path
        depth = self.store.resolve(scene_id, frame["depth"]) if frame.get("depth") else None
        return prepare_capture(source, depth, source.with_name(f"{source.stem}_prepared_{uuid.uuid4().hex[:6]}.png"), bool(options.get("shadows")),
                               colour, bool(options.get("grain")), float(options.get("colour_amount") or 0.6))

    def prepare_frame(self, scene_id: str, frame_id: str, options: dict[str, Any]) -> dict[str, Any]:
        """Phase 0 step by step (v87): the frame's textured capture prepared and kept as frame["prepared"], to look at before the realism
        pass, which then starts from it."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        if not any(options.get(key) for key in ("shadows", "grain", "colour")):
            raise ValueError("Tick at least one way to prepare the capture.")
        source = rgb_copy(self.store.resolve(scene_id, frame.get("textured") or frame["clay"]))
        made = self._prepare_picture(scene_id, frame, source, options)
        kept = self.store.keep_file(scene_id, made, "frames", f"{frame_id}_prepared.png")
        return self.store.update_frame(scene_id, frame_id, prepared=kept)

    def set_textured(self, scene_id: str, frame_id: str, picture: Path, depth: Path | None = None, ids: Path | None = None,
                     legend: list | None = None) -> dict[str, Any]:
        """The frame's textured capture (v66), taken again from its camera with the set as it is now (the pictures and colours given
        since): what Texture + realism starts from."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_textured.png")
        changes: dict[str, Any] = {"textured": kept, "prepared": ""}  # a prepared capture of the old one no longer fits
        if depth is not None:
            changes["depth"] = self.store.keep_file(scene_id, depth, "frames", f"{frame_id}_depth.png")
        if ids is not None and isinstance(legend, list):
            from .scenes import _legend
            changes["ids"] = self.store.keep_file(scene_id, ids, "frames", f"{frame_id}_ids.png")
            changes["ids_legend"] = _legend(legend)
        return self.store.update_frame(scene_id, frame_id, **changes)

    def style_photos(self, scene_id: str) -> dict[str, Any]:
        """The photos a "more real" pass can take its style from (v71): the photos of every room made from photos, and the ones the user
        uploaded for it."""
        folder = self.store.folder(scene_id)
        photos: list[str] = []
        for path in sorted((folder / "rooms").glob("*.json")) if (folder / "rooms").is_dir() else []:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            photos += [entry for entry in room_pictures(record) if entry not in photos and (folder / entry).is_file()]
        own = sorted((folder / "plates").glob("style_*"), key=lambda path: path.stat().st_mtime, reverse=True) if (folder / "plates").is_dir() else []
        return {"photos": [*(path.relative_to(folder).as_posix() for path in own), *photos]}

    def add_style_photo(self, scene_id: str, picture: Path, filename: str = "") -> dict[str, Any]:
        """A photo of the user's own to take a style from (v71): any place with the light they like."""
        kept = self.store.keep_file(scene_id, picture, "plates", f"style_{Path(filename or picture.name).stem}{picture.suffix}")
        return {"photo": kept}

    def _keep_people(self, scene_id: str, frame: dict[str, Any], before: Path, after: Path) -> Path:
        """v292: the people of the picture before (the frame's people mask, a little wider) laid over the new one, softly."""
        import numpy as np
        from PIL import Image, ImageFilter
        with Image.open(after) as opened:
            new = opened.convert("RGB")
        with Image.open(before) as opened:
            old = opened.convert("RGB").resize(new.size, Image.LANCZOS)
        with Image.open(self.store.resolve(scene_id, frame["mask"])) as opened:
            mask = opened.convert("L").resize(new.size, Image.BILINEAR)
        grow = max(3, new.size[1] // 120) | 1
        mask = mask.point(lambda value: 255 if value > 100 else 0).filter(ImageFilter.MaxFilter(grow)).filter(ImageFilter.GaussianBlur(grow / 2))
        merged = Image.composite(old, new, mask)
        target = after.with_name(f"{after.stem}_people.png")
        merged.save(target)
        print(f"[Previs 3D] More real: the people kept as they were ({float(np.asarray(mask).mean()) / 255:.1%} of the picture)")
        return target

    def _frame_things(self, scene_id: str, frame: dict[str, Any], frame_id: str, limit: int) -> list[tuple[Path, str]]:
        """v284: the things this capture shows that have a picture alone (their own piece of a real photo, or one drawn or uploaded in
        the review), the biggest first: [(picture, "the sofa in the middle")], at most `limit`."""
        if limit <= 0 or not frame.get("ids") or not frame.get("ids_legend"):
            return []
        import numpy as np
        by_id = {item.get("id"): item for item in (frame.get("snapshot") or {}).get("objects") or []}
        labels = object_labels(self.store.resolve(scene_id, frame["ids"]), frame["ids_legend"], (320, 180))
        found = []
        for index, entry in enumerate(frame["ids_legend"]):
            item = by_id.get(entry["id"])
            share = float((labels == index).mean())
            if item is None or object_kind(item) != "thing" or share < OBJECT_MIN_SHARE:
                continue
            alone = self._alone_of(scene_id, item["id"]) or look_crop(self.store.folder(scene_id), self._look_of(scene_id, item),
                                                                      self.store.folder(scene_id) / "frames" / f"{frame_id}_look_{object_key(item['id'])}.jpg")
            if alone is None:
                continue
            ys, xs = np.nonzero(labels == index)
            spot = where_in_frame([xs.min() / labels.shape[1], ys.min() / labels.shape[0], xs.max() / labels.shape[1], ys.max() / labels.shape[0]])
            found.append((share, alone, f"the {object_words(item).replace('the ', '', 1)} {spot}"))
        found.sort(key=lambda entry: -entry[0])
        return [(alone, words) for _, alone, words in found[:limit]]

    def polish(self, scene_id: str, frame_id: str, version: int = -1, change: float = POLISH_CHANGE, model: str = "", room: str = "",
               style: str = "", snapback: bool = False, simple: bool = True, mood: str = "", fix: str = "",
               lora_scale: float = 1.0, finish: bool = False, creativity: int = 3, style_use: str = "look", keep_people: bool = True) -> dict[str, Any]:
        """Make it more real (v68): one light pass over a finished version (image to image with part of the noise), for one coherent light,
        shadows and real textures. The result is a new version; the picture before it is its step."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        realistic = frame.get("realistic") or []
        if not realistic:
            raise ValueError("This frame has no realistic picture yet.")
        version = version if 0 <= version < len(realistic) else len(realistic) - 1
        change = max(0.15, min(0.9, float(change)))
        chosen = model or str(self.config().get("repaint_model") or "")
        ideogram = chosen == "ideogram4_6"  # v79: Ideogram 4.6's instruction edit, the user's other choice
        if ideogram and self._has_model("ideogram4_6") is False:
            raise ValueError("This WanGP has no Ideogram 4.6: update WanGP from Pinokio, then restart it.")
        model = chosen if ideogram or (chosen in EDIT_MODELS and chosen.startswith("qwen")) else "qwen_image_21_turbo_7B"
        plain = model == EDIT_2511  # v84: a plain edit (the LoRA's way), no strength
        aspect = frame.get("aspect") or "16:9"
        room = (str(room or "").strip() or str(self.store.get(scene_id).get("prompt") or "").strip() or "this room").rstrip(".")
        style_path = None
        if style:
            folder = self.store.folder(scene_id)
            style_path = (folder / str(style)).resolve()
            if ".." in str(style) or not style_path.is_file() or folder.resolve() not in style_path.parents:
                raise ValueError("That style photo is not in this scene.")

        def work(job: Job) -> dict[str, Any]:
            mark = len(next(item for item in self.store.frames(scene_id) if item["id"] == frame_id).get("structures", []))
            source = rgb_copy(self.store.resolve(scene_id, realistic[version]))
            kept = self.store.keep_file(scene_id, source, "frames", f"{frame_id}_before_polish{source.suffix}")
            current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
            self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
            nonlocal mood, fix
            mood, fix = self._english(job, mood), self._english(job, fix)  # v102: Deepy puts Catalan (or any language) in English
            text = without_daylight(POLISH_PROMPT_SIMPLE if simple else POLISH_PROMPT.format(room=room), mood) + mood_line(mood) + fix_line(fix)
            # v247 (the user: «more real did what it wanted»): the minimal text too says what the place is, in the user's words (in English):
            # the buildings stay buildings of that street, the car that car
            place = self._english(job, room) if simple and room.strip() else ""
            if place:
                text += f" The place is: {place.rstrip('.')}. Make each thing more real as what it is there; do not change what it is."
            refs: list[str] = []
            if style_path is not None:
                # v71: one photo whose look the pass takes (its light, colour, grain), never its content: the structure is held by
                # starting from the picture itself with little noise, and the prompt says what may be taken
                from PIL import Image
                with Image.open(style_path) as image:
                    look = image.convert("RGB")
                look.thumbnail((1536, 1536) if style_use == "content" else (1024, 1024))  # v284: its details are what is copied
                styled = source.with_name(f"{frame_id}_style_{uuid.uuid4().hex[:6]}.png")
                look.save(styled)
                refs.append(str(styled))
                if style_use == "content":
                    # v279 (the user: «a reference picture so that it copies how the house really is»): a real photo of the same place,
                    # whose things are copied (materials, windows, details), while the camera and where everything stands stay image 1's
                    text += (" <image2> is a real photograph of this same place. Make every thing in <image1> look exactly as it really is in "
                             "<image2>: the same materials, colours, wall finishes, window and door frames, glass, wood slats, roof edges, "
                             "plants and furniture, with their real fine detail. Keep the camera, the framing and the perspective of <image1>, "
                             "and where each thing stands and its size; do not copy the framing of <image2>. Parts that <image2> does not show "
                             "continue in the same style.")
                else:
                    text += (" <image2> is a style reference only: take from it only its photographic look, the quality and colour of its light, "
                             "its colour grading and contrast, its grain and how real its materials look. Never take its content, its things, its "
                             "walls or its framing: what is in the picture and where it is come only from <image1>.")
            # v284 (the user: «the painting is not the one in the real photo, nor the sofa: I want it to keep to the real reference
            # pictures»): the things in the picture that have their own piece of a real photo (a split scan's things, or the review's),
            # each as its own reference: seen up close, the model copies them far better than from the whole photo
            frame_now = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
            # v292 (the user: «Realistic gets her face right, but More real with the 2511 loses it»): each person with a real photo is
            # that person, before any thing (the 2511 takes three pictures in all)
            people = [] if ideogram else self._photo_figures(scene_id, frame_now)[: (1 if plain else 3)]
            person_lines = []
            for person in people:
                refs.append(str(rgb_copy(self.store.folder(scene_id) / str(person["photo"]))))
                person_lines.append(f"The person {where_in_frame([max(0.0, person['screen_x'] - 0.05), 0.2, min(1.0, person['screen_x'] + 0.05), 0.8])} is "
                                    f"exactly the person in <image{len(refs) + 1}>: the same face, the same features, hair and skin; keep their "
                                    f"pose, clothes, place and size from <image1>.")
            if person_lines:
                text += " " + " ".join(person_lines)
            if not ideogram and (style_use == "content" or style_path is None):
                room_left = (3 - 1 - len(refs)) if plain else (6 - len(people))
                things = self._frame_things(scene_id, frame_now, frame_id, max(0, room_left))
                lines = []
                for alone, words in things:
                    refs.append(str(alone))
                    lines.append(f"{words[0].upper()}{words[1:]} is exactly the one in <image{len(refs) + 1}>: the same shape, material, colour, "
                                 f"pattern and details, at the place, size and angle it has in <image1>.")
                if lines:
                    text += " " + " ".join(lines)
                    print(f"[Previs 3D] More real: {len(things)} things with their own real picture: {', '.join(words for _, words in things)}")
            if ideogram:
                # Ideogram 4.6 has no strength: an edit of image 1 in its own caption, a change of style only, everything kept; the style
                # photo, if any, is image 2. Snapback copies back the pixels it left alone.
                styles = [{"type": "style_transfer", "desc": "From a picture that still looks partly generated to a real photograph, with nothing added, "
                                                             "removed or changed."}] if simple else [{"type": "style_transfer", "desc": "From a picture that still looks partly generated to one real interior photograph taken with a "
                                                             "good full-frame camera: one coherent natural light across the whole picture, soft realistic "
                                                             "shadows and contact shadows, natural bounce light, real textures with fine detail (wood grain, "
                                                             "fabric weave and folds, matt plaster, glass), seamless edges between things, true-to-life colour "
                                                             "and a little photographic grain."}]
                if fix.strip():  # v101: the user's corrections, as content changes
                    caption_fix = fix.strip().rstrip(".")
                else:
                    caption_fix = ""
                if mood.strip():  # v95: the conditions the user gave, as a change of look (light, time of day), nothing else
                    styles.append({"type": "style_transfer", "desc": f"Scene conditions: {mood.strip().rstrip('.')}. Only the light and the time of day change."})
                if refs and style_use == "content":
                    styles.append({"type": "style_reference", "desc": "Image 2 is a real photograph of the same place: every thing in image 1 takes the "
                                                                      "real look it has in image 2 (its materials, colours, frames, wood, glass and fine "
                                                                      "detail), at image 1's place, size and framing."})
                elif refs:
                    styles.append({"type": "style_reference", "desc": "The photographic look of image 2: the quality and colour of its light, its colour "
                                                                      "grading and contrast, its grain and how real its materials look; none of its content."})
                caption = {"instruction_caption": {
                    "high_level_instruction": ("Image 1 made more photorealistic, with nothing in it added, removed or changed." if simple else
                                               f"Image 1, a photograph of {room}, made more real and more unified, with nothing in it changed.")
                                              + (f" Except these corrections: {caption_fix}." if caption_fix else ""),
                    "content_change_instructions": [],
                    "content_that_stay_the_same": [
                        {"type": "layout_reference", "desc": "The camera, lens, perspective and framing of image 1, and the place, size and outline of every "
                                                             "wall, window, door, piece of furniture and picture in it."},
                        {"type": "object_reference", "desc": "Every thing in image 1 as it is: its shape, colour and material, and the image each picture "
                                                             "on the walls shows."}],
                    "style_change_instructions": styles,
                    "style_that_stay_the_same": []}}
                text = json.dumps(caption, ensure_ascii=False)
                settings = {"model_type": "ideogram4_6", "prompt": text, "image_mode": 1, "video_prompt_type": "KI", "image_refs": [str(source), *refs],
                            "resolution": QWEN_SIZES.get(aspect, "1920x1088"), "num_inference_steps": 12, "guidance_scale": 1.0, "prompt_enhancer": "",
                            "custom_settings": {"ideogram_mu": 1.25, "ideogram_std": 2.25, "ideogram_alpha": 0.25, "ideogram_snapback": "1" if snapback else "0"}}
            elif plain:
                settings = edit_settings(self.config(), model, aspect, "Change the picture 1 to a more realistic photograph. " + text, [str(source), *refs],
                                         lora_scale=lora_scale)
            else:
                settings = edit_settings(self.config(), model, aspect, text, [str(source), *refs], realism="polish_loras", lora_scale=lora_scale)
                settings.update({"image_mode": 2, "video_prompt_type": "VAGI" if refs else "VAG", "image_guide": str(source), "image_mask": str(full_mask(source)),
                                 "image_refs": refs or None, "denoising_strength": change, "masking_strength": 1.0})
            job.update(text="Making it more real")
            print(f"[Previs 3D] More real: version {version + 1}, {'Ideogram 4.6, snapback ' + ('on' if snapback else 'off') if ideogram else f'change {change:.2f}'}{(', how it really is, from ' if style_use == 'content' else ', style from ') + str(style) if style else ''}")
            picture = next((path for path in self._generate(job, settings, 0.0, 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
            if picture is None:
                raise RuntimeError("The image model made no picture.")
            if keep_people and frame_now.get("mask") and people:
                # v292: the people as they were (their faces right) put back over the new picture, faded in at their edges
                try:
                    picture = self._keep_people(scene_id, frame_now, source, picture)
                    text += "\n(the people with a photo kept as they were)"
                except Exception as error:  # noqa: BLE001 - the new picture as it is
                    print(f"[Previs 3D] More real: the people could not be kept as they were: {error}")
            if finish:  # v226: and then sharpened at its own size
                job.update(text="Sharpening it at its own size (ImageSR 2.0 Flash ×1)")
                try:
                    picture = self._sharpen_picture(job, picture, creativity, 0.85, 1.0)
                    text += f"\n(then sharpened: ImageSR 2.0 Flash ×1, creativity {int(creativity)})"
                except RuntimeError as error:
                    if job.cancelled:
                        raise
                    print(f"[Previs 3D] More real: the sharpening did not work, the picture is kept without it: {error}")
            updated = self.store.add_realistic(scene_id, frame_id, picture, f"More real ({'Ideogram 4.6' if ideogram else f'change {change:.2f}'}{', minimal text' if simple else ''}{', style: ' + str(style) if style else ''}{', conditions: ' + mood.strip() if mood.strip() else ''}{', LoRAs at ' + format(lora_scale, '.0%') if abs(lora_scale - 1) > 1e-3 and not ideogram else ''}) from version {version + 1}:\n{text}", steps_from=mark)
            return {"frame": frame_id, "picture": updated["realistic"][-1]}

        return self._start("realistic", scene_id, f"More real: {frame.get('label') or frame.get('camera_name') or 'frame'}", work)

    def make_realistic(self, scene_id: str, frame_id: str, prompt: str, references: list[Path], structure: dict[str, Any] | None = None,
                       photo: Path | None = None, angle_strength: float = 1.0, restore: str | None = None,
                       people: dict[str, Any] | None = None, difix: bool = False, fidelity: float = 0.0) -> dict[str, Any]:
        """structure: {"prompt", "strength"} to make the picture in two passes. The first one draws a photo that follows the frame's depth map
        (every wall, object and figure stays where the set puts it); the second edits that photo with H3-Image and the references. Without
        references, the first photo is the result. Without structure, H3-Image works from the clay frame alone, more freely."""
        frame = next((item for item in self.store.frames(scene_id) if item["id"] == frame_id), None)
        if frame is None:
            raise KeyError(f"No frame {frame_id!r}.")
        prompt = str(prompt or "").strip()
        # Fidelity to the capture, 0 to 1: how much of the room pass starts from the capture itself (1 - denoising strength, kept above 0.35
        # so that the look can still change).
        restore_denoise = 1.0 - 0.65 * max(0.0, min(1.0, float(fidelity or 0.0)))
        if restore:
            # Restoring a scan's capture: the capture (holes filled) is picture 1, the place photos say what each thing looks like.
            if restore not in EDIT_MODELS:
                raise ValueError(f"Unknown model {restore!r} for restoring the capture.")
            if not prompt:
                raise ValueError("Describe what the realistic picture should look like.")
            structure, photo = None, None
        elif structure:
            if structure.get("pipeline") == "ideogram" and self._has_model("ideogram4_6") is False:
                raise ValueError("This WanGP has no Ideogram 4.6 yet (it came in December 2026): update WanGP from Pinokio, then restart it.")
            structure = {"prompt": str(structure.get("prompt") or "").strip(), "strength": max(0.3, min(1.2, float(structure.get("strength") or 0.8))),
                         "scan_colours": bool(structure.get("scan_colours")), "model": str(structure.get("model") or "h3"),
                         "by_object": bool(structure.get("by_object")), "lock": structure.get("lock", True) is not False,
                         # v55: "objects" = the structure photo, then each thing inpainted alone from its picture, then one light pass for
                         # coherence; "" = the look in one pass with all the references (up to v54)
                         "pipeline": structure.get("pipeline") if structure.get("pipeline") in ("objects", "steps", "ideogram", "texture") else "",
                         # v66, Texture + realism: how much the one pass over the textured capture may change it
                         "change": max(0.3, min(1.0, float(structure.get("change") if structure.get("change") is not None else TEXTURE_CHANGE))),
                         "simple": structure.get("simple") is not False,  # v81: the minimal text, unless the detailed one is asked for
                         "mood": re.sub(r"\s+", " ", str(structure.get("mood") or "")).strip()[:400],  # v95: night, lamps on... added to any text
                         "style": str(structure.get("style") or "")[:300],  # v83: a photo whose look Texture + realism takes
                         "description": str(structure.get("description") or "")[:2500],  # v84: the capture described
                         # v86: a sample first: a real photo of the room redrawn by AnyAngle from this camera, then the look of the pass
                         "sample_photo": str(structure.get("sample_photo") or "")[:300],
                         "sample_strength": max(0.5, min(1.5, float(structure.get("sample_strength") or 1.0))),
                         # v87: step by step (start from the capture prepared before, if any) or all at once (prepare, sample, realism, finish)
                         "chain": bool(structure.get("chain")),
                         "use_prepared": structure.get("use_prepared") is not False,
                         "prepare": structure.get("prepare") if isinstance(structure.get("prepare"), dict) else {},
                         "finish_change": max(0.0, min(0.8, float(structure.get("finish_change") or 0.0))),
                         "snapback": structure.get("snapback", True) is not False,
                         "control": "lines" if structure.get("control") == "lines" else "depth",  # v63: what Z-Image's ControlNet follows
                         "coherence": max(0.0, min(0.6, float(structure.get("coherence") if structure.get("coherence") is not None else COHERENCE_DENOISE))),
                         # v57, said before painting: areas of the capture drawn by the user (nothing there, or a thing fills them) and
                         # things that are not in the room ("no window on the left")
                         "zones": [zone for zone in (structure.get("zones") or []) if isinstance(zone, dict)][:16],
                         "absent": [str(line).strip()[:160] for line in (structure.get("absent") or []) if str(line).strip()][:12]}
            if structure["model"] not in EDIT_MODELS and not (structure["model"] == P_H3_MODEL and structure["pipeline"] == "texture"):
                raise ValueError(f"Unknown model {structure['model']!r} for the second pass.")
            if structure["pipeline"] == "texture" and structure["sample_photo"] and self.anyangle_lora() is None:
                raise ValueError("Download the AnyAngle LoRA first.")
            if structure["pipeline"] == "texture" and not frame.get("textured") and ((frame.get("snapshot") or {}).get("lighting") or {}).get("photo_colors") is False:
                raise ValueError("This frame was captured in grey clay: turn on “Photo colours” in the set and update the textures in this dialog.")
            if not frame.get("depth"):
                raise ValueError("This frame has no depth map: capture it again.")
            if not structure["prompt"]:
                raise ValueError("Describe what the realistic picture should look like.")
        elif photo is not None:  # AnyAngle: the real photo nearest to the frame's camera, seen from that camera
            if self.anyangle_lora() is None:
                raise ValueError("Download the AnyAngle LoRA first.")
        elif not prompt:
            raise ValueError("Describe what the realistic picture should look like.")

        def work(job: Job):
            config = self.config()
            mark = len(next(item for item in self.store.frames(scene_id) if item["id"] == frame_id).get("structures", []))
            aspect = frame.get("aspect") or "16:9"
            source = rgb_copy(self.store.resolve(scene_id, frame["clay"]))
            if structure and structure["pipeline"] == "texture":
                start = int(people["from"]) if people and 0 <= int(people.get("from") or 0) < len(references) else len(references)
                return self._texture_realism(job, scene_id, frame_id, frame, structure, prompt, aspect, mark, people, references[start:])
            if restore:
                job.update(text="Restoring the capture with the photos of the place")
                scanned = any(item.get("type") == "scan" for item in (frame.get("snapshot") or {}).get("objects", []))
                # A scan's capture has holes to fill; a clay capture (a room made from photos) is used as it is.
                guide = scan_colour_guide(self.store.resolve(scene_id, frame["clay"])) if scanned else rgb_copy(self.store.resolve(scene_id, frame["clay"]))
                kept = self.store.keep_file(scene_id, guide, "frames", f"{frame_id}_filled{guide.suffix}")
                current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                first = guide  # what the room pass restores: the capture, or Difix's cleaned version of it
                folder = self.root / "models" / "difix"
                if difix and scanned and difix_module.installed(folder):
                    job.update(text="Cleaning the capture with Difix")
                    try:
                        # guided by the nearest real photo: the first place reference the dialog sends
                        repaired = difix_module.repair(folder, guide, references[0] if references else None, guide.with_name(f"{guide.stem}_difix.png"))
                        kept = self.store.keep_file(scene_id, repaired, "frames", f"{frame_id}_difix{repaired.suffix}")
                        current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                        self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                        first = repaired
                    except Exception as error:  # Difix is a help: without it the restore still runs
                        traceback.print_exc()
                        job.update(text=f"Difix could not run ({str(error)[:120]}); going on without it")
                # With people, two passes: the room with unknown people in place, then only their faces from their pictures.
                split = people["from"] if people and 0 <= int(people["from"]) < len(references) else len(references)
                passes = [(prompt, [str(first), *(str(path) for path in references[:split])], {"denoise": restore_denoise})]
                studio_ready = self._studio_ready(scene_id, frame)  # v235: the people step does the people
                if split < len(references) and not studio_ready:
                    passes.append((str(people["prompt"]).strip(), [None, *(str(path) for path in references[split:])]))


                figures = {"clay": self.store.resolve(scene_id, frame["clay"]), "mask": self.store.resolve(scene_id, frame["mask"]), "paste": True} if frame.get("mask") else None
                picture = self._edit_chain(job, scene_id, frame_id, restore, aspect, passes, 0.0, 0.9 if studio_ready else 1.0, figures, check=guide)
                if studio_ready:
                    picture = self._people_pose_studio(job, scene_id, frame, picture, 0.9, 1.0) or picture
                updated = self.store.add_realistic(scene_id, frame_id, picture, prompt if len(passes) == 1 else f"{prompt}\n\n{passes[1][0]}", steps_from=mark)
                return {"frame": frame_id, "picture": updated["realistic"][-1]}
            if photo is not None and not structure:
                job.update(text="Turning the real photo to the frame's camera")
                turbo = "turbo" in config["anyangle_model"]
                settings = {"model_type": config["anyangle_model"], "prompt": ANYANGLE_PROMPT, "image_mode": 1, "video_prompt_type": "KI",
                            "image_refs": [str(source), str(rgb_copy(photo))], "resolution": QWEN_SIZES.get(aspect, "1920x1088"),
                            # WanGP looks a LoRA up by its name inside the model's LoRA folder, not by a path
                            "activated_loras": [ANYANGLE_LORA["file"]], "loras_multipliers": f"{max(0.3, min(1.6, float(angle_strength))):g}",
                            "num_inference_steps": 8 if turbo else 40, "guidance_scale": 1.0 if turbo else 4.0,
                            "sample_solver": "qwen21_turbo" if turbo else "default"}
                source = next((path for path in self._generate(job, settings, 0.0, 0.5 if references else 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                if source is None:
                    raise RuntimeError("Qwen Image 2.1 made no picture.")
                kept = self.store.keep_file(scene_id, source, "frames", f"{frame_id}_anyangle{source.suffix}")
                current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                if not references:
                    updated = self.store.add_realistic(scene_id, frame_id, source, ANYANGLE_PROMPT, steps_from=mark)
                    return {"frame": frame_id, "picture": updated["realistic"][-1]}
            scanned = any(item.get("type") == "scan" for item in (frame.get("snapshot") or {}).get("objects", []))
            # A room made from photos, its clay in their colours: the capture itself is the colour guide (same camera, no holes).
            snapshot = frame.get("snapshot") or {}
            coloured = not scanned and any(item.get("color") for item in snapshot.get("objects", [])) and (snapshot.get("lighting") or {}).get("photo_colors", True) is not False
            colours = bool(structure and structure.get("scan_colours") and (scanned or coloured))

            def colour_guide(source: Path) -> Path:
                clay = self.store.resolve(scene_id, frame["clay"])
                return scan_colour_guide(clay, source) if scanned else rgb_copy(clay)
            more = bool(references) or colours  # a second pass follows the structure photo
            if structure:
                if structure.get("control") == "lines" and not scanned:
                    # v63: the capture as a line drawing (every object's outline and the clay's edges) instead of the depth map
                    job.update(text="Drawing the structure from the sketch")
                    guide_picture = sketch_guide(self.store.resolve(scene_id, frame["clay"]), self.store.resolve(scene_id, frame["ids"]) if frame.get("ids") else None,
                                                 frame.get("ids_legend") or [], self.store.folder(scene_id) / "frames" / f"{frame_id}_sketch.png")
                    kept_sketch = self.store.keep_file(scene_id, guide_picture, "frames", f"{frame_id}_sketch.png")
                    current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                    self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept_sketch])
                else:
                    job.update(text="Drawing the structure from the depth map")
                    guide_picture = depth_guide(self.store.resolve(scene_id, frame["depth"])) if scanned else rgb_copy(self.store.resolve(scene_id, frame["depth"]))
                settings = {"model_type": config["structure_model"], "prompt": structure["prompt"] + absent_line(structure.get("absent") or []), "image_mode": 1, "video_prompt_type": "V",
                            "image_guide": str(guide_picture),
                            "control_net_weight": structure["strength"],
                            "resolution": Z_IMAGE_SIZES.get(aspect, "1920x1088")}
                source = next((path for path in self._generate(job, settings, 0.0, 0.5 if more else 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
                if source is None:
                    raise RuntimeError("The structure model made no picture.")
                kept = self.store.keep_file(scene_id, source, "frames", f"{frame_id}_structure{source.suffix}")
                current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                if not more:
                    updated = self.store.add_realistic(scene_id, frame_id, source, structure["prompt"], steps_from=mark)
                    return {"frame": frame_id, "picture": updated["realistic"][-1]}
            if structure and structure["pipeline"] == "ideogram" and frame.get("ids") and frame.get("ids_legend"):
                picture = self._ideogram_edit(job, scene_id, frame_id, frame, source, aspect, structure["snapback"], 0.5, 1.0)
                updated = self.store.add_realistic(scene_id, frame_id, picture, "Ideogram 4.6, from the structure photo and each thing's picture", steps_from=mark)
                return {"frame": frame_id, "picture": updated["realistic"][-1]}
            if structure and structure["pipeline"] == "steps":
                # Step by step (v58): only the structure photo (every thing in its place) as a version; the user then paints the things
                # one by one in the review, sees each one and goes back if it is wrong
                updated = self.store.add_realistic(scene_id, frame_id, source, "Step by step: the structure photo\n" + structure["prompt"], steps_from=mark)
                return {"frame": frame_id, "picture": updated["realistic"][-1], "steps": True}
            if structure and structure["pipeline"] == "objects" and structure["model"] != "h3" and frame.get("ids") and frame.get("ids_legend"):
                picture = self._inpaint_objects(job, scene_id, frame_id, frame, source, colour_guide(source) if colours else rgb_copy(self.store.resolve(scene_id, frame["clay"])),
                                                structure["model"], aspect, prompt, 0.5, 0.88, structure["zones"], structure["absent"])
                passes = []
                if structure["coherence"] > 0:
                    passes.append((COHERENCE_PROMPT.format(room=prompt.rstrip(".")) + absent_line(structure["absent"]), [str(picture)], {"denoise": structure["coherence"]}))
                split = people["from"] if people and 0 <= int(people["from"]) < len(references) else len(references)
                if split < len(references) and not self._studio_ready(scene_id, frame):  # v238: the people step does them
                    passes.append((str(people["prompt"]).strip(), [None if passes else str(picture), *(str(path) for path in references[split:])]))
                if passes:
                    job.update(text="Bringing the whole picture together")
                    figures = {"clay": self.store.resolve(scene_id, frame["clay"]), "mask": self.store.resolve(scene_id, frame["mask"]), "paste": False} if frame.get("mask") else None
                    kept = self.store.keep_file(scene_id, picture, "frames", f"{frame_id}_objects_done{picture.suffix}")
                    current = next(item for item in self.store.frames(scene_id) if item["id"] == frame_id)
                    self.store.update_frame(scene_id, frame_id, structures=[*current.get("structures", []), kept])
                    picture = self._edit_chain(job, scene_id, frame_id, structure["model"], aspect, passes, 0.88, 1.0, figures)
                updated = self.store.add_realistic(scene_id, frame_id, picture, "Object by object:\n" + prompt, steps_from=mark)
                return {"frame": frame_id, "picture": updated["realistic"][-1]}
            if structure and structure["pipeline"] == "objects" and not frame.get("ids"):
                job.update(text="This frame was captured before v44: capture it again to work object by object")
            if structure and structure["model"] != "h3" or (restore is None and structure and people):
                # Keep positions, then the chosen model: the look (scan colours, place photos, objects, styles), then the faces.
                split = people["from"] if people and 0 <= int(people["from"]) < len(references) else len(references)
                look_refs = [*([str(colour_guide(source))] if colours else []), *(str(path) for path in references[:split])]
                # Object by object: a close-up of each thing in view, from the room's photos, after the other pictures
                by_object = bool(structure.get("by_object") and coloured and colours and frame.get("ids") and frame.get("ids_legend"))
                crops: dict[str, Path] = {}
                room_prompt = prompt
                if by_object:
                    job.update(text="Finding what is in view, object by object")
                    crops, lines = self._object_closeups(scene_id, frame, structure["model"], 2 + len(look_refs), 10 - 1 - len(look_refs))
                    look_refs += [str(path) for path in crops.values()]
                    room_prompt = "\n".join([prompt, *lines])
                elif structure.get("by_object") and coloured and not frame.get("ids"):
                    job.update(text="This frame was captured before v44: capture it again to work object by object")
                # Locked (v54, default): painted over the structure photo with part of the noise, so nothing can move
                lock = {"denoise": LOCKED_DENOISE} if structure.get("lock", True) and structure["model"] != "h3" else {}
                if lock:
                    room_prompt = room_prompt + "\nKeep <image1> exactly as it is framed: the same camera, walls, windows and every thing in the same place and size; change only how they look."
                passes = [(room_prompt, [str(source), *look_refs], lock)] if look_refs else []
                if split < len(references) and not self._studio_ready(scene_id, frame):  # v238: the people step does them
                    passes.append((str(people["prompt"]).strip(), [str(source) if not passes else None, *(str(path) for path in references[split:])]))
                job.update(text="Painting the realistic frame")
                figures = {"clay": self.store.resolve(scene_id, frame["clay"]), "mask": self.store.resolve(scene_id, frame["mask"]), "paste": False} if frame.get("mask") else None
                repairs = by_object and structure["model"] != "h3" and bool(passes)
                picture = self._edit_chain(job, scene_id, frame_id, structure["model"], aspect, passes, 0.5, 0.8 if repairs else 1.0, figures, check=source)
                if repairs:
                    picture = self._repair_by_object(job, scene_id, frame_id, frame, picture, colour_guide(source), crops, structure["model"], aspect, 0.8, 1.0)
                elif by_object:
                    job.update(text="H3-Image cannot repaint a single object: choose Qwen Image 2.1 for the object-by-object check")
                updated = self.store.add_realistic(scene_id, frame_id, picture, "\n\n".join(text for text, *_ in passes), steps_from=mark)
                return {"frame": frame_id, "picture": updated["realistic"][-1]}
            job.update(text="Painting the realistic frame")
            settings = {"model_type": config["realistic_model"], "prompt": prompt, "image_mode": 1, "video_prompt_type": "KI",
                        "image_refs": [str(source), *([str(colour_guide(source))] if colours else []),
                                       *(str(path) for path in references)], "resolution": H3_IMAGE_SIZES.get(aspect, "5472x3072")}
            picture = next((path for path in self._generate(job, settings, 0.5 if (structure or photo is not None) else 0.0, 1.0) if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
            if picture is None:
                raise RuntimeError("The image model made no picture.")
            updated = self.store.add_realistic(scene_id, frame_id, picture, prompt, steps_from=mark)
            return {"frame": frame_id, "picture": updated["realistic"][-1]}

        # v238: whatever the way the picture was made, the people with a photo are drawn again from it in their figures' poses before it is
        # kept (the «respect the positions» way drew them as in their photos, ignoring the figure's pose)
        inner = work

        def work(job: Job):
            plain = self.store.add_realistic

            def add(sid, fid, picture, *args, **kwargs):
                if sid == scene_id and fid == frame_id:
                    picture = self._people_pose_studio(job, scene_id, frame, Path(picture), 0.92, 1.0) or picture
                return plain(sid, fid, picture, *args, **kwargs)

            self.store.add_realistic = add
            try:
                return inner(job)
            finally:
                del self.store.add_realistic

        return self._start("realistic", scene_id, f"Realistic: {frame.get('label') or frame.get('camera_name') or 'frame'}", work)


__all__ = ["PrevisService", "RevisionConflict", "extract_json", "RECON_MODELS", "H3_IMAGE_SIZES"]
