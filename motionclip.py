"""v314: a figure moving like a person in a video. SAM 3D Body (bodypose.py) reads one still at a time, so the readings shake and there are only
some a second; here they become a motion: the shaking taken out, every frame filled in, the lean of the camera removed, and the way the person
goes over the floor worked out from the foot that stands on it (a single camera sees distance badly, but a standing foot does not move).

The motion: {"fps", "count", "joints": {name: [[x, y, z]...]}, "turn": [degrees...], "way": [[x, z]...], "lift": [metres...]}. Turn and way are
from its first frame, in the figure's own space (it starts facing +Z)."""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from . import bodypose
from .bodypose import (L_ANKLE, L_BIG_TOE, L_HEEL, L_HIP, L_KNEE, L_SHOULDER, L_SMALL_TOE, NECK, R_ANKLE, R_BIG_TOE, R_HEEL, R_HIP, R_KNEE, R_SHOULDER, R_SMALL_TOE)

FPS = 24
SOLES = (L_HEEL, L_BIG_TOE, L_SMALL_TOE, R_HEEL, R_BIG_TOE, R_SMALL_TOE)


def _fill(values: np.ndarray, known: np.ndarray, at: np.ndarray, times: np.ndarray) -> np.ndarray:
    """The readings at every time, by a curve through them (monotone where they stop: it never goes past a reading and back)."""
    t, v = at[known], values[known]
    if len(t) == 1:
        return np.repeat(v, len(times), axis=0)
    step = np.diff(t)[:, None]
    slope = np.diff(v, axis=0) / step
    tangent = np.concatenate([slope[:1], (slope[:-1] + slope[1:]) / 2, slope[-1:]])
    # a joint that stops or turns back there: no overshoot
    flat = np.concatenate([np.zeros_like(slope[:1], dtype=bool), slope[:-1] * slope[1:] <= 0, np.zeros_like(slope[:1], dtype=bool)])
    tangent = np.where(flat, 0.0, tangent)
    index = np.clip(np.searchsorted(t, times, side="right") - 1, 0, len(t) - 2)
    h = (t[index + 1] - t[index])[:, None]
    s = np.clip((times - t[index]) / h[:, 0], 0, 1)[:, None]
    return ((2 * s**3 - 3 * s**2 + 1) * v[index] + (s**3 - 2 * s**2 + s) * h * tangent[index]
            + (-2 * s**3 + 3 * s**2) * v[index + 1] + (s**3 - s**2) * h * tangent[index + 1])


def _smooth(values: np.ndarray, seconds: float, rate: float) -> np.ndarray:
    """A gaussian over time; the ends are mirrored through themselves, so a movement does not slow down at them."""
    sigma = seconds * rate
    if sigma < 0.3 or len(values) < 3:
        return values
    reach = min(len(values) - 1, max(1, int(math.ceil(3 * sigma))))
    kernel = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    padded = np.concatenate([2 * values[:1] - values[reach:0:-1], values, 2 * values[-1:] - values[-2:-reach - 2:-1]])
    return np.stack([np.convolve(column, kernel, mode="valid") for column in padded.reshape(len(padded), -1).T], axis=1).reshape(values.shape)


def _without_jumps(points: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Which readings to keep: one that is far from both of its neighbours, while they agree, is a wrong one (left taken for right...)."""
    keep = known.copy()
    order = np.flatnonzero(known)
    body = [L_SHOULDER, R_SHOULDER, L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE]
    away = lambda a, b: float(np.linalg.norm(points[a][body] - points[b][body], axis=1).mean())  # noqa: E731
    for before, here, after in zip(order, order[1:], order[2:]):
        if keep[before] and min(away(before, here), away(here, after)) > max(0.25, 2.5 * away(before, after)):
            keep[here] = False
    return keep


def _lean(p: np.ndarray) -> float:
    """The camera's own tilt, in radians about X: over the moments the person stands, their trunk and legs are upright on average."""
    hips, neck = (p[:, L_HIP] + p[:, R_HIP]) / 2, p[:, NECK]
    ankles = (p[:, L_ANKLE] + p[:, R_ANKLE]) / 2
    up = neck - ankles
    long = np.linalg.norm(neck - hips, axis=1) + np.linalg.norm(hips - ankles, axis=1)
    standing = (np.linalg.norm(up, axis=1) > 0.93 * long) & (up[:, 1] > 0.75 * np.linalg.norm(up, axis=1))
    if standing.sum() < max(3, 0.1 * len(p)):
        return 0.0
    return float(np.clip(np.median(np.arctan2(up[standing, 2], up[standing, 1])), -math.radians(25), math.radians(25)))


def _travel(p: np.ndarray, camera: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    """How the hips go over the floor (x, z) and how high the feet are off it, frame by frame. p: the body about its own middle, upright."""
    count = len(p)
    soles = p[:, SOLES]
    low = soles[:, :, 1].min(axis=1)
    lift = np.zeros(count)
    if camera is not None and count > 8:
        # the lowest sole in the camera's space against the floor (a straight line of it over the distance): well above it is a jump
        height = camera[:, 1] + low
        A = np.column_stack([np.ones(count), camera[:, 0], camera[:, 2]])
        near = np.ones(count, dtype=bool)
        for _ in range(6):
            spread = np.linalg.matrix_rank(A[near])
            fit = np.linalg.lstsq(A[near], height[near], rcond=None)[0] if spread == 3 and near.sum() > 8 else np.array([np.median(height[near]), 0, 0])
            rest = height - A @ fit
            near = rest < np.quantile(rest, 0.6)
            if near.sum() < 5:
                break
        rest = _smooth((height - A @ fit)[:, None], 0.05, FPS)[:, 0]
        lift = np.where(rest > 0.09, rest, 0.0)
        # a jump goes up and comes down within a second and a bit; anything longer is the camera's bad eye for distance
        start = None
        for index in range(count + 1):
            if index < count and lift[index] > 0:
                start = index if start is None else start
            elif start is not None:
                if index - start > 1.3 * FPS or index - start < 3 or start == 0 or index == count:
                    lift[start:index] = 0
                start = None
    steps = np.zeros((count, 2))
    for turn in range(4):
        # the first time with only the heights to tell the standing foot; then knowing about how fast and where the person goes, the foot
        # that swings low over the floor (it goes forwards, faster than the body) is no longer taken for it
        expected = _smooth(steps, 0.3 if turn < 3 else 0.15, FPS) if turn else None
        going = np.zeros(2)
        for index in range(1, count):
            if lift[index] > 0:  # in the air: it goes on as it went
                steps[index] = going
                continue
            high = np.maximum(soles[index, :, 1] - soles[index, :, 1].min(), soles[index - 1, :, 1] - soles[index - 1, :, 1].min())
            weight = np.exp(-(high / (0.025 if turn == 0 else 0.05)) ** 2)  # the soles on the floor, by how close to it they are
            moved = -(soles[index] - soles[index - 1])[:, [0, 2]]
            if turn == 0:  # the one that goes back under the body carries it: of two feet at a height, the slower is not better
                middle = (weight[:, None] * moved).sum(axis=0) / weight.sum()
            else:
                ahead = expected[index]
                pace = float(np.linalg.norm(ahead))
                along = moved @ (ahead / pace) if pace > 0.004 else np.zeros(len(moved))
                weight = weight * (1 / (1 + np.exp(-(along - 0.25 * pace) / 0.006)) if pace > 0.004 else 1) + 1e-6
                middle = (weight[:, None] * moved).sum(axis=0) / weight.sum()
            for _ in range(3):  # of those, the ones that move together
                fit = weight * np.exp(-(np.linalg.norm(moved - middle, axis=1) / 0.02) ** 2) + 1e-9
                middle = (fit[:, None] * moved).sum(axis=0) / fit.sum()
            size = float(np.linalg.norm(middle))
            if size > 10.0 / FPS:
                middle = middle * (10.0 / FPS / size)
            going = 0.6 * going + 0.4 * middle
            steps[index] = middle
    way = np.cumsum(steps, axis=0)
    return _smooth(way, 0.06, FPS), _smooth(lift[:, None], 0.03, FPS)[:, 0].clip(0)


def make(readings: list[dict[str, Any] | None], rate: float, *, travel: bool = True, calm: float = 1.0) -> dict[str, Any]:
    """readings: for each still, SAM 3D Body's person ({"keypoints_3d_m", "translation_m"}) or None where nobody was found; rate: stills a second.
    calm: how much the shaking is taken out (1 as usual, 0 not at all)."""
    known = np.array([bool(item and len(item.get("keypoints_3d_m") or []) >= 70) for item in readings])
    if known.sum() < 2:
        raise ValueError("The person was found in too few moments of the video.")
    points = np.zeros((len(readings), 70, 3))
    camera = np.zeros((len(readings), 3))
    for index in np.flatnonzero(known):
        points[index] = np.asarray(readings[index]["keypoints_3d_m"], dtype=float)[:70, :3]
        camera[index] = np.asarray(readings[index].get("translation_m") or [0, 0, 0], dtype=float)[:3]
    turned = np.array([1.0, -1.0, -1.0])
    points, camera = points * turned, camera * turned
    known = _without_jumps(points, known)
    at = np.arange(len(readings)) / rate
    first, last = np.flatnonzero(known)[[0, -1]]
    times = np.arange(at[first], at[last] + 1e-6, 1.0 / FPS)
    p = _fill(points.reshape(len(points), -1), known, at, times).reshape(len(times), 70, 3)
    place = _fill(camera, known, at, times)
    p = _smooth(p, 0.045 * calm, FPS)
    place = _smooth(place, 0.12, FPS)
    lean = _lean(p)
    level = bodypose._axis_angle(np.array([1.0, 0, 0]), -lean)
    p, place = p @ level.T, place @ level.T
    way, lift = _travel(p, place)
    joints: dict[str, list[list[float]]] = {}
    turns, heights = [], []
    for frame in p:
        pose = bodypose.joints_from_landmarks(frame * turned)
        turns.append(pose["yaw"])
        heights.append(pose["height"])
        for name, angles in pose["joints"].items():
            joints.setdefault(name, []).append(angles)
    turn = np.degrees(np.unwrap(np.radians(turns)))
    start = math.radians(turn[0])
    # into the figure's own space: it starts facing +Z
    c, s = math.cos(-start), math.sin(-start)
    way = way - way[0]
    way = np.column_stack([way[:, 0] * c + way[:, 1] * s, -way[:, 0] * s + way[:, 1] * c])
    if not travel:
        way = way * 0
    # the same angle written without a turn of 360 between one frame and the next
    smooth = {name: np.degrees(np.unwrap(np.radians(np.array(track)), axis=0)) for name, track in joints.items()}
    return {"fps": FPS, "count": len(times), "joints": {name: np.round(track, 1).tolist() for name, track in smooth.items()}, "turn": np.round(turn - turn[0], 1).tolist(),
            "way": np.round(way, 3).tolist(), "lift": np.round(lift, 3).tolist(), "height": round(float(np.median(heights)), 2), "found": int(known.sum()), "looked": len(readings)}
