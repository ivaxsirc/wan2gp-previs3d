"""v224: a figure's pose from a photo. SAM 3D Body (WanGP 24) gives each person's 70 landmarks in 3D ("mhr70": the body, the feet,
the hands and the neck); this turns them into the mannequin's joint rotations (figure.js: Euler XYZ in degrees, every joint at rest
lined up with the body, limbs pointing down, feet forwards), so the mannequin, the realistic body and its clothes take that pose.

Each bone is turned the shortest way from its rest direction to the direction it has in the photo; the upper arm and the thigh are
then twisted about themselves so that the elbow and the knee bend the only way they can (about their own X). The whole body keeps the
pose but faces the figure's own way: the turn of the hips about the vertical is given apart (`yaw`), for placing a group."""
from __future__ import annotations

import math
from typing import Any

import numpy as np

# mhr70 landmarks (sam-3d-body, metadata/mhr70.py)
NOSE, L_EYE, R_EYE, L_EAR, R_EAR = 0, 1, 2, 3, 4
L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = range(5, 15)
L_BIG_TOE, L_SMALL_TOE, L_HEEL, R_BIG_TOE, R_SMALL_TOE, R_HEEL = range(15, 21)
R_WRIST, L_WRIST, NECK = 41, 62, 69
# knuckles (the "third joint" of a finger is the one on the palm)
R_INDEX, R_MIDDLE, R_PINKY = 28, 32, 40
L_INDEX, L_MIDDLE, L_PINKY = 49, 53, 61

DOWN, UP, FORWARD = np.array([0.0, -1.0, 0.0]), np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else v * 0.0


def _frame(x: np.ndarray, up: np.ndarray) -> np.ndarray:
    """A rotation whose X is `x` and whose Y is as close to `up` as can be (columns X, Y, Z = X × Y)."""
    x = _unit(x)
    y = _unit(up - x * float(np.dot(up, x)))
    return np.column_stack([x, y, np.cross(x, y)])


def _between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The shortest rotation taking direction a to direction b."""
    a, b = _unit(a), _unit(b)
    axis = np.cross(a, b)
    s, c = float(np.linalg.norm(axis)), float(np.dot(a, b))
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        other = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 0.0, 1.0])
        return _axis_angle(_unit(np.cross(a, other)), math.pi)
    return _axis_angle(axis / s, math.atan2(s, c))


def _axis_angle(axis: np.ndarray, angle: float) -> np.ndarray:
    x, y, z = _unit(axis)
    c, s, t = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y],
                     [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
                     [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])


def _slerp(a: np.ndarray, b: np.ndarray, f: float) -> np.ndarray:
    delta = a.T @ b
    angle = math.acos(max(-1.0, min(1.0, (np.trace(delta) - 1) / 2)))
    if angle < 1e-6:
        return a
    axis = np.array([delta[2, 1] - delta[1, 2], delta[0, 2] - delta[2, 0], delta[1, 0] - delta[0, 1]])
    return a @ _axis_angle(axis, angle * f)


def euler_xyz(m: np.ndarray) -> list[float]:
    """three.js's Euler 'XYZ' of a rotation, in degrees, rounded to a tenth."""
    y = math.asin(max(-1.0, min(1.0, m[0, 2])))
    if abs(m[0, 2]) < 0.9999:
        x, z = math.atan2(-m[1, 2], m[2, 2]), math.atan2(-m[0, 1], m[0, 0])
    else:
        x, z = math.atan2(m[2, 1], m[1, 1]), 0.0
    return [round(math.degrees(value), 1) + 0.0 for value in (x, y, z)]


def matrix_xyz(angles: list[float]) -> np.ndarray:
    x, y, z = (math.radians(value) for value in angles)
    return _axis_angle(np.array([1.0, 0, 0]), x) @ _axis_angle(np.array([0, 1.0, 0]), y) @ _axis_angle(np.array([0, 0, 1.0]), z)


def _twisted(parent: np.ndarray, rest: np.ndarray, direction: np.ndarray, child: np.ndarray | None, bend_sign: float) -> np.ndarray:
    """The local rotation of a joint whose bone (rest direction `rest`) must point along `direction` (world), twisted about the bone
    so that the next bone (world direction `child`) bends about the joint's own X, forwards (bend_sign +1, an elbow) or backwards (-1, a
    knee). Without a clear bend the shortest turn is kept."""
    local_dir = parent.T @ direction
    turn = _between(rest, local_dir)
    if child is None:
        return turn
    world = parent @ turn
    child_local = world.T @ child  # the next bone, seen from this joint once turned
    sideways = np.array([child_local[0], 0.0, child_local[2]])
    if np.linalg.norm(sideways) < 0.17:  # nearly straight: the twist cannot be seen
        return turn
    # turn about the bone (local Y) so the next bone goes to +Z (forwards) or -Z
    angle = math.atan2(child_local[0] * bend_sign, child_local[2] * bend_sign)
    return turn @ _axis_angle(np.array([0.0, 1.0, 0.0]), angle)


def joints_from_landmarks(points: list[list[float]] | np.ndarray, *, keep_turn: bool = False) -> dict[str, Any]:
    """SAM 3D Body's `keypoints_3d_m` of one person (X right, Y down, Z away from the camera) → {"joints": {name: [x, y, z]}, "yaw": deg,
    "height": m}. The figure faces +Z with its left on +X: a person facing the camera already does, once Y and Z are turned round."""
    p = np.asarray(points, dtype=float)[:, :3] * np.array([1.0, -1.0, -1.0])
    mid = lambda a, b: (p[a] + p[b]) / 2  # noqa: E731
    hips_mid, shoulders_mid = mid(L_HIP, R_HIP), mid(L_SHOULDER, R_SHOULDER)
    neck = p[NECK] if np.isfinite(p[NECK]).all() else shoulders_mid
    pelvis = _frame(p[L_HIP] - p[R_HIP], neck - hips_mid)
    if abs(pelvis[1, 2]) < 0.7:  # where the hips face, about the vertical
        yaw = math.degrees(math.atan2(pelvis[0, 2], pelvis[2, 2]))
    else:  # lying face up or down: where the head points (a body lying face up, unturned, has its head towards -Z)
        sign = 1 if pelvis[1, 2] > 0 else -1
        yaw = math.degrees(math.atan2(-pelvis[0, 1] * sign, -pelvis[2, 1] * sign))
    if not keep_turn:  # the figure faces its own way: the photo gives the pose, not the direction
        unturn = _axis_angle(UP, -math.radians(yaw))
        p = (unturn @ p.T).T
        hips_mid, shoulders_mid, neck = unturn @ hips_mid, unturn @ shoulders_mid, unturn @ neck
        pelvis = unturn @ pelvis
    chest = _frame(p[L_SHOULDER] - p[R_SHOULDER], neck - hips_mid)
    # the head: ears across, the nose forwards (in a level head the nose sits a little below the ears: some 12 degrees)
    ears = mid(L_EAR, R_EAR)
    across = _unit(p[L_EAR] - p[R_EAR])
    lift = _unit(np.cross(_unit(p[NOSE] - ears), across))
    head = np.column_stack([across, lift, np.cross(across, lift)])
    head = head @ _axis_angle(np.array([1.0, 0, 0]), math.radians(-12))
    world = {"root": pelvis, "hips": pelvis, "spine": _slerp(pelvis, chest, 0.5), "chest": chest}
    world["neck"] = _slerp(chest, head, 0.5)
    world["head"] = head
    local = {"root": pelvis, "hips": np.eye(3), "spine": world["hips"].T @ world["spine"], "chest": world["spine"].T @ world["chest"],
             "neck": world["chest"].T @ world["neck"], "head": world["neck"].T @ world["head"]}
    for side, (shoulder, elbow, wrist, index, middle, pinky, hip, knee, ankle, toe, small, heel) in {
            "l": (L_SHOULDER, L_ELBOW, L_WRIST, L_INDEX, L_MIDDLE, L_PINKY, L_HIP, L_KNEE, L_ANKLE, L_BIG_TOE, L_SMALL_TOE, L_HEEL),
            "r": (R_SHOULDER, R_ELBOW, R_WRIST, R_INDEX, R_MIDDLE, R_PINKY, R_HIP, R_KNEE, R_ANKLE, R_BIG_TOE, R_SMALL_TOE, R_HEEL)}.items():
        upper, lower = p[elbow] - p[shoulder], p[wrist] - p[elbow]
        hand = p[middle] - p[wrist]
        local[f"{side}_shoulder"] = _twisted(world["chest"], DOWN, upper, lower, +1)
        world[f"{side}_shoulder"] = world["chest"] @ local[f"{side}_shoulder"]
        local[f"{side}_elbow"] = _between(DOWN, world[f"{side}_shoulder"].T @ lower)
        world[f"{side}_elbow"] = world[f"{side}_shoulder"] @ local[f"{side}_elbow"]
        if np.linalg.norm(hand) > 0.02:  # the hand: towards its knuckles, the thumb side (index) to the front
            y = -_unit(hand)
            z = _unit((p[index] - p[pinky]) - y * float(np.dot(p[index] - p[pinky], y)))
            target = np.column_stack([np.cross(y, z), y, z])
            local[f"{side}_wrist"] = world[f"{side}_elbow"].T @ target
        else:
            local[f"{side}_wrist"] = np.eye(3)
        thigh, shin = p[knee] - p[hip], p[ankle] - p[knee]
        foot = (p[toe] + p[small]) / 2 - p[heel]
        local[f"{side}_hip"] = _twisted(world["hips"], DOWN, thigh, shin, -1)
        straight = np.linalg.norm(np.cross(_unit(thigh), _unit(shin))) < 0.17
        if straight and np.linalg.norm(foot) > 0.03:  # a straight leg turns with its foot
            turned = world["hips"] @ local[f"{side}_hip"]
            f = turned.T @ foot
            local[f"{side}_hip"] = local[f"{side}_hip"] @ _axis_angle(UP, math.atan2(f[0], f[2]))
        world[f"{side}_hip"] = world["hips"] @ local[f"{side}_hip"]
        local[f"{side}_knee"] = _between(DOWN, world[f"{side}_hip"].T @ shin)
        world[f"{side}_knee"] = world[f"{side}_hip"] @ local[f"{side}_knee"]
        local[f"{side}_ankle"] = _between(FORWARD, world[f"{side}_knee"].T @ foot) if np.linalg.norm(foot) > 0.03 else np.eye(3)
    joints = {name: euler_xyz(rotation) for name, rotation in local.items()}
    # the standing height, from the lengths of the bones (not from the pose: a kneeling person is as tall as a standing one).
    # Hip to ankle is some 49% of it, hip to the base of the neck some 30%.
    length = lambda a, b: float(np.linalg.norm(p[a] - p[b]))  # noqa: E731
    leg = (length(L_HIP, L_KNEE) + length(L_KNEE, L_ANKLE) + length(R_HIP, R_KNEE) + length(R_KNEE, R_ANKLE)) / 2
    trunk = float(np.linalg.norm(neck - hips_mid))
    return {"joints": joints, "yaw": round(yaw, 1), "height": round((leg + trunk) / 0.79, 2)}


def people_from_pose(data: dict[str, Any], *, keep_turn: bool = False) -> list[dict[str, Any]]:
    """Every person of a `_pose.json`, left to right in the photo, with its pose and where it stands: x (right) and z (towards the
    camera) in metres, from the camera's own estimate (relative)."""
    people = []
    for person in data.get("people") or []:
        points = person.get("keypoints_3d_m")
        if not points or len(points) < 70:
            continue
        pose = joints_from_landmarks(points, keep_turn=keep_turn)
        t = [float(value) for value in (person.get("translation_m") or [0, 0, 0])[:3]]
        body = np.asarray(points, dtype=float)
        feet = (body[L_ANKLE] + body[R_ANKLE]) / 2 + np.asarray(t)
        pose.update({"x": round(float(feet[0]), 3), "z": round(-float(feet[2]), 3), "box": person.get("bbox_xyxy")})
        people.append(pose)
    people.sort(key=lambda item: (item.get("box") or [0])[0])
    return people
