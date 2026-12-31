"""v302 (the user: «in close shots the facial expressions matter a lot; turning the face, closing the eyes… by prompt is very hard for the
AI»): a face in a realistic picture posed with sliders, by LivePortrait (KwaiVGI, MIT: liveportrait/LICENSE). The picture's own face is
moved: its skin, eyes and wrinkles stay; the head turns a little, the eyes open or close, the brows, the gaze, the lips and the smile move.

The face is found by SCRFD (insightface's detector, det_10g.onnx: its models are for non-commercial use) and its 203 points by
LivePortrait's landmark.onnx; the face crop is posed by LivePortrait's networks and pasted back into the picture with its mask.
The sliders are the ones of LivePortrait's own image retargeting (src/gradio_pipeline.py), with the same ranges."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

# The weights, from LivePortrait's Hugging Face repository (KwaiVGI/LivePortrait), relative to the folder they are kept in
FILES = {
    "appearance_feature_extractor.pth": "liveportrait/base_models/appearance_feature_extractor.pth",
    "motion_extractor.pth": "liveportrait/base_models/motion_extractor.pth",
    "spade_generator.pth": "liveportrait/base_models/spade_generator.pth",
    "warping_module.pth": "liveportrait/base_models/warping_module.pth",
    "stitching_retargeting_module.pth": "liveportrait/retargeting_models/stitching_retargeting_module.pth",
    "landmark.onnx": "liveportrait/landmark.onnx",
    "det_10g.onnx": "insightface/models/buffalo_l/det_10g.onnx",
}
REPO = "https://huggingface.co/KwaiVGI/LivePortrait/resolve/main/"

# name: (low, high, neutral) — LivePortrait's own ranges. "eyes" and "lips" are the open ratios: their neutral is the face's own.
SLIDERS = {
    "pitch": (-15.0, 15.0, 0.0), "yaw": (-25.0, 25.0, 0.0), "roll": (-15.0, 15.0, 0.0),
    "eyes": (0.0, 0.8, None), "lips": (0.0, 0.8, None),
    "smile": (-0.3, 1.3, 0.0), "wink": (0.0, 39.0, 0.0), "eyebrow": (-30.0, 30.0, 0.0),
    "gaze_x": (-30.0, 30.0, 0.0), "gaze_y": (-63.0, 63.0, 0.0),
    "pout": (-0.09, 0.09, 0.0), "purse": (-20.0, 15.0, 0.0), "grin": (0.0, 15.0, 0.0), "open": (-90.0, 120.0, 0.0),
}


def missing(folder: Path) -> list[str]:
    return [name for name in FILES if not (folder / FILES[name]).is_file()]


@dataclass
class Face:
    box: list[float]          # x0, y0, x1, y1 in the picture's pixels
    score: float
    kps: np.ndarray           # the detector's 5 points


@dataclass
class Prepared:
    picture: np.ndarray       # the whole picture, RGB
    crop_m_c2o: np.ndarray
    mask: np.ndarray
    feature: Any
    kp_source: Any
    info: dict
    lmk: np.ndarray
    eyes: float               # the face's own eyes-open ratio
    lips: float               # and lip-open ratio
    still: np.ndarray | None = None  # v337: its crop as LivePortrait repaints it, without moving anything


class FaceEditor:
    def __init__(self, folder: Path, device: str | None = None):
        import onnxruntime
        import torch
        from .liveportrait.config.inference_config import InferenceConfig
        from .liveportrait.live_portrait_wrapper import LivePortraitWrapper
        from .liveportrait.scrfd import SCRFD
        from .liveportrait.utils.human_landmark_runner import LandmarkRunner
        self.folder = Path(folder)
        gone = missing(self.folder)
        if gone:
            raise FileNotFoundError(f"LivePortrait's weights are missing: {', '.join(gone)}")
        cuda = torch.cuda.is_available() if device is None else device.startswith("cuda")
        providers = (["CUDAExecutionProvider", "CPUExecutionProvider"] if cuda and "CUDAExecutionProvider" in onnxruntime.get_available_providers()
                     else ["CPUExecutionProvider"])
        path = lambda name: str(self.folder / FILES[name])
        config = InferenceConfig(checkpoint_F=path("appearance_feature_extractor.pth"), checkpoint_M=path("motion_extractor.pth"),
                                 checkpoint_G=path("spade_generator.pth"), checkpoint_W=path("warping_module.pth"),
                                 checkpoint_S=path("stitching_retargeting_module.pth"), flag_force_cpu=not cuda,
                                 flag_use_half_precision=bool(cuda))
        self.wrapper = LivePortraitWrapper(config)
        self.detector = SCRFD(path("det_10g.onnx"), providers=providers)
        self.detector.prepare(0 if cuda else -1, input_size=(512, 512), det_thresh=0.3)
        self.landmarks = LandmarkRunner(ckpt_path=path("landmark.onnx"), onnx_provider="cuda" if cuda and providers[0].startswith("CUDA") else "cpu")
        self.cache: dict[tuple, Prepared] = {}

    def faces(self, picture: np.ndarray) -> list[Face]:
        """The faces of a picture (RGB), from left to right."""
        import cv2
        boxes, kpss = self.detector.detect(cv2.cvtColor(picture, cv2.COLOR_RGB2BGR), max_num=0, metric="default")
        found = [Face([float(v) for v in boxes[i, :4]], float(boxes[i, 4]), kpss[i]) for i in range(boxes.shape[0])] if kpss is not None else []
        return sorted(found, key=lambda face: face.box[0])

    def prepare(self, picture: np.ndarray, face: Face, key: tuple = ()) -> Prepared:
        """Everything of one face that the sliders do not change, kept for the next move of a slider."""
        if key and key in self.cache:
            return self.cache[key]
        import cv2
        import torch
        from .liveportrait.utils.crop import crop_image, prepare_paste_back
        from .liveportrait.utils.retargeting_utils import calc_eye_close_ratio, calc_lip_close_ratio
        lmk = self.landmarks.run(picture, np.asarray(face.kps, np.float32))  # 203 points, from the detector's 5
        lmk = self.landmarks.run(picture, lmk)                                # once more, from a crop round those
        crop = crop_image(picture, lmk, dsize=512, scale=2.3, vx_ratio=0.0, vy_ratio=-0.125, flag_do_rot=True)
        small = cv2.resize(crop["img_crop"], (256, 256), interpolation=cv2.INTER_AREA)
        source = self.wrapper.prepare_source(small)
        with torch.no_grad():
            info = self.wrapper.get_kp_info(source)
            feature = self.wrapper.extract_feature_3d(source)
            kp_source = self.wrapper.transform_keypoint(info)
        mask = prepare_paste_back(self.wrapper.inference_cfg.mask_crop, crop["M_c2o"], dsize=(picture.shape[1], picture.shape[0]))
        prepared = Prepared(picture=picture, crop_m_c2o=crop["M_c2o"], mask=mask, feature=feature, kp_source=kp_source, info=info, lmk=lmk,
                            eyes=round(float(calc_eye_close_ratio(lmk[None]).mean()), 3), lips=round(float(calc_lip_close_ratio(lmk[None])[0][0]), 3))
        if key:
            if len(self.cache) > 6:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = prepared
        return prepared

    def read_motion(self, crops: list[np.ndarray]) -> dict[str, np.ndarray]:
        """v320: how an acting face moves: its rotation and expression in every picture (256×256, RGB, the face in the middle)."""
        import torch
        from .liveportrait.utils.camera import get_rotation_matrix
        turns, faces = [], []
        with torch.no_grad():
            for start in range(0, len(crops), 16):
                several = torch.from_numpy(np.stack(crops[start:start + 16]).astype(np.float32) / 255.0).permute(0, 3, 1, 2)
                info = self.wrapper.get_kp_info(several.to(self.wrapper.device))
                turns.append(get_rotation_matrix(info["pitch"], info["yaw"], info["roll"]).float().cpu().numpy())
                faces.append(info["exp"].float().cpu().numpy())
        return {"turn": np.concatenate(turns), "face": np.concatenate(faces)}

    def act(self, prepared: Prepared, motion: dict[str, np.ndarray], index: int, rest: int, strength: float = 1.0, head: bool = True) -> np.ndarray:
        """The picture's face as the actor's in picture `index`, counted from the actor at rest (LivePortrait's relative motion)."""
        import torch
        from .liveportrait.utils.camera import get_rotation_matrix
        from .liveportrait.utils.crop import paste_back
        wrapper, device, info = self.wrapper, self.wrapper.device, prepared.info
        with torch.no_grad():
            turn = get_rotation_matrix(info["pitch"], info["yaw"], info["roll"]).to(device).float()
            if head:
                now, still = (torch.from_numpy(motion["turn"][i:i + 1]).to(device) for i in (index, rest))
                turn = (now @ still.permute(0, 2, 1)) @ turn
            moved = torch.from_numpy(motion["face"][index:index + 1] - motion["face"][rest:rest + 1]).to(device)
            x_s = prepared.kp_source.to(device)
            x_d = info["scale"].to(device) * (info["kp"].to(device) @ turn + info["exp"].to(device) + strength * moved) + info["t"].to(device)
            if prepared.lips >= 0.03:  # a photo with the mouth open: closed first, or the actor's words open it twice
                x_d = x_d + wrapper.retarget_lip(x_s, wrapper.calc_combined_lip_ratio([0.0], prepared.lmk))
            x_d = wrapper.stitching(x_s, x_d)
            face = wrapper.parse_output(wrapper.warp_decode(prepared.feature, x_s, x_d)["out"])[0]
        return paste_back(face, prepared.crop_m_c2o, prepared.picture, prepared.mask)

    def edit(self, prepared: Prepared, values: dict[str, float]) -> np.ndarray:
        """The whole picture with that face posed by the sliders (as LivePortrait's execute_image_retargeting does)."""
        from .liveportrait.utils.crop import paste_back
        return paste_back(self.pose(prepared, values), prepared.crop_m_c2o, prepared.picture, prepared.mask)

    def edit_sharp(self, prepared: Prepared, values: dict[str, float]) -> np.ndarray:
        """v337: the same, at the photo's own quality: LivePortrait's face (512 pixels) only says where each thing goes."""
        if prepared.still is None:
            prepared.still = self.pose(prepared, {})
        return keep_detail(prepared.picture, prepared.crop_m_c2o, prepared.mask, prepared.still, self.pose(prepared, values))

    def pose(self, prepared: Prepared, values: dict[str, float]) -> np.ndarray:
        """The face's crop (512×512, RGB) posed by the sliders."""
        import torch
        from .liveportrait.utils.camera import get_rotation_matrix
        value = {name: float(values.get(name, SLIDERS[name][2] if SLIDERS[name][2] is not None else
                                        (prepared.eyes if name == "eyes" else prepared.lips))) for name in SLIDERS}
        for name, (low, high, _) in SLIDERS.items():
            if name in values:  # the face's own eyes and lips stay as they are, even past the sliders' ends
                value[name] = min(high, max(low, value[name]))
        wrapper, device = self.wrapper, self.wrapper.device
        info = prepared.info
        with torch.no_grad():
            r_s = get_rotation_matrix(info["pitch"], info["yaw"], info["roll"])
            r_d = get_rotation_matrix(info["pitch"] + value["pitch"], info["yaw"] + value["yaw"], info["roll"] + value["roll"])
            x_s = prepared.kp_source.to(device)
            delta = info["exp"].clone().to(device)
            r_new = (r_d.to(device) @ r_s.to(device).permute(0, 2, 1)) @ r_s.to(device)
            delta = shape_face(delta, value)
            x_d = info["scale"].to(device) * (info["kp"].to(device) @ r_new + delta) + info["t"].to(device)
            if abs(value["eyes"] - prepared.eyes) > 1e-3:
                x_d = x_d + wrapper.retarget_eye(x_s, wrapper.calc_combined_eye_ratio([[value["eyes"]]], prepared.lmk))
            if abs(value["lips"] - prepared.lips) > 1e-3:
                x_d = x_d + wrapper.retarget_lip(x_s, wrapper.calc_combined_lip_ratio([[value["lips"]]], prepared.lmk))
            x_d = wrapper.stitching(x_s, x_d)
            out = wrapper.warp_decode(prepared.feature, x_s, x_d)
            return wrapper.parse_output(out["out"])[0]


def keep_detail(picture: np.ndarray, m_c2o: np.ndarray, mask: np.ndarray, still: np.ndarray, posed: np.ndarray) -> np.ndarray:
    """v337 (the user: «and save the picture with the same quality»): the photo's own pixels moved as LivePortrait moved its face.
    still, posed: LivePortrait's crop (RGB) at rest and with the sliders, both as soft as each other: the movement between them is
    measured and given to the photo. Only what was hidden and now shows (a piece of iris, of the white of the eye) is taken from
    LivePortrait; what does not move is not touched at all."""
    import cv2
    side = still.shape[0]
    height, width = picture.shape[:2]
    m = np.asarray(m_c2o, np.float64)[:2]
    grey = lambda image: cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    flow_maker = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    flow_maker.setFinestScale(0)
    flow_maker.setPatchSize(8)
    flow_maker.setPatchStride(2)
    flow = flow_maker.calc(grey(posed), grey(still), None)  # posed(p) = still(p + flow)
    ys, xs = np.mgrid[0:side, 0:side].astype(np.float32)
    moved = cv2.remap(still, xs + flow[..., 0], ys + flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    gap = lambda a, b: np.abs(a.astype(np.float32) - b.astype(np.float32)).max(axis=2)
    step = lambda value, low, high: np.clip((value - low) / (high - low), 0, 1)
    trust = 1 - step(cv2.GaussianBlur(gap(moved, posed), (0, 0), 1.0), 7, 18)
    change = np.maximum(step(np.hypot(flow[..., 0], flow[..., 1]), 0.35, 0.9) * step(cv2.GaussianBlur(gap(still, posed), (0, 0), 2.0), 1.0, 3.0),
                        step(gap(still, posed), 5, 12))
    change = np.clip(cv2.GaussianBlur(cv2.dilate(change, np.ones((5, 5), np.uint8)), (0, 0), 2.0), 0, 1)
    # only the part of the photo the face's crop covers
    corners = np.array([[0, 0, 1], [side, 0, 1], [0, side, 1], [side, side, 1]], np.float64) @ m.T
    x0, y0 = np.maximum(np.floor(corners.min(axis=0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(corners.max(axis=0)).astype(int), [width, height])
    result = picture.copy()
    if x1 <= x0 or y1 <= y0:
        return result
    here = m.copy()
    here[:, 2] -= [x0, y0]
    size = (int(x1 - x0), int(y1 - y0))
    put = lambda image, how=cv2.INTER_LINEAR: cv2.warpAffine(image, here, size, flags=how, borderMode=cv2.BORDER_REPLICATE)
    own = picture[y0:y1, x0:x1].astype(np.float32)
    turned = put(flow @ here[:, :2].T.astype(np.float32))  # the movement, in the photo's pixels and directions
    ys, xs = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    shifted = cv2.remap(own, xs + turned[..., 0], ys + turned[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    # LivePortrait repaints the colours a little: what is taken from it gets the photo's own
    to_crop = cv2.invertAffineTransform(here)
    small = cv2.warpAffine(own, to_crop, (side, side), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    tint = cv2.GaussianBlur(small - still.astype(np.float32), (0, 0), 12)
    painted = put(np.clip(posed.astype(np.float32) + tint, 0, 255), cv2.INTER_CUBIC)
    trust, change = put(trust.astype(np.float32))[..., None], put(change.astype(np.float32))[..., None]
    soft = mask[y0:y1, x0:x1].astype(np.float32)
    weight = change * (soft if soft.ndim == 3 else soft[..., None])
    mixed = own * (1 - weight) + (shifted * trust + painted * (1 - trust)) * weight
    result[y0:y1, x0:x1] = np.where(weight > 0.004, np.clip(mixed + 0.5, 0, 255), own).astype(np.uint8)
    return result


# v320 (the user: «it is hard to know how that face will look on the real photo»): the person's photo makes the figure's face
PRESETS = {"smile": {"smile": 0.55}, "grin": {"smile": 0.9, "grin": 6}, "laugh": {"smile": 1.0, "grin": 5, "open": 35}, "surprise": {"eyebrow": 18, "eyes": 0.45, "open": 45},
           "pucker": {"pout": 0.06, "purse": 10}, "frown": {"eyebrow": -18}, "sad": {"smile": -0.3, "eyebrow": -8}, "angry": {"eyebrow": -24, "smile": -0.2},
           "squint": {"eyes": 0.16}, "raise": {"eyebrow": 22}, "closed": {"eyes": 0}, "scrunch": {"eyebrow": -12, "eyes": 0.2}}  # as app.js's FACE_PRESETS


def values_of(shape: dict[str, float], eyes: float, lips: float) -> dict[str, float]:
    """GNM's expressions (OpenXR names, 0..1) as the sliders' values, for a face whose own open ratios are `eyes` and `lips`. The two
    sides are one here; the head is not moved."""
    get = lambda name: float(shape.get(name) or 0.0)
    both = lambda name: (get(f"{name}_l") + get(f"{name}_r")) / 2
    four = lambda name: sum(get(f"{name}_{part}") for part in ("lb", "lt", "rb", "rt")) / 4
    values: dict[str, float] = {}
    closed, wide = both("eyes_closed"), both("upper_lid_raiser")
    open_eyes = eyes * (1 - min(1.0, closed)) * (1 - 0.35 * both("lid_tightener")) + 0.12 * wide
    if abs(open_eyes - eyes) > 0.01:
        values["eyes"] = open_eyes
    jaw = max(0.0, get("jaw_drop") - 0.6 * get("lips_toward"))
    if jaw > 0.02:
        values["lips"] = lips + 0.55 * jaw
    elif both("lip_pressor") > 0.3:
        values["lips"] = 0.0
    values["smile"] = 1.1 * both("lip_corner_puller") - 0.3 * both("lip_corner_depressor")
    values["grin"] = 8 * max(both("upper_lip_raiser"), 0.6 * max(0.0, both("lip_corner_puller") - 0.5))
    values["eyebrow"] = 26 * max(both("inner_brow_raiser"), both("outer_brow_raiser")) - 26 * both("brow_lowerer")
    pucker = max(both("lip_pucker"), four("lip_funneler"))
    values["pout"], values["purse"] = 0.07 * pucker, 10 * both("lip_pucker")
    # a keypoint moved towards +x goes to the picture's right: the person's left
    values["gaze_x"] = 28 * (both("eyes_look_left") - both("eyes_look_right"))
    values["gaze_y"] = 35 * (both("eyes_look_up") - both("eyes_look_down"))
    return {name: round(min(SLIDERS[name][1], max(SLIDERS[name][0], value)), 4) for name, value in values.items() if abs(value) > 1e-3 or name in ("eyes", "lips")}


def shape_face(delta, value: dict[str, float]):
    """The expression sliders on LivePortrait's 21 implicit keypoints, as its GradioPipeline.update_delta_new_* (MIT) move them."""
    x, y = value["gaze_x"], value["gaze_y"]
    if x or y:
        if x > 0:
            delta[0, 11, 0] += x * 0.0007
            delta[0, 15, 0] += x * 0.001
        else:
            delta[0, 11, 0] += x * 0.001
            delta[0, 15, 0] += x * 0.0007
        delta[0, 11, 1] += y * -0.001
        delta[0, 15, 1] += y * -0.001
        blink = -y / 2.0
        delta[0, 11, 1] += blink * -0.001
        delta[0, 13, 1] += blink * 0.0003
        delta[0, 15, 1] += blink * -0.001
        delta[0, 16, 1] += blink * 0.0003
    smile = value["smile"]
    if smile:
        for joint, axis, step in ((20, 1, -0.01), (14, 1, -0.02), (17, 1, 0.0065), (17, 2, 0.003), (13, 1, -0.00275), (16, 1, -0.00275),
                                  (3, 1, -0.0035), (7, 1, -0.0035)):
            delta[0, joint, axis] += smile * step
    wink = value["wink"]
    if wink:
        for joint, axis, step in ((11, 1, 0.001), (13, 1, -0.0003), (17, 0, 0.0003), (17, 1, 0.0003), (3, 1, -0.0003)):
            delta[0, joint, axis] += wink * step
    brow = value["eyebrow"]
    if brow > 0:
        delta[0, 1, 1] += brow * 0.001
        delta[0, 2, 1] += brow * -0.001
    elif brow < 0:
        delta[0, 1, 0] += brow * -0.001
        delta[0, 2, 0] += brow * 0.001
        delta[0, 1, 1] += brow * 0.0003
        delta[0, 2, 1] += brow * -0.0003
    if value["pout"]:
        delta[0, 19, 0] += value["pout"]
    if value["purse"]:
        for joint, axis, step in ((14, 1, 0.001), (3, 1, -0.0005), (7, 1, -0.0005), (17, 2, -0.0005)):
            delta[0, joint, axis] += value["purse"] * step
    if value["grin"]:
        for joint, axis, step in ((20, 2, -0.001), (20, 1, -0.001), (14, 1, -0.001)):
            delta[0, joint, axis] += value["grin"] * step
    if value["open"]:
        for joint, axis, step in ((19, 1, 0.001), (19, 2, 0.0001), (17, 1, -0.0001)):
            delta[0, joint, axis] += value["open"] * step
    return delta
